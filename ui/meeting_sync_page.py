"""Halaman 3: Sinkronisasi Rapat & Pencari Slot Kosong Bersama Tim."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from html import escape

import streamlit as st

from services.activity_service import create_activity
from services.ics_service import parse_ics_busy_slots
from services.scheduler_service import (
    add_busy_slot,
    add_team_member,
    delete_busy_slot,
    delete_team_member,
    find_common_free_slots,
    list_busy_slots,
    list_team_members,
)
from ui.styles import (
    render_card_header,
    render_date_pill,
    render_page_header,
    render_slot_slip_header,
)


def render_team_members() -> None:
    """Merender panel Notebook Sheet untuk mengelola anggota tim."""
    with st.container(border=True):
        render_card_header("Kelola Anggota Tim", icon="users")

        with st.form("add_member_form", clear_on_submit=True):
            c_name, c_role = st.columns(2, gap="small")
            with c_name:
                name = st.text_input("Nama anggota", placeholder="Contoh: Owen")
            with c_role:
                role = st.text_input("Peran anggota (opsional)", placeholder="Backend & Dashboard")

            submitted = st.form_submit_button("Tambah Anggota", type="primary", width="stretch")

            if submitted:
                try:
                    add_team_member(name, role)
                    st.success(f"Anggota {name} berhasil ditambahkan.")
                except ValueError as error:
                    st.error(str(error))

        members = list_team_members()

        st.markdown('<div class="ak-perforated-divider"></div>', unsafe_allow_html=True)
        st.markdown(
            "<p style=\"font-size:11px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:#94A3B8;margin:0 0 8px 0;\">"
            "Daftar Anggota Tim</p>",
            unsafe_allow_html=True,
        )

        if not members:
            st.info("Belum ada anggota tim.")
            return

        for member in members:
            initial = escape(member.name.strip()[:1].upper() or "?")
            role_display = escape(member.role or "Anggota Tim")
            col_info, col_del = st.columns([3.5, 1.1], vertical_alignment="center")
            with col_info:
                st.markdown(
                    f"""
                    <div class="ak-member-row" style="background:#17233E;border:1px solid rgba(38,59,99,0.65);border-radius:10px;padding:8px 12px;">
                        <span class="ak-avatar-chip">{initial}</span>
                        <div>
                            <div style="font-family:'Bricolage Grotesque',sans-serif;font-size:14.5px;font-weight:600;color:#F1F5F9;line-height:1.2;">
                                {escape(member.name)}
                            </div>
                            <div style="font-size:12.5px;color:#94A3B8;">{role_display}</div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with col_del:
                if st.button("Hapus", key=f"delete_member_{member.id}", width="stretch"):
                    delete_team_member(member.id)
                    st.rerun()


def render_busy_slots() -> None:
    """Merender sub-tab Input Manual jadwal sibuk anggota tim."""
    members = list_team_members()

    if not members:
        st.info("Tambahkan anggota tim terlebih dahulu.")
        return

    member_names = {member.id: member.name for member in members}

    with st.form("add_busy_slot_form", clear_on_submit=True):
        c_mem, c_title = st.columns([1.2, 2], gap="small")
        with c_mem:
            member_id = st.selectbox(
                "Pilih anggota",
                options=list(member_names.keys()),
                format_func=lambda x: member_names[x],
            )
        with c_title:
            title = st.text_input("Nama kegiatan", placeholder="Contoh: Kuliah DDP 1")

        c_date, c_start, c_end = st.columns([1.4, 1, 1], gap="small")
        with c_date:
            selected_date = st.date_input("Tanggal kegiatan", value=date.today())
        with c_start:
            start_time = st.time_input("Jam mulai", value=time(8, 0))
        with c_end:
            end_time = st.time_input("Jam selesai", value=time(10, 0))

        submitted = st.form_submit_button("Tambah Jadwal Sibuk", width="stretch")

        if submitted:
            try:
                start = datetime.combine(selected_date, start_time)
                end = datetime.combine(selected_date, end_time)
                add_busy_slot(member_id, title, start, end)
                st.success("Jadwal sibuk berhasil ditambahkan.")
            except ValueError as error:
                st.error(str(error))

    st.markdown('<div class="ak-perforated-divider"></div>', unsafe_allow_html=True)
    st.markdown(
        "<p style=\"font-size:11px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:#94A3B8;margin:0 0 8px 0;\">"
        "Daftar Jadwal Sibuk</p>",
        unsafe_allow_html=True,
    )

    slots = list_busy_slots()

    if not slots:
        st.info("Belum ada jadwal sibuk.")
        return

    for slot in slots:
        m_name = escape(member_names.get(slot.member_id, "-"))
        time_label = f"{slot.start_time:%d/%m/%Y %H:%M} - {slot.end_time:%H:%M}"
        col_info, col_del = st.columns([4.2, 1.0], vertical_alignment="center")
        with col_info:
            st.markdown(
                f"""
                <div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;background:#17233E;border:1px solid rgba(38,59,99,0.65);border-radius:10px;padding:8px 12px;">
                    <span class="ak-member-pill">{m_name}</span>
                    <span style="font-size:13.5px;color:#F1F5F9;font-weight:500;">{escape(slot.title)}</span>
                    <span style="font-family:'JetBrains Mono',monospace;font-size:12px;color:#94A3B8;margin-left:auto;">{escape(time_label)}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with col_del:
            if st.button("Hapus", key=f"delete_slot_{slot.id}", width="stretch"):
                delete_busy_slot(slot.id)
                st.rerun()


def render_import_ics() -> None:
    """Merender sub-tab Import Kalender (.ics) ke jadwal sibuk anggota tim."""
    members = list_team_members()

    if not members:
        st.info("Tambahkan anggota tim terlebih dahulu.")
        return

    member_names = {member.id: member.name for member in members}

    col_m, col_s, col_e = st.columns(3, gap="small")
    with col_m:
        member_id = st.selectbox(
            "Pilih anggota tujuan",
            options=list(member_names.keys()),
            format_func=lambda x: member_names[x],
            key="ics_member",
        )
    with col_s:
        start_date = st.date_input("Tanggal awal import", value=date.today(), key="ics_start")
    with col_e:
        end_date = st.date_input(
            "Tanggal akhir import",
            value=date.today() + timedelta(days=7),
            key="ics_end",
        )

    uploaded_file = st.file_uploader("Upload file kalender (.ics)", type=["ics"])

    if uploaded_file is not None:
        try:
            slots = parse_ics_busy_slots(uploaded_file.getvalue(), start_date, end_date)

            if not slots:
                st.info("Tidak ada jadwal dalam rentang tanggal tersebut.")
                return

            st.markdown("**Pratinjau Jadwal Import**")
            st.dataframe(
                [
                    {
                        "Kegiatan": slot["title"],
                        "Mulai": slot["start_time"],
                        "Selesai": slot["end_time"],
                    }
                    for slot in slots
                ],
                width="stretch",
                hide_index=True,
            )

            if st.button("Simpan Jadwal Import", type="primary", width="stretch"):
                existing = {
                    (slot.title, slot.start_time, slot.end_time)
                    for slot in list_busy_slots([member_id])
                }

                count = 0
                for slot in slots:
                    identity = (slot["title"], slot["start_time"], slot["end_time"])
                    if identity not in existing:
                        add_busy_slot(
                            member_id,
                            slot["title"],
                            slot["start_time"],
                            slot["end_time"],
                            source="ics_import",
                        )
                        existing.add(identity)
                        count += 1

                st.success(f"{count} jadwal baru berhasil diimport.")

        except ValueError as error:
            st.error(str(error))


def render_schedule_meeting(slot, member_ids: list[int]) -> None:
    """Merender form penjadwalan rapat di dalam Perforated Schedule Slip."""
    slot_key = slot.start_time.strftime("%Y%m%d%H%M")

    with st.form(f"meeting_form_{slot_key}"):
        c_title, c_dur = st.columns([2.2, 1.0], gap="small")
        with c_title:
            title = st.text_input(
                "Judul rapat",
                placeholder="Mis. Sinkronisasi Final C4",
                key=f"meeting_title_{slot_key}",
            )
        with c_dur:
            duration = st.number_input(
                "Durasi (menit)",
                min_value=1,
                max_value=slot.duration_minutes,
                value=min(60, slot.duration_minutes),
                step=1,
                key=f"meeting_duration_{slot_key}",
            )

        submitted = st.form_submit_button(
            "Jadwalkan Rapat di Slot Ini",
            type="primary",
            width="stretch",
        )

        if submitted:
            try:
                if not title.strip():
                    raise ValueError("Judul rapat tidak boleh kosong.")

                start = slot.start_time
                end = start + timedelta(minutes=int(duration))

                members = list_team_members()
                existing_ids = {member.id for member in members}

                if not set(member_ids).issubset(existing_ids):
                    raise ValueError("Daftar anggota berubah. Cari ulang slot.")

                for busy in list_busy_slots(member_ids):
                    if busy.start_time < end and busy.end_time > start:
                        raise ValueError("Jadwal sudah tidak kosong. Silakan cari ulang.")

                create_activity(
                    title=title.strip(),
                    course_or_context="Rapat Kelompok",
                    activity_type="meeting",
                    deadline=start,
                    estimated_minutes=int(duration),
                    difficulty=3,
                    notes="Dibuat melalui Sinkronisasi Rapat",
                )

                for member_id in member_ids:
                    add_busy_slot(member_id, title.strip(), start, end)

                st.session_state.pop("meeting_free_slots", None)
                st.session_state["meeting_success"] = f"Rapat {title} berhasil dijadwalkan."
                st.rerun()

            except ValueError as error:
                st.error(str(error))


def render_free_slots() -> None:
    """Merender kartu filter pencarian dan hasil Perforated Schedule Slips."""
    if "meeting_success" in st.session_state:
        st.success(st.session_state.pop("meeting_success"))

    members = list_team_members()
    if not members:
        st.info("Tambahkan anggota tim terlebih dahulu untuk mencari slot kosong bersama.")
        return

    member_names = {member.id: member.name for member in members}

    with st.container(border=True):
        render_card_header(
            title="Cari Slot Kosong Bersama",
            subtitle="Pilih peserta rapat dan rentang jam operasional untuk menemukan irisan waktu kosong.",
            icon="spark",
        )

        selected_members = st.multiselect(
            "Pilih anggota rapat",
            options=list(member_names.keys()),
            default=list(member_names.keys()),
            format_func=lambda x: member_names[x],
        )

        c1, c2, c3, c4, c5 = st.columns([1.15, 1.15, 1.0, 1.0, 1.0], gap="small")
        with c1:
            start_date = st.date_input("Tanggal awal", value=date.today(), key="search_start")
        with c2:
            end_date = st.date_input(
                "Tanggal akhir",
                value=date.today() + timedelta(days=7),
                key="search_end",
            )
        with c3:
            work_start = st.time_input("Jam operasional mulai", value=time(8, 0))
        with c4:
            work_end = st.time_input("Jam operasional selesai", value=time(21, 0))
        with c5:
            min_duration = st.selectbox(
                "Durasi minimum (menit)",
                options=[30, 60, 90, 120],
                index=1,
            )

        if st.button("Cari Slot Kosong", type="primary", width="stretch"):
            try:
                slots = find_common_free_slots(
                    selected_members,
                    start_date,
                    end_date,
                    work_start,
                    work_end,
                    min_duration,
                )
                st.session_state["meeting_free_slots"] = slots
                st.session_state["meeting_selected_members"] = selected_members
            except ValueError as error:
                st.session_state.pop("meeting_free_slots", None)
                st.error(str(error))

    if "meeting_free_slots" in st.session_state:
        slots = st.session_state["meeting_free_slots"]

        if not slots:
            st.warning("Tidak ditemukan slot kosong bersama.")
            return

        st.markdown(
            f"""
            <div style="background:#0B2918;border:1px solid #166534;border-radius:12px;padding:12px 18px;margin:14px 0 10px 0;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;">
                <span style="font-family:'Bricolage Grotesque',sans-serif;font-size:16px;font-weight:600;color:#4ADE80;">
                    ✓ Ditemukan {len(slots)} slot kosong bersama.
                </span>
                <span style="font-size:12.5px;color:#86EFAC;">
                    Cari ulang jika jadwal atau pilihan anggota berubah.
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Kelompokkan slot berdasarkan tanggal agar bisa ditampilkan dalam grid 2 kolom per tanggal
        slots_by_day: dict[date, list] = {}
        for slot in slots:
            day = slot.start_time.date()
            slots_by_day.setdefault(day, []).append(slot)

        can_schedule = selected_members == st.session_state["meeting_selected_members"]

        for day, day_slots in slots_by_day.items():
            render_date_pill(f"{day:%d/%m/%Y}")
            for idx in range(0, len(day_slots), 2):
                pair = day_slots[idx : idx + 2]
                cols = st.columns(2, gap="medium")
                for col, slot in zip(cols, pair):
                    with col:
                        with st.container(border=True):
                            render_slot_slip_header(
                                f"{slot.start_time:%H:%M} - {slot.end_time:%H:%M} WIB",
                                slot.duration_minutes,
                            )
                            if can_schedule:
                                render_schedule_meeting(slot, selected_members)


def render_meeting_sync_page() -> None:
    """Entry point halaman Sinkronisasi Rapat."""
    render_page_header(
        title="Sinkronisasi Rapat",
        subtitle="Temukan jadwal kosong bersama anggota tim.",
        handwritten_note="Nggak perlu debat jadwal di grup chat lagi!",
    )

    col_team, col_busy = st.columns([5, 7], gap="large")

    with col_team:
        render_team_members()

    with col_busy:
        with st.container(border=True):
            render_card_header("Kelola Jadwal Sibuk", icon="calendar")
            tab_manual, tab_import = st.tabs(["Input Manual", "Import Kalender (.ics)"])

            with tab_manual:
                render_busy_slots()

            with tab_import:
                render_import_ics()

    st.divider()
    render_free_slots()
