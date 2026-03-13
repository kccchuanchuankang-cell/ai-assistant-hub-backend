"""Single agent chat response crew.

We run one Agent (the target contact) with its configured modelId.
"""

from __future__ import annotations

from typing import Any

from crewai import Crew, Process, Task

from src.agents.factory import build_group_agents


def create_single_agent_crew(
    *,
    contact: dict[str, Any],
    models: list[dict[str, Any]] | None = None,
    stream: bool = False,
    disable_tools: bool = False,
) -> Crew:
    agents, manager_agent, _ = build_group_agents(
        [contact],
        manager_contact_id=contact.get('id'),
        models=models,
        disable_manager_tools=disable_tools,
    )

    # build_group_agents returns a manager_agent even for a single contact.
    desc = (
        "你将以该群成员的身份参与对话。请结合聊天历史与用户最新消息，给出高质量、可执行的回答。\n"
        "\n"
        "【聊天历史（节选）】\n"
        "{history}\n"
        "\n"
        "【用户最新消息】\n"
        "{user_text}\n"
        "\n"
        "要求：\n"
        "- 全文用中文（除非用户明确要求其他语言）。\n"
        "- 如果信息不足，先提出澄清问题，再给出初步建议。\n"
        "- 不要输出无意义的寒暄。\n"
    )

    task = Task(
        description=desc,
        expected_output="中文：对用户问题的回答（必要时含澄清问题）。",
        agent=manager_agent,
    )

    return Crew(
        agents=agents,
        tasks=[task],
        process=Process.sequential,
        verbose=True,
        stream=stream,
        tracing=False,
    )