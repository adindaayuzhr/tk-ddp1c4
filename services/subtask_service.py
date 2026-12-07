"""Layanan CRUD dan kalkulasi rekursif pohon sub-task."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from database.db import get_connection, init_db
from models.subtask import SubTask, SubTaskNode


def _row_to_subtask(row: sqlite3.Row) -> SubTask:
    """Mengonversi baris hasil query SQLite menjadi objek SubTask."""
    return SubTask(
        id=int(row["id"]),
        activity_id=int(row["activity_id"]),
        parent_id=int(row["parent_id"]) if row["parent_id"] is not None else None,
        title=str(row["title"]),
        estimated_minutes=int(row["estimated_minutes"]),
        is_completed=bool(row["is_completed"]),
        sort_order=int(row["sort_order"]),
    )


def _validate_parent_if_given(
    conn: sqlite3.Connection,
    activity_id: int,
    parent_id: int | None,
) -> None:
    """Memastikan parent_id ada dan berada pada activity_id yang sama."""
    if parent_id is None:
        return

    row = conn.execute(
        "SELECT id, activity_id FROM subtasks WHERE id = ?",
        (parent_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"Parent subtask dengan id={parent_id} tidak ditemukan.")
    if int(row["activity_id"]) != int(activity_id):
        raise ValueError("Parent subtask harus berasal dari aktivitas yang sama.")


def create_subtask(
    activity_id: int,
    title: str,
    estimated_minutes: int = 30,
    parent_id: int | None = None,
    db_path: Path | str | None = None,
) -> int:
    """Menambahkan sub-task baru ke database dan mengembalikan ID-nya."""
    cleaned_title = title.strip()
    if not cleaned_title:
        raise ValueError("Judul sub-task tidak boleh kosong.")
    if estimated_minutes <= 0:
        raise ValueError("Estimasi durasi sub-task harus lebih dari 0 menit.")

    init_db(db_path)
    with get_connection(db_path) as conn:
        activity_row = conn.execute(
            "SELECT id FROM activities WHERE id = ?",
            (activity_id,),
        ).fetchone()
        if activity_row is None:
            raise ValueError(f"Aktivitas dengan id={activity_id} tidak ditemukan.")

        _validate_parent_if_given(conn, activity_id, parent_id)

        # Tentukan urutan terakhir di level/parent yang sama
        if parent_id is None:
            order_row = conn.execute(
                """
                SELECT COALESCE(MAX(sort_order), -1) + 1 AS next_order
                FROM subtasks
                WHERE activity_id = ? AND parent_id IS NULL
                """,
                (activity_id,),
            ).fetchone()
        else:
            order_row = conn.execute(
                """
                SELECT COALESCE(MAX(sort_order), -1) + 1 AS next_order
                FROM subtasks
                WHERE activity_id = ? AND parent_id = ?
                """,
                (activity_id, parent_id),
            ).fetchone()

        next_order = int(order_row["next_order"]) if order_row else 0

        cursor = conn.execute(
            """
            INSERT INTO subtasks (
                activity_id, parent_id, title, estimated_minutes, is_completed, sort_order
            )
            VALUES (?, ?, ?, ?, 0, ?)
            """,
            (activity_id, parent_id, cleaned_title, int(estimated_minutes), next_order),
        )
        new_id = int(cursor.lastrowid)

        # Jika menambah anak baru yang belum selesai, parent tidak lagi selesai penuh
        if parent_id is not None:
            conn.execute(
                "UPDATE subtasks SET is_completed = 0 WHERE id = ?",
                (parent_id,),
            )

        return new_id


def delete_subtask(subtask_id: int, db_path: Path | str | None = None) -> bool:
    """Menghapus sub-task beserta turunannya (ON DELETE CASCADE)."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT id, parent_id FROM subtasks WHERE id = ?",
            (subtask_id,),
        ).fetchone()
        if existing is None:
            return False

        parent_id = int(existing["parent_id"]) if existing["parent_id"] is not None else None
        conn.execute("DELETE FROM subtasks WHERE id = ?", (subtask_id,))

        if parent_id is not None:
            _sync_ancestors_completion(conn, parent_id)

        return True


def get_subtasks_for_activity(
    activity_id: int,
    db_path: Path | str | None = None,
) -> list[SubTask]:
    """Mengambil seluruh sub-task milik sebuah aktivitas secara terurut."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, activity_id, parent_id, title, estimated_minutes, is_completed, sort_order
            FROM subtasks
            WHERE activity_id = ?
            ORDER BY sort_order ASC, id ASC
            """,
            (activity_id,),
        ).fetchall()
    return [_row_to_subtask(row) for row in rows]


def build_subtask_tree(subtasks: list[SubTask]) -> list[SubTaskNode]:
    """Membangun struktur pohon (tree) bertingkat dari daftar flat SubTask."""
    nodes_by_id: dict[int, SubTaskNode] = {
        item.id: SubTaskNode(subtask=item, children=[], depth=0)
        for item in subtasks
    }
    roots: list[SubTaskNode] = []

    for item in subtasks:
        node = nodes_by_id[item.id]
        if item.parent_id is not None and item.parent_id in nodes_by_id:
            parent_node = nodes_by_id[item.parent_id]
            parent_node.children.append(node)
        else:
            roots.append(node)

    def _assign_depth(node: SubTaskNode, current_depth: int, visited: set[int]) -> None:
        """Menetapkan kedalaman node secara rekursif dengan penjagaan siklus."""
        if node.subtask.id in visited:
            return
        visited.add(node.subtask.id)
        node.depth = current_depth
        for child in node.children:
            _assign_depth(child, current_depth + 1, visited)
        visited.remove(node.subtask.id)

    for root in roots:
        _assign_depth(root, 0, set())

    return roots


def calculate_node_stats(node: SubTaskNode) -> tuple[int, int]:
    """Menghitung (total_minutes, completed_minutes) secara rekursif tanpa double-counting."""
    # Jika node adalah leaf (tidak punya anak), hitung langsung dari estimasi node ini
    if not node.children:
        total = max(0, int(node.subtask.estimated_minutes))
        completed = total if node.subtask.is_completed else 0
        return total, completed

    # Jika node punya anak, jumlahkan statistik seluruh anak agar tidak double-counting
    total_minutes = 0
    completed_minutes = 0
    for child in node.children:
        child_total, child_completed = calculate_node_stats(child)
        total_minutes += child_total
        completed_minutes += child_completed

    return total_minutes, completed_minutes


def get_activity_subtask_stats(
    activity_id: int,
    db_path: Path | str | None = None,
) -> dict:
    """Mengembalikan ringkasan progres & durasi sub-task untuk satu aktivitas."""
    subtasks = get_subtasks_for_activity(activity_id, db_path=db_path)
    if not subtasks:
        return {
            "has_subtasks": False,
            "total_minutes": 0,
            "completed_minutes": 0,
            "remaining_minutes": 0,
            "progress_pct": 0.0,
        }

    tree = build_subtask_tree(subtasks)
    total_minutes = 0
    completed_minutes = 0
    for root in tree:
        root_total, root_completed = calculate_node_stats(root)
        total_minutes += root_total
        completed_minutes += root_completed

    remaining_minutes = max(0, total_minutes - completed_minutes)
    progress_pct = (
        round((completed_minutes / total_minutes) * 100.0, 1)
        if total_minutes > 0
        else 0.0
    )

    return {
        "has_subtasks": True,
        "total_minutes": total_minutes,
        "completed_minutes": completed_minutes,
        "remaining_minutes": remaining_minutes,
        "progress_pct": progress_pct,
    }


def get_all_remaining_minutes(db_path: Path | str | None = None) -> dict[int, int]:
    """Mengembalikan {activity_id: remaining_minutes} untuk aktivitas yang punya sub-task."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT DISTINCT activity_id FROM subtasks ORDER BY activity_id ASC"
        ).fetchall()

    result: dict[int, int] = {}
    for row in rows:
        activity_id = int(row["activity_id"])
        stats = get_activity_subtask_stats(activity_id, db_path=db_path)
        if stats["has_subtasks"]:
            result[activity_id] = int(stats["remaining_minutes"])

    return result


def _set_descendants_completed(
    conn: sqlite3.Connection,
    subtask_id: int,
    is_completed: bool,
) -> None:
    """Menandai seluruh turunan (anak, cucu, dst.) secara rekursif (top-down)."""
    flag = 1 if is_completed else 0
    children = conn.execute(
        "SELECT id FROM subtasks WHERE parent_id = ?",
        (subtask_id,),
    ).fetchall()
    for child in children:
        child_id = int(child["id"])
        conn.execute(
            "UPDATE subtasks SET is_completed = ? WHERE id = ?",
            (flag, child_id),
        )
        _set_descendants_completed(conn, child_id, is_completed)


def _sync_ancestors_completion(
    conn: sqlite3.Connection,
    parent_id: int | None,
) -> None:
    """Memperbarui status selesai ancestor secara bottom-up berdasarkan anak-anaknya."""
    current_id = parent_id
    while current_id is not None:
        parent_row = conn.execute(
            "SELECT id, parent_id FROM subtasks WHERE id = ?",
            (current_id,),
        ).fetchone()
        if parent_row is None:
            break

        children = conn.execute(
            "SELECT is_completed FROM subtasks WHERE parent_id = ?",
            (current_id,),
        ).fetchall()

        # Jika masih punya anak, status selesai parent = semua anak selesai
        if children:
            all_done = all(bool(c["is_completed"]) for c in children)
            conn.execute(
                "UPDATE subtasks SET is_completed = ? WHERE id = ?",
                (1 if all_done else 0, current_id),
            )

        current_id = (
            int(parent_row["parent_id"])
            if parent_row["parent_id"] is not None
            else None
        )


def toggle_subtask_completion(
    subtask_id: int,
    is_completed: bool,
    db_path: Path | str | None = None,
) -> None:
    """Mengubah status selesai sub-task + cascade ke anak + sinkronisasi ke parent."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id, parent_id FROM subtasks WHERE id = ?",
            (subtask_id,),
        ).fetchone()
        if row is None:
            raise ValueError(f"Sub-task dengan id={subtask_id} tidak ditemukan.")

        flag = 1 if is_completed else 0
        conn.execute(
            "UPDATE subtasks SET is_completed = ? WHERE id = ?",
            (flag, subtask_id),
        )

        # Top-down: seluruh anak ikut berubah statusnya
        _set_descendants_completed(conn, subtask_id, is_completed)

        # Bottom-up: perbarui status ancestor jika ada
        parent_id = int(row["parent_id"]) if row["parent_id"] is not None else None
        _sync_ancestors_completion(conn, parent_id)