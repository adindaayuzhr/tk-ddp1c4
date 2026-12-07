"""Model data untuk sub-task dan struktur pohon sub-task bertingkat."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SubTask:
    """Representasi satu baris data sub-task dari tabel subtasks."""

    id: int
    activity_id: int
    parent_id: int | None
    title: str
    estimated_minutes: int = 30
    is_completed: bool = False
    sort_order: int = 0


@dataclass
class SubTaskNode:
    """Representasi node pada pohon sub-task rekursif."""

    subtask: SubTask
    children: list[SubTaskNode] = field(default_factory=list)
    depth: int = 0