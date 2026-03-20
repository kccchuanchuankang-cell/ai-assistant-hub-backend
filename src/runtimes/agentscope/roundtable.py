from __future__ import annotations

import os
import re
from typing import Any

from .adapters import render_agentscope_team_context


def _find_team_role(runtime: Any, contact: dict[str, Any]) -> dict[str, Any] | None:
    resolver = getattr(runtime, "find_team_role_for_contact", None)
    if callable(resolver):
        return resolver(contact)
    return None


def _render_missing_roles(runtime: Any) -> str:
    renderer = getattr(runtime, "render_missing_team_roles", None)
    if callable(renderer):
        return renderer()
    return ""


def _output_contract(runtime: Any) -> str:
    lines: list[str] = []
    if getattr(runtime, "output_format_label", None) or getattr(runtime, "output_format_id", None):
        label = getattr(runtime, "output_format_label", None) or getattr(runtime, "output_format_id", None)
        format_id = getattr(runtime, "output_format_id", None)
        render_as = getattr(runtime, "output_format_render_as", None)
        suffix = ""
        if format_id or render_as:
            suffix = f"（{format_id or '-'} / {render_as or '-'}）"
        lines.append(f"- 最终输出格式：{label}{suffix}")
    if getattr(runtime, "output_format_schema_name", None):
        lines.append(f"- 输出 Schema：{runtime.output_format_schema_name}")
    if getattr(runtime, "prompt_contract", None):
        lines.append(f"- 输出合约：{runtime.prompt_contract}")
    if not lines:
        return ""
    return "\n\n【输出合约】\n" + "\n".join(lines) + "\n"

def _extract_react_role_preferences(react_brief: str) -> list[str]:
    if not react_brief:
        return []
    patterns = [
        r"优先角色[:：]\s*(.+)",
        r"建议优先角色[:：]\s*(.+)",
        r"先让以下角色发言[:：]\s*(.+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, react_brief)
        if not match:
            continue
        raw = match.group(1).splitlines()[0]
        candidates = [part.strip(' -、，,；;。') for part in re.split(r'[、，,；;]+', raw) if part.strip()]
        return [candidate for candidate in candidates if candidate]
    return []


def _react_requests_direct_summary(react_brief: str) -> bool:
    if not react_brief:
        return False
    keywords = ("可直接汇总", "直接汇总", "无需下一轮", "可以结束讨论", "建议直接总结")
    return any(keyword in react_brief for keyword in keywords)


def _extract_react_focus_hint(text: str) -> str:
    if not text:
        return ""

    section_patterns = [
        r"##\s*下一步决策\s*(.+?)(?=\n##|\Z)",
        r"##\s*下一轮焦点\s*(.+?)(?=\n##|\Z)",
    ]
    for pattern in section_patterns:
        match = re.search(pattern, text, re.S)
        if match:
            extracted = match.group(1).strip()
            if extracted:
                return extracted

    line_patterns = [
        r"下一步决策[:：]\s*(.+)",
        r"下一轮焦点[:：]\s*(.+)",
        r"重点追问[:：]\s*(.+)",
    ]
    for pattern in line_patterns:
        match = re.search(pattern, text)
        if match:
            extracted = match.group(1).splitlines()[0].strip()
            if extracted:
                return extracted
    return ""


def _react_signal_for_round(react_brief: str, previous_summary: str, round_index: int) -> str:
    if round_index == 1:
        return react_brief
    return previous_summary or react_brief


def _react_requests_stop_after_round(text: str) -> bool:
    if not text:
        return False
    keywords = (
        "可直接汇总",
        "直接汇总",
        "无需下一轮",
        "可以结束讨论",
        "建议直接总结",
        "本轮后结束",
        "建议本轮收口",
    )
    return any(keyword in text for keyword in keywords)


def _extract_named_roles(text: str, patterns: list[str]) -> list[str]:
    if not text:
        return []
    for pattern in patterns:
        match = re.search(pattern, text)
        if not match:
            continue
        raw = match.group(1).splitlines()[0]
        candidates = [part.strip(' -、，,；;。') for part in re.split(r'[、，,；;]+', raw) if part.strip()]
        cleaned = [candidate for candidate in candidates if candidate]
        if cleaned:
            return cleaned
    return []


def _extract_react_skip_roles(text: str) -> list[str]:
    return _extract_named_roles(
        text,
        [
            r"可跳过角色[:：]\s*(.+)",
            r"本轮可跳过角色[:：]\s*(.+)",
            r"本轮可不发言角色[:：]\s*(.+)",
        ],
    )


def _extract_react_blocking_roles(text: str) -> list[str]:
    return _extract_named_roles(
        text,
        [
            r"必须补位角色[:：]\s*(.+)",
            r"继续前需补位[:：]\s*(.+)",
            r"阻塞角色缺口[:：]\s*(.+)",
        ],
    )


def _match_role_names(runtime: Any, contact: dict[str, Any]) -> str:
    role = _find_team_role(runtime, contact) or {}
    return " ".join(
        value
        for value in [
            contact.get("name") or "",
            contact.get("role") or "",
            role.get("suggestedName") or "",
            role.get("role") or "",
            role.get("id") or "",
        ]
        if value
    )


def _filter_contacts_by_skip_roles(runtime: Any, contacts: list[dict[str, Any]], react_signal: str) -> tuple[list[dict[str, Any]], list[str]]:
    skip_roles = _extract_react_skip_roles(react_signal)
    if not skip_roles:
        return contacts, []
    kept: list[dict[str, Any]] = []
    skipped: list[str] = []
    for contact in contacts:
        if contact.get("id") == getattr(runtime, "manager_id", None):
            kept.append(contact)
            continue
        joined = _match_role_names(runtime, contact)
        if any(role_name and role_name in joined for role_name in skip_roles):
            skipped.append(contact.get("name") or contact.get("id") or "未命名成员")
            continue
        kept.append(contact)
    return kept, skipped


def _react_blocked_by_missing_roles(runtime: Any, react_signal: str, missing_roles_text: str) -> bool:
    blocking_roles = _extract_react_blocking_roles(react_signal)
    if not blocking_roles or not missing_roles_text:
        return False
    return any(role_name and role_name in missing_roles_text for role_name in blocking_roles)


def _sort_contacts_by_react(runtime: Any, contacts: list[dict[str, Any]], react_brief: str) -> list[dict[str, Any]]:
    preferences = _extract_react_role_preferences(react_brief)
    if not preferences:
        return contacts

    def score(contact: dict[str, Any]) -> tuple[int, int, str]:
        role = _find_team_role(runtime, contact) or {}
        values = [
            contact.get("name") or "",
            contact.get("role") or "",
            role.get("suggestedName") or "",
            role.get("role") or "",
            role.get("id") or "",
        ]
        best = len(preferences) + 1
        joined = _match_role_names(runtime, contact)
        for index, pref in enumerate(preferences):
            if pref and pref in joined:
                best = index
                break
        is_manager = 1 if contact.get("id") == getattr(runtime, "manager_id", None) else 0
        return (best, is_manager, contact.get("name") or contact.get("id") or "")

    return sorted(list(contacts), key=score)



def _run_manager_react_brief(runtime: Any, *, topic: str, team_context: str, missing_roles_text: str, contract_text: str) -> str:
    prompt = (
        "你是本次 AgentScope 团队协作中的 Manager，当前启用了 ReAct 推理模式。\n"
        "请先完成一轮轻量的观察-判断-决策，不要直接输出最终结论。\n\n"
        "输出要求：\n"
        "- 使用结构化 Markdown\n"
        "- 必须包含三个分段：观察、判断、下一步决策\n"
        "- 观察：总结当前输入、材料、团队与角色缺口\n"
        "- 判断：指出当前最关键的风险、冲突、待确认项\n"
        "- 下一步决策：说明这轮准备先让哪些角色发言、重点追什么\n"
        "- 简洁，不要代替最终总结\n\n"
        f"用户输入：\n{topic}\n\n"
        f"{getattr(runtime, 'material_context', '')}"
        f"{team_context}"
        f"{missing_roles_text + chr(10) + chr(10) if missing_roles_text else ''}"
        f"{contract_text}"
    )
    return runtime.run_manager_summary(prompt, getattr(runtime, "skill_id", "agentscope"))


def run_agentscope_roundtable(runtime: Any, definition: Any, topic: str) -> str:
    runtime.control_signals = {
        "status": "执行中",
        "focus": "",
        "skippedRoles": [],
        "blockedRoles": [],
        "stopDecision": "",
        "reactPlan": "",
    }

    runtime.emit_status(
        "workflow_executor_start",
        f"{runtime.executor_title or 'AgentScope Executor'} 正在组织多角色 roundtable…",
        contact_id=runtime.manager_id,
        event="status",
    )
    runtime.emit_status(
        "workflow_executor_runtime",
        "当前使用 AgentScope 实验执行器，流程会先生成协作计划，再按角色逐步推进。",
        contact_id=runtime.manager_id,
        event="status",
    )

    team_context = render_agentscope_team_context(
        team_blueprint=runtime.team_blueprint,
        manager_contact=runtime.manager_contact,
        ai_contacts=runtime.ai_contacts,
    )

    plan_lines = [
        "## AgentScope 协作计划",
        "- 先由 Manager 判断当前问题和团队状态",
        "- 再按角色逐个收集关键观点",
        "- 每轮结束由 Manager 收敛，并决定是否继续下一轮",
    ]
    contract_text = _output_contract(runtime)
    if contract_text:
        plan_lines.append("- 最终产出必须遵守当前工作台定义的输出格式与 schema")
    missing_roles_text = _render_missing_roles(runtime)
    if missing_roles_text:
        plan_lines.append("- 当前存在角色缺口，本轮将按降级模式推进")

    runtime.emit_status("agentscope_plan", "AgentScope 正在生成 roundtable 协作计划…", contact_id=runtime.manager_id, event="status")
    react_brief = ""
    if getattr(runtime, "reasoning_mode", "plain") == "react" and runtime.manager_contact:
        runtime.emit_status(
            "manager_react_observe",
            "Manager ReAct 正在观察上下文与团队状态…",
            contact_id=runtime.manager_id,
            event="manager_delta",
        )
        react_brief = _run_manager_react_brief(
            runtime,
            topic=topic,
            team_context=team_context,
            missing_roles_text=missing_roles_text,
            contract_text=contract_text,
        )
        runtime.control_signals["reactPlan"] = react_brief
        runtime.emit_manager_message(f"## Manager ReAct 计划\n\n{react_brief}", status="sent")
        runtime.emit_status(
            "manager_react_decide",
            "Manager ReAct 已完成当前阶段判断，接下来将按计划组织成员协作。",
            contact_id=runtime.manager_id,
            event="manager_done",
        )
    ordered_contacts = _sort_contacts_by_react(runtime, runtime.ai_contacts, react_brief)
    react_direct_summary = _react_requests_direct_summary(react_brief)
    effective_num_rounds = runtime.num_rounds
    if react_direct_summary and runtime.num_rounds > 1 and not missing_roles_text:
        effective_num_rounds = 1
        runtime.emit_status(
            "manager_react_shortcut",
            "Manager ReAct 判断本次问题可在首轮完成收敛，系统将优先在第一轮后直接汇总。",
            contact_id=runtime.manager_id,
            event="manager_delta",
        )
    runtime.emit_manager_message("\n".join(plan_lines), status="sent")

    if missing_roles_text:
        runtime.emit_status(
            "agentscope_degraded_mode",
            "AgentScope 检测到必需角色缺失，本轮将按降级模式继续执行。",
            contact_id=runtime.manager_id,
            event="status",
        )
        runtime.emit_manager_message(missing_roles_text, status="sent")

    if os.getenv("AUTO_GROOMING_FAKE") == "1":
        others = [c for c in ordered_contacts if c.get("id") != runtime.manager_id]
        round_summaries: list[str] = []
        for round_index in range(1, effective_num_rounds + 1):
            runtime.emit_status(
                "workflow_round_start",
                definition.round_start_template.format(round_index=round_index),
                contact_id=runtime.manager_id,
                event="status",
            )
            for contact in others:
                runtime.emit_status(
                    "agentscope_member_start",
                    f"{contact.get('name') or contact.get('id')} 正在用 AgentScope 角色模式发言…",
                    contact_id=contact.get("id"),
                    event="member_start",
                )
                role = _find_team_role(runtime, contact)
                role_name = (role or {}).get("suggestedName") or contact.get("name") or contact.get("id")
                runtime.emit_message(
                    contact["id"],
                    f"## {role_name}（FAKE）\n- 第 {round_index} 轮观点\n- 围绕 `{topic or '(empty)'}` 给出本角色判断\n- 提示下一位角色继续补充",
                )
            if runtime.manager_contact and round_index < effective_num_rounds:
                interim = f"## 第 {round_index} 轮 AgentScope 收敛（FAKE）\n- 已完成本轮观点收集\n- 下一轮将继续围绕争议点推进"
                round_summaries.append(interim)
                runtime.emit_manager_message(interim, status="sent")

        final_text = (
            "# AgentScope Roundtable 结果（FAKE）\n\n"
            "## 输入\n"
            f"{topic or '(empty)'}\n\n"
            "## 协作方式\n"
            "- AgentScope 负责组织 roundtable\n"
            "- Manager 做多轮收敛\n\n"
            "## 最终结论\n"
            "- (mock) 已完成基于团队协作的正式总结\n"
        )
        runtime.emit_status(
            "workflow_executor_completed",
            f"{runtime.executor_title or 'AgentScope Executor'} 已完成本次协作。",
            contact_id=runtime.manager_id,
            event="workflow_done",
        )
        return final_text

    round_summaries: list[str] = []
    all_contribution_blocks: list[str] = []

    for round_index in range(1, effective_num_rounds + 1):
        runtime.emit_status(
            "workflow_round_start",
            definition.round_start_template.format(round_index=round_index),
            contact_id=runtime.manager_id,
            event="status",
        )

        round_focus = (
            definition.first_round_context
            if round_index == 1
            else definition.followup_round_context
        )
        previous_summary = round_summaries[-1] if round_summaries else ""
        react_signal = _react_signal_for_round(react_brief, previous_summary, round_index)
        react_focus_hint = _extract_react_focus_hint(react_signal)

        if react_brief and round_index == 1:
            round_focus += f"\n\n【Manager ReAct 判断】\n{react_brief}"
        if previous_summary:
            round_focus += f"\n\n上一轮收敛：\n{previous_summary}"
        if react_focus_hint:
            round_focus += f"\n\n【本轮重点】\n{react_focus_hint}"
            runtime.control_signals["focus"] = react_focus_hint

        if react_brief and round_index == 1:
            runtime.emit_status(
                "manager_react_focus",
                "Manager ReAct 已将本轮重点同步给团队，成员将围绕该焦点展开协作。",
                contact_id=runtime.manager_id,
                event="manager_delta",
            )
        elif react_focus_hint:
            runtime.emit_status(
                f"manager_react_round_{round_index}_focus",
                f"Manager 已为第 {round_index} 轮指定新的追问焦点，团队将围绕该焦点继续补充。",
                contact_id=runtime.manager_id,
                event="manager_delta",
            )

        current_round_contacts = _sort_contacts_by_react(runtime, runtime.ai_contacts, react_signal)
        current_round_contacts, skipped_contacts = _filter_contacts_by_skip_roles(runtime, current_round_contacts, react_signal)
        if skipped_contacts:
            runtime.control_signals["skippedRoles"] = skipped_contacts
            runtime.emit_status(
                f"manager_react_round_{round_index}_skip",
                "Manager 判断本轮可暂时跳过部分角色：" + "、".join(skipped_contacts),
                contact_id=runtime.manager_id,
                event="manager_delta",
            )

        original_contacts = runtime.ai_contacts
        runtime.ai_contacts = current_round_contacts
        try:
            round_blocks = runtime.run_member_contributions(
                build_prompt=lambda _contact, ri=round_index, focus=round_focus: (
                    "你正在参加一个由 AgentScope 协调的多角色 roundtable。\n"
                    "请优先输出：1) 当前角色视角判断；2) 关键风险/约束；3) 建议交接给谁继续补充。\n\n"
                    f"第 {ri} 轮任务：\n{focus}\n\n"
                    f"用户输入：\n{topic}\n\n"
                    f"{runtime.material_context}"
                    f"{team_context}"
                    f"{contract_text}"
                    f"角色信息：{((_find_team_role(runtime, _contact) or {}).get('suggestedName') or _contact.get('name') or _contact.get('id'))}"
                    f" / {((_find_team_role(runtime, _contact) or {}).get('role') or _contact.get('role') or '成员')}\n"
                ),
                start_phase=f"agentscope_round_{round_index}_member_start",
                skill_id=definition.skill_id,
            )
        finally:
            runtime.ai_contacts = original_contacts
        all_contribution_blocks.extend(round_blocks)
        runtime.emit_status(
            "workflow_round_member_done",
            definition.member_done_template.format(round_index=round_index),
            contact_id=runtime.manager_id,
            event="member_done",
        )

        if runtime.manager_contact and round_index < effective_num_rounds:
            runtime.emit_status(
                f"agentscope_manager_round_{round_index}_summary_start",
                f"AgentScope Manager 正在收敛第 {round_index} 轮并决定下一轮焦点…",
                contact_id=runtime.manager_id,
                event="manager_delta",
            )
            contribution_context = ""
            if round_blocks:
                contribution_context = "\n\n【本轮成员观点】\n" + "\n\n".join(round_blocks[:4])
            interim_summary = runtime.run_manager_summary(
                (
                    "你是 AgentScope roundtable 的 Manager。请输出第 {round_index} 轮的中间小结。\n"
                    "要求：\n"
                    "- 用结构化 Markdown\n"
                    "- 包含：当前共识、分歧、待确认项、下一轮焦点、继续协作判断\n"
                    "- 继续协作判断只能写两种之一：继续下一轮 / 本轮后结束并汇总\n\n"
                    "用户输入：\n{topic}\n\n"
                    "{material_context}{team_context}{contribution_context}"
                ).format(
                    round_index=round_index,
                    topic=topic,
                    material_context=runtime.material_context,
                    team_context=team_context,
                    contribution_context=(
                        (
                            "\n\n【Manager ReAct 判断】\n" + react_brief
                            if react_brief and round_index == 1
                            else ""
                        )
                        + contribution_context
                        + contract_text
                    ),
                ),
                definition.skill_id,
            )
            round_summaries.append(interim_summary)
            runtime.emit_manager_message(interim_summary, status="sent")
            if _react_blocked_by_missing_roles(runtime, interim_summary, missing_roles_text):
                runtime.control_signals["status"] = "阻塞降级"
                runtime.control_signals["blockedRoles"] = _extract_react_blocking_roles(interim_summary)
                runtime.control_signals["stopDecision"] = "因关键角色缺口阻塞，直接进入风险化汇总"
                runtime.emit_status(
                    f"manager_react_round_{round_index}_blocked",
                    f"Manager 判断当前仍受关键角色缺口阻塞，后续轮次将暂停并直接进入风险化汇总。",
                    contact_id=runtime.manager_id,
                    event="manager_done",
                )
                break
            if _react_requests_stop_after_round(interim_summary) and not missing_roles_text:
                runtime.control_signals["status"] = "准备收口"
                runtime.control_signals["stopDecision"] = f"第 {round_index} 轮后已具备收口条件"
                runtime.emit_status(
                    f"manager_react_round_{round_index}_stop",
                    f"Manager 判断第 {round_index} 轮后已具备收口条件，后续轮次将跳过并直接进入最终总结。",
                    contact_id=runtime.manager_id,
                    event="manager_done",
                )
                break

    contribution_context = ""
    if all_contribution_blocks:
        contribution_context = "\n\n【各角色观点】\n" + "\n\n".join(all_contribution_blocks[:8])
    rounds_context = ""
    if round_summaries:
        rounds_context = "\n\n【各轮中间收敛】\n" + "\n\n".join(round_summaries)

    runtime.control_signals["status"] = "正在汇总"
    runtime.emit_status(
        "manager_summary_start",
        "AgentScope Manager 正在生成最终总结…",
        contact_id=runtime.manager_id,
        event="manager_delta",
    )
    final_text = runtime.run_manager_summary(
        (
            "你是 AgentScope roundtable 的 Manager。请根据多轮角色协作结果输出最终正式总结。\n"
            "要求：\n"
            "- 使用结构化 Markdown\n"
            "- 综合成员观点与各轮小结，不要机械复述\n"
            "- 明确结论、风险、待确认项和下一步\n"
            "- 如果有缺失角色，单独说明影响\n\n"
            "用户输入：\n{topic}\n\n"
            "{material_context}{team_context}{missing_roles}{rounds_context}{contribution_context}"
        ).format(
            topic=topic,
            material_context=runtime.material_context,
            team_context=team_context,
            missing_roles=(missing_roles_text + "\n\n") if missing_roles_text else "",
            rounds_context=rounds_context,
            contribution_context=(
                (
                    "\n\n【Manager ReAct 判断】\n" + react_brief
                    if react_brief
                    else ""
                )
                + contribution_context
                + contract_text
            ),
        ),
        definition.skill_id,
    )

    runtime.control_signals["status"] = "已完成"
    runtime.emit_status(
        "workflow_executor_completed",
        f"{runtime.executor_title or 'AgentScope Executor'} 已完成本次协作。",
        contact_id=runtime.manager_id,
        event="workflow_done",
    )
    return final_text
