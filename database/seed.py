"""Pengisian data contoh mahasiswa Fasilkom UI untuk demo dan pengujian AntiKeteteran."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

from database.db import get_connection, init_db

DATETIME_MINUTE_FMT = "%Y-%m-%d %H:%M"
DATETIME_SECOND_FMT = "%Y-%m-%d %H:%M:%S"


def _fmt_minute(dt: datetime) -> str:
    """Memformat datetime ke string SQLite YYYY-MM-DD HH:MM."""
    return dt.strftime(DATETIME_MINUTE_FMT)


def _fmt_second(dt: datetime) -> str:
    """Memformat datetime ke string SQLite YYYY-MM-DD HH:MM:SS."""
    return dt.strftime(DATETIME_SECOND_FMT)


def _slot_dt(target_day: date, hour: int, minute: int = 0) -> str:
    """Membentuk timestamp jadwal YYYY-MM-DD HH:MM untuk tanggal dan jam tertentu."""
    return datetime(
        target_day.year,
        target_day.month,
        target_day.day,
        hour,
        minute,
    ).strftime(DATETIME_MINUTE_FMT)


def _deadline_on(target_day: date, hour: int, minute: int = 0) -> str:
    """Membentuk timestamp deadline pada tanggal dan jam tertentu."""
    return _slot_dt(target_day, hour, minute)


def seed_sample_data(db_path: Path | str | None = None) -> bool:
    """Mengisi data contoh mahasiswa secara idempotent.

    Mengembalikan True jika data contoh baru dimasukkan, atau False jika database
    sudah berisi aktivitas atau anggota tim.
    """
    init_db(db_path)

    with get_connection(db_path) as conn:
        activity_count = conn.execute("SELECT COUNT(*) FROM activities").fetchone()[0]
        member_count = conn.execute("SELECT COUNT(*) FROM team_members").fetchone()[0]
        if activity_count > 0 or member_count > 0:
            return False

        now = datetime.now().replace(second=0, microsecond=0)
        today = now.date()
        created_at = _fmt_second(now)

        # 1. Aktivitas mahasiswa beragam jenis (7 aktif + 1 selesai = 8 aktivitas)
        activities_data = [
            (
                "Proyek Kelompok AntiKeteteran",
                "DDP 1",
                "assignment",
                _deadline_on(today + timedelta(days=3), 23, 59),
                300,
                5,
                "Tugas kelompok DDP 1 C4 (Owen, Adit, Irsyad) dengan pohon sub-task 3 tingkat.",
                0,
                created_at,
            ),
            (
                "Kuis 3 Kalkulus 1",
                "Kalkulus 1",
                "quiz_exam",
                _fmt_minute(now + timedelta(hours=20)),
                120,
                4,
                "Latihan soal integral tentu, substitusi, dan volume benda putar.",
                0,
                created_at,
            ),
            (
                "Lab 9 DDP 1: Rekursi & OOP",
                "DDP 1",
                "lab",
                _fmt_minute(now - timedelta(hours=3)),
                90,
                3,
                "Segera unggah revisi kode dan test case ke SCELE.",
                0,
                created_at,
            ),
            (
                "Rapat Sinkronisasi Proyek C4",
                "DDP 1 - Kelompok C4",
                "meeting",
                _fmt_minute(now + timedelta(hours=6)),
                60,
                2,
                "Review integrasi Stage 1 dan pembagian uji coba halaman Streamlit.",
                0,
                created_at,
            ),
            (
                "Tugas Pemrograman 4 (TP 4)",
                "DDP 1",
                "assignment",
                _deadline_on(today + timedelta(days=2), 21, 0),
                180,
                4,
                "Perhatikan validasi input dan edge case saat pengujian.",
                0,
                created_at,
            ),
            (
                "Praktikum PSD: Rangkaian Sekuensial",
                "PSD",
                "lab",
                _deadline_on(today + timedelta(days=4), 16, 0),
                90,
                3,
                "Siapkan file simulasi Logisim sebelum sesi praktikum dimulai.",
                0,
                created_at,
            ),
            (
                "Makalah Refleksi Etika Teknologi",
                "MPKT",
                "assignment",
                _deadline_on(today + timedelta(days=6), 23, 59),
                120,
                2,
                "Minimal 1500 kata dengan 3 referensi jurnal/buku akademik.",
                0,
                created_at,
            ),
            (
                "Rapat Evaluasi Divisi Akademik",
                "BEM Fasilkom",
                "meeting",
                _fmt_minute(now - timedelta(days=1)),
                60,
                1,
                "Notulensi sudah dibagikan ke grup divisi.",
                1,
                created_at,
            ),
        ]

        activity_ids: dict[str, int] = {}
        for row in activities_data:
            cursor = conn.execute(
                """
                INSERT INTO activities (
                    title, course_or_context, activity_type, deadline,
                    estimated_minutes, difficulty, notes, is_completed, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                row,
            )
            activity_ids[row[0]] = int(cursor.lastrowid)

        # 2. Pohon sub-task 3 tingkat untuk "Proyek Kelompok AntiKeteteran"
        project_id = activity_ids["Proyek Kelompok AntiKeteteran"]

        # Level 1
        l1_backend_id = int(
            conn.execute(
                """
                INSERT INTO subtasks (activity_id, parent_id, title, estimated_minutes, is_completed, sort_order)
                VALUES (?, NULL, ?, ?, ?, ?)
                """,
                (project_id, "Perancangan & Backend Inti", 150, 0, 1),
            ).lastrowid
        )
        l1_ui_id = int(
            conn.execute(
                """
                INSERT INTO subtasks (activity_id, parent_id, title, estimated_minutes, is_completed, sort_order)
                VALUES (?, NULL, ?, ?, ?, ?)
                """,
                (project_id, "Antarmuka Streamlit & Presentasi", 150, 0, 2),
            ).lastrowid
        )

        # Level 2 (anak dari Level 1)
        l2_schema_id = int(
            conn.execute(
                """
                INSERT INTO subtasks (activity_id, parent_id, title, estimated_minutes, is_completed, sort_order)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (project_id, l1_backend_id, "Desain Skema SQLite & OOP Activity", 60, 1, 1),
            ).lastrowid
        )
        l2_service_id = int(
            conn.execute(
                """
                INSERT INTO subtasks (activity_id, parent_id, title, estimated_minutes, is_completed, sort_order)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (project_id, l1_backend_id, "Implementasi Layanan & Unit Test", 90, 0, 2),
            ).lastrowid
        )
        conn.execute(
            """
            INSERT INTO subtasks (activity_id, parent_id, title, estimated_minutes, is_completed, sort_order)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (project_id, l1_ui_id, "Susun Halaman Dashboard & Tugas", 90, 0, 1),
        )
        conn.execute(
            """
            INSERT INTO subtasks (activity_id, parent_id, title, estimated_minutes, is_completed, sort_order)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (project_id, l1_ui_id, "Rekam Video Demo YouTube (< 15 menit)", 60, 0, 2),
        )

        # Level 3 (anak dari Level 2 "Implementasi Layanan & Unit Test")
        l3_crud_id = int(
            conn.execute(
                """
                INSERT INTO subtasks (activity_id, parent_id, title, estimated_minutes, is_completed, sort_order)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (project_id, l2_service_id, "Buat CRUD & Ranking Skor Urgensi", 45, 1, 1),
            ).lastrowid
        )
        conn.execute(
            """
            INSERT INTO subtasks (activity_id, parent_id, title, estimated_minutes, is_completed, sort_order)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (project_id, l2_service_id, "Tulis Unit Test pytest & Seed Data", 45, 0, 2),
        )

        # 3. Anggota tim Kelompok C4
        members_data = [
            ("Owen", "Backend & Dashboard"),
            ("Adit", "Sub-task & Pomodoro"),
            ("Irsyad", "Scheduler & ICS"),
        ]
        member_ids: dict[str, int] = {}
        for name, role in members_data:
            cursor = conn.execute(
                "INSERT INTO team_members (name, role) VALUES (?, ?)",
                (name, role),
            )
            member_ids[name] = int(cursor.lastrowid)

        # 4. Jadwal sibuk minggu ini (3 hari: hari ini, besok, lusa) dengan slot kosong bersama
        day0 = today
        day1 = today + timedelta(days=1)
        day2 = today + timedelta(days=2)

        busy_slots_data = [
            # Hari ini
            (member_ids["Owen"], "Kuliah DDP 1", _slot_dt(day0, 8, 0), _slot_dt(day0, 10, 0), "ics_import"),
            (member_ids["Owen"], "Asistensi Lab DDP 1", _slot_dt(day0, 13, 0), _slot_dt(day0, 14, 30), "manual"),
            (member_ids["Adit"], "Kuliah DDP 1", _slot_dt(day0, 8, 0), _slot_dt(day0, 10, 0), "ics_import"),
            (member_ids["Adit"], "Kuliah Kalkulus 1", _slot_dt(day0, 10, 30), _slot_dt(day0, 12, 30), "manual"),
            (member_ids["Irsyad"], "Kuliah PSD", _slot_dt(day0, 9, 0), _slot_dt(day0, 11, 0), "ics_import"),
            (member_ids["Irsyad"], "Rapat Organisasi", _slot_dt(day0, 13, 30), _slot_dt(day0, 15, 0), "manual"),
            # Besok
            (member_ids["Owen"], "Kuliah MPKT", _slot_dt(day1, 9, 0), _slot_dt(day1, 11, 0), "ics_import"),
            (member_ids["Owen"], "Praktikum PSD", _slot_dt(day1, 14, 0), _slot_dt(day1, 16, 0), "manual"),
            (member_ids["Adit"], "Kuliah PSD", _slot_dt(day1, 10, 0), _slot_dt(day1, 12, 0), "ics_import"),
            (member_ids["Adit"], "Latihan UKM", _slot_dt(day1, 16, 0), _slot_dt(day1, 18, 0), "manual"),
            (member_ids["Irsyad"], "Kuliah Kalkulus 1", _slot_dt(day1, 8, 0), _slot_dt(day1, 10, 0), "ics_import"),
            (member_ids["Irsyad"], "Praktikum DDP 1", _slot_dt(day1, 13, 0), _slot_dt(day1, 15, 0), "manual"),
            # Lusa
            (member_ids["Owen"], "Kuliah Kalkulus 1", _slot_dt(day2, 10, 0), _slot_dt(day2, 12, 0), "ics_import"),
            (member_ids["Adit"], "Kuliah MPKT", _slot_dt(day2, 11, 0), _slot_dt(day2, 13, 0), "manual"),
            (member_ids["Irsyad"], "Kuliah DDP 1", _slot_dt(day2, 8, 0), _slot_dt(day2, 10, 0), "ics_import"),
            (member_ids["Irsyad"], "Klinik Tugas PSD", _slot_dt(day2, 15, 0), _slot_dt(day2, 16, 30), "manual"),
        ]
        conn.executemany(
            """
            INSERT INTO busy_slots (member_id, title, start_time, end_time, source)
            VALUES (?, ?, ?, ?, ?)
            """,
            busy_slots_data,
        )

        # 5. Tiga riwayat sesi fokus Pomodoro
        quiz_id = activity_ids["Kuis 3 Kalkulus 1"]
        focus_sessions_data = [
            (project_id, l2_schema_id, 25, _fmt_second(now - timedelta(minutes=75))),
            (project_id, l3_crud_id, 25, _fmt_second(now - timedelta(minutes=30))),
            (quiz_id, None, 25, _fmt_second(now - timedelta(days=1))),
        ]
        conn.executemany(
            """
            INSERT INTO focus_sessions (activity_id, subtask_id, duration_minutes, completed_at)
            VALUES (?, ?, ?, ?)
            """,
            focus_sessions_data,
        )

    return True


def reset_and_seed(db_path: Path | str | None = None) -> None:
    """Menghapus seluruh data pada 5 tabel lalu mengisi ulang data contoh."""
    init_db(db_path)

    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM focus_sessions")
        conn.execute("DELETE FROM subtasks")
        conn.execute("DELETE FROM busy_slots")
        conn.execute("DELETE FROM activities")
        conn.execute("DELETE FROM team_members")

    seed_sample_data(db_path)
