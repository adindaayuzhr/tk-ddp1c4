from datetime import datetime, date, time, timedelta, timezone

from icalendar import Calendar, Event, Alarm


WIB = timezone(timedelta(hours=7))


def to_local_datetime(value) -> datetime:

    if isinstance(value, datetime):

        if value.tzinfo is not None:
            return value.astimezone(WIB).replace(tzinfo=None)

        return value

    if isinstance(value, date):
        return datetime.combine(value, time.min)

    raise ValueError("Format waktu kalender tidak valid.")


def parse_ics_busy_slots(
    ics_bytes: bytes,
    start_date: date,
    end_date: date
) -> list[dict]:

    if end_date < start_date:
        raise ValueError("Rentang tanggal tidak valid.")

    range_start = datetime.combine(start_date, time.min)

    range_end = datetime.combine(
        end_date + timedelta(days=1),
        time.min
    )

    busy_slots = []

    try:
        calendar = Calendar.from_ical(ics_bytes)

        for component in calendar.walk("VEVENT"):

            if component.get("DTSTART") is None:
                continue

            title = str(
                component.get("SUMMARY", "Kegiatan")
            )

            raw_start = component.decoded("DTSTART")

            start = to_local_datetime(raw_start)

            if component.get("DTEND") is not None:

                end = to_local_datetime(
                    component.decoded("DTEND")
                )

            elif component.get("DURATION") is not None:

                end = start + component.decoded("DURATION")

            elif not isinstance(raw_start, datetime):

                end = start + timedelta(days=1)

            else:

                end = start + timedelta(hours=1)

            if end <= start:
                continue

            if start < range_end and end > range_start:

                busy_slots.append({
                    "title": title,
                    "start_time": start,
                    "end_time": end
                })

    except Exception as error:

        raise ValueError(
            "File kalender .ics tidak valid."
        ) from error

    busy_slots.sort(
        key=lambda slot: slot["start_time"]
    )

    return busy_slots

def export_activities_to_ics(items: list[dict]) -> bytes:

    calendar = Calendar()

    calendar.add("prodid", "-//AntiKeteteran//DDP1 C4//ID")
    calendar.add("version", "2.0")

    for item in items:

        activity = item["activity"]

        score = item.get("score", 0)
        tier = item.get("tier", "Rendah")

        minutes = item.get(
            "effective_minutes",
            activity.estimated_minutes
        )

        event = Event()

        event.add(
            "uid",
            f"antiketeteran-{activity.id}@tk-ddp1c4"
        )

        event.add("dtstamp", datetime.now(timezone.utc))

        summary = f"[{tier.upper()}] {activity.title}"

        if activity.course_or_context:
            summary += f" ({activity.course_or_context})"

        event.add("summary", summary)

        deadline = to_local_datetime(activity.deadline)

        if activity.activity_type == "meeting":

            start = deadline

            end = start + timedelta(
                minutes=max(1, activity.estimated_minutes)
            )

        else:

            end = deadline

            start = end - timedelta(
                minutes=max(1, minutes)
            )

        event.add("dtstart", start.replace(tzinfo=WIB))
        event.add("dtend", end.replace(tzinfo=WIB))

        description = (
            f"Jenis aktivitas: {activity.activity_type}\n"
            f"Skor prioritas: {score}/100\n"
            f"Estimasi sisa waktu: {minutes} menit\n"
            f"Catatan: {activity.notes}\n"
        )

        if activity.activity_type != "meeting":
            description += "Blok pengerjaan sebelum deadline.\n"

        subtasks = item.get("subtasks", [])

        if subtasks:

            description += "\nChecklist Sub-task:\n"

            for subtask in subtasks:

                if isinstance(subtask, dict):
                    title = subtask["title"]
                    completed = subtask.get("is_completed", False)
                else:
                    title = subtask.title
                    completed = subtask.is_completed

                status = "[x]" if completed else "[ ]"

                description += f"{status} {title}\n"

        event.add("description", description)

        alarm = Alarm()

        alarm.add("action", "DISPLAY")
        alarm.add("description", "Pengingat AntiKeteteran")
        alarm.add("trigger", timedelta(minutes=-60))

        event.add_component(alarm)

        calendar.add_component(event)

    return calendar.to_ical()