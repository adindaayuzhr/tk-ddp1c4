"""Halaman Manajemen Aktivitas, Pohon Sub-task Bertingkat, dan Mode Fokus (Run B3)."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import Any

import streamlit as st

from models.subtask import SubTaskNode
from services.activity_service import (
    create_activity,
    delete_activity,
    list_activities_with_scores,
    set_activity_completed,
    update_activity,
)
from services.subtask_service import (
    build_subtask_tree,
    create_subtask,
    delete_subtask,
    get_activity_subtask_stats,
    get_all_remaining_minutes,
    get_subtasks_for_activity,
    toggle_subtask_completion,
)
from ui.styles import (
    ACTIVITY_TYPE_LABELS,
    format_deadline_relative,
    format_minutes,
    render_tier_badge,
)

MAX_SUBTASK_DEPTH = 2  # depth 0 = Level 1, depth 1 = Level 2, depth 2 = Level 3


def _format_activity_option(item: dict[str, Any]) -> str:
    """Membentuk label opsi aktivitas pada selectbox."""
    activity = item["activity"]
    tier = item["tier"]
    type_label = ACTIVITY_TYPE_LABELS.get(activity.activity_type, activity.activity_type)
    status_prefix = "[Selesai] " if activity.is_completed else ""
    course_part = f" • {activity.course_or_context}" if activity.course_or_context else ""
    return f"{status_prefix}{activity.title}{course_part} ({type_label} | {tier} | Skor {item['score']:.1f})"


def _render_create_activity_section() -> None:
    """Merender form tambah aktivitas baru dengan validasi ramah pengguna."""
    st.subheader("Tambah Aktivitas Baru")

    default_deadline_dt = datetime.now() + timedelta(days=2)
    activity_type_keys = list(ACTIVITY_TYPE_LABELS.keys())

    with st.form("form_create_activity", clear_on_submit=True):
        title = st.text_input(
            "Judul Aktivitas *",
            placeholder="Contoh: Mengerjakan Tugas Besar Sistem Informasi",
        )

        col_ctx, col_type = st.columns(2)
        with col_ctx:
            course_or_context = st.text_input(
                "Mata Kuliah / Konteks",
                placeholder="Contoh: Basis Data / Kepanitiaan",
            )
        with col_type:
            activity_type = st.selectbox(
                "Jenis Aktivitas *",
                options=activity_type_keys,
                format_func=lambda k: ACTIVITY_TYPE_LABELS.get(k, k),
            )

        col_date, col_time = st.columns(2)
        with col_date:
            deadline_date = st.date_input("Tanggal Deadline *", value=default_deadline_dt.date())
        with col_time:
            deadline_time = st.time_input(
                "Jam Deadline *",
                value=time(hour=23, minute=59),
            )

        col_est, col_diff = st.columns(2)
        with col_est:
            estimated_minutes = st.number_input(
                "Estimasi Durasi (menit) *",
                min_value=5,
                max_value=2400,
                step=15,
                value=60,
            )
        with col_diff:
            difficulty = st.slider(
                "Tingkat Kesulitan (1–5) *",
                min_value=1,
                max_value=5,
                value=3,
            )

        notes = st.text_area(
            "Catatan Tambahan",
            placeholder="Detail instruksi, tautan referensi, atau catatan pengerjaan...",
            height=80,
        )

        submitted = st.form_submit_button("Simpan Aktivitas", type="primary", use_container_width=True)

    if submitted:
        errors: list[str] = []
        if not title or not title.strip():
            errors.append("Judul aktivitas wajib diisi.")
        if int(estimated_minutes) <= 0:
            errors.append("Estimasi durasi harus lebih dari 0 menit.")
        if not (1 <= int(difficulty) <= 5):
            errors.append("Tingkat kesulitan harus berada di rentang 1 sampai 5.")

        combined_deadline = datetime.combine(deadline_date, deadline_time)

        if errors:
            for err in errors:
                st.error(err)
            return

        try:
            new_id = create_activity(
                title=title.strip(),
                course_or_context=(course_or_context or "").strip(),
                activity_type=activity_type,
                deadline=combined_deadline,
                estimated_minutes=int(estimated_minutes),
                difficulty=int(difficulty),
                notes=(notes or "").strip(),
            )
            st.session_state["selected_activity_id"] = new_id
            st.success(f"Aktivitas **{title.strip()}** berhasil ditambahkan.")
            st.rerun()
        except ValueError as exc:
            st.error(f"Gagal menyimpan aktivitas: {exc}")


def _render_activity_detail_and_actions(item: dict[str, Any]) -> None:
    """Menampilkan detail aktivitas terpilih serta aksi edit/selesai/hapus."""
    activity = item["activity"]
    tier = item["tier"]
    score = item["score"]
    effective_minutes = item["effective_minutes"]
    type_label = ACTIVITY_TYPE_LABELS.get(activity.activity_type, activity.activity_type)

    with st.container(border=True):
        top_left, top_right = st.columns([3, 1])
        with top_left:
            st.markdown(f"### {activity.title}")
            meta_ctx = activity.course_or_context if activity.course_or_context else "Tanpa konteks/matkul"
            st.caption(f"{type_label} • {meta_ctx}")
        with top_right:
            st.markdown(render_tier_badge(tier), unsafe_allow_html=True)
            st.caption(f"Skor: **{score:.1f}**")

        m1, m2, m3 = st.columns(3)
        m1.metric("Deadline", activity.deadline.strftime("%d %b %Y %H:%M"))
        m2.metric("Sisa Waktu", format_deadline_relative(activity.deadline))
        m3.metric("Beban Efektif", format_minutes(effective_minutes))

        if activity.notes:
            st.info(activity.notes)

        act_col1, act_col2, act_col3 = st.columns(3)
        with act_col1:
            target_completed = not bool(activity.is_completed)
            btn_label = "Tandai Selesai" if target_completed else "Buka Kembali"
            if st.button(btn_label, key=f"toggle_act_{activity.id}", use_container_width=True):
                set_activity_completed(activity.id, target_completed)
                st.rerun()

        with act_col2:
            edit_key = f"editing_activity_{activity.id}"
            is_editing = bool(st.session_state.get(edit_key, False))
            if st.button(
                "Tutup Form Edit" if is_editing else "Edit Aktivitas",
                key=f"btn_edit_act_{activity.id}",
                use_container_width=True,
            ):
                st.session_state[edit_key] = not is_editing
                st.rerun()

        with act_col3:
            confirm_del_key = f"confirm_del_act_{activity.id}"
            if not st.session_state.get(confirm_del_key, False):
                if st.button("Hapus Aktivitas", key=f"btn_del_act_{activity.id}", use_container_width=True):
                    st.session_state[confirm_del_key] = True
                    st.rerun()
            else:
                if st.button(
                    "Konfirmasi Hapus",
                    key=f"btn_confirm_del_act_{activity.id}",
                    type="primary",
                    use_container_width=True,
                ):
                    delete_activity(activity.id)
                    st.session_state[confirm_del_key] = False
                    st.session_state.pop("selected_activity_id", None)
                    st.success("Aktivitas berhasil dihapus.")
                    st.rerun()

        if st.session_state.get(f"editing_activity_{activity.id}", False):
            st.divider()
            st.markdown("**Edit Detail Aktivitas**")
            activity_type_keys = list(ACTIVITY_TYPE_LABELS.keys())
            default_type_idx = (
                activity_type_keys.index(activity.activity_type)
                if activity.activity_type in activity_type_keys
                else 0
            )

            with st.form(f"form_edit_activity_{activity.id}"):
                edit_title = st.text_input("Judul Aktivitas", value=activity.title)
                e_col1, e_col2 = st.columns(2)
                with e_col1:
                    edit_course = st.text_input(
                        "Mata Kuliah / Konteks",
                        value=activity.course_or_context or "",
                    )
                with e_col2:
                    edit_type = st.selectbox(
                        "Jenis Aktivitas",
                        options=activity_type_keys,
                        index=default_type_idx,
                        format_func=lambda k: ACTIVITY_TYPE_LABELS.get(k, k),
                    )

                e_col3, e_col4 = st.columns(2)
                with e_col3:
                    edit_date = st.date_input("Tanggal Deadline", value=activity.deadline.date())
                with e_col4:
                    edit_time = st.time_input(
                        "Jam Deadline",
                        value=activity.deadline.time().replace(second=0, microsecond=0),
                    )

                e_col5, e_col6 = st.columns(2)
                with e_col5:
                    edit_est = st.number_input(
                        "Estimasi Durasi (menit)",
                        min_value=5,
                        max_value=2400,
                        step=15,
                        value=max(5, int(activity.estimated_minutes)),
                    )
                with e_col6:
                    edit_diff = st.slider(
                        "Tingkat Kesulitan (1–5)",
                        min_value=1,
                        max_value=5,
                        value=int(activity.difficulty),
                    )

                edit_notes = st.text_area("Catatan", value=activity.notes or "", height=75)
                save_edit = st.form_submit_button("Simpan Perubahan", type="primary")

            if save_edit:
                try:
                    update_activity(
                        activity_id=activity.id,
                        title=edit_title.strip(),
                        course_or_context=(edit_course or "").strip(),
                        activity_type=edit_type,
                        deadline=datetime.combine(edit_date, edit_time),
                        estimated_minutes=int(edit_est),
                        difficulty=int(edit_diff),
                        notes=(edit_notes or "").strip(),
                    )
                    st.session_state[f"editing_activity_{activity.id}"] = False
                    st.success("Perubahan aktivitas tersimpan.")
                    st.rerun()
                except ValueError as exc:
                    st.error(f"Gagal memperbarui aktivitas: {exc}")


def _render_subtask_node(node: SubTaskNode, activity_id: int) -> None:
    """Merender satu node sub-task beserta anak-anaknya hingga batas maksimal 3 level."""
    depth = node.depth
    if depth > MAX_SUBTASK_DEPTH:
        return

    subtask = node.subtask
    level_num = depth + 1
    indent_spaces = depth * 3  # indentasi visual jelas antar Level 1 -> Level 2 -> Level 3

    with st.container(border=depth == 0):
        indent_prefix = "&nbsp;&nbsp;&nbsp;&nbsp;" * indent_spaces
        level_badge = f"`Level {level_num}`"

        row_cb, row_info, row_add, row_del = st.columns([0.55, 0.25, 0.12, 0.08])

        with row_cb:
            if depth > 0:
                st.markdown(f"{indent_prefix}{level_badge}", unsafe_allow_html=True)
            else:
                st.markdown(level_badge)

            checked = st.checkbox(
                f"**{subtask.title}**",
                value=bool(subtask.is_completed),
                key=f"subtask_cb_{activity_id}_{subtask.id}_{subtask.is_completed}",
            )
            if checked != bool(subtask.is_completed):
                try:
                    toggle_subtask_completion(subtask.id, checked)
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

        with row_info:
            st.caption(f"Est: **{format_minutes(subtask.estimated_minutes)}**")
            status_text = "Selesai" if subtask.is_completed else "Belum selesai"
            st.caption(status_text)

        with row_add:
            add_child_key = f"add_child_open_{subtask.id}"
            if depth < MAX_SUBTASK_DEPTH:
                is_open = bool(st.session_state.get(add_child_key, False))
                if st.button(
                    "✕" if is_open else "+ Anak",
                    key=f"btn_toggle_child_{subtask.id}",
                    help=f"Tambah sub-task Level {level_num + 1}",
                ):
                    st.session_state[add_child_key] = not is_open
                    st.rerun()
            else:
                st.caption("Max L3")

        with row_del:
            if st.button("🗑", key=f"btn_del_subtask_{subtask.id}", help="Hapus sub-task"):
                delete_subtask(subtask.id)
                st.rerun()

        # Form tambah anak sub-task (hanya jika belum mencapai Level 3)
        if depth < MAX_SUBTASK_DEPTH and st.session_state.get(f"add_child_open_{subtask.id}", False):
            with st.form(f"form_add_child_{subtask.id}", clear_on_submit=True):
                st.caption(f"Tambah anak untuk **{subtask.title}** (Level {level_num + 1})")
                c_title, c_min, c_sub = st.columns([3, 1.2, 1.2])
                with c_title:
                    child_title = st.text_input(
                        "Judul Sub-task Anak",
                        placeholder="Contoh: Susun kerangka bab 1",
                        label_visibility="collapsed",
                    )
                with c_min:
                    child_mins = st.number_input(
                        "Menit",
                        min_value=5,
                        max_value=720,
                        step=5,
                        value=25,
                        label_visibility="collapsed",
                    )
                with c_sub:
                    child_submit = st.form_submit_button("Tambah", use_container_width=True)

            if child_submit:
                try:
                    create_subtask(
                        activity_id=activity_id,
                        title=child_title,
                        estimated_minutes=int(child_mins),
                        parent_id=subtask.id,
                    )
                    st.session_state[f"add_child_open_{subtask.id}"] = False
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

    # Render anak-anak secara rekursif (batas maksimal depth == 2 -> Level 3)
    for child in node.children:
        if child.depth <= MAX_SUBTASK_DEPTH:
            _render_subtask_node(child, activity_id=activity_id)


def _render_subtask_tree_section(activity_id: int, activity_title: str) -> None:
    """Merender statistik progres, form root sub-task, dan pohon rekursif 3 tingkat."""
    st.subheader(f"Pohon Sub-task Bertingkat — {activity_title}")
    st.caption("Struktur bertingkat maksimal 3 level (Level 1 → Level 2 → Level 3). Mencentang parent akan menandai seluruh anak, dan semua anak selesai akan menandai parent selesai.")

    stats = get_activity_subtask_stats(activity_id)
    if stats["has_subtasks"]:
        progress_ratio = min(1.0, max(0.0, float(stats["progress_pct"]) / 100.0))
        st.progress(
            progress_ratio,
            text=(
                f"Progres: {stats['progress_pct']:.1f}% • "
                f"Selesai: {format_minutes(stats['completed_minutes'])} / "
                f"Total: {format_minutes(stats['total_minutes'])} • "
                f"Sisa Waktu: {format_minutes(stats['remaining_minutes'])}"
            ),
        )
    else:
        st.caption("Belum ada sub-task pada aktivitas ini. Tambahkan root sub-task pertama di bawah.")

    # Form tambah root sub-task (Level 1)
    with st.form(f"form_add_root_subtask_{activity_id}", clear_on_submit=True):
        r_col1, r_col2, r_col3 = st.columns([3.5, 1.3, 1.2])
        with r_col1:
            root_title = st.text_input(
                "Nama Sub-task Utama (Level 1)",
                placeholder="Contoh: Riset referensi dan baca modul",
            )
        with r_col2:
            root_mins = st.number_input(
                "Estimasi (menit)",
                min_value=5,
                max_value=720,
                step=5,
                value=30,
            )
        with r_col3:
            st.write("")
            root_submit = st.form_submit_button("Tambah Sub-task", type="primary", use_container_width=True)

    if root_submit:
        try:
            create_subtask(
                activity_id=activity_id,
                title=root_title,
                estimated_minutes=int(root_mins),
                parent_id=None,
            )
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))

    subtasks = get_subtasks_for_activity(activity_id)
    tree = build_subtask_tree(subtasks)

    if not tree:
        return

    for root_node in tree:
        _render_subtask_node(root_node, activity_id=activity_id)


def _render_tasks_and_subtasks_tab() -> None:
    """Merender konten utama tab Tugas & Sub-task (Run B3)."""
    remaining_map = get_all_remaining_minutes()
    include_completed = st.checkbox("Tampilkan juga aktivitas yang sudah selesai", value=False)

    items = list_activities_with_scores(
        include_completed=include_completed,
        remaining_minutes_map=remaining_map,
    )

    col_left, col_right = st.columns([1.05, 1.45], gap="large")

    with col_left:
        _render_create_activity_section()

    with col_right:
        st.subheader("Aktivitas Aktif & Pohon Sub-task")
        if not items:
            st.info("Belum ada aktivitas untuk ditampilkan. Tambahkan aktivitas baru di panel sebelah kiri.")
            return

        activity_ids = [it["activity"].id for it in items if it["activity"].id is not None]
        preferred_id = st.session_state.get("selected_activity_id")
        default_idx = activity_ids.index(preferred_id) if preferred_id in activity_ids else 0

        selected_item = st.selectbox(
            "Pilih Aktivitas Aktif",
            options=items,
            index=default_idx,
            format_func=_format_activity_option,
            key="activity_selector_box",
        )

        if selected_item is not None:
            st.session_state["selected_activity_id"] = selected_item["activity"].id
            _render_activity_detail_and_actions(selected_item)
            st.divider()
            _render_subtask_tree_section(
                activity_id=selected_item["activity"].id,
                activity_title=selected_item["activity"].title,
            )


def render_tasks_page() -> None:
    """Entry point halaman Tugas (Run B3: Aktivitas & Sub-task; Run B4: Mode Fokus Pomodoro)."""
    st.title("Manajemen Tugas & Fokus")
    st.caption("Kelola aktivitas, pecah menjadi sub-task bertingkat hingga 3 level, dan pantau progres pengerjaan.")

    tab_tasks, tab_pomodoro = st.tabs(["Tugas & Sub-task", "Mode Fokus (Pomodoro)"])

    with tab_tasks:
        _render_tasks_and_subtasks_tab()

    with tab_pomodoro:
        st.info(
            "Panel **Mode Fokus (Pomodoro)** akan diaktifkan pada **Run B4** "
            "dengan timer berbasis `st.session_state` + `@st.fragment(run_every='1s')`."
        )