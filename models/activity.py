"""Model OOP aktivitas mahasiswa dan rumus skor urgensi AntiKeteteran."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, ClassVar

WIB = timezone(timedelta(hours=7))


def _to_naive_wib(dt: datetime) -> datetime:
    """Menormalisasi datetime menjadi naive local time WIB agar aman dibandingkan."""
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(WIB).replace(tzinfo=None)


def _parse_datetime(value: datetime | str) -> datetime:
    """Mengubah string ISO-8601 dari SQLite atau objek datetime menjadi naive WIB."""
    if isinstance(value, datetime):
        return _to_naive_wib(value)
    return _to_naive_wib(datetime.fromisoformat(value))


def get_priority_tier(score: float, is_overdue: bool = False) -> str:
    """Mengelompokkan skor urgensi ke tier prioritas: Kritis, Tinggi, Sedang, Rendah."""
    if is_overdue or score >= 75.0:
        return "Kritis"
    if score >= 50.0:
        return "Tinggi"
    if score >= 25.0:
        return "Sedang"
    return "Rendah"


@dataclass
class Activity(ABC):
    """Abstract Base Class untuk seluruh jenis aktivitas mahasiswa."""

    activity_type: ClassVar[str]
    base_weight: ClassVar[float]

    title: str
    deadline: datetime
    course_or_context: str = ""
    estimated_minutes: int = 60
    difficulty: int = 3
    notes: str = ""
    is_completed: bool = False
    id: int | None = None
    created_at: datetime = field(default_factory=datetime.now)

    def is_overdue(self, now: datetime | None = None) -> bool:
        """Mengembalikan True jika aktivitas belum selesai dan sudah melewati deadline."""
        if self.is_completed:
            return False
        reference = _to_naive_wib(datetime.now() if now is None else now)
        target_deadline = _to_naive_wib(self.deadline)
        return target_deadline <= reference

    def get_effective_minutes(self, remaining_minutes: int | None = None) -> int:
        """Mengambil sisa menit kerja efektif (prioritaskan sisa menit sub-task jika ada)."""
        minutes = self.estimated_minutes if remaining_minutes is None else remaining_minutes
        return max(0, int(minutes))

    @abstractmethod
    def get_subclass_bonus(self, hours_left: float, effective_minutes: int) -> float:
        """Menghitung bonus urgensi polimorfik sesuai karakteristik jenis aktivitas."""

    def calculate_urgency_score(
        self,
        now: datetime | None = None,
        remaining_minutes: int | None = None,
    ) -> float:
        """Menghitung skor urgensi deterministik pada skala 0.0–100.0."""
        # 1. Aktivitas yang sudah selesai selalu bernilai 0.0
        if self.is_completed:
            return 0.0

        reference = _to_naive_wib(datetime.now() if now is None else now)
        target_deadline = _to_naive_wib(self.deadline)
        hours_left = (target_deadline - reference).total_seconds() / 3600.0

        # 2. Skor kedekatan waktu (maks 60.0): overdue = maks, selain itu peluruhan mulus
        if hours_left <= 0:
            time_score = 60.0
        else:
            time_score = 60.0 * (1.0 / (1.0 + (hours_left / 36.0)))

        # 3. Skor beban kerja (maks 20.0; 360 menit / 6 jam kerja = penuh)
        effective_minutes = self.get_effective_minutes(remaining_minutes)
        effort_score = min(20.0, (effective_minutes / 360.0) * 20.0)

        # 4. Skor tingkat kesulitan (maks 10.0 untuk skala 1–5)
        clamped_difficulty = min(5, max(1, int(self.difficulty)))
        difficulty_score = (clamped_difficulty / 5.0) * 10.0

        # 5. Pengali jenis aktivitas + bonus polimorfik masing-masing subclass
        subclass_bonus = self.get_subclass_bonus(hours_left, effective_minutes)
        raw_score = (time_score + effort_score + difficulty_score) * self.base_weight + subclass_bonus

        return round(min(100.0, max(0.0, raw_score)), 1)


@dataclass
class Assignment(Activity):
    """Tugas kuliah (PR, makalah, proyek) dengan bonus saat rasio kerja mepet deadline."""

    activity_type: ClassVar[str] = "assignment"
    base_weight: ClassVar[float] = 1.15

    def get_subclass_bonus(self, hours_left: float, effective_minutes: int) -> float:
        if (effective_minutes / 60.0) > (hours_left * 0.5):
            return 10.0
        return 0.0


@dataclass
class QuizExam(Activity):
    """Kuis atau ujian dengan bobot tertinggi dan bonus menjelang 48 jam terakhir."""

    activity_type: ClassVar[str] = "quiz_exam"
    base_weight: ClassVar[float] = 1.30

    def get_subclass_bonus(self, hours_left: float, effective_minutes: int) -> float:
        if hours_left <= 48.0:
            return 10.0
        return 0.0


@dataclass
class LabTask(Activity):
    """Praktikum lab dengan deadline ketat harian atau mingguan."""

    activity_type: ClassVar[str] = "lab"
    base_weight: ClassVar[float] = 1.05

    def get_subclass_bonus(self, hours_left: float, effective_minutes: int) -> float:
        return 0.0


@dataclass
class Meeting(Activity):
    """Rapat kelompok/organisasi dengan lonjakan prioritas 12 jam sebelum mulai."""

    activity_type: ClassVar[str] = "meeting"
    base_weight: ClassVar[float] = 0.90

    def get_subclass_bonus(self, hours_left: float, effective_minutes: int) -> float:
        if 0.0 < hours_left <= 12.0:
            return 15.0
        return 0.0


ACTIVITY_CLASS_MAP: dict[str, type[Activity]] = {
    Assignment.activity_type: Assignment,
    QuizExam.activity_type: QuizExam,
    LabTask.activity_type: LabTask,
    Meeting.activity_type: Meeting,
}


def create_activity_from_row(row: Mapping[str, Any]) -> Activity:
    """Factory function untuk mengubah baris SQLite/dict menjadi instance subclass Activity."""
    data = dict(row)
    activity_type = data.get("activity_type")
    activity_cls = ACTIVITY_CLASS_MAP.get(activity_type)
    if activity_cls is None:
        raise ValueError(f"Jenis aktivitas tidak dikenal: {activity_type!r}")

    created_raw = data.get("created_at")
    created_at = _parse_datetime(created_raw) if created_raw is not None else datetime.now()

    return activity_cls(
        id=data.get("id"),
        title=str(data["title"]),
        course_or_context=str(data.get("course_or_context") or ""),
        deadline=_parse_datetime(data["deadline"]),
        estimated_minutes=int(data.get("estimated_minutes", 60)),
        difficulty=int(data.get("difficulty", 3)),
        notes=str(data.get("notes") or ""),
        is_completed=bool(data.get("is_completed", False)),
        created_at=created_at,
    )
