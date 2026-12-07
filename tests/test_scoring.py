"""Unit tests untuk hierarki OOP Activity dan rumus skor urgensi (Run A1)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from database.db import get_connection, init_db
from models.activity import (
    Activity,
    Assignment,
    LabTask,
    Meeting,
    QuizExam,
    create_activity_from_row,
    get_priority_tier,
)

BASE_NOW = datetime(2026, 12, 7, 10, 0)


def test_activity_base_class_cannot_be_instantiated() -> None:
    """Activity adalah Abstract Base Class sehingga tidak bisa diinstansiasi langsung."""
    with pytest.raises(TypeError):
        Activity(title="Abstrak", deadline=BASE_NOW + timedelta(hours=12))  # type: ignore[abstract]


def test_completed_activity_returns_zero_score() -> None:
    """Aktivitas yang sudah selesai selalu memiliki skor 0.0 dan tidak overdue."""
    task = Assignment(
        title="TP 3 DDP 1",
        course_or_context="DDP 1",
        deadline=BASE_NOW - timedelta(hours=5),
        estimated_minutes=180,
        difficulty=5,
        is_completed=True,
    )

    assert task.calculate_urgency_score(BASE_NOW) == 0.0
    assert task.is_overdue(BASE_NOW) is False


def test_overdue_activity_always_gets_kritis_tier() -> None:
    """Aktivitas overdue selalu berstatus Kritis walaupun skor mentahnya di bawah 75."""
    overdue_meeting = Meeting(
        title="Rapat Singkat",
        course_or_context="BEM",
        deadline=BASE_NOW - timedelta(hours=2),
        estimated_minutes=15,
        difficulty=1,
    )

    score = overdue_meeting.calculate_urgency_score(BASE_NOW)
    assert overdue_meeting.is_overdue(BASE_NOW) is True
    assert score < 75.0
    assert get_priority_tier(score, is_overdue=True) == "Kritis"


def test_closer_deadline_produces_higher_score() -> None:
    """Deadline yang lebih dekat menghasilkan skor lebih tinggi dibanding deadline jauh."""
    near_lab = LabTask(
        title="Lab 8",
        course_or_context="DDP 1",
        deadline=BASE_NOW + timedelta(hours=12),
        estimated_minutes=90,
        difficulty=3,
    )
    far_lab = LabTask(
        title="Lab 9",
        course_or_context="DDP 1",
        deadline=BASE_NOW + timedelta(days=7),
        estimated_minutes=90,
        difficulty=3,
    )

    assert near_lab.calculate_urgency_score(BASE_NOW) > far_lab.calculate_urgency_score(BASE_NOW)


def test_remaining_minutes_and_difficulty_affect_score() -> None:
    """Sisa menit kerja (termasuk override sub-task) dan kesulitan memengaruhi skor."""
    task_easy = LabTask(
        title="Lab Ringan",
        deadline=BASE_NOW + timedelta(hours=36),
        estimated_minutes=60,
        difficulty=1,
    )
    task_hard = LabTask(
        title="Lab Berat",
        deadline=BASE_NOW + timedelta(hours=36),
        estimated_minutes=60,
        difficulty=5,
    )

    # Pengaruh kesulitan
    assert task_hard.calculate_urgency_score(BASE_NOW) > task_easy.calculate_urgency_score(BASE_NOW)

    # Pengaruh remaining_minutes dari agregasi sub-task vs estimated_minutes
    score_low_remaining = task_easy.calculate_urgency_score(BASE_NOW, remaining_minutes=30)
    score_high_remaining = task_easy.calculate_urgency_score(BASE_NOW, remaining_minutes=300)
    assert score_high_remaining > score_low_remaining

    # Effort score mentok di 360 menit (6 jam = 20 poin penuh)
    score_at_cap = task_easy.calculate_urgency_score(BASE_NOW, remaining_minutes=360)
    score_above_cap = task_easy.calculate_urgency_score(BASE_NOW, remaining_minutes=720)
    assert score_at_cap == score_above_cap


def test_polymorphism_quiz_exam_beats_meeting_outside_12_hours() -> None:
    """Di luar 12 jam terakhir, QuizExam memiliki skor jauh lebih tinggi dari Meeting."""
    deadline = BASE_NOW + timedelta(hours=24)
    quiz = QuizExam(
        title="Kuis 2 DDP 1",
        course_or_context="DDP 1",
        deadline=deadline,
        estimated_minutes=90,
        difficulty=3,
    )
    meeting = Meeting(
        title="Rapat Divisi",
        course_or_context="Himpunan",
        deadline=deadline,
        estimated_minutes=90,
        difficulty=3,
    )

    assert quiz.calculate_urgency_score(BASE_NOW) > meeting.calculate_urgency_score(BASE_NOW)


def test_meeting_gets_15_point_bonus_within_12_hours() -> None:
    """Meeting mendapat bonus +15 saat 0 < hours_left <= 12 agar tampil di atas."""
    meeting_12h = Meeting(
        title="Rapat Kelompok C4",
        deadline=BASE_NOW + timedelta(hours=12),
        estimated_minutes=60,
        difficulty=2,
    )
    meeting_13h = Meeting(
        title="Rapat Kelompok C4",
        deadline=BASE_NOW + timedelta(hours=13),
        estimated_minutes=60,
        difficulty=2,
    )

    score_12h = meeting_12h.calculate_urgency_score(BASE_NOW)
    score_13h = meeting_13h.calculate_urgency_score(BASE_NOW)

    # Selisih waktu hanya 1 jam (~0.8 poin), namun ada lonjakan bonus +15 poin
    assert score_12h - score_13h > 15.0


def test_assignment_gets_10_point_bonus_when_effort_is_tight() -> None:
    """Assignment mendapat bonus +10 saat effective_minutes/60 > hours_left * 0.5."""
    assignment = Assignment(
        title="Makalah MPKT",
        deadline=BASE_NOW + timedelta(hours=10),
        estimated_minutes=120,
        difficulty=3,
    )

    # 10 jam tersisa -> batas 50% = 5 jam (300 menit)
    # 300 menit tepat: belum mepet (5.0 > 5.0 False)
    # 301 menit: mepet (5.016 > 5.0 True) -> dapat bonus +10
    score_not_tight = assignment.calculate_urgency_score(BASE_NOW, remaining_minutes=300)
    score_tight = assignment.calculate_urgency_score(BASE_NOW, remaining_minutes=301)

    assert score_tight - score_not_tight >= 10.0


def test_quiz_exam_gets_10_point_bonus_within_48_hours() -> None:
    """QuizExam mendapat bonus +10 saat hours_left <= 48."""
    quiz_48h = QuizExam(
        title="UTS Kalkulus",
        deadline=BASE_NOW + timedelta(hours=48),
        estimated_minutes=120,
        difficulty=3,
    )
    quiz_49h = QuizExam(
        title="UTS Kalkulus",
        deadline=BASE_NOW + timedelta(hours=49),
        estimated_minutes=120,
        difficulty=3,
    )

    assert quiz_48h.calculate_urgency_score(BASE_NOW) - quiz_49h.calculate_urgency_score(BASE_NOW) >= 10.0


def test_score_is_clamped_to_max_100() -> None:
    """Skor akhir tidak pernah melebihi 100.0 meski seluruh faktor maksimal."""
    extreme_quiz = QuizExam(
        title="UAS Akhir",
        deadline=BASE_NOW - timedelta(hours=1),
        estimated_minutes=600,
        difficulty=5,
    )

    assert extreme_quiz.calculate_urgency_score(BASE_NOW) == 100.0


@pytest.mark.parametrize(
    ("score", "is_overdue", "expected_tier"),
    [
        (85.0, False, "Kritis"),
        (75.0, False, "Kritis"),
        (20.0, True, "Kritis"),
        (74.9, False, "Tinggi"),
        (50.0, False, "Tinggi"),
        (49.9, False, "Sedang"),
        (25.0, False, "Sedang"),
        (24.9, False, "Rendah"),
        (0.0, False, "Rendah"),
    ],
)
def test_priority_tier_boundaries(score: float, is_overdue: bool, expected_tier: str) -> None:
    """Menguji seluruh batas klasifikasi tier prioritas."""
    assert get_priority_tier(score, is_overdue) == expected_tier


@pytest.mark.parametrize(
    ("activity_type", "expected_cls"),
    [
        ("assignment", Assignment),
        ("quiz_exam", QuizExam),
        ("lab", LabTask),
        ("meeting", Meeting),
    ],
)
def test_create_activity_from_row_returns_correct_subclass(
    activity_type: str,
    expected_cls: type[Activity],
) -> None:
    """Factory function mengembalikan subclass yang sesuai berdasarkan activity_type."""
    row = {
        "id": 42,
        "title": "Contoh Aktivitas",
        "course_or_context": "DDP 1",
        "activity_type": activity_type,
        "deadline": "2026-12-09 23:59",
        "estimated_minutes": 90,
        "difficulty": 4,
        "notes": "Kerjakan bertahap",
        "is_completed": 0,
        "created_at": "2026-12-07 09:00:00",
    }

    activity = create_activity_from_row(row)
    assert isinstance(activity, expected_cls)
    assert activity.id == 42
    assert activity.deadline == datetime(2026, 12, 9, 23, 59)
    assert activity.is_completed is False


def test_create_activity_from_sqlite_row(tmp_path) -> None:
    """Factory function kompatibel langsung dengan objek sqlite3.Row dari database."""
    db_file = tmp_path / "test_activity.db"
    init_db(db_file)

    with get_connection(db_file) as conn:
        conn.execute(
            """
            INSERT INTO activities (
                title, course_or_context, activity_type, deadline,
                estimated_minutes, difficulty, notes, is_completed, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "TP 4 DDP 1",
                "DDP 1",
                "assignment",
                "2026-12-10 23:59",
                240,
                4,
                "Fokus OOP",
                0,
                "2026-12-07 08:30:00",
            ),
        )
        row = conn.execute("SELECT * FROM activities LIMIT 1").fetchone()

    activity = create_activity_from_row(row)
    assert isinstance(activity, Assignment)
    assert activity.title == "TP 4 DDP 1"
    assert activity.estimated_minutes == 240
    assert activity.difficulty == 4


def test_create_activity_from_row_rejects_unknown_type() -> None:
    """Factory function melempar ValueError jika activity_type tidak valid."""
    bad_row = {
        "title": "Tidak Valid",
        "activity_type": "unknown_type",
        "deadline": "2026-12-09 12:00",
    }

    with pytest.raises(ValueError, match="Jenis aktivitas tidak dikenal"):
        create_activity_from_row(bad_row)


def test_timezone_aware_datetime_is_normalized_to_wib() -> None:
    """Perbandingan datetime timezone-aware (UTC) dengan naive WIB tidak menimbulkan TypeError."""
    # 2026-12-07 10:00 WIB == 2026-12-07 03:00 UTC
    now_utc = datetime(2026, 12, 7, 3, 0, tzinfo=timezone.utc)
    task = LabTask(
        title="Lab Timezone",
        deadline=BASE_NOW + timedelta(hours=36),
        estimated_minutes=60,
        difficulty=3,
    )

    assert task.calculate_urgency_score(now_utc) == task.calculate_urgency_score(BASE_NOW)
