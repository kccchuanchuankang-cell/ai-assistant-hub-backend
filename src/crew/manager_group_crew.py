"""Generic group chat crew: manager delegates to chat members and summarizes."""

from __future__ import annotations

from typing import Any

from crewai import Crew, Process, Task

from src.agents.factory import build_group_agents


def create_group_manager_crew(
    *,
    contacts: list[dict[str, Any]],
    manager_contact_id: str | None,
    models: list[dict[str, Any]] | None = None,
    stream: bool = False,
) -> Crew:
    agents, manager_agent, _resolved_manager_id = build_group_agents(
        contacts,
        manager_contact_id=manager_contact_id,
        models=models,
        disable_manager_tools=True,
    )
    # CrewAI validation: manager_agent must not be included in agents list.
    agents_no_manager = [a for a in agents if a is not manager_agent]

    participants_md = "\n".join(
        [
            f"- {c.get('name') or c.get('id')}（{c.get('role') or 'AI'}）"
            for c in contacts
            if c.get('type') == 'ai'
        ]
    )
    if not participants_md:
        participants_md = "- (no AI participants)"

    desc = (
        "你是这个群聊的 Manager，负责把用户需求拆解成可执行的步骤，并把子任务分配给群里的 AI 成员，然后汇总输出。\n"
        "\n"
        "【参与者（可 delegation）】\n"
        f"{participants_md}\n"
        "\n"
        "【用户需求】\n"
        "{request}\n"
        "\n"
        "要求：\n"
        "- 先输出一个简洁的计划（编号步骤），说明每步由谁负责。\n"
        "- 然后分别收集各参与者的观点/产出（可通过 delegation 获取）。\n"
        "- 最后给出你作为 Manager 的统一结论和下一步建议。\n"
        "- 全文用中文，不要用 ``` 代码块包裹，直接输出纯 Markdown。\n"
    )

    task = Task(
        description=desc,
        expected_output="中文：含计划、各成员产出、最终汇总结论的 Markdown。",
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
