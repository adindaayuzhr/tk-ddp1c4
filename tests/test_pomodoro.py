"""Unit test untuk layanan sesi fokus Pomodoro."""

from __future__ import annotations

from pathlib import Path
import pytest

from database.db import get_connection, init_db
from services.pomodoro_service import (
    calculate_elapsed_seconds,
    format_countdown,
    get_focus_sessions_for_activity,
    get_focus_summary,
    record_focus_session,
)
from services.subtask_service import create_subtask


def _insert_sample_activity(db_path: Path, title: str = "Belajar DDP 1") -> int:
    """Helper membuat satu baris aktivitas uji di SQLite."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO activities (
                title, course_or_context, activity_type, deadline,
                estimated_minutes, difficulty, notes, is_completed, created_at
            )
            VALUES (?, 'DDP 1', 'study', '2026-12-12 20:00', 120, 3, '', 0, '2026-12-07 11:50:00')
            """,
            (title,),
        )
        return int(cursor.lastrowid)


def test_timer_helpers() -> None:
    """Menguji format waktu MM:SS dan perhitungan detik berlalu."""
    assert format_countdown(1500) == "25:00"
    assert format_countdown(65) == "01:05"
    assert format_countdown(-10) == "00:00"

    assert calculate_elapsed_seconds(1000.0, 1045.8, accumulated_seconds=30, is_running=True) == 75
    assert calculate_elapsed_seconds(1000.0, 1045.8, accumulated_seconds=30, is_running=False) == 30


def test_record_and_summarize_focus_sessions(tmp_path: Path) -> None:
    """Menguji penyimpanan sesi fokus ke SQLite serta ringkasan durasinya."""
    db_file = tmp_path / "test_pomodoro.db"
    act_id = _insert_sample_activity(db_file)
    sub_id = create_subtask(act_id, "Latihan rekursi", estimated_minutes=25, db_path=db_file)

    record_focus_session(act_id, 25, subtask_id=sub_id, completed_at="2026-12-07 11:55:00", db_path=db_file)
    record_focus_session(act_id, 15, completed_at="2026-12-07 12:15:00", db_path=db_file)

    sessions = get_focus_sessions_for_activity(act_id, db_path=db_file)
    assert len(sessions) == 2
    assert sessions[0].subtask_id == sub_id or sessions[1].subtask_id == sub_id

    summary = get_focus_summary(act_id, db_path=db_file)
    assert summary["session_count"] == 2
    assert summary["total_minutes"] == 40


def test_invalid_focus_session_raises_value_error(tmp_path: Path) -> None:
    """Pastikan durasi <= 0 atau activity/subtask tidak valid memunculkan ValueError."""
    db_file = tmp_path / "test_pomodoro_err.db"
    act_id = _insert_sample_activity(db_file)

    with pytest.raises(ValueError):
        record_focus_session(act_id, 0, db_path=db_file)

    with pytest.raises(ValueError):
        record_focus_session(99999, 25, db_path=db_file)