"""Group chat grooming crew: hierarchical process with a configurable manager agent."""

from __future__ import annotations

from typing import Any

from crewai import Crew, Process, Task

from src.agents.factory import build_group_agents


def create_group_grooming_crew(
    *,
    contacts: list[dict[str, Any]],
    manager_contact_id: str | None,
    models: list[dict[str, Any]] | None = None,
    stream: bool = False,
    num_rounds: int = 1,
    parallel: bool = False,
) -> Crew:
    agents, manager_agent, resolved_manager_id = build_group_agents(
        contacts,
        manager_contact_id=manager_contact_id,
        models=models,
        disable_manager_tools=True,
    )
    # CrewAI validation: manager_agent must not be included in agents list.
    agents_no_manager = [a for a in agents if a is not manager_agent]

    participants_md = "\n".join(
        [f"- {c.get('name') or c.get('id')}（{c.get('role') or 'AI'}）" for c in contacts if c.get("type") == "ai"]
    )
    if not participants_md:
        participants_md = "- (no AI participants)"

    # One high-level task for the manager; in hierarchical mode, manager may delegate to other agents.
    desc = (
        "你是本次 Grooming 会议的主持人（Manager）。请基于输入的待办，组织一场虚拟 Grooming 会议并输出详细的 Markdown 报告。\n"
        "\n"
        "【参与者（可 delegation）】\n"
        f"{participants_md}\n"
        "\n"
        "【上下文】平台：{platform}；需求面向对象：{target_audience}。\n"
        "待办输入：\n"
        "{backlog_input}\n"
        "\n"
        "要求：\n"
        f"- 讨论轮数约为 {max(1, int(num_rounds))} 轮；若 parallel={str(bool(parallel)).lower()}，可在第一轮并行征询多个视角再汇总。\n"
        "- 请主动向其他参与者分配子任务并收集观点（PO/Tech/QA/用户视角），然后在报告中综合。\n"
        "- 报告必须结构清晰、内容充实，可直接用于评审与排期。\n"
        "- 全文用中文，不要用 ``` 代码块包裹，直接输出纯 Markdown。\n"
        "\n"
        "必须包含以下部分（均用中文）：\n"
        "## 1. 报告标题与摘要\n"
        "## 2. 精炼待办总览（表格）\n"
        "## 3. 逐条故事详情（每条故事一个小节：价值/优先级/估点/AC/边界/风险/用户反馈）\n"
        "## 4. 待澄清项与风险汇总（可选）\n"
    )

    task = Task(
        description=desc,
        expected_output="中文：结构完整的 Markdown 报告，含摘要、总览表、逐条故事详情（价值/优先级/估点/AC/边界/风险/用户反馈）、待澄清与风险汇总。",
        agent=manager_agent,
    )

    return Crew(
        agents=agents_no_manager,
        tasks=[task],
        process=Process.hierarchical,
        manager_agent=manager_agent,
        verbose=True,
        stream=stream,
        tracing=False,
    )
