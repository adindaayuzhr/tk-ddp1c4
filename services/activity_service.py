"""Layanan CRUD aktivitas mahasiswa dan pengurutan skor urgensi AntiKeteteran."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from database.db import get_connection
from models.activity import (
    ACTIVITY_CLASS_MAP,
    Activity,
    create_activity_from_row,
    get_priority_tier,
)

WIB = timezone(timedelta(hours=7))
DATETIME_MINUTE_FMT = "%Y-%m-%d %H:%M"
DATETIME_SECOND_FMT = "%Y-%m-%d %H:%M:%S"


def _to_naive_wib(dt: datetime) -> datetime:
    """Menormalisasi objek datetime menjadi naive local time WIB."""
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(WIB).replace(tzinfo=None)


def _validate_title(title: str) -> str:
    """Memastikan judul aktivitas berupa teks tidak kosong."""
    if not isinstance(title, str) or not title.strip():
        raise ValueError("Judul aktivitas tidak boleh kosong.")
    return title.strip()


def _validate_activity_type(activity_type: str) -> str:
    """Memastikan jenis aktivitas termasuk salah satu tipe yang didukung."""
    if activity_type not in ACTIVITY_CLASS_MAP:
        valid_types = ", ".join(sorted(ACTIVITY_CLASS_MAP))
        raise ValueError(
            f"Jenis aktivitas tidak valid: {activity_type!r}. Pilihan: {valid_types}."
        )
    return activity_type


def _validate_estimated_minutes(estimated_minutes: int) -> int:
    """Memastikan estimasi durasi kerja berupa bilangan bulat positif (> 0)."""
    if isinstance(estimated_minutes, bool) or not isinstance(estimated_minutes, int):
        raise ValueError("Estimasi durasi harus berupa bilangan bulat positif.")
    if estimated_minutes <= 0:
        raise ValueError("Estimasi durasi harus lebih dari 0 menit.")
    return estimated_minutes


def _validate_difficulty(difficulty: int) -> int:
    """Memastikan tingkat kesulitan berada pada rentang 1 sampai 5."""
    if isinstance(difficulty, bool) or not isinstance(difficulty, int):
        raise ValueError("Tingkat kesulitan harus berupa bilangan bulat 1–5.")
    if not (1 <= difficulty <= 5):
        raise ValueError("Tingkat kesulitan harus berada di antara 1 dan 5.")
    return difficulty


def _format_deadline(deadline: datetime | str) -> str:
    """Memvalidasi dan mengubah deadline ke string ISO-8601 naive WIB (YYYY-MM-DD HH:MM)."""
    if isinstance(deadline, datetime):
        dt = _to_naive_wib(deadline)
    elif isinstance(deadline, str):
        raw = deadline.strip()
        if not raw:
            raise ValueError("Deadline tidak boleh kosong.")
        try:
            dt = _to_naive_wib(datetime.fromisoformat(raw))
        except ValueError as exc:
            raise ValueError(f"Format deadline tidak valid: {deadline!r}.") from exc
    else:
        raise ValueError("Deadline harus berupa objek datetime atau string ISO-8601.")
    return dt.strftime(DATETIME_MINUTE_FMT)


def create_activity(
    title: str,
    course_or_context: str,
    activity_type: str,
    deadline: datetime | str,
    estimated_minutes: int = 60,
    difficulty: int = 3,
    notes: str = "",
    db_path: Path | str | None = None,
) -> int:
    """Menambahkan aktivitas baru ke SQLite dan mengembalikan ID yang dibuat."""
    clean_title = _validate_title(title)
    clean_type = _validate_activity_type(activity_type)
    clean_deadline = _format_deadline(deadline)
    clean_minutes = _validate_estimated_minutes(estimated_minutes)
    clean_difficulty = _validate_difficulty(difficulty)
    clean_course = (course_or_context or "").strip()
    clean_notes = (notes or "").strip()
    created_at = _to_naive_wib(datetime.now()).strftime(DATETIME_SECOND_FMT)

    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO activities (
                title,
                course_or_context,
                activity_type,
                deadline,
                estimated_minutes,
                difficulty,
                notes,
                is_completed,
                created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                clean_title,
                clean_course,
                clean_type,
                clean_deadline,
                clean_minutes,
                clean_difficulty,
                clean_notes,
                created_at,
            ),
        )
        return int(cursor.lastrowid)


def get_activity(
    activity_id: int,
    db_path: Path | str | None = None,
) -> Activity | None:
    """Mengambil satu aktivitas berdasarkan ID sebagai instance subclass Activity."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM activities WHERE id = ?",
            (activity_id,),
        ).fetchone()

    if row is None:
        return None
    return create_activity_from_row(row)


def update_activity(
    activity_id: int,
    title: str | None = None,
    course_or_context: str | None = None,
    activity_type: str | None = None,
    deadline: datetime | str | None = None,
    estimated_minutes: int | None = None,
    difficulty: int | None = None,
    notes: str | None = None,
    is_completed: bool | None = None,
    db_path: Path | str | None = None,
) -> bool:
    """Memperbarui sebagian atau seluruh field aktivitas. Return True jika baris ditemukan."""
    updates: list[str] = []
    params: list[Any] = []

    if title is not None:
        updates.append("title = ?")
        params.append(_validate_title(title))
    if course_or_context is not None:
        updates.append("course_or_context = ?")
        params.append(course_or_context.strip())
    if activity_type is not None:
        updates.append("activity_type = ?")
        params.append(_validate_activity_type(activity_type))
    if deadline is not None:
        updates.append("deadline = ?")
        params.append(_format_deadline(deadline))
    if estimated_minutes is not None:
        updates.append("estimated_minutes = ?")
        params.append(_validate_estimated_minutes(estimated_minutes))
    if difficulty is not None:
        updates.append("difficulty = ?")
        params.append(_validate_difficulty(difficulty))
    if notes is not None:
        updates.append("notes = ?")
        params.append(notes.strip())
    if is_completed is not None:
        updates.append("is_completed = ?")
        params.append(1 if is_completed else 0)

    if not updates:
        return get_activity(activity_id, db_path=db_path) is not None

    params.append(activity_id)
    sql = f"UPDATE activities SET {', '.join(updates)} WHERE id = ?"

    with get_connection(db_path) as conn:
        cursor = conn.execute(sql, params)
        return cursor.rowcount > 0


def set_activity_completed(
    activity_id: int,
    is_completed: bool,
    db_path: Path | str | None = None,
) -> bool:
    """Mengubah status selesai aktivitas. Return True jika aktivitas ditemukan."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "UPDATE activities SET is_completed = ? WHERE id = ?",
            (1 if is_completed else 0, activity_id),
        )
        return cursor.rowcount > 0


def delete_activity(
    activity_id: int,
    db_path: Path | str | None = None,
) -> bool:
    """Menghapus aktivitas berdasarkan ID (beserta sub-task & sesi fokus terkait)."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM activities WHERE id = ?",
            (activity_id,),
        )
        return cursor.rowcount > 0


def list_activities_with_scores(
    include_completed: bool = False,
    remaining_minutes_map: dict[int, int] | None = None,
    now: datetime | None = None,
    db_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Mengambil daftar aktivitas lengkap dengan skor urgensi dan tier prioritas.

    Diurutkan berdasarkan: score DESC, deadline ASC, effective_minutes DESC.
    """
    reference_now = _to_naive_wib(datetime.now() if now is None else now)

    query = "SELECT * FROM activities"
    if not include_completed:
        query += " WHERE is_completed = 0"

    with get_connection(db_path) as conn:
        rows = conn.execute(query).fetchall()

    results: list[dict[str, Any]] = []
    for row in rows:
        activity = create_activity_from_row(row)
        remaining = (
            remaining_minutes_map.get(activity.id)
            if (remaining_minutes_map is not None and activity.id is not None)
            else None
        )
        effective_minutes = activity.get_effective_minutes(remaining)
        score = activity.calculate_urgency_score(
            now=reference_now,
            remaining_minutes=remaining,
        )
        overdue = activity.is_overdue(now=reference_now)
        tier = get_priority_tier(score, is_overdue=overdue)

        results.append(
            {
                "activity": activity,
                "score": score,
                "tier": tier,
                "is_overdue": overdue,
                "effective_minutes": effective_minutes,
            }
        )

    # Tie-breaker pengurutan: score tertinggi -> deadline terdekat -> beban terbesar
    results.sort(
        key=lambda item: (
            -item["score"],
            item["activity"].deadline,
            -item["effective_minutes"],
        )
    )
    return results
