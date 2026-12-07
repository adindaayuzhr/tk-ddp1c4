"""Unit test untuk pohon sub-task rekursif dan kalkulasi progres."""

from __future__ import annotations

from pathlib import Path
import pytest

from database.db import get_connection, init_db
from services.subtask_service import (
    build_subtask_tree,
    calculate_node_stats,
    create_subtask,
    delete_subtask,
    get_activity_subtask_stats,
    get_all_remaining_minutes,
    get_subtasks_for_activity,
    toggle_subtask_completion,
)


def _insert_sample_activity(db_path: Path, title: str = "Tugas Besar DDP 1") -> int:
    """Helper membuat satu baris aktivitas uji di SQLite."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO activities (
                title, course_or_context, activity_type, deadline,
                estimated_minutes, difficulty, notes, is_completed, created_at
            )
            VALUES (?, 'DDP 1', 'assignment', '2026-12-10 23:59', 180, 4, '', 0, '2026-12-07 09:00:00')
            """,
            (title,),
        )
        return int(cursor.lastrowid)


def test_tree_three_levels_and_no_double_counting(tmp_path: Path) -> None:
    """Pastikan pohon 3 tingkat terbentuk dan statistik tidak menghitung parent ganda."""
    db_file = tmp_path / "test_subtasks.db"
    act_id = _insert_sample_activity(db_file)

    # Level 0 (root): durasi 100 (akan diabaikan karena punya anak)
    lvl0_id = create_subtask(act_id, "Bab 1", estimated_minutes=100, db_path=db_file)
    # Level 1: durasi 80 (akan diabaikan karena punya anak)
    lvl1_id = create_subtask(
        act_id, "Sub-bagian 1.1", estimated_minutes=80, parent_id=lvl0_id, db_path=db_file
    )
    # Level 2 (leaf): 30 menit dan 20 menit -> total 50 menit
    leaf_a = create_subtask(
        act_id, "Tulis draft", estimated_minutes=30, parent_id=lvl1_id, db_path=db_file
    )
    leaf_b = create_subtask(
        act_id, "Review kode", estimated_minutes=20, parent_id=lvl1_id, db_path=db_file
    )

    items = get_subtasks_for_activity(act_id, db_path=db_file)
    tree = build_subtask_tree(items)

    assert len(tree) == 1
    assert tree[0].depth == 0
    assert len(tree[0].children) == 1
    assert tree[0].children[0].depth == 1
    assert len(tree[0].children[0].children) == 2
    assert tree[0].children[0].children[0].depth == 2

    total_min, completed_min = calculate_node_stats(tree[0])
    assert total_min == 50
    assert completed_min == 0

    # Tandai 1 leaf selesai (30 dari 50 menit -> 60.0%)
    toggle_subtask_completion(leaf_a, True, db_path=db_file)
    stats = get_activity_subtask_stats(act_id, db_path=db_file)
    assert stats["has_subtasks"] is True
    assert stats["total_minutes"] == 50
    assert stats["completed_minutes"] == 30
    assert stats["remaining_minutes"] == 20
    assert stats["progress_pct"] == 60.0

    # Tandai leaf kedua selesai -> parent & root otomatis selesai
    toggle_subtask_completion(leaf_b, True, db_path=db_file)
    updated_items = {s.id: s for s in get_subtasks_for_activity(act_id, db_path=db_file)}
    assert updated_items[lvl1_id].is_completed is True
    assert updated_items[lvl0_id].is_completed is True

    final_stats = get_activity_subtask_stats(act_id, db_path=db_file)
    assert final_stats["remaining_minutes"] == 0
    assert final_stats["progress_pct"] == 100.0


def test_top_down_cascade_and_bottom_up_sync(tmp_path: Path) -> None:
    """Menguji toggle parent ke anak (top-down) dan anak ke parent (bottom-up)."""
    db_file = tmp_path / "test_cascade.db"
    act_id = _insert_sample_activity(db_file)

    parent_id = create_subtask(act_id, "Modul Utama", estimated_minutes=60, db_path=db_file)
    child1_id = create_subtask(
        act_id, "Langkah 1", estimated_minutes=25, parent_id=parent_id, db_path=db_file
    )
    child2_id = create_subtask(
        act_id, "Langkah 2", estimated_minutes=35, parent_id=parent_id, db_path=db_file
    )

    # Centang parent -> semua anak ikut selesai
    toggle_subtask_completion(parent_id, True, db_path=db_file)
    subtasks_map = {s.id: s for s in get_subtasks_for_activity(act_id, db_path=db_file)}
    assert subtasks_map[child1_id].is_completed is True
    assert subtasks_map[child2_id].is_completed is True

    # Uncheck satu anak -> parent ikut menjadi belum selesai
    toggle_subtask_completion(child2_id, False, db_path=db_file)
    subtasks_map = {s.id: s for s in get_subtasks_for_activity(act_id, db_path=db_file)}
    assert subtasks_map[parent_id].is_completed is False

    rem_map = get_all_remaining_minutes(db_path=db_file)
    assert rem_map == {act_id: 35}

    assert delete_subtask(child1_id, db_path=db_file) is True
    assert delete_subtask(999999, db_path=db_file) is False


def test_invalid_inputs_raise_value_error(tmp_path: Path) -> None:
    """Pastikan input tidak valid memunculkan ValueError."""
    db_file = tmp_path / "test_errors.db"
    act_id = _insert_sample_activity(db_file)

    with pytest.raises(ValueError):
        create_subtask(act_id, "   ", estimated_minutes=20, db_path=db_file)

    with pytest.raises(ValueError):
        create_subtask(act_id, "Sub-task valid", estimated_minutes=0, db_path=db_file)

    with pytest.raises(ValueError):
        create_subtask(act_id, "Anak tidak valid", parent_id=12345, db_path=db_file)