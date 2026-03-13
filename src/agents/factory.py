"""Build dynamic CrewAI agents from persisted contacts (for group chat)."""

from __future__ import annotations

import os
from typing import Any

from crewai import Agent, LLM

from src.config import LLM_PROVIDER, OPENAI_MODEL, GLM_MODEL, GLM_BASE_URL
from src.tools import ReadPRDTool, SearchCompetitorTool, SearchPainPointsTool


def default_llm() -> LLM:
    """CrewAI native LLM, matching src.agents.definitions._default_llm()."""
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


def llm_from_model_record(model: dict[str, Any]) -> LLM:
    litellm_model = (model.get("litellmModel") or "").strip()
    if not litellm_model:
        return default_llm()
    provider = (model.get("provider") or "").strip().lower()
    # In this repo we don't guarantee optional provider extras (e.g. crewai[anthropic]) are installed.
    # If an unsupported provider is selected, fall back to the default LLM (usually GLM in your .env).
    if provider and provider not in ("openai", "glm"):
        return default_llm()
    base_url = (model.get("baseUrl") or "").strip() or None
    api_key_env = (model.get("apiKeyEnv") or "").strip()
    api_key = os.getenv(api_key_env) if api_key_env else None
    kwargs: dict[str, Any] = {"model": litellm_model, "temperature": 0.3}
    if base_url:
        kwargs["base_url"] = base_url
    if api_key:
        kwargs["api_key"] = api_key
    try:
        return LLM(**kwargs)
    except Exception:
        return default_llm()


def _toolset_for_contact(
    contact: dict[str, Any],
    *,
    is_manager: bool,
    disable_manager_tools: bool,
) -> list[Any]:
    # Keep it simple and predictable: choose tools based on the role text.
    role_text = (contact.get("role") or "") + " " + (contact.get("name") or "")
    role_text = role_text.lower()

    read_prd = ReadPRDTool()
    search_competitor = SearchCompetitorTool()
    search_pain_points = SearchPainPointsTool()

    if is_manager:
        if disable_manager_tools:
            return []
        return [read_prd, search_competitor, search_pain_points]

    # PO-ish
    if ("po" in role_text) or ("产品" in role_text):
        return [read_prd, search_competitor, search_pain_points]
    # Tech-ish
    if ("tech" in role_text) or ("开发" in role_text) or ("技术" in role_text) or ("工程" in role_text):
        return [read_prd, search_competitor]
    # QA-ish
    if ("qa" in role_text) or ("测试" in role_text):
        return [read_prd]
    # User advocate-ish
    if ("用户" in role_text):
        return [read_prd, search_pain_points]

    return [read_prd]


def build_group_agents(
    contacts: list[dict[str, Any]],
    *,
    manager_contact_id: str | None,
    models: list[dict[str, Any]] | None = None,
    llm: LLM | None = None,
    disable_manager_tools: bool = False,
) -> tuple[list[Agent], Agent, str | None]:
    """Return (agents, manager_agent, resolved_manager_contact_id)."""
    base_llm = llm or default_llm()
    model_map: dict[str, dict[str, Any]] = {m["id"]: m for m in (models or []) if m.get("id")}

    ai_contacts = [c for c in contacts if c.get("type") == "ai"]
    resolved_manager_id = manager_contact_id if manager_contact_id else (ai_contacts[0]["id"] if ai_contacts else None)

    agents: list[Agent] = []
    manager_agent: Agent | None = None

    for c in ai_contacts:
        is_manager = bool(resolved_manager_id and c.get("id") == resolved_manager_id)
        role = (c.get("role") or "AI Agent").strip()
        name = (c.get("name") or c.get("id") or "AI").strip()
        system_prompt = (c.get("systemPrompt") or "").strip()
        desc = (c.get("description") or "").strip()

        contact_llm = base_llm
        mid = c.get("modelId")
        if mid and mid in model_map:
            contact_llm = llm_from_model_record(model_map[mid])

        agent = Agent(
            role=f"{name}（{role}）" if role else name,
            goal=f"在 Grooming 会议中以「{role or name}」视角帮助梳理需求，输出结构化、可执行的结论。",
            backstory=system_prompt or desc or f"你是{name}，在虚拟 Grooming 会议中与团队协作产出可交付的需求梳理报告。",
            tools=_toolset_for_contact(c, is_manager=is_manager, disable_manager_tools=disable_manager_tools),
            llm=contact_llm,
            verbose=True,
            allow_delegation=is_manager,
        )

        agents.append(agent)
        if is_manager:
            manager_agent = agent

    if manager_agent is None:
        # Fallback: create a small manager even if there are no AI contacts.
        manager_agent = Agent(
            role="Facilitator（Manager）",
            goal="组织 Grooming 会议并输出结构化报告。",
            backstory="你是会议主持人，擅长组织讨论、分配任务并汇总结论。",
            tools=[ReadPRDTool(), SearchCompetitorTool(), SearchPainPointsTool()],
            llm=llm,
            verbose=True,
            allow_delegation=True,
        )
        agents.append(manager_agent)
        resolved_manager_id = None

    return agents, manager_agent, resolved_manager_id
