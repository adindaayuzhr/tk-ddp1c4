from datetime import datetime, date, timedelta, timezone
from types import SimpleNamespace

import pytest

from icalendar import Calendar, Event

from services.ics_service import (
    parse_ics_busy_slots,
    export_activities_to_ics
)


def make_calendar(events):
    calendar = Calendar()
    calendar.add("prodid", "-//Test AntiKeteteran//ID")
    calendar.add("version", "2.0")

    for event in events:
        calendar.add_component(event)

    return calendar.to_ical()


def make_event(title, start, end):
    event = Event()
    event.add("uid", f"{title}@test")
    event.add("dtstamp", datetime.now(timezone.utc))
    event.add("summary", title)
    event.add("dtstart", start)
    event.add("dtend", end)

    return event


def make_activity(activity_type="assignment"):
    return SimpleNamespace(
        id=1,
        title="Proyek DDP1",
        course_or_context="DDP1",
        activity_type=activity_type,
        deadline=datetime(2026, 12, 10, 15, 0),
        estimated_minutes=120,
        notes="Kerjakan bersama kelompok"
    )


def test_import_basic():

    event = make_event(
        "Kuliah",
        datetime(2026, 12, 8, 8),
        datetime(2026, 12, 8, 10)
    )

    result = parse_ics_busy_slots(
        make_calendar([event]),
        date(2026, 12, 8),
        date(2026, 12, 8)
    )

    assert len(result) == 1
    assert result[0]["title"] == "Kuliah"

    assert result[0]["start_time"] == datetime(
        2026, 12, 8, 8
    )

    assert result[0]["end_time"] == datetime(
        2026, 12, 8, 10
    )


def test_import_utc_to_wib():

    event = make_event(
        "Rapat",
        datetime(2026, 12, 8, 1, tzinfo=timezone.utc),
        datetime(2026, 12, 8, 3, tzinfo=timezone.utc)
    )

    result = parse_ics_busy_slots(
        make_calendar([event]),
        date(2026, 12, 8),
        date(2026, 12, 8)
    )

    assert result[0]["start_time"] == datetime(
        2026, 12, 8, 8
    )

    assert result[0]["end_time"] == datetime(
        2026, 12, 8, 10
    )


def test_import_date_filter():

    event1 = make_event(
        "Kuliah",
        datetime(2026, 12, 8, 8),
        datetime(2026, 12, 8, 10)
    )

    event2 = make_event(
        "Rapat",
        datetime(2026, 12, 12, 8),
        datetime(2026, 12, 12, 10)
    )

    result = parse_ics_busy_slots(
        make_calendar([event1, event2]),
        date(2026, 12, 8),
        date(2026, 12, 10)
    )

    assert len(result) == 1
    assert result[0]["title"] == "Kuliah"


def test_import_all_day():

    event = make_event(
        "Kegiatan Seharian",
        date(2026, 12, 8),
        date(2026, 12, 9)
    )

    result = parse_ics_busy_slots(
        make_calendar([event]),
        date(2026, 12, 8),
        date(2026, 12, 8)
    )

    assert len(result) == 1

    assert result[0]["start_time"] == datetime(
        2026, 12, 8, 0, 0
    )

    assert result[0]["end_time"] == datetime(
        2026, 12, 9, 0, 0
    )


def test_import_invalid_file():

    with pytest.raises(ValueError):
        parse_ics_busy_slots(
            b"File tidak valid",
            date(2026, 12, 8),
            date(2026, 12, 10)
        )


def test_import_invalid_date_range():

    with pytest.raises(ValueError):
        parse_ics_busy_slots(
            b"",
            date(2026, 12, 10),
            date(2026, 12, 8)
        )


def test_export_valid_calendar():

    items = [{
        "activity": make_activity(),
        "score": 85,
        "tier": "Kritis",
        "effective_minutes": 120
    }]

    result = export_activities_to_ics(items)

    assert isinstance(result, bytes)
    assert b"BEGIN:VCALENDAR" in result
    assert b"BEGIN:VEVENT" in result
    assert b"SUMMARY" in result
    assert b"DTSTART" in result
    assert b"DTEND" in result
    assert b"BEGIN:VALARM" in result

    calendar = Calendar.from_ical(result)

    events = calendar.walk("VEVENT")

    assert len(events) == 1


def test_export_summary():

    result = export_activities_to_ics([{
        "activity": make_activity(),
        "tier": "Kritis"
    }])

    calendar = Calendar.from_ical(result)
    event = calendar.walk("VEVENT")[0]

    assert str(event["SUMMARY"]) == (
        "[KRITIS] Proyek DDP1 (DDP1)"
    )


def test_export_assignment_time():

    result = export_activities_to_ics([{
        "activity": make_activity(),
        "effective_minutes": 120
    }])

    slots = parse_ics_busy_slots(
        result,
        date(2026, 12, 10),
        date(2026, 12, 10)
    )

    assert slots[0]["start_time"] == datetime(
        2026, 12, 10, 13
    )

    assert slots[0]["end_time"] == datetime(
        2026, 12, 10, 15
    )


def test_export_meeting_time():

    result = export_activities_to_ics([{
        "activity": make_activity("meeting")
    }])

    slots = parse_ics_busy_slots(
        result,
        date(2026, 12, 10),
        date(2026, 12, 10)
    )

    assert slots[0]["start_time"] == datetime(
        2026, 12, 10, 15
    )

    assert slots[0]["end_time"] == datetime(
        2026, 12, 10, 17
    )


def test_export_subtasks():

    result = export_activities_to_ics([{
        "activity": make_activity(),
        "subtasks": [
            {
                "title": "Membuat kode",
                "is_completed": True
            },
            {
                "title": "Membuat video",
                "is_completed": False
            }
        ]
    }])

    calendar = Calendar.from_ical(result)
    event = calendar.walk("VEVENT")[0]

    description = str(event["DESCRIPTION"])

    assert "[x] Membuat kode" in description
    assert "[ ] Membuat video" in description


def test_export_alarm():

    result = export_activities_to_ics([{
        "activity": make_activity()
    }])

    calendar = Calendar.from_ical(result)
    alarms = calendar.walk("VALARM")

    assert len(alarms) == 1

    assert alarms[0].decoded("TRIGGER") == timedelta(
        minutes=-60
    )


def test_export_empty():

    result = export_activities_to_ics([])

    calendar = Calendar.from_ical(result)

    assert calendar.walk("VEVENT") == []