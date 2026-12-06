"""Manajemen koneksi dan inisialisasi skema database SQLite AntiKeteteran."""

from __future__ import annotations

import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path("data/antiketeteran.db")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS activities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    course_or_context TEXT DEFAULT '',
    activity_type TEXT NOT NULL,
    deadline TEXT NOT NULL,
    estimated_minutes INTEGER NOT NULL DEFAULT 60,
    difficulty INTEGER NOT NULL DEFAULT 3,
    notes TEXT DEFAULT '',
    is_completed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS subtasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    activity_id INTEGER NOT NULL,
    parent_id INTEGER NULL,
    title TEXT NOT NULL,
    estimated_minutes INTEGER NOT NULL DEFAULT 30,
    is_completed INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (activity_id) REFERENCES activities(id) ON DELETE CASCADE,
    FOREIGN KEY (parent_id) REFERENCES subtasks(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS focus_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    activity_id INTEGER NOT NULL,
    subtask_id INTEGER NULL,
    duration_minutes INTEGER NOT NULL,
    completed_at TEXT NOT NULL,
    FOREIGN KEY (activity_id) REFERENCES activities(id) ON DELETE CASCADE,
    FOREIGN KEY (subtask_id) REFERENCES subtasks(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS team_members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    role TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS busy_slots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'manual',
    FOREIGN KEY (member_id) REFERENCES team_members(id) ON DELETE CASCADE
);
"""


def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Membuka koneksi SQLite dengan PRAGMA foreign_keys aktif dan row_factory Row."""
    target = DEFAULT_DB_PATH if db_path is None else Path(db_path)

    # Buat folder parent otomatis (kecuali saat memakai database in-memory)
    if str(target) != ":memory:":
        target.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path | str | None = None) -> None:
    """Membuat seluruh 5 tabel aplikasi jika belum ada."""
    with get_connection(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
