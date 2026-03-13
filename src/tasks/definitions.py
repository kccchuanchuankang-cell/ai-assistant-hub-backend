"""定义 Task 链：支持顺序（PO→Tech→QA→User→汇总）、并行、以及多轮讨论。"""
from crewai import Task


def get_stream_step_labels(num_rounds: int = 1) -> list[str]:
    """根据轮数生成步骤标签，用于控制台进度显示。共 4*num_rounds+1 步。"""
    labels: list[str] = []
    total = 4 * num_rounds + 1
    for r in range(num_rounds):
        base = 4 * r
        labels.append(f"{base + 1}/{total} 第{r + 1}轮-产品负责人（PO）")
        labels.append(f"{base + 2}/{total} 第{r + 1}轮-技术负责人")
        labels.append(f"{base + 3}/{total} 第{r + 1}轮-测试（QA）")
        labels.append(f"{base + 4}/{total} 第{r + 1}轮-用户代言人")
    labels.append(f"{total}/{total} 汇总精炼 Backlog 报告")
    return labels


def _round1_po_desc(parallel: bool) -> str:
    return """请根据以下待办输入，澄清业务价值与优先级，输出要足够详细以便后续拆分与验收。
【平台】{platform}
【需求面向对象】{target_audience}
待办输入：
{backlog_input}
若提供了 prd_path（{prd_path}），可用 read_prd 工具对齐产品目标；可选 search_competitor、search_pain_points 获取上下文。
请结合「平台」与「面向对象」理解需求场景。若平台或对象未填写，可忽略或做合理假设。
请用中文输出，且每条需求至少包含：
1. 业务价值说明（2～3 句：解决谁的问题、带来什么收益）；
2. MoSCoW 优先级（必须/应该/可以/不做）及简要理由；
3. 初步验收期望（2～4 条可验证的要点）。
不要只写一句话，要写清「为什么重要」和「怎么算完成」。"""


def _round2_po_desc() -> str:
    return """第一轮讨论已完成。请以产品负责人视角做第二轮发言：基于上述 PO、技术、QA、用户代言人的输出，补充或修正价值与优先级、回应技术/测试/用户角度的疑问或建议。平台：{platform}；面向对象：{target_audience}。仍用中文、每条需求含价值说明、MoSCoW 与理由、验收要点。"""


def _round1_tech_desc(parallel: bool) -> str:
    if parallel:
        return """请根据以下待办输入，按 INVEST 原则拆成可开发的小故事（与 PO/QA/用户代言人并行，仅基于同一份输入）。【上下文】平台：{platform}；面向对象：{target_audience}。"""
    return """根据上下文里 PO 的价值与优先级结论，按 INVEST 原则拆成可开发的小故事。【上下文】平台：{platform}；面向对象：{target_audience}。估点与风险时请考虑平台差异（如 Web/App/小程序/API）。"""


def _round2_tech_desc() -> str:
    return """第一轮讨论已完成。请以技术负责人视角做第二轮发言：基于上述各角色输出，补充或修正故事拆分、估点与风险、回应 PO/QA/用户角度的疑问。平台：{platform}；面向对象：{target_audience}。"""


def _round1_qa_desc(parallel: bool) -> str:
    if parallel:
        return """请根据以下待办输入，从测试角度为需求/故事补充验收标准与边界场景（与 PO/Tech/用户代言人并行）。【上下文】平台：{platform}；面向对象：{target_audience}。"""
    return """根据上下文中 PO 与 Tech 的输出，为每条故事补充完整、可测试的验收标准与边界场景。【上下文】平台：{platform}；面向对象：{target_audience}。"""


def _round2_qa_desc() -> str:
    return """第一轮讨论已完成。请以 QA 视角做第二轮发言：基于上述各角色输出，补充或修正验收标准与边界场景、回应其他角色提出的测试相关问题。平台：{platform}；面向对象：{target_audience}。"""


def _round1_user_desc(parallel: bool) -> str:
    if parallel:
        return """请根据以下待办输入，从用户视角补充真实场景、痛点和反馈（与 PO/Tech/QA 并行）。【上下文】平台：{platform}；面向对象：{target_audience}。"""
    return """根据前面所有上下文，从用户视角补充真实场景、痛点和反馈。【上下文】平台：{platform}；面向对象：{target_audience}。"""


def _round2_user_desc() -> str:
    return """第一轮讨论已完成。请以用户代言人视角做第二轮发言：基于上述各角色输出，补充或修正用户场景与成功标准、回应其他角色提到的用户侧问题。平台：{platform}；面向对象：{target_audience}。若配置了 pain_points_source，可使用 search_pain_points。"""


_COMMON_TECH = """
对每个故事必须给出：
1. 故事标题（一句话用户故事风格）；
2. 1～2 句描述/范围说明；
3. 故事点估点（1/2/3/5/8）及估点理由；
4. 技术风险或依赖（至少 2 条）；
5. 建议实现顺序或依赖关系（如有）。
请用中文、按故事分小节输出。"""

_COMMON_QA = """
对每条故事或每个需求主题必须给出：
1. 验收标准（至少 3～5 条）：Given-When-Then 或「当…时，应…」的格式；
2. 边界与异常场景（至少 2～3 条）；
3. 非功能考量（若适用）。
请用中文、按故事或主题分小节列出。"""

_COMMON_USER = """
对每条故事或每个主题请输出：
1. 典型用户场景（谁、在什么情境下、怎么使用，2～3 句）；
2. 现有痛点或期望；
3. 用户角度的成功标准。
请用中文、按故事或主题分小节，内容具体可感。若配置了 pain_points_source，请使用 search_pain_points。"""


def create_tasks(
    agents,
    output_file: str | None = None,
    parallel: bool = False,
    num_rounds: int = 1,
):
    """创建 4*num_rounds+1 个任务。num_rounds=1 为单轮；>1 时每轮为 PO→Tech→QA→User，第二轮起基于上一轮输出补充/修正。parallel 仅影响第一轮四任务是否并行。"""
    po, tech, qa, user_advocate = (
        agents["product_owner"],
        agents["tech_lead"],
        agents["qa"],
        agents["user_advocate"],
    )
    tasks: list[Task] = []
    last_round: list[Task] = []

    for r in range(num_rounds):
        is_first = r == 0
        ctx_po = [] if (is_first and parallel) else last_round
        t_po = Task(
            description=_round1_po_desc(parallel) if is_first else _round2_po_desc(),
            expected_output="中文 Markdown：每条需求包含「价值说明」「MoSCoW 与理由」「验收要点」。",
            agent=po,
            context=ctx_po,
            async_execution=parallel and is_first,
        )
        tasks.append(t_po)

        ctx_tech = [] if (is_first and parallel) else (last_round + [t_po])
        t_tech = Task(
            description=(_round1_tech_desc(parallel) if is_first else _round2_tech_desc()) + _COMMON_TECH,
            expected_output="中文 Markdown：每个故事一小节，含标题、描述、故事点+理由、风险/依赖、实现顺序。",
            agent=tech,
            context=ctx_tech,
            async_execution=parallel and is_first,
        )
        tasks.append(t_tech)

        ctx_qa = [] if (is_first and parallel) else (last_round + [t_po, t_tech])
        t_qa = Task(
            description=(_round1_qa_desc(parallel) if is_first else _round2_qa_desc()) + _COMMON_QA,
            expected_output="中文 Markdown：每条故事/主题含 3～5 条 AC、2～3 条边界/异常、非功能要点（若适用）。",
            agent=qa,
            context=ctx_qa,
            async_execution=parallel and is_first,
        )
        tasks.append(t_qa)

        ctx_user = [] if (is_first and parallel) else (last_round + [t_po, t_tech, t_qa])
        t_user = Task(
            description=(_round1_user_desc(parallel) if is_first else _round2_user_desc()) + _COMMON_USER,
            expected_output="中文 Markdown：每条故事/主题含「典型场景」「痛点/期望」「用户角度的成功标准」。",
            agent=user_advocate,
            context=ctx_user,
            async_execution=parallel and is_first,
        )
        tasks.append(t_user)
        last_round = [t_po, t_tech, t_qa, t_user]

    task_summary = Task(
        description="""将整场 Grooming 汇总成一份可直接用于评审的详细 Markdown 报告。要求内容充实、结构清晰。
【上下文】平台：{platform}；需求面向对象：{target_audience}。请在摘要或总览中体现这两项（若已提供）。
必须包含以下部分（均用中文）：

## 1. 报告标题与摘要
- 标题：Backlog Grooming 报告 - [主题/产品名]
- 摘要：3～5 句话概括本次梳理的范围、主要结论与建议（优先级、故事数、主要风险）

## 2. 精炼待办总览（表格）
表格列：故事标题 | 优先级(MoSCoW) | 故事点 | 风险等级 | 备注

## 3. 逐条故事详情（每条故事一个小节）
每个小节必须包含：
- **故事标题**
- **价值说明**（为什么做、为谁）
- **优先级与理由**
- **故事点与估点理由**
- **验收标准**（列表，至少 3 条，Given/When/Then 或可测试表述）
- **边界与异常**（列表）
- **技术风险与依赖**
- **用户场景与反馈要点**

## 4. 待澄清项与风险汇总（可选）
- 待澄清：需要产品/业务进一步确认的问题列表
- 风险汇总：按优先级或类型归纳的主要风险

请全文使用中文，不要用 ``` 代码块包裹，直接输出纯 Markdown。篇幅要充实，便于团队评审与开发排期。""",
        expected_output="中文：结构完整的 Markdown 报告，含摘要、总览表、每条故事的详细小节（价值/优先级/估点/AC/边界/风险/用户反馈）、待澄清与风险汇总。",
        agent=po,
        context=last_round,
        output_file=output_file,
    )
    tasks.append(task_summary)
    return tasks
