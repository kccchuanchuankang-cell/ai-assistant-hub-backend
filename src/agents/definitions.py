"""Define CrewAI agents: PO, Tech Lead, QA, User Advocate (verbose=True)."""
import os

from crewai import Agent, LLM

from src.config import LLM_PROVIDER, OPENAI_MODEL, GLM_MODEL, GLM_BASE_URL
from src.tools import ReadPRDTool, SearchCompetitorTool, SearchPainPointsTool


def _default_llm():
    """用 CrewAI 原生 LLM，根据 GROOMING_LLM 选 OpenAI 或 GLM（智谱 OpenAI 兼容接口）。"""
    if LLM_PROVIDER == "glm":
        api_key = os.getenv("GLM_API_KEY") or os.getenv("ZHIPUAI_API_KEY")
        return LLM(
            model=GLM_MODEL,
            base_url=GLM_BASE_URL,
            api_key=api_key,
            temperature=0.3,
        )
    return LLM(
        model=OPENAI_MODEL if OPENAI_MODEL.startswith("openai/") else f"openai/{OPENAI_MODEL}",
        temperature=0.3,
    )


def create_agents(llm=None):
    """Create the 4 core agents for Grooming. All use verbose=True."""
    if llm is None:
        llm = _default_llm()

    read_prd = ReadPRDTool()
    search_competitor = SearchCompetitorTool()
    search_pain_points = SearchPainPointsTool()

    product_owner = Agent(
        role="产品负责人（PO）",
        goal="澄清需求业务价值、优先级（MoSCoW）、验收期望与范围边界，输出可执行的待办项。",
        backstory="你是敏捷团队中的产品负责人，关注用户价值、清晰的验收标准与优先级排序，让团队先做对的事。",
        tools=[read_prd, search_competitor, search_pain_points],
        llm=llm,
        verbose=True,
    )

    tech_lead = Agent(
        role="技术负责人 / 开发",
        goal="评估技术可行性，按 INVEST 原则拆分故事，给出依赖与故事点估点（类 Planning Poker），并标注实现风险。",
        backstory="你是资深开发与技术负责人，擅长把 Epic 拆成可开发的小故事、估点，并提前识别技术风险与依赖。",
        tools=[read_prd, search_competitor],
        llm=llm,
        verbose=True,
    )

    qa = Agent(
        role="测试工程师（QA）",
        goal="保证可测性，补全验收标准与边界、异常场景，让「完成」有清晰的验收依据。",
        backstory="你是 QA，重视清晰的验收条件、测试场景和边界/异常用例，确保交付可验证。",
        tools=[read_prd],
        llm=llm,
        verbose=True,
    )

    user_advocate = Agent(
        role="用户代言人",
        goal="从用户视角补充真实场景、体验与痛点反馈，让待办与用户需求对齐。",
        backstory="你代表终端用户，强调功能在真实场景中的用法、现有痛点以及用户反馈中的诉求。",
        tools=[read_prd, search_pain_points],
        llm=llm,
        verbose=True,
    )

    return {
        "product_owner": product_owner,
        "tech_lead": tech_lead,
        "qa": qa,
        "user_advocate": user_advocate,
    }
