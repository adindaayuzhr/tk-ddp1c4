from datetime import datetime, date, time

import pytest

from database.db import init_db

from services.scheduler_service import (
    add_team_member,
    list_team_members,
    delete_team_member,
    add_busy_slot,
    list_busy_slots,
    delete_busy_slot,
    merge_intervals,
    find_common_free_slots
)


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "test.db"
    init_db(path)
    return path


def dt(hour, minute=0, day=8):
    return datetime(2026, 12, day, hour, minute)


def test_merge_overlap():
    intervals = [
        (dt(8), dt(10)),
        (dt(9), dt(11))
    ]

    result = merge_intervals(intervals)

    assert result == [(dt(8), dt(11))]


def test_merge_adjacent():
    intervals = [
        (dt(8), dt(10)),
        (dt(10), dt(12))
    ]

    result = merge_intervals(intervals)

    assert result == [(dt(8), dt(12))]


def test_merge_separate():
    intervals = [
        (dt(8), dt(9)),
        (dt(10), dt(11))
    ]

    assert merge_intervals(intervals) == intervals


def test_merge_empty():
    assert merge_intervals([]) == []


def test_team_member_crud(db_path):
    member_id = add_team_member(
        "Irsyad", db_path=db_path
    )

    members = list_team_members(db_path)

    assert len(members) == 1
    assert members[0].name == "Irsyad"

    assert delete_team_member(member_id, db_path)
    assert list_team_members(db_path) == []


def test_invalid_member_name(db_path):
    with pytest.raises(ValueError):
        add_team_member("", db_path=db_path)


def test_duplicate_member(db_path):
    add_team_member("Irsyad", db_path=db_path)

    with pytest.raises(ValueError):
        add_team_member("Irsyad", db_path=db_path)


def test_busy_slot_crud(db_path):
    member_id = add_team_member(
        "Irsyad", db_path=db_path
    )

    slot_id = add_busy_slot(
        member_id,
        "Kuliah",
        dt(8),
        dt(10),
        db_path=db_path
    )

    slots = list_busy_slots(db_path=db_path)

    assert len(slots) == 1
    assert slots[0].title == "Kuliah"

    assert delete_busy_slot(slot_id, db_path)
    assert list_busy_slots(db_path=db_path) == []


def test_invalid_busy_slot(db_path):
    member_id = add_team_member(
        "Irsyad", db_path=db_path
    )

    with pytest.raises(ValueError):
        add_busy_slot(
            member_id,
            "Kuliah",
            dt(10),
            dt(8),
            db_path=db_path
        )


def test_common_free_slots(db_path):
    owen = add_team_member(
        "Owen", db_path=db_path
    )
    adit = add_team_member(
        "Adit", db_path=db_path
    )
    irsyad = add_team_member(
        "Irsyad", db_path=db_path
    )

    add_busy_slot(
        owen, "Kuliah", dt(8), dt(10),
        db_path=db_path
    )

    add_busy_slot(
        adit, "Lab", dt(9), dt(11),
        db_path=db_path
    )

    add_busy_slot(
        irsyad, "Kuis", dt(12), dt(13),
        db_path=db_path
    )

    result = find_common_free_slots(
        [owen, adit, irsyad],
        date(2026, 12, 8),
        date(2026, 12, 9),
        work_start=time(8),
        work_end=time(14),
        min_duration_minutes=60,
        db_path=db_path
    )

    assert len(result) == 3

    assert result[0].start_time == dt(11)
    assert result[0].end_time == dt(12)

    assert result[1].start_time == dt(13)
    assert result[1].end_time == dt(14)

    assert result[2].start_time == dt(8, day=9)
    assert result[2].end_time == dt(14, day=9)


def test_fully_free_day(db_path):
    member_id = add_team_member(
        "Irsyad", db_path=db_path
    )

    result = find_common_free_slots(
        [member_id],
        date(2026, 12, 8),
        date(2026, 12, 8),
        work_start=time(8),
        work_end=time(21),
        db_path=db_path
    )

    assert len(result) == 1
    assert result[0].duration_minutes == 780


def test_fully_busy_day(db_path):
    member_id = add_team_member(
        "Irsyad", db_path=db_path
    )

    add_busy_slot(
        member_id,
        "Kegiatan seharian",
        dt(8),
        dt(21),
        db_path=db_path
    )

    result = find_common_free_slots(
        [member_id],
        date(2026, 12, 8),
        date(2026, 12, 8),
        db_path=db_path
    )

    assert result == []


def test_minimum_duration(db_path):
    member_id = add_team_member(
        "Irsyad", db_path=db_path
    )

    add_busy_slot(
        member_id,
        "Kuliah",
        dt(8, 30),
        dt(10),
        db_path=db_path
    )

    result = find_common_free_slots(
        [member_id],
        date(2026, 12, 8),
        date(2026, 12, 8),
        work_start=time(8),
        work_end=time(12),
        min_duration_minutes=60,
        db_path=db_path
    )

    assert len(result) == 1
    assert result[0].start_time == dt(10)
    assert result[0].duration_minutes == 120


def test_clamp_interval(db_path):
    member_id = add_team_member(
        "Irsyad", db_path=db_path
    )

    add_busy_slot(
        member_id,
        "Kegiatan pagi",
        dt(6),
        dt(10),
        db_path=db_path
    )

    result = find_common_free_slots(
        [member_id],
        date(2026, 12, 8),
        date(2026, 12, 8),
        work_start=time(8),
        work_end=time(12),
        db_path=db_path
    )

    assert len(result) == 1
    assert result[0].start_time == dt(10)
    assert result[0].end_time == dt(12)