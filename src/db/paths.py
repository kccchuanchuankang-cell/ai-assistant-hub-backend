"""Database path helpers."""

from __future__ import annotations

import os
from pathlib import Path


def get_db_path() -> Path:
    """Return SQLite DB path.

    Priority:
    - AUTO_GROOMING_DB_PATH env var
    - <repo>/data/grooming.db
    """

    env_path = os.getenv("AUTO_GROOMING_DB_PATH") or os.getenv("GROOMING_DB_PATH")
    if env_path:
        return Path(env_path).expanduser().resolve()

    repo_root = Path(__file__).resolve().parents[2]
    return repo_root / "data" / "grooming.db"


def ensure_db_dir(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
