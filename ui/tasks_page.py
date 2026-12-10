"""Halaman Manajemen Aktivitas, Pohon Sub-task Bertingkat, dan Mode Fokus Pomodoro."""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from html import escape
import time as time_module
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
from services.pomodoro_service import (
    calculate_elapsed_seconds,
    format_countdown,
    get_focus_sessions_for_activity,
    get_focus_summary,
    record_focus_session,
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
    render_card_header,
    render_empty_state_card,
    render_kpi_card,
    render_level_badge,
    render_mini_metric_chips,
    render_page_header,
    render_score_pill,
    render_sticky_note,
    render_tier_badge,
)

MAX_SUBTASK_DEPTH = 2  # depth 0 = Level 1, depth 1 = Level 2, depth 2 = Level 3

POMODORO_PRESETS: dict[str, int] = {
    "Fokus 25 menit": 25,
    "Istirahat 5 menit": 5,
    "Demo Cepat 1 menit": 1,
}

WIB = timezone(timedelta(hours=7))


def _format_activity_option(item: dict[str, Any]) -> str:
    """Membentuk label opsi aktivitas pada selectbox."""
    activity = item["activity"]
    tier = item["tier"]
    type_label = ACTIVITY_TYPE_LABELS.get(activity.activity_type, activity.activity_type)
    status_prefix = "[Selesai] " if activity.is_completed else ""
    course_part = f" • {activity.course_or_context}" if activity.course_or_context else ""
    return f"{status_prefix}{activity.title}{course_part} ({type_label} | {tier} | Skor {item['score']:.1f})"


def _render_create_activity_section() -> None:
    """Merender Notebook Form Sheet untuk tambah aktivitas baru."""
    default_deadline_dt = datetime.now() + timedelta(days=2)
    activity_type_keys = list(ACTIVITY_TYPE_LABELS.keys())

    with st.form("form_create_activity", clear_on_submit=True):
        render_card_header("Tambah Aktivitas Baru", icon="edit")

        title = st.text_input(
            "Judul Aktivitas *",
            placeholder="Contoh: Mengerjakan Tugas Besar Sistem Informasi",
        )

        col_ctx, col_type = st.columns(2)
        with col_ctx:
            course_or_context = st.text_input(
                "Mata Kuliah / Konteks",
                placeholder="Contoh: DDP 1 / Kepanitiaan",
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
            placeholder="Tulis detail, link repo, atau pembagian tugas kelompok...",
            height=85,
        )

        submitted = st.form_submit_button("Simpan Aktivitas", type="primary", width="stretch")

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
    """Menampilkan kartu detail aktivitas terpilih serta aksi selesai/edit/hapus."""
    activity = item["activity"]
    tier = item["tier"]
    score = float(item["score"])
    is_overdue = bool(item.get("is_overdue", False))
    effective_minutes = int(item["effective_minutes"])
    type_label = ACTIVITY_TYPE_LABELS.get(activity.activity_type, activity.activity_type)
    meta_ctx = activity.course_or_context if activity.course_or_context else "Tanpa konteks/matkul"

    with st.container(border=True):
        st.markdown(
            f"""
            <div style="display:flex;flex-wrap:wrap;align-items:flex-start;justify-content:space-between;gap:12px;">
                <div>
                    <p style="font-size:13px;color:#94A3B8;margin:0 0 4px 0;">{escape(type_label)} • {escape(meta_ctx)}</p>
                    <h3 style="font-family:'Bricolage Grotesque',sans-serif;font-size:21px;font-weight:700;color:#F1F5F9;margin:0;">
                        {escape(activity.title)}
                    </h3>
                </div>
                <div style="display:flex;align-items:center;gap:8px;flex-shrink:0;">
                    {render_tier_badge(tier)}
                    {render_score_pill(score, is_critical=(tier == "Kritis"))}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        render_mini_metric_chips(
            [
                ("Deadline", activity.deadline.strftime("%d %b %Y %H:%M"), "default"),
                (
                    "Sisa Waktu",
                    format_deadline_relative(activity.deadline),
                    "red" if is_overdue else "blue",
                ),
                ("Beban Efektif", format_minutes(effective_minutes), "default"),
            ]
        )

        if activity.notes:
            render_sticky_note(activity.notes)

        act_col1, act_col2, act_col3 = st.columns(3, gap="small")
        with act_col1:
            target_completed = not bool(activity.is_completed)
            btn_label = "✓ Tandai Selesai" if target_completed else "↺ Buka Kembali"
            if st.button(btn_label, key=f"toggle_act_{activity.id}", width="stretch"):
                set_activity_completed(activity.id, target_completed)
                st.rerun()

        with act_col2:
            edit_key = f"editing_activity_{activity.id}"
            is_editing = bool(st.session_state.get(edit_key, False))
            if st.button(
                "Tutup Form Edit" if is_editing else "Edit Aktivitas",
                key=f"btn_edit_act_{activity.id}",
                width="stretch",
            ):
                st.session_state[edit_key] = not is_editing
                st.rerun()

        with act_col3:
            confirm_del_key = f"confirm_del_act_{activity.id}"
            if not st.session_state.get(confirm_del_key, False):
                if st.button("Hapus Aktivitas", key=f"btn_del_act_{activity.id}", width="stretch"):
                    st.session_state[confirm_del_key] = True
                    st.rerun()
            else:
                if st.button(
                    "Konfirmasi Hapus",
                    key=f"btn_confirm_del_act_{activity.id}",
                    type="primary",
                    width="stretch",
                ):
                    delete_activity(activity.id)
                    st.session_state[confirm_del_key] = False
                    st.session_state.pop("selected_activity_id", None)
                    st.success("Aktivitas berhasil dihapus.")
                    st.rerun()

        if st.session_state.get(f"editing_activity_{activity.id}", False):
            st.markdown('<div class="ak-perforated-divider"></div>', unsafe_allow_html=True)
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
                save_edit = st.form_submit_button("Simpan Perubahan", type="primary", width="stretch")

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
    """Merender satu node sub-task Cornell Outline beserta anak-anaknya hingga 3 level."""
    depth = node.depth
    if depth > MAX_SUBTASK_DEPTH:
        return

    subtask = node.subtask
    level_num = depth + 1

    def _render_row_content() -> None:
        row_cb, row_info, row_add, row_del = st.columns([0.52, 0.25, 0.14, 0.09], vertical_alignment="center")

        with row_cb:
            badge = render_level_badge(level_num)
            st.markdown(badge, unsafe_allow_html=True)

            label_text = f"~~{subtask.title}~~" if subtask.is_completed else f"**{subtask.title}**"
            checked = st.checkbox(
                label_text,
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
            status_color = "#4ADE80" if subtask.is_completed else "#94A3B8"
            status_text = "Selesai" if subtask.is_completed else "Belum selesai"
            st.markdown(
                f"<div style=\"font-family:'JetBrains Mono',monospace;font-size:12px;color:{status_color};line-height:1.4;\">"
                f"Est: {escape(format_minutes(subtask.estimated_minutes))}<br>{status_text}</div>",
                unsafe_allow_html=True,
            )

        with row_add:
            add_child_key = f"add_child_open_{subtask.id}"
            if depth < MAX_SUBTASK_DEPTH:
                is_open = bool(st.session_state.get(add_child_key, False))
                if st.button(
                    "✕" if is_open else "+ Anak",
                    key=f"btn_toggle_child_{subtask.id}",
                    help=f"Tambah sub-task Level {level_num + 1}",
                    width="stretch",
                ):
                    st.session_state[add_child_key] = not is_open
                    st.rerun()
            else:
                st.markdown(
                    "<span style=\"font-family:'JetBrains Mono',monospace;font-size:11px;color:#64748B;\">Max L3</span>",
                    unsafe_allow_html=True,
                )

        with row_del:
            if st.button("🗑", key=f"btn_del_subtask_{subtask.id}", help="Hapus sub-task", width="stretch"):
                delete_subtask(subtask.id)
                st.rerun()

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
                    child_submit = st.form_submit_button("Tambah", type="primary", width="stretch")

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

    if depth == 0:
        with st.container(border=True):
            _render_row_content()
            for child in node.children:
                if child.depth <= MAX_SUBTASK_DEPTH:
                    _render_subtask_node(child, activity_id=activity_id)
    else:
        indent_ratio = 0.055 if depth == 1 else 0.11
        col_indent, col_body = st.columns([indent_ratio, 1.0 - indent_ratio])
        with col_indent:
            st.markdown(
                "<div style='border-left:2px solid #263B63;height:48px;margin-left:50%;'></div>",
                unsafe_allow_html=True,
            )
        with col_body:
            _render_row_content()
        for child in node.children:
            if child.depth <= MAX_SUBTASK_DEPTH:
                _render_subtask_node(child, activity_id=activity_id)


def _render_subtask_tree_section(activity_id: int, activity_title: str) -> None:
    """Merender Cornell Outline Card untuk statistik progres, form root, dan pohon 3 tingkat."""
    with st.container(border=True):
        render_card_header(
            title=f"Pohon Sub-task Bertingkat — {activity_title}",
            subtitle="Aturan cascade 3 level (Level 1 → Level 2 → Level 3). Centang parent menandai semua anak.",
            icon="tree",
        )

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

        with st.form(f"form_add_root_subtask_{activity_id}", clear_on_submit=True):
            r_col1, r_col2, r_col3 = st.columns([3.4, 1.2, 1.4], vertical_alignment="bottom")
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
                root_submit = st.form_submit_button("Tambah Sub-task", type="primary", width="stretch")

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
    """Merender konten utama tab Tugas & Sub-task."""
    remaining_map = get_all_remaining_minutes()
    include_completed = st.checkbox("Tampilkan juga aktivitas yang sudah selesai", value=False)

    items = list_activities_with_scores(
        include_completed=include_completed,
        remaining_minutes_map=remaining_map,
    )

    col_left, col_right = st.columns([1.0, 1.45], gap="large")

    with col_left:
        _render_create_activity_section()

    with col_right:
        if not items:
            render_empty_state_card(
                title="Belum Ada Aktivitas",
                message="Tambahkan aktivitas baru melalui formulir catatan di panel sebelah kiri.",
            )
            return

        activity_ids = [it["activity"].id for it in items if it["activity"].id is not None]
        preferred_id = st.session_state.get("selected_activity_id")
        default_idx = activity_ids.index(preferred_id) if preferred_id in activity_ids else 0

        with st.container(border=True):
            selected_item = st.selectbox(
                "Aktivitas Aktif & Pohon Sub-task",
                options=items,
                index=default_idx,
                format_func=_format_activity_option,
                key="activity_selector_box",
            )

        if selected_item is not None:
            st.session_state["selected_activity_id"] = selected_item["activity"].id
            _render_activity_detail_and_actions(selected_item)
            _render_subtask_tree_section(
                activity_id=selected_item["activity"].id,
                activity_title=selected_item["activity"].title,
            )


def _init_pomodoro_state(default_minutes: int = 25) -> None:
    """Menginisialisasi state timer Pomodoro di st.session_state."""
    if "pomo_preset_minutes" not in st.session_state:
        st.session_state["pomo_preset_minutes"] = int(default_minutes)
    if "pomo_is_running" not in st.session_state:
        st.session_state["pomo_is_running"] = False
    if "pomo_started_at" not in st.session_state:
        st.session_state["pomo_started_at"] = 0.0
    if "pomo_accumulated_seconds" not in st.session_state:
        st.session_state["pomo_accumulated_seconds"] = 0


def _apply_preset_duration(minutes: int) -> None:
    """Mengatur durasi preset baru dan mereset timer ke posisi awal."""
    st.session_state["pomo_preset_minutes"] = int(minutes)
    st.session_state["pomo_is_running"] = False
    st.session_state["pomo_started_at"] = 0.0
    st.session_state["pomo_accumulated_seconds"] = 0


def _current_elapsed_seconds(now_ts: float | None = None) -> int:
    """Menghitung detik berjalan terkini berdasarkan state di session_state."""
    now_val = time_module.time() if now_ts is None else now_ts
    return calculate_elapsed_seconds(
        started_at_timestamp=float(st.session_state.get("pomo_started_at", 0.0)),
        now_timestamp=now_val,
        accumulated_seconds=int(st.session_state.get("pomo_accumulated_seconds", 0)),
        is_running=bool(st.session_state.get("pomo_is_running", False)),
    )


@st.fragment(run_every="1s")
def _pomodoro_countdown_fragment() -> None:
    """Blok Cobalt Desk Study Clock 1 detik non-blocking yang me-refresh dirinya sendiri."""
    preset_minutes = int(st.session_state.get("pomo_preset_minutes", 25))
    total_seconds = preset_minutes * 60
    elapsed = _current_elapsed_seconds()
    remaining_seconds = max(0, total_seconds - elapsed)
    is_running = bool(st.session_state.get("pomo_is_running", False))
    target_display = str(st.session_state.get("pomo_target_display", ""))

    status_label = "Sedang Berjalan" if is_running else ("Dijeda" if elapsed > 0 else "Siap Mulai")
    dot_cls = "ak-clock-dot" if is_running else "ak-clock-dot ak-clock-dot--idle"
    target_html = (
        f'<p class="ak-clock-target">Target: {escape(target_display)}</p>'
        if target_display
        else ""
    )

    clock_html = (
        f'<div class="ak-clock-hero">'
        f'<div class="ak-clock-pill"><span class="{dot_cls}" aria-hidden="true"></span>'
        f"<span>{status_label} • Target: {preset_minutes} menit</span></div>"
        f'<div class="ak-clock-digits">{format_countdown(remaining_seconds)}</div>'
        f"{target_html}"
        f"</div>"
    )
    st.markdown(clock_html, unsafe_allow_html=True)

    ratio = min(1.0, max(0.0, elapsed / total_seconds)) if total_seconds > 0 else 0.0
    st.progress(ratio)

    if is_running and remaining_seconds == 0:
        st.toast("Waktu timer telah habis! Kamu bisa klik 'Selesaikan & Catat Sesi'.", icon="⏰")


def _render_pomodoro_tab() -> None:
    """Merender panel Mode Fokus (Pomodoro) dengan Cobalt Desk Study Clock."""
    items = list_activities_with_scores(include_completed=False)
    if not items:
        items = list_activities_with_scores(include_completed=True)

    if not items:
        render_empty_state_card(
            title="Belum Ada Aktivitas untuk Mode Fokus",
            message="Tambahkan aktivitas terlebih dahulu di tab 'Tugas & Sub-task' agar sesi fokusmu dapat dicatat.",
        )
        return

    _init_pomodoro_state(default_minutes=25)

    activity_ids = [it["activity"].id for it in items if it["activity"].id is not None]
    preferred_id = st.session_state.get("selected_activity_id")
    default_idx = activity_ids.index(preferred_id) if preferred_id in activity_ids else 0

    # Config Card
    with st.container(border=True):
        col_target, col_preset = st.columns([1.35, 1.15], gap="large")

        with col_target:
            c_act, c_sub = st.columns(2, gap="small")
            with c_act:
                selected_item = st.selectbox(
                    "Pilih Aktivitas Target",
                    options=items,
                    index=default_idx,
                    format_func=_format_activity_option,
                    key="pomo_activity_selector",
                )
                selected_activity = selected_item["activity"]
                st.session_state["selected_activity_id"] = selected_activity.id

            subtasks = get_subtasks_for_activity(selected_activity.id)
            subtask_options: list[int | None] = [None] + [s.id for s in subtasks]
            subtask_map = {s.id: s for s in subtasks}

            def _fmt_subtask(sub_id: int | None) -> str:
                if sub_id is None:
                    return "— Tanpa sub-task spesifik —"
                st_obj = subtask_map.get(sub_id)
                if not st_obj:
                    return f"Sub-task #{sub_id}"
                done_tag = " [Selesai]" if st_obj.is_completed else ""
                return f"{st_obj.title} ({st_obj.estimated_minutes}m){done_tag}"

            with c_sub:
                selected_subtask_id = st.selectbox(
                    "Pilih Sub-task Target (Opsional)",
                    options=subtask_options,
                    format_func=_fmt_subtask,
                    key="pomo_subtask_selector",
                )

        with col_preset:
            st.markdown("**Preset Durasi**")
            preset_labels = list(POMODORO_PRESETS.keys())
            current_preset_mins = int(st.session_state.get("pomo_preset_minutes", 25))
            current_label = next(
                (lbl for lbl, mins in POMODORO_PRESETS.items() if mins == current_preset_mins),
                "Fokus 25 menit",
            )

            chosen_label = st.radio(
                "Pilih Durasi",
                options=preset_labels,
                index=preset_labels.index(current_label),
                horizontal=True,
                label_visibility="collapsed",
                key="pomo_preset_radio",
            )
            chosen_minutes = POMODORO_PRESETS[chosen_label]
            if chosen_minutes != current_preset_mins:
                _apply_preset_duration(chosen_minutes)
                st.rerun()

    # Sinkronisasi teks target untuk hero clock
    if selected_subtask_id is not None and selected_subtask_id in subtask_map:
        st.session_state["pomo_target_display"] = (
            f"{selected_activity.title} → {subtask_map[selected_subtask_id].title}"
        )
    else:
        st.session_state["pomo_target_display"] = selected_activity.title

    # Desk Study Clock Hero & Controls
    with st.container(border=True):
        _pomodoro_countdown_fragment()

        mark_subtask_done = False
        if selected_subtask_id is not None and not subtask_map[selected_subtask_id].is_completed:
            mark_subtask_done = st.checkbox(
                "Tandai sub-task selesai saat dicatat",
                value=False,
                key="pomo_mark_subtask_done",
            )

        b1, b2, b3, b4 = st.columns(4, gap="small")
        is_running = bool(st.session_state.get("pomo_is_running", False))

        with b1:
            if st.button("▶ Mulai", type="primary", disabled=is_running, width="stretch", key="pomo_btn_start"):
                st.session_state["pomo_is_running"] = True
                st.session_state["pomo_started_at"] = time_module.time()
                st.rerun()

        with b2:
            if st.button("⏸ Jeda", disabled=not is_running, width="stretch", key="pomo_btn_pause"):
                now_ts = time_module.time()
                st.session_state["pomo_accumulated_seconds"] = _current_elapsed_seconds(now_ts)
                st.session_state["pomo_is_running"] = False
                st.session_state["pomo_started_at"] = 0.0
                st.rerun()

        with b3:
            if st.button("↺ Reset", width="stretch", key="pomo_btn_reset"):
                st.session_state["pomo_is_running"] = False
                st.session_state["pomo_started_at"] = 0.0
                st.session_state["pomo_accumulated_seconds"] = 0
                st.rerun()

        with b4:
            if st.button("✓ Selesaikan & Catat Sesi", width="stretch", key="pomo_btn_complete"):
                elapsed_sec = _current_elapsed_seconds(time_module.time())
                preset_mins = int(st.session_state.get("pomo_preset_minutes", 25))
                if elapsed_sec >= preset_mins * 60:
                    logged_minutes = preset_mins
                else:
                    logged_minutes = max(1, round(elapsed_sec / 60)) if elapsed_sec > 0 else preset_mins

                try:
                    record_focus_session(
                        activity_id=selected_activity.id,
                        duration_minutes=int(logged_minutes),
                        subtask_id=selected_subtask_id,
                    )
                    if selected_subtask_id is not None and mark_subtask_done:
                        toggle_subtask_completion(selected_subtask_id, True)

                    st.session_state["pomo_is_running"] = False
                    st.session_state["pomo_started_at"] = 0.0
                    st.session_state["pomo_accumulated_seconds"] = 0
                    st.success(f"Sesi fokus ({logged_minutes} menit) berhasil dicatat ke riwayat!")
                    st.rerun()
                except ValueError as exc:
                    st.error(f"Gagal mencatat sesi fokus: {exc}")

    # Ringkasan sesi & tabel riwayat sesi fokus terbaru
    overall_summary = get_focus_summary()
    activity_summary = get_focus_summary(activity_id=selected_activity.id)
    sessions = get_focus_sessions_for_activity(selected_activity.id)

    today_str = datetime.now(WIB).strftime("%Y-%m-%d")
    today_utc_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    today_sessions = [
        s for s in sessions if s.completed_at.startswith(today_str) or s.completed_at.startswith(today_utc_str)
    ]
    today_minutes = sum(s.duration_minutes for s in today_sessions)

    m_col1, m_col2, m_col3 = st.columns(3, gap="medium")
    with m_col1:
        render_kpi_card(
            label="Sesi Hari Ini (Aktivitas Ini)",
            value=f"{len(today_sessions)} sesi ({today_minutes}m)",
            variant="default",
            icon="timer",
        )
    with m_col2:
        render_kpi_card(
            label="Total Aktivitas Ini",
            value=f"{activity_summary['session_count']} sesi ({format_minutes(activity_summary['total_minutes'])})",
            variant="navy",
            icon="book",
        )
    with m_col3:
        render_kpi_card(
            label="Total Semua Aktivitas",
            value=f"{overall_summary['session_count']} sesi ({format_minutes(overall_summary['total_minutes'])})",
            variant="sky",
            icon="spark",
        )

    st.write("")
    with st.container(border=True):
        render_card_header(
            title=f"Riwayat Sesi Fokus Terbaru — {selected_activity.title}",
            icon="timer",
            right_badge=f"{len(sessions)} sesi",
        )
        if not sessions:
            st.caption("Belum ada sesi fokus yang tercatat untuk aktivitas ini.")
        else:
            rows_data = []
            for sess in sessions[:15]:
                sub_label = (
                    subtask_map[sess.subtask_id].title
                    if (sess.subtask_id is not None and sess.subtask_id in subtask_map)
                    else ("—" if sess.subtask_id is None else f"Sub-task #{sess.subtask_id}")
                )
                rows_data.append(
                    {
                        "ID": f"#{sess.id:02d}" if sess.id is not None else "—",
                        "Sub-task": sub_label,
                        "Durasi": f"{sess.duration_minutes} menit",
                        "Waktu Selesai": sess.completed_at,
                    }
                )
            st.dataframe(rows_data, width="stretch", hide_index=True)


def render_tasks_page() -> None:
    """Entry point halaman Tugas (Aktivitas & Sub-task; Mode Fokus Pomodoro)."""
    render_page_header(
        title="Manajemen Tugas & Fokus",
        subtitle="Kelola aktivitas, pecah menjadi sub-task bertingkat hingga 3 level, dan jalankan sesi fokus Pomodoro.",
    )

    tab_tasks, tab_pomodoro = st.tabs(["Tugas & Sub-task", "Mode Fokus (Pomodoro)"])

    with tab_tasks:
        _render_tasks_and_subtasks_tab()

    with tab_pomodoro:
        _render_pomodoro_tab()
