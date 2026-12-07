from dataclasses import dataclass
from datetime import datetime


@dataclass
class TeamMember:
    id: int
    name: str
    role: str = ""


@dataclass
class BusySlot:
    id: int
    member_id: int
    title: str
    start_time: datetime
    end_time: datetime
    source: str = "manual"


@dataclass
class TimeSlot:
    start_time: datetime
    end_time: datetime

    @property
    def duration_minutes(self) -> int:
        duration = self.end_time - self.start_time
        return int(duration.total_seconds() / 60)