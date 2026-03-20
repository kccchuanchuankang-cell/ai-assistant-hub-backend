"""Database CRUD helpers for the chat-like API."""

from __future__ import annotations

import json
import sqlite3
import uuid
from typing import Any


def _json_dumps_or_none(val: Any) -> str | None:
    if val is None:
        return None
    return json.dumps(val, ensure_ascii=False)


def _row_to_contact(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "role": row["role"],
        "type": row["type"],
        "avatar": row["avatar"],
        "status": row["status"],
        "description": row["description"],
        "skills": json.loads(row["skills_json"]) if row["skills_json"] else None,
        "model": row["model"],
        "modelId": row["model_id"] if "model_id" in row.keys() else None,
        "systemPrompt": row["system_prompt"],
        "traits": json.loads(row["traits_json"]) if row["traits_json"] else None,
    }


def list_contacts(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    cur = conn.execute("SELECT * FROM contacts ORDER BY created_at ASC, id ASC")
    return [_row_to_contact(r) for r in cur.fetchall()]


def create_contact(conn: sqlite3.Connection, contact: dict[str, Any]) -> dict[str, Any]:
    conn.execute(
        """
        INSERT INTO contacts(
          id,name,role,type,avatar,status,description,skills_json,model,model_id,system_prompt,traits_json
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            contact["id"],
            contact["name"],
            contact.get("role") or "",
            contact["type"],
            contact.get("avatar") or "",
            contact.get("status"),
            contact.get("description"),
            _json_dumps_or_none(contact.get("skills")),
            contact.get("model"),
            contact.get("modelId"),
            contact.get("systemPrompt"),
            _json_dumps_or_none(contact.get("traits")),
        ),
    )
    conn.commit()
    cur = conn.execute("SELECT * FROM contacts WHERE id=?", (contact["id"],))
    return _row_to_contact(cur.fetchone())


def update_contact(conn: sqlite3.Connection, contact_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
    allowed = {
        "name": "name",
        "role": "role",
        "type": "type",
        "avatar": "avatar",
        "status": "status",
        "description": "description",
        "skills": "skills_json",
        "model": "model",
        "modelId": "model_id",
        "systemPrompt": "system_prompt",
        "traits": "traits_json",
    }
    sets: list[str] = []
    vals: list[Any] = []
    for k, col in allowed.items():
        if k not in patch:
            continue
        sets.append(f"{col}=?")
        if k in ("skills", "traits"):
            vals.append(_json_dumps_or_none(patch[k]))
        else:
            vals.append(patch[k])

    if sets:
        vals.append(contact_id)
        conn.execute(f"UPDATE contacts SET {', '.join(sets)} WHERE id=?", tuple(vals))
        conn.commit()

    cur = conn.execute("SELECT * FROM contacts WHERE id=?", (contact_id,))
    row = cur.fetchone()
    if not row:
        return None
    return _row_to_contact(row)


def delete_contact(conn: sqlite3.Connection, contact_id: str) -> bool:
    cur = conn.execute("DELETE FROM contacts WHERE id=?", (contact_id,))
    conn.commit()
    return cur.rowcount > 0


def _chat_members(conn: sqlite3.Connection, chat_id: str) -> list[str]:
    cur = conn.execute(
        "SELECT contact_id FROM chat_members WHERE chat_id=? ORDER BY created_at ASC, contact_id ASC",
        (chat_id,),
    )
    return [r[0] for r in cur.fetchall()]


def _row_to_chat(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "type": row["type"],
        "managerId": row["manager_id"] if "manager_id" in row.keys() else None,
        "teamBlueprintId": row["team_blueprint_id"] if "team_blueprint_id" in row.keys() else None,
        "teamBlueprint": json.loads(row["team_blueprint_json"]) if "team_blueprint_json" in row.keys() and row["team_blueprint_json"] else None,
        "enabledSkillIds": json.loads(row["enabled_skills_json"]) if row["enabled_skills_json"] else None,
        "skillConfig": json.loads(row["skill_config_json"]) if "skill_config_json" in row.keys() and row["skill_config_json"] else None,
        "members": _chat_members(conn, row["id"]),
        "lastMessage": row["last_message"],
        "lastTimestamp": row["last_timestamp"],
        "avatar": row["avatar"],
        "notice": row["notice"],
        "myAlias": row["my_alias"],
        "profile": row["profile"],
        "description": row["description"],
    }


def list_chats(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    cur = conn.execute("SELECT * FROM chats ORDER BY created_at DESC, id DESC")
    return [_row_to_chat(conn, r) for r in cur.fetchall()]


def create_chat(conn: sqlite3.Connection, chat: dict[str, Any]) -> dict[str, Any]:
    conn.execute(
        """
        INSERT INTO chats(id,name,type,manager_id,team_blueprint_id,team_blueprint_json,last_message,last_timestamp,avatar,notice,my_alias,profile,description,skill_config_json)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            chat["id"],
            chat["name"],
            chat["type"],
            chat.get("managerId"),
            chat.get("teamBlueprintId"),
            _json_dumps_or_none(chat.get("teamBlueprint")),
            chat.get("lastMessage"),
            chat.get("lastTimestamp"),
            chat.get("avatar"),
            chat.get("notice"),
            chat.get("myAlias"),
            chat.get("profile"),
            chat.get("description"),
            _json_dumps_or_none(chat.get("skillConfig")),
        ),
    )
    if "enabledSkillIds" in chat:
        conn.execute(
            "UPDATE chats SET enabled_skills_json=? WHERE id=?",
            (_json_dumps_or_none(chat.get("enabledSkillIds")), chat["id"]),
        )
    for member_id in chat.get("members", []):
        conn.execute(
            "INSERT OR IGNORE INTO chat_members(chat_id,contact_id) VALUES(?,?)",
            (chat["id"], member_id),
        )
    conn.commit()
    return chat


def update_chat(conn: sqlite3.Connection, chat_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
    allowed = {
        "name": "name",
        "type": "type",
        "managerId": "manager_id",
        "teamBlueprintId": "team_blueprint_id",
        "teamBlueprint": "team_blueprint_json",
        "enabledSkillIds": "enabled_skills_json",
        "skillConfig": "skill_config_json",
        "lastMessage": "last_message",
        "lastTimestamp": "last_timestamp",
        "avatar": "avatar",
        "notice": "notice",
        "myAlias": "my_alias",
        "profile": "profile",
        "description": "description",
    }
    sets: list[str] = []
    vals: list[Any] = []
    for k, col in allowed.items():
        if k in patch:
            sets.append(f"{col}=?")
            vals.append(_json_dumps_or_none(patch[k]) if k in ("enabledSkillIds", "skillConfig", "teamBlueprint") else patch[k])
    if sets:
        vals.append(chat_id)
        conn.execute(f"UPDATE chats SET {', '.join(sets)} WHERE id=?", tuple(vals))
    if "members" in patch and isinstance(patch["members"], list):
        conn.execute("DELETE FROM chat_members WHERE chat_id=?", (chat_id,))
        for member_id in patch["members"]:
            conn.execute(
                "INSERT OR IGNORE INTO chat_members(chat_id,contact_id) VALUES(?,?)",
                (chat_id, member_id),
            )
    conn.commit()

    cur = conn.execute("SELECT * FROM chats WHERE id=?", (chat_id,))
    row = cur.fetchone()
    if not row:
        return None
    return _row_to_chat(conn, row)


def get_chat(conn: sqlite3.Connection, chat_id: str) -> dict[str, Any] | None:
    cur = conn.execute("SELECT * FROM chats WHERE id=?", (chat_id,))
    row = cur.fetchone()
    if not row:
        return None
    return _row_to_chat(conn, row)


def get_contact(conn: sqlite3.Connection, contact_id: str) -> dict[str, Any] | None:
    cur = conn.execute("SELECT * FROM contacts WHERE id=?", (contact_id,))
    r = cur.fetchone()
    if not r:
        return None
    return {
        "id": r["id"],
        "name": r["name"],
        "role": r["role"],
        "type": r["type"],
        "avatar": r["avatar"],
        "status": r["status"],
        "description": r["description"],
        "skills": json.loads(r["skills_json"]) if r["skills_json"] else None,
        "model": r["model"],
        "modelId": r["model_id"] if "model_id" in r.keys() else None,
        "systemPrompt": r["system_prompt"],
        "traits": json.loads(r["traits_json"]) if r["traits_json"] else None,
    }


def list_models(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    cur = conn.execute("SELECT * FROM models ORDER BY updated_at DESC, id DESC")
    res: list[dict[str, Any]] = []
    for r in cur.fetchall():
        res.append(
            {
                "id": r["id"],
                "name": r["name"],
                "provider": r["provider"],
                "litellmModel": r["litellm_model"],
                "baseUrl": r["base_url"],
                "apiKeyEnv": r["api_key_env"],
                "status": r["status"],
                "updatedAt": r["updated_at"],
            }
        )
    return res


def create_model(conn: sqlite3.Connection, model: dict[str, Any]) -> dict[str, Any]:
    conn.execute(
        """
        INSERT INTO models(id,name,provider,litellm_model,base_url,api_key_env,status,updated_at)
        VALUES(?,?,?,?,?,?,?,datetime('now'))
        """,
        (
            model["id"],
            model["name"],
            model["provider"],
            model["litellmModel"],
            model.get("baseUrl"),
            model.get("apiKeyEnv"),
            model.get("status") or "active",
        ),
    )
    conn.commit()
    cur = conn.execute("SELECT * FROM models WHERE id=?", (model["id"],))
    r = cur.fetchone()
    return {
        "id": r["id"],
        "name": r["name"],
        "provider": r["provider"],
        "litellmModel": r["litellm_model"],
        "baseUrl": r["base_url"],
        "apiKeyEnv": r["api_key_env"],
        "status": r["status"],
        "updatedAt": r["updated_at"],
    }


def update_model(conn: sqlite3.Connection, model_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
    allowed = {
        "name": "name",
        "provider": "provider",
        "litellmModel": "litellm_model",
        "baseUrl": "base_url",
        "apiKeyEnv": "api_key_env",
        "status": "status",
    }
    sets: list[str] = []
    vals: list[Any] = []
    for k, col in allowed.items():
        if k in patch:
            sets.append(f"{col}=?")
            vals.append(patch[k])
    if sets:
        sets.append("updated_at=datetime('now')")
        vals.append(model_id)
        conn.execute(f"UPDATE models SET {', '.join(sets)} WHERE id=?", tuple(vals))
        conn.commit()
    cur = conn.execute("SELECT * FROM models WHERE id=?", (model_id,))
    r = cur.fetchone()
    if not r:
        return None
    return {
        "id": r["id"],
        "name": r["name"],
        "provider": r["provider"],
        "litellmModel": r["litellm_model"],
        "baseUrl": r["base_url"],
        "apiKeyEnv": r["api_key_env"],
        "status": r["status"],
        "updatedAt": r["updated_at"],
    }


def delete_model(conn: sqlite3.Connection, model_id: str) -> bool:
    cur = conn.execute("DELETE FROM models WHERE id=?", (model_id,))
    conn.commit()
    return cur.rowcount > 0


def _row_to_message(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "senderId": row["sender_id"],
        "text": row["text"],
        "timestamp": row["timestamp"],
        "isAi": bool(row["is_ai"]),
        "image": row["image"],
        "isSystem": bool(row["is_system"]),
        "status": row["status"],
    }


def list_messages(conn: sqlite3.Connection, chat_id: str) -> list[dict[str, Any]]:
    cur = conn.execute(
        "SELECT * FROM messages WHERE chat_id=? ORDER BY created_at ASC, id ASC",
        (chat_id,),
    )
    return [_row_to_message(r) for r in cur.fetchall()]


def list_messages_page(
    conn: sqlite3.Connection,
    chat_id: str,
    *,
    limit: int = 30,
    before_id: str | None = None,
) -> dict[str, Any]:
    page_size = max(1, min(int(limit), 200))

    params: list[Any] = [chat_id]
    where_sql = "WHERE chat_id=?"

    if before_id:
        cutoff = conn.execute(
            "SELECT created_at, id FROM messages WHERE chat_id=? AND id=?",
            (chat_id, before_id),
        ).fetchone()
        if not cutoff:
            return {"items": [], "hasMore": False, "nextBeforeId": None}
        where_sql += " AND (created_at < ? OR (created_at = ? AND id < ?))"
        params.extend([cutoff["created_at"], cutoff["created_at"], cutoff["id"]])

    params.append(page_size + 1)
    cur = conn.execute(
        f"SELECT * FROM messages {where_sql} ORDER BY created_at DESC, id DESC LIMIT ?",
        tuple(params),
    )
    rows = cur.fetchall()
    has_more = len(rows) > page_size
    rows = rows[:page_size]
    ordered_rows = list(reversed(rows))
    items = [_row_to_message(r) for r in ordered_rows]
    next_before_id = items[0]["id"] if has_more and items else None
    return {
        "items": items,
        "hasMore": has_more,
        "nextBeforeId": next_before_id,
    }


def create_message(conn: sqlite3.Connection, chat_id: str, msg: dict[str, Any]) -> dict[str, Any]:
    conn.execute(
        """
        INSERT INTO messages(id,chat_id,sender_id,text,timestamp,is_ai,image,is_system,status)
        VALUES(?,?,?,?,?,?,?,?,?)
        """,
        (
            msg["id"],
            chat_id,
            msg.get("senderId") or "user-me",
            msg.get("text") or "",
            msg.get("timestamp") or "",
            1 if msg.get("isAi") else 0,
            msg.get("image"),
            1 if msg.get("isSystem") else 0,
            msg.get("status"),
        ),
    )
    conn.execute(
        "UPDATE chats SET last_message=?, last_timestamp=? WHERE id=?",
        (msg.get("text") or "", msg.get("timestamp") or "", chat_id),
    )
    conn.commit()
    return msg


def update_message_text_status(conn: sqlite3.Connection, message_id: str, *, text: str, status: str | None = None) -> bool:
    """Update an existing message's text/status and keep chat last_message in sync."""
    cur = conn.execute("SELECT chat_id FROM messages WHERE id=?", (message_id,))
    row = cur.fetchone()
    if not row:
        return False
    chat_id = row["chat_id"]
    conn.execute(
        "UPDATE messages SET text=?, status=? WHERE id=?",
        (text, status, message_id),
    )
    # Keep chat preview aligned with the latest content.
    conn.execute(
        "UPDATE chats SET last_message=? WHERE id=?",
        (text, chat_id),
    )
    conn.commit()
    return True


def delete_chat(conn: sqlite3.Connection, chat_id: str) -> bool:
    cur = conn.execute("SELECT id FROM chats WHERE id=?", (chat_id,))
    row = cur.fetchone()
    if not row:
        return False
    conn.execute("DELETE FROM chats WHERE id=?", (chat_id,))
    conn.commit()
    return True


def clear_messages(conn: sqlite3.Connection, chat_id: str) -> dict[str, Any]:
    conn.execute("DELETE FROM messages WHERE chat_id=?", (chat_id,))
    conn.execute(
        "UPDATE chats SET last_message=?, last_timestamp=? WHERE id=?",
        ("", "", chat_id),
    )
    conn.commit()
    return {"ok": True, "chatId": chat_id}


def list_materials(conn: sqlite3.Connection, chat_id: str) -> list[dict[str, Any]]:
    cur = conn.execute(
        "SELECT * FROM chat_materials WHERE chat_id=? ORDER BY created_at DESC, id DESC",
        (chat_id,),
    )
    res: list[dict[str, Any]] = []
    for r in cur.fetchall():
        res.append(
            {
                "id": r["id"],
                "chatId": r["chat_id"],
                "title": r["title"],
                "type": r["type"],
                "path": r["path"],
                "source": r["source"],
                "sizeBytes": r["size_bytes"],
                "createdAt": r["created_at"],
            }
        )
    return res


def create_material(conn: sqlite3.Connection, chat_id: str, material: dict[str, Any]) -> dict[str, Any]:
    conn.execute(
        """
        INSERT INTO chat_materials(id,chat_id,title,type,path,content,source,size_bytes)
        VALUES(?,?,?,?,?,?,?,?)
        """,
        (
            material["id"],
            chat_id,
            material["title"],
            material["type"],
            material.get("path"),
            material.get("content"),
            material.get("source") or "user",
            material.get("sizeBytes"),
        ),
    )
    conn.commit()
    return material


def get_material_content(conn: sqlite3.Connection, material_id: str) -> dict[str, Any] | None:
    cur = conn.execute("SELECT * FROM chat_materials WHERE id=?", (material_id,))
    r = cur.fetchone()
    if not r:
        return None
    return {
        "id": r["id"],
        "chatId": r["chat_id"],
        "title": r["title"],
        "type": r["type"],
        "path": r["path"],
        "content": r["content"],
        "source": r["source"],
        "sizeBytes": r["size_bytes"],
        "createdAt": r["created_at"],
    }


def list_presets(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    cur = conn.execute("SELECT * FROM presets ORDER BY updated_at DESC, id DESC")
    res: list[dict[str, Any]] = []
    for r in cur.fetchall():
        res.append(
            {
                "id": r["id"],
                "title": r["title"],
                "category": r["category"],
                "description": r["description"],
                "content": r["content"],
                "icon": r["icon"],
                "updatedAt": r["updated_at"],
            }
        )
    return res


def get_user_profile(conn: sqlite3.Connection) -> dict[str, Any]:
    cur = conn.execute("SELECT * FROM user_profile WHERE id=1")
    r = cur.fetchone()
    if not r:
        settings = {"isDarkMode": True, "primaryColor": "#3b82f6"}
        return {"name": "User", "avatar": "", "settings": settings}
    return {
        "name": r["name"],
        "avatar": r["avatar"],
        "settings": json.loads(r["settings_json"]) if r["settings_json"] else {},
    }


def update_user_settings(conn: sqlite3.Connection, patch: dict[str, Any]) -> dict[str, Any]:
    profile = get_user_profile(conn)
    settings = dict(profile.get("settings") or {})
    settings.update(patch)
    conn.execute(
        "UPDATE user_profile SET settings_json=?, updated_at=datetime('now') WHERE id=1",
        (json.dumps(settings, ensure_ascii=False),),
    )
    conn.commit()
    return settings


def get_installed_skill_ids(conn: sqlite3.Connection) -> list[str]:
    profile = get_user_profile(conn)
    settings = dict(profile.get("settings") or {})
    raw = settings.get("installedSkillIds")
    if isinstance(raw, list):
        return [str(x) for x in raw if x]
    return []


def set_installed_skill(conn: sqlite3.Connection, skill_id: str, installed: bool) -> list[str]:
    installed_ids = set(get_installed_skill_ids(conn))
    if installed:
        installed_ids.add(skill_id)
    else:
        installed_ids.discard(skill_id)
    update_user_settings(conn, {"installedSkillIds": sorted(installed_ids)})
    return sorted(installed_ids)


def delete_material(conn: sqlite3.Connection, material_id: str) -> dict[str, Any] | None:
    cur = conn.execute("SELECT path FROM chat_materials WHERE id=?", (material_id,))
    r = cur.fetchone()
    if not r:
        return None
    conn.execute("DELETE FROM chat_materials WHERE id=?", (material_id,))
    conn.commit()
    return {"path": r["path"]}


def list_skill_runs(conn: sqlite3.Connection, chat_id: str) -> list[dict[str, Any]]:
    cur = conn.execute(
        "SELECT * FROM skill_runs WHERE chat_id=? ORDER BY completed_at DESC, id DESC",
        (chat_id,),
    )
    rows = cur.fetchall()
    results: list[dict[str, Any]] = []
    for row in rows:
        results.append(
            {
                "id": row["id"],
                "chatId": row["chat_id"],
                "skillId": row["skill_id"],
                "skillTitle": row["skill_title"],
                "status": row["status"],
                "completedAt": row["completed_at"],
                "numRounds": row["num_rounds"],
                "finalMessageId": row["final_message_id"],
                "finalMessageText": row["final_message_text"],
                "artifact": json.loads(row["artifact_json"]) if row["artifact_json"] else {"summary": "", "decisions": [], "todos": []},
            }
        )
    return results


def get_skill_run(conn: sqlite3.Connection, run_id: str) -> dict[str, Any] | None:
    cur = conn.execute("SELECT * FROM skill_runs WHERE id=?", (run_id,))
    row = cur.fetchone()
    if not row:
        return None
    return {
        "id": row["id"],
        "chatId": row["chat_id"],
        "skillId": row["skill_id"],
        "skillTitle": row["skill_title"],
        "status": row["status"],
        "completedAt": row["completed_at"],
        "numRounds": row["num_rounds"],
        "finalMessageId": row["final_message_id"],
        "finalMessageText": row["final_message_text"],
        "artifact": json.loads(row["artifact_json"]) if row["artifact_json"] else {"summary": "", "decisions": [], "todos": []},
    }


def create_skill_run(conn: sqlite3.Connection, record: dict[str, Any]) -> dict[str, Any]:
    conn.execute(
        """
        INSERT OR REPLACE INTO skill_runs(
          id,chat_id,skill_id,skill_title,status,completed_at,num_rounds,final_message_id,final_message_text,artifact_json
        ) VALUES(?,?,?,?,?,?,?,?,?,?)
        """,
        (
            record["id"],
            record["chatId"],
            record["skillId"],
            record["skillTitle"],
            record["status"],
            record["completedAt"],
            record.get("numRounds"),
            record.get("finalMessageId"),
            record.get("finalMessageText"),
            _json_dumps_or_none(record.get("artifact")),
        ),
    )
    conn.commit()
    return record


def _row_to_template_candidate(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "runId": row["run_id"],
        "chatId": row["chat_id"],
        "chatName": row["chat_name"],
        "skillId": row["skill_id"],
        "skillTitle": row["skill_title"],
        "reuseLabel": row["reuse_label"],
        "summary": row["summary"] or "",
        "teamBlueprintId": row["team_blueprint_id"] if "team_blueprint_id" in row.keys() else None,
        "teamBlueprint": json.loads(row["team_blueprint_json"]) if "team_blueprint_json" in row.keys() and row["team_blueprint_json"] else None,
        "skillConfig": json.loads(row["skill_config_json"]) if "skill_config_json" in row.keys() and row["skill_config_json"] else None,
        "createdAt": row["created_at"],
    }


def _row_to_workspace_template(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "sourceCandidateId": row["source_candidate_id"],
        "sourceRunId": row["source_run_id"],
        "title": row["title"],
        "summary": row["summary"] or "",
        "skillId": row["skill_id"],
        "skillTitle": row["skill_title"],
        "teamBlueprintId": row["team_blueprint_id"] if "team_blueprint_id" in row.keys() else None,
        "teamBlueprint": json.loads(row["team_blueprint_json"]) if "team_blueprint_json" in row.keys() and row["team_blueprint_json"] else None,
        "skillConfig": json.loads(row["skill_config_json"]) if "skill_config_json" in row.keys() and row["skill_config_json"] else None,
        "createdAt": row["created_at"],
    }


def _row_to_team_blueprint_candidate(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "sourceTemplateId": row["source_template_id"],
        "title": row["title"],
        "summary": row["summary"] or "",
        "skillId": row["skill_id"],
        "skillTitle": row["skill_title"],
        "teamBlueprintId": row["team_blueprint_id"] if "team_blueprint_id" in row.keys() else None,
        "teamBlueprint": json.loads(row["team_blueprint_json"]) if "team_blueprint_json" in row.keys() and row["team_blueprint_json"] else None,
        "createdAt": row["created_at"],
    }


def _row_to_team_blueprint(row: sqlite3.Row) -> dict[str, Any]:
    roles = json.loads(row["roles_json"]) if row["roles_json"] else []
    return {
        "id": row["id"],
        "sourceCandidateId": row["source_candidate_id"] if "source_candidate_id" in row.keys() else None,
        "title": row["title"],
        "description": row["description"] or "",
        "skillId": row["skill_id"],
        "skillTitle": row["skill_title"],
        "managerRoleId": row["manager_role_id"],
        "roles": roles,
        "createdAt": row["created_at"],
    }


def list_template_candidates(conn: sqlite3.Connection, chat_id: str) -> list[dict[str, Any]]:
    cur = conn.execute(
        "SELECT * FROM template_candidates WHERE chat_id=? ORDER BY created_at DESC, id DESC",
        (chat_id,),
    )
    return [_row_to_template_candidate(row) for row in cur.fetchall()]


def get_template_candidate(conn: sqlite3.Connection, candidate_id: str) -> dict[str, Any] | None:
    cur = conn.execute("SELECT * FROM template_candidates WHERE id=?", (candidate_id,))
    row = cur.fetchone()
    if not row:
        return None
    return _row_to_template_candidate(row)


def create_template_candidate(conn: sqlite3.Connection, candidate: dict[str, Any]) -> dict[str, Any]:
    existing = conn.execute(
        "SELECT id FROM template_candidates WHERE run_id=?",
        (candidate["runId"],),
    ).fetchone()
    candidate_id = existing["id"] if existing else candidate["id"]

    conn.execute(
        """
        INSERT OR REPLACE INTO template_candidates(
          id,run_id,chat_id,chat_name,skill_id,skill_title,reuse_label,summary,team_blueprint_id,team_blueprint_json,skill_config_json,created_at
        ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            candidate_id,
            candidate["runId"],
            candidate["chatId"],
            candidate["chatName"],
            candidate["skillId"],
            candidate["skillTitle"],
            candidate["reuseLabel"],
            candidate.get("summary") or "",
            candidate.get("teamBlueprintId"),
            _json_dumps_or_none(candidate.get("teamBlueprint")),
            _json_dumps_or_none(candidate.get("skillConfig")),
            candidate["createdAt"],
        ),
    )
    conn.commit()
    cur = conn.execute("SELECT * FROM template_candidates WHERE id=?", (candidate_id,))
    row = cur.fetchone()
    return _row_to_template_candidate(row)


def delete_template_candidate(conn: sqlite3.Connection, candidate_id: str) -> bool:
    cur = conn.execute("DELETE FROM template_candidates WHERE id=?", (candidate_id,))
    conn.commit()
    return cur.rowcount > 0


def list_workspace_templates(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    cur = conn.execute("SELECT * FROM workspace_templates ORDER BY created_at DESC, id DESC")
    return [_row_to_workspace_template(row) for row in cur.fetchall()]


def create_workspace_template(conn: sqlite3.Connection, template: dict[str, Any]) -> dict[str, Any]:
    conn.execute(
        """
        INSERT INTO workspace_templates(
          id,source_candidate_id,source_run_id,title,summary,skill_id,skill_title,team_blueprint_id,team_blueprint_json,skill_config_json,created_at
        ) VALUES(?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            template["id"],
            template.get("sourceCandidateId"),
            template.get("sourceRunId"),
            template["title"],
            template.get("summary") or "",
            template["skillId"],
            template["skillTitle"],
            template.get("teamBlueprintId"),
            _json_dumps_or_none(template.get("teamBlueprint")),
            _json_dumps_or_none(template.get("skillConfig")),
            template["createdAt"],
        ),
    )
    conn.commit()
    cur = conn.execute("SELECT * FROM workspace_templates WHERE id=?", (template["id"],))
    row = cur.fetchone()
    return _row_to_workspace_template(row)


def delete_workspace_template(conn: sqlite3.Connection, template_id: str) -> bool:
    cur = conn.execute("DELETE FROM workspace_templates WHERE id=?", (template_id,))
    conn.commit()
    return cur.rowcount > 0


def list_team_blueprint_candidates(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    cur = conn.execute("SELECT * FROM team_blueprint_candidates ORDER BY created_at DESC, id DESC")
    return [_row_to_team_blueprint_candidate(row) for row in cur.fetchall()]


def create_team_blueprint_candidate(conn: sqlite3.Connection, candidate: dict[str, Any]) -> dict[str, Any]:
    conn.execute(
        """
        INSERT INTO team_blueprint_candidates(
          id,source_template_id,title,summary,skill_id,skill_title,team_blueprint_id,team_blueprint_json,created_at
        ) VALUES(?,?,?,?,?,?,?,?,?)
        """,
        (
            candidate["id"],
            candidate.get("sourceTemplateId"),
            candidate["title"],
            candidate.get("summary") or "",
            candidate["skillId"],
            candidate["skillTitle"],
            candidate.get("teamBlueprintId"),
            _json_dumps_or_none(candidate.get("teamBlueprint")),
            candidate["createdAt"],
        ),
    )
    conn.commit()
    cur = conn.execute("SELECT * FROM team_blueprint_candidates WHERE id=?", (candidate["id"],))
    row = cur.fetchone()
    return _row_to_team_blueprint_candidate(row)


def delete_team_blueprint_candidate(conn: sqlite3.Connection, candidate_id: str) -> bool:
    cur = conn.execute("DELETE FROM team_blueprint_candidates WHERE id=?", (candidate_id,))
    conn.commit()
    return cur.rowcount > 0


def list_team_blueprints(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    cur = conn.execute("SELECT * FROM team_blueprints ORDER BY created_at DESC, id DESC")
    return [_row_to_team_blueprint(row) for row in cur.fetchall()]


def create_team_blueprint(conn: sqlite3.Connection, blueprint: dict[str, Any]) -> dict[str, Any]:
    conn.execute(
        """
        INSERT INTO team_blueprints(
          id,source_candidate_id,title,description,skill_id,skill_title,manager_role_id,roles_json,created_at
        ) VALUES(?,?,?,?,?,?,?,?,?)
        """,
        (
            blueprint["id"],
            blueprint.get("sourceCandidateId"),
            blueprint["title"],
            blueprint.get("description") or "",
            blueprint["skillId"],
            blueprint["skillTitle"],
            blueprint.get("managerRoleId"),
            _json_dumps_or_none(blueprint.get("roles") or []),
            blueprint["createdAt"],
        ),
    )
    conn.commit()
    cur = conn.execute("SELECT * FROM team_blueprints WHERE id=?", (blueprint["id"],))
    row = cur.fetchone()
    return _row_to_team_blueprint(row)


def delete_team_blueprint(conn: sqlite3.Connection, blueprint_id: str) -> bool:
    cur = conn.execute("DELETE FROM team_blueprints WHERE id=?", (blueprint_id,))
    conn.commit()
    return cur.rowcount > 0


def get_message(conn: sqlite3.Connection, message_id: str) -> dict[str, Any] | None:
    cur = conn.execute("SELECT * FROM messages WHERE id=?", (message_id,))
    row = cur.fetchone()
    if not row:
        return None
    return {
        "id": row["id"],
        "chatId": row["chat_id"],
        "senderId": row["sender_id"],
        "text": row["text"],
        "timestamp": row["timestamp"],
        "isAi": bool(row["is_ai"]),
        "image": row["image"],
        "isSystem": bool(row["is_system"]),
        "status": row["status"],
    }


def get_latest_message_by_sender(conn: sqlite3.Connection, chat_id: str, sender_id: str) -> dict[str, Any] | None:
    cur = conn.execute(
        "SELECT * FROM messages WHERE chat_id=? AND sender_id=? ORDER BY created_at DESC, id DESC LIMIT 1",
        (chat_id, sender_id),
    )
    row = cur.fetchone()
    if not row:
        return None
    return {
        "id": row["id"],
        "chatId": row["chat_id"],
        "senderId": row["sender_id"],
        "text": row["text"],
        "timestamp": row["timestamp"],
        "isAi": bool(row["is_ai"]),
        "image": row["image"],
        "isSystem": bool(row["is_system"]),
        "status": row["status"],
    }


def list_tasks(conn: sqlite3.Connection, chat_id: str) -> list[dict[str, Any]]:
    cur = conn.execute(
        "SELECT * FROM tasks WHERE chat_id=? ORDER BY created_at DESC, id DESC",
        (chat_id,),
    )
    rows = cur.fetchall()
    return [
        {
            "id": row["id"],
            "chatId": row["chat_id"],
            "skillRunId": row["skill_run_id"],
            "title": row["title"],
            "source": row["source"],
            "status": row["status"],
            "createdAt": row["created_at"],
        }
        for row in rows
    ]


def create_tasks(conn: sqlite3.Connection, chat_id: str, skill_run_id: str | None, tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    created: list[dict[str, Any]] = []
    for task in tasks:
        title = (task.get("title") or "").strip()
        if not title:
            continue
        task_id = f"task-{uuid.uuid4().hex[:10]}"
        conn.execute(
            """
            INSERT OR IGNORE INTO tasks(id,chat_id,skill_run_id,title,source,status)
            VALUES(?,?,?,?,?,?)
            """,
            (
                task_id,
                chat_id,
                skill_run_id,
                title,
                task.get("source") or "skill_run",
                task.get("status") or "open",
            ),
        )
        cur = conn.execute(
            "SELECT * FROM tasks WHERE chat_id=? AND skill_run_id IS ? AND title=? ORDER BY created_at DESC, id DESC LIMIT 1",
            (chat_id, skill_run_id, title),
        )
        row = cur.fetchone()
        if row:
            created.append(
                {
                    "id": row["id"],
                    "chatId": row["chat_id"],
                    "skillRunId": row["skill_run_id"],
                    "title": row["title"],
                    "source": row["source"],
                    "status": row["status"],
                    "createdAt": row["created_at"],
                }
            )
    conn.commit()
    return created
