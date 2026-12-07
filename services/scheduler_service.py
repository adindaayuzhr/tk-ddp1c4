import sqlite3
from datetime import datetime, date, time, timedelta

from database.db import get_connection
from models.schedule import TeamMember, BusySlot, TimeSlot


def add_team_member(name: str, role: str = "", db_path=None) -> int:
    name = name.strip()

    if not name:
        raise ValueError("Nama anggota tidak boleh kosong.")

    conn = get_connection(db_path)

    try:
        cursor = conn.execute(
            "INSERT INTO team_members (name, role) VALUES (?, ?)",
            (name, role)
        )

        conn.commit()
        return cursor.lastrowid

    except sqlite3.IntegrityError:
        raise ValueError("Nama anggota sudah terdaftar.")

    finally:
        conn.close()


def list_team_members(db_path=None) -> list[TeamMember]:
    conn = get_connection(db_path)

    try:
        rows = conn.execute(
            "SELECT * FROM team_members ORDER BY name"
        ).fetchall()

        return [
            TeamMember(
                id=row["id"],
                name=row["name"],
                role=row["role"]
            )
            for row in rows
        ]

    finally:
        conn.close()


def delete_team_member(member_id: int, db_path=None) -> bool:
    conn = get_connection(db_path)

    try:
        cursor = conn.execute(
            "DELETE FROM team_members WHERE id = ?",
            (member_id,)
        )

        conn.commit()
        return cursor.rowcount > 0

    finally:
        conn.close()

def add_busy_slot(
    member_id: int,
    title: str,
    start_time: datetime,
    end_time: datetime,
    source: str = "manual",
    db_path=None
) -> int:

    if end_time <= start_time:
        raise ValueError(
            "Waktu selesai harus setelah waktu mulai."
        )

    if not title.strip():
        raise ValueError("Judul kegiatan tidak boleh kosong.")

    if source not in ("manual", "ics_import"):
        raise ValueError("Sumber jadwal tidak valid.")

    conn = get_connection(db_path)

    try:
        cursor = conn.execute(
            """
            INSERT INTO busy_slots
            (member_id, title, start_time, end_time, source)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                member_id,
                title.strip(),
                start_time.strftime("%Y-%m-%d %H:%M"),
                end_time.strftime("%Y-%m-%d %H:%M"),
                source
            )
        )

        conn.commit()
        return cursor.lastrowid

    except sqlite3.IntegrityError:
        raise ValueError("Anggota tidak ditemukan.")

    finally:
        conn.close()


def list_busy_slots(
    member_ids: list[int] | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    db_path=None
) -> list[BusySlot]:

    query = "SELECT * FROM busy_slots WHERE 1 = 1"
    params = []

    if member_ids is not None:
        if not member_ids:
            return []

        placeholders = ",".join(
            ["?"] * len(member_ids)
        )

        query += f" AND member_id IN ({placeholders})"
        params.extend(member_ids)

    if start_date is not None:
        query += " AND end_time > ?"
        params.append(
            datetime.combine(
                start_date, time.min
            ).strftime("%Y-%m-%d %H:%M")
        )

    if end_date is not None:
        query += " AND start_time < ?"
        params.append(
            datetime.combine(
                end_date + timedelta(days=1),
                time.min
            ).strftime("%Y-%m-%d %H:%M")
        )

    query += " ORDER BY start_time"

    conn = get_connection(db_path)

    try:
        rows = conn.execute(query, params).fetchall()

        return [
            BusySlot(
                id=row["id"],
                member_id=row["member_id"],
                title=row["title"],
                start_time=datetime.fromisoformat(
                    row["start_time"]
                ),
                end_time=datetime.fromisoformat(
                    row["end_time"]
                ),
                source=row["source"]
            )
            for row in rows
        ]

    finally:
        conn.close()


def delete_busy_slot(
    slot_id: int,
    db_path=None
) -> bool:

    conn = get_connection(db_path)

    try:
        cursor = conn.execute(
            "DELETE FROM busy_slots WHERE id = ?",
            (slot_id,)
        )

        conn.commit()
        return cursor.rowcount > 0

    finally:
        conn.close()

def merge_intervals(
    intervals: list[tuple[datetime, datetime]]
) -> list[tuple[datetime, datetime]]:

    if not intervals:
        return []

    intervals = sorted(intervals, key=lambda x: x[0])

    merged = [intervals[0]]

    for start, end in intervals[1:]:

        last_start, last_end = merged[-1]

        if start <= last_end:

            merged[-1] = (
                last_start,
                max(last_end, end)
            )

        else:
            merged.append((start, end))

    return merged


def find_common_free_slots(
    member_ids: list[int],
    start_date: date,
    end_date: date,
    work_start: time = time(8, 0),
    work_end: time = time(21, 0),
    min_duration_minutes: int = 60,
    db_path=None
) -> list[TimeSlot]:

    if not member_ids:
        raise ValueError("Pilih minimal satu anggota.")

    if end_date < start_date:
        raise ValueError("Rentang tanggal tidak valid.")

    if work_end <= work_start:
        raise ValueError("Jam operasional tidak valid.")

    if min_duration_minutes <= 0:
        raise ValueError("Durasi rapat harus lebih dari 0.")

    existing_ids = {
        member.id
        for member in list_team_members(db_path)
    }

    if not set(member_ids).issubset(existing_ids):
        raise ValueError("Terdapat anggota yang tidak ditemukan.")

    busy_slots = list_busy_slots(
        member_ids,
        start_date,
        end_date,
        db_path
    )

    free_slots = []

    current_date = start_date

    while current_date <= end_date:

        day_start = datetime.combine(
            current_date, work_start
        )

        day_end = datetime.combine(
            current_date, work_end
        )

        intervals = []

        for slot in busy_slots:

            start = max(slot.start_time, day_start)
            end = min(slot.end_time, day_end)

            if start < end:
                intervals.append((start, end))

        merged = merge_intervals(intervals)

        cursor = day_start

        for start, end in merged:

            if cursor < start:

                free_slot = TimeSlot(cursor, start)

                if (
                    free_slot.duration_minutes
                    >= min_duration_minutes
                ):
                    free_slots.append(free_slot)

            cursor = max(cursor, end)

        if cursor < day_end:

            free_slot = TimeSlot(cursor, day_end)

            if (
                free_slot.duration_minutes
                >= min_duration_minutes
            ):
                free_slots.append(free_slot)

        current_date += timedelta(days=1)

    return free_slots