"""SQLite schema initialization."""

from __future__ import annotations

import sqlite3


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS models (
          id TEXT PRIMARY KEY,
          name TEXT NOT NULL,
          provider TEXT NOT NULL,
          litellm_model TEXT NOT NULL,
          base_url TEXT,
          api_key_env TEXT,
          status TEXT NOT NULL DEFAULT 'active',
          created_at TEXT DEFAULT (datetime('now')),
          updated_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS contacts (
          id TEXT PRIMARY KEY,
          name TEXT NOT NULL,
          role TEXT NOT NULL,
          type TEXT NOT NULL CHECK(type IN ('ai','human')),
          avatar TEXT NOT NULL,
          status TEXT,
          description TEXT,
          skills_json TEXT,
          model TEXT,
          model_id TEXT,
          system_prompt TEXT,
          traits_json TEXT,
          created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS chats (
          id TEXT PRIMARY KEY,
          name TEXT NOT NULL,
          type TEXT NOT NULL CHECK(type IN ('direct','group')),
          manager_id TEXT,
          enabled_skills_json TEXT,
          last_message TEXT,
          last_timestamp TEXT,
          avatar TEXT,
          notice TEXT,
          my_alias TEXT,
          profile TEXT,
          description TEXT,
          created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS chat_members (
          chat_id TEXT NOT NULL,
          contact_id TEXT NOT NULL,
          created_at TEXT DEFAULT (datetime('now')),
          PRIMARY KEY (chat_id, contact_id),
          FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE,
          FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS messages (
          id TEXT PRIMARY KEY,
          chat_id TEXT NOT NULL,
          sender_id TEXT NOT NULL,
          text TEXT NOT NULL,
          timestamp TEXT NOT NULL,
          is_ai INTEGER DEFAULT 0,
          image TEXT,
          is_system INTEGER DEFAULT 0,
          status TEXT,
          created_at TEXT DEFAULT (datetime('now')),
          FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS chat_materials (
          id TEXT PRIMARY KEY,
          chat_id TEXT NOT NULL,
          title TEXT NOT NULL,
          type TEXT NOT NULL,
          path TEXT,
          content TEXT,
          source TEXT NOT NULL DEFAULT 'user',
          size_bytes INTEGER,
          created_at TEXT DEFAULT (datetime('now')),
          FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS presets (
          id TEXT PRIMARY KEY,
          title TEXT NOT NULL,
          category TEXT NOT NULL,
          description TEXT NOT NULL,
          content TEXT NOT NULL,
          icon TEXT NOT NULL,
          updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS user_profile (
          id INTEGER PRIMARY KEY CHECK(id = 1),
          name TEXT NOT NULL,
          avatar TEXT NOT NULL,
          settings_json TEXT NOT NULL,
          updated_at TEXT DEFAULT (datetime('now'))
        );
        """
    )

    # Lightweight migrations for existing DBs
    cur = conn.execute("PRAGMA table_info(contacts)")
    ccols = {r[1] for r in cur.fetchall()}
    if "model_id" not in ccols:
        conn.execute("ALTER TABLE contacts ADD COLUMN model_id TEXT")

    cur = conn.execute("PRAGMA table_info(chats)")
    cols = {r[1] for r in cur.fetchall()}  # (cid, name, type, notnull, dflt_value, pk)
    if "manager_id" not in cols:
        conn.execute("ALTER TABLE chats ADD COLUMN manager_id TEXT")
    if "enabled_skills_json" not in cols:
        conn.execute("ALTER TABLE chats ADD COLUMN enabled_skills_json TEXT")
    conn.commit()
