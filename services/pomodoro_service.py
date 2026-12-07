"""Layanan manajemen sesi fokus Pomodoro dan pencatatan ke SQLite."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import sqlite3
from pathlib import Path

from database.db import get_connection, init_db


@dataclass
class FocusSession:
    """Representasi satu baris sesi fokus dari tabel focus_sessions."""

    id: int
    activity_id: int
    subtask_id: int | None
    duration_minutes: int
    completed_at: str


def _row_to_session(row: sqlite3.Row) -> FocusSession:
    """Mengonversi baris hasil query SQLite menjadi objek FocusSession."""
    return FocusSession(
        id=int(row["id"]),
        activity_id=int(row["activity_id"]),
        subtask_id=int(row["subtask_id"]) if row["subtask_id"] is not None else None,
        duration_minutes=int(row["duration_minutes"]),
        completed_at=str(row["completed_at"]),
    )


def format_countdown(seconds_remaining: int) -> str:
    """Mengubah sisa detik menjadi format MM:SS (minimal 00:00)."""
    safe_seconds = max(0, int(seconds_remaining))
    minutes, seconds = divmod(safe_seconds, 60)
    return f"{minutes:02d}:{seconds:02d}"


def calculate_elapsed_seconds(
    started_at_timestamp: float,
    now_timestamp: float,
    accumulated_seconds: int = 0,
    is_running: bool = True,
) -> int:
    """Menghitung total detik fokus yang telah berjalan secara akurat."""
    base = max(0, int(accumulated_seconds))
    if not is_running:
        return base
    delta = max(0, int(now_timestamp - started_at_timestamp))
    return base + delta


def record_focus_session(
    activity_id: int,
    duration_minutes: int,
    subtask_id: int | None = None,
    completed_at: str | None = None,
    db_path: Path | str | None = None,
) -> int:
    """Menyimpan sesi fokus yang selesai ke tabel focus_sessions dan mengembalikan ID-nya."""
    if duration_minutes <= 0:
        raise ValueError("Durasi sesi fokus harus lebih dari 0 menit.")

    init_db(db_path)
    timestamp_str = (
        completed_at.strip()
        if completed_at and completed_at.strip()
        else datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    )

    with get_connection(db_path) as conn:
        activity_row = conn.execute(
            "SELECT id FROM activities WHERE id = ?",
            (activity_id,),
        ).fetchone()
        if activity_row is None:
            raise ValueError(f"Aktivitas dengan id={activity_id} tidak ditemukan.")

        if subtask_id is not None:
            subtask_row = conn.execute(
                "SELECT id, activity_id FROM subtasks WHERE id = ?",
                (subtask_id,),
            ).fetchone()
            if subtask_row is None:
                raise ValueError(f"Sub-task dengan id={subtask_id} tidak ditemukan.")
            if int(subtask_row["activity_id"]) != int(activity_id):
                raise ValueError("Sub-task harus termasuk dalam aktivitas yang sama.")

        cursor = conn.execute(
            """
            INSERT INTO focus_sessions (
                activity_id, subtask_id, duration_minutes, completed_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (activity_id, subtask_id, int(duration_minutes), timestamp_str),
        )
        return int(cursor.lastrowid)


def get_focus_sessions_for_activity(
    activity_id: int,
    db_path: Path | str | None = None,
) -> list[FocusSession]:
    """Mengambil riwayat sesi fokus untuk sebuah aktivitas."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, activity_id, subtask_id, duration_minutes, completed_at
            FROM focus_sessions
            WHERE activity_id = ?
            ORDER BY id DESC
            """,
            (activity_id,),
        ).fetchall()
    return [_row_to_session(row) for row in rows]


def get_focus_summary(
    activity_id: int | None = None,
    db_path: Path | str | None = None,
) -> dict:
    """Menghitung total sesi dan total menit fokus (opsional per activity_id)."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        if activity_id is None:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS session_count,
                    COALESCE(SUM(duration_minutes), 0) AS total_minutes
                FROM focus_sessions
                """
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS session_count,
                    COALESCE(SUM(duration_minutes), 0) AS total_minutes
                FROM focus_sessions
                WHERE activity_id = ?
                """,
                (activity_id,),
            ).fetchone()

    return {
        "session_count": int(row["session_count"]) if row else 0,
        "total_minutes": int(row["total_minutes"]) if row else 0,
    }