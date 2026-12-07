"""Unit tests untuk hierarki OOP Activity, skor urgensi, CRUD service, dan seed (Run A1–A2)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from database.db import get_connection, init_db
from database.seed import reset_and_seed, seed_sample_data
from models.activity import (
    Activity,
    Assignment,
    LabTask,
    Meeting,
    QuizExam,
    create_activity_from_row,
    get_priority_tier,
)
from services.activity_service import (
    create_activity,
    delete_activity,
    get_activity,
    list_activities_with_scores,
    set_activity_completed,
    update_activity,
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


# ---------------------------------------------------------------------------
# Unit tests Run A2: CRUD activity_service, ranking tie-breaker, dan seed.py
# ---------------------------------------------------------------------------


def test_activity_crud_lifecycle(tmp_path) -> None:
    """Menguji siklus penuh CRUD aktivitas: create, get, update, complete, delete."""
    db_file = tmp_path / "crud.db"
    init_db(db_file)

    deadline = BASE_NOW + timedelta(days=2)
    activity_id = create_activity(
        title="  TP 4 DDP 1  ",
        course_or_context="DDP 1",
        activity_type="assignment",
        deadline=deadline,
        estimated_minutes=180,
        difficulty=4,
        notes="Fokus modul service",
        db_path=db_file,
    )

    created = get_activity(activity_id, db_path=db_file)
    assert isinstance(created, Assignment)
    assert created.id == activity_id
    assert created.title == "TP 4 DDP 1"
    assert created.course_or_context == "DDP 1"
    assert created.deadline == deadline
    assert created.estimated_minutes == 180
    assert created.difficulty == 4
    assert created.is_completed is False

    # Update sebagian field termasuk jenis aktivitas
    new_deadline = BASE_NOW + timedelta(days=1)
    updated_ok = update_activity(
        activity_id,
        title="Kuis Susulan DDP 1",
        activity_type="quiz_exam",
        deadline=new_deadline,
        estimated_minutes=90,
        difficulty=5,
        notes="Belajar OOP & rekursi",
        db_path=db_file,
    )
    assert updated_ok is True

    updated = get_activity(activity_id, db_path=db_file)
    assert isinstance(updated, QuizExam)
    assert updated.title == "Kuis Susulan DDP 1"
    assert updated.deadline == new_deadline
    assert updated.estimated_minutes == 90
    assert updated.difficulty == 5
    assert updated.notes == "Belajar OOP & rekursi"

    # Toggle status selesai
    assert set_activity_completed(activity_id, True, db_path=db_file) is True
    assert get_activity(activity_id, db_path=db_file).is_completed is True
    assert set_activity_completed(activity_id, False, db_path=db_file) is True
    assert get_activity(activity_id, db_path=db_file).is_completed is False

    # ID yang tidak ada mengembalikan False / None
    assert update_activity(9999, title="Tidak Ada", db_path=db_file) is False
    assert set_activity_completed(9999, True, db_path=db_file) is False
    assert get_activity(9999, db_path=db_file) is None

    # Hapus aktivitas
    assert delete_activity(activity_id, db_path=db_file) is True
    assert get_activity(activity_id, db_path=db_file) is None
    assert delete_activity(activity_id, db_path=db_file) is False


def test_activity_service_validates_invalid_inputs(tmp_path) -> None:
    """Validasi create_activity dan update_activity menolak input tidak valid."""
    db_file = tmp_path / "validation.db"
    init_db(db_file)
    deadline = BASE_NOW + timedelta(hours=24)

    with pytest.raises(ValueError, match="Judul"):
        create_activity("   ", "DDP 1", "assignment", deadline, db_path=db_file)

    with pytest.raises(ValueError, match="Jenis aktivitas"):
        create_activity("Tugas", "DDP 1", "seminar", deadline, db_path=db_file)

    with pytest.raises(ValueError, match="Estimasi durasi"):
        create_activity("Tugas", "DDP 1", "assignment", deadline, estimated_minutes=0, db_path=db_file)

    with pytest.raises(ValueError, match="Tingkat kesulitan"):
        create_activity("Tugas", "DDP 1", "assignment", deadline, difficulty=0, db_path=db_file)

    with pytest.raises(ValueError, match="Tingkat kesulitan"):
        create_activity("Tugas", "DDP 1", "assignment", deadline, difficulty=6, db_path=db_file)

    with pytest.raises(ValueError, match="deadline"):
        create_activity("Tugas", "DDP 1", "assignment", "bukan-tanggal", db_path=db_file)

    valid_id = create_activity("Tugas Valid", "DDP 1", "lab", deadline, db_path=db_file)
    with pytest.raises(ValueError, match="Judul"):
        update_activity(valid_id, title="", db_path=db_file)
    with pytest.raises(ValueError, match="Estimasi durasi"):
        update_activity(valid_id, estimated_minutes=-10, db_path=db_file)
    with pytest.raises(ValueError, match="Tingkat kesulitan"):
        update_activity(valid_id, difficulty=7, db_path=db_file)


def test_list_activities_with_scores_tie_breakers(tmp_path) -> None:
    """Ranking mengikuti urutan: score DESC, deadline ASC, effective_minutes DESC."""
    db_file = tmp_path / "ranking.db"
    init_db(db_file)

    # Tiga QuizExam overdue ekstrem -> semuanya mentok skor 100.0 untuk uji tie-breaker
    dl_earlier = BASE_NOW - timedelta(hours=4)
    dl_later = BASE_NOW - timedelta(hours=2)

    id_later_small = create_activity(
        "UAS Lebih Lambat & Ringan",
        "Kalkulus",
        "quiz_exam",
        dl_later,
        estimated_minutes=360,
        difficulty=5,
        db_path=db_file,
    )
    id_later_big = create_activity(
        "UAS Lebih Lambat & Berat",
        "Kalkulus",
        "quiz_exam",
        dl_later,
        estimated_minutes=480,
        difficulty=5,
        db_path=db_file,
    )
    id_earlier = create_activity(
        "UAS Paling Awal",
        "DDP 1",
        "quiz_exam",
        dl_earlier,
        estimated_minutes=360,
        difficulty=5,
        db_path=db_file,
    )
    id_low_score = create_activity(
        "Makalah Santai",
        "MPKT",
        "assignment",
        BASE_NOW + timedelta(days=10),
        estimated_minutes=60,
        difficulty=1,
        db_path=db_file,
    )

    ranked = list_activities_with_scores(now=BASE_NOW, db_path=db_file)
    ranked_ids = [item["activity"].id for item in ranked]

    # Skor 100.0 di atas skor rendah; sesama 100.0 diurutkan deadline ASC lalu effective_minutes DESC
    assert [item["score"] for item in ranked[:3]] == [100.0, 100.0, 100.0]
    assert ranked[3]["score"] < 100.0
    assert ranked_ids == [id_earlier, id_later_big, id_later_small, id_low_score]
    assert ranked[0]["tier"] == "Kritis"
    assert ranked[0]["is_overdue"] is True


def test_list_activities_filters_completed_and_applies_remaining_minutes_map(tmp_path) -> None:
    """include_completed menyaring aktivitas selesai dan remaining_minutes_map menimpa estimasi."""
    db_file = tmp_path / "filter_remaining.db"
    init_db(db_file)

    active_id = create_activity(
        "Proyek Besar",
        "DDP 1",
        "assignment",
        BASE_NOW + timedelta(days=3),
        estimated_minutes=120,
        difficulty=3,
        db_path=db_file,
    )
    done_id = create_activity(
        "Lab Lama",
        "DDP 1",
        "lab",
        BASE_NOW - timedelta(days=1),
        estimated_minutes=60,
        difficulty=2,
        db_path=db_file,
    )
    set_activity_completed(done_id, True, db_path=db_file)

    only_active = list_activities_with_scores(include_completed=False, now=BASE_NOW, db_path=db_file)
    assert [item["activity"].id for item in only_active] == [active_id]

    with_done = list_activities_with_scores(include_completed=True, now=BASE_NOW, db_path=db_file)
    assert [item["activity"].id for item in with_done] == [active_id, done_id]
    assert with_done[1]["score"] == 0.0

    # remaining_minutes_map menimpa estimated_minutes (termasuk nilai 0)
    high_remaining = list_activities_with_scores(
        remaining_minutes_map={active_id: 360},
        now=BASE_NOW,
        db_path=db_file,
    )
    zero_remaining = list_activities_with_scores(
        remaining_minutes_map={active_id: 0},
        now=BASE_NOW,
        db_path=db_file,
    )
    assert high_remaining[0]["effective_minutes"] == 360
    assert zero_remaining[0]["effective_minutes"] == 0
    assert high_remaining[0]["score"] > zero_remaining[0]["score"]


def test_seed_sample_data_is_idempotent_and_populates_all_tables(tmp_path) -> None:
    """seed_sample_data mengisi 5 tabel secara realistis dan idempotent saat dipanggil ulang."""
    db_file = tmp_path / "seed.db"

    first_run = seed_sample_data(db_file)
    second_run = seed_sample_data(db_file)

    assert first_run is True
    assert second_run is False

    with get_connection(db_file) as conn:
        activities = conn.execute("SELECT * FROM activities").fetchall()
        subtasks = conn.execute("SELECT * FROM subtasks").fetchall()
        members = conn.execute("SELECT * FROM team_members").fetchall()
        busy_slots = conn.execute("SELECT * FROM busy_slots").fetchall()
        sessions = conn.execute("SELECT * FROM focus_sessions").fetchall()

    # 6–8 aktivitas mencakup seluruh 4 jenis aktivitas
    assert 6 <= len(activities) <= 8
    assert {row["activity_type"] for row in activities} == {
        "assignment",
        "quiz_exam",
        "lab",
        "meeting",
    }

    # Sub-task memiliki kedalaman 3 tingkat (root -> level 2 -> level 3)
    parent_by_id = {row["id"]: row["parent_id"] for row in subtasks}
    has_level_3 = any(
        parent_id is not None and parent_by_id.get(parent_id) is not None
        for parent_id in parent_by_id.values()
    )
    assert has_level_3 is True

    # 3 anggota tim: Owen, Adit, Irsyad + jadwal sibuk valid + 3 sesi fokus
    assert {row["name"] for row in members} == {"Owen", "Adit", "Irsyad"}
    assert len(busy_slots) >= 6
    assert all(row["end_time"] > row["start_time"] for row in busy_slots)
    assert len(sessions) == 3

    # Data seed dapat langsung diranking oleh activity_service tanpa error
    ranked = list_activities_with_scores(db_path=db_file)
    assert len(ranked) >= 6


def test_reset_and_seed_restores_clean_sample_dataset(tmp_path) -> None:
    """reset_and_seed menghapus data tambahan dan mengembalikan data contoh awal."""
    db_file = tmp_path / "reset_seed.db"
    seed_sample_data(db_file)

    initial_count = len(list_activities_with_scores(include_completed=True, db_path=db_file))
    create_activity(
        "Aktivitas Sementara",
        "Uji Coba",
        "lab",
        BASE_NOW + timedelta(days=1),
        db_path=db_file,
    )
    assert len(list_activities_with_scores(include_completed=True, db_path=db_file)) == initial_count + 1

    reset_and_seed(db_file)
    restored = list_activities_with_scores(include_completed=True, db_path=db_file)
    assert len(restored) == initial_count
    assert all(item["activity"].title != "Aktivitas Sementara" for item in restored)
