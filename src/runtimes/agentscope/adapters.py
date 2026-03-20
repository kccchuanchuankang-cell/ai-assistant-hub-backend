from __future__ import annotations

from typing import Any


def build_agentscope_member_brief(contact: dict[str, Any], role: dict[str, Any] | None = None) -> str:
    contact_name = contact.get("name") or contact.get("id") or "未命名成员"
    role_name = (role or {}).get("role") or contact.get("role") or "成员"
    suggested_name = (role or {}).get("suggestedName") or contact_name
    return f"{suggested_name}（{role_name}）"


def render_agentscope_team_context(
    *,
    team_blueprint: dict[str, Any] | None,
    manager_contact: dict[str, Any] | None,
    ai_contacts: list[dict[str, Any]],
) -> str:
    if not team_blueprint:
        return ""

    roles = team_blueprint.get("roles") or []
    if not isinstance(roles, list) or not roles:
        return ""

    lines = ["【AgentScope 团队上下文】"]
    if manager_contact:
        lines.append(f"- 当前 Manager: {manager_contact.get('name') or manager_contact.get('id')}")
    lines.append(f"- 团队蓝图: {team_blueprint.get('title') or team_blueprint.get('id') or '未命名蓝图'}")
    lines.append("- 推荐角色：")
    for role in roles:
        if not isinstance(role, dict):
            continue
        name = role.get("suggestedName") or role.get("id") or "未命名角色"
        role_name = role.get("role") or "成员"
        role_type = role.get("roleType") or "member"
        required = "必需" if role.get("required") else "可选"
        lines.append(f"  - {name}（{role_name} / {role_type} / {required}）")

    if ai_contacts:
        lines.append("- 当前群内 AI 成员：")
        for contact in ai_contacts:
            lines.append(f"  - {contact.get('name') or contact.get('id')}（{contact.get('role') or '成员'}）")

    return "\n".join(lines) + "\n"
