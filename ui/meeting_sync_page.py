import streamlit as st

from datetime import datetime, date, time, timedelta

from services.scheduler_service import (
    add_team_member,
    list_team_members,
    delete_team_member,
    add_busy_slot,
    list_busy_slots,
    delete_busy_slot,
    find_common_free_slots
)

from services.ics_service import parse_ics_busy_slots

from services.activity_service import create_activity


def render_team_members():

    st.subheader("Kelola Anggota Tim")

    with st.form("add_member_form"):

        name = st.text_input("Nama anggota")

        role = st.text_input(
            "Peran anggota (opsional)"
        )

        submitted = st.form_submit_button(
            "Tambah Anggota"
        )

        if submitted:

            try:
                add_team_member(name, role)

                st.success(
                    f"Anggota {name} berhasil ditambahkan."
                )

            except ValueError as error:
                st.error(str(error))

    members = list_team_members()

    if not members:
        st.info("Belum ada anggota tim.")
        return

    st.write("Daftar Anggota Tim")

    for member in members:

        col1, col2, col3 = st.columns([2, 2, 1])

        col1.write(member.name)
        col2.write(member.role or "-")

        if col3.button(
            "Hapus",
            key=f"delete_member_{member.id}"
        ):
            delete_team_member(member.id)
            st.rerun()


def render_meeting_sync_page():

    st.title("Sinkronisasi Rapat")

    st.caption(
        "Temukan jadwal kosong bersama anggota tim."
    )

    render_team_members()

    st.divider()

    tab_manual, tab_import = st.tabs([
        "Input Manual",
        "Import Kalender (.ics)"
    ])

    with tab_manual:
        render_busy_slots()

    with tab_import:
        render_import_ics()

    st.divider()

    render_free_slots()


def render_busy_slots():

    st.subheader("Kelola Jadwal Sibuk")

    members = list_team_members()

    if not members:
        st.info("Tambahkan anggota tim terlebih dahulu.")
        return

    member_names = {
        member.id: member.name
        for member in members
    }

    with st.form("add_busy_slot_form"):

        member_id = st.selectbox(
            "Pilih anggota",
            options=list(member_names.keys()),
            format_func=lambda x: member_names[x]
        )

        title = st.text_input("Nama kegiatan")

        selected_date = st.date_input(
            "Tanggal kegiatan",
            value=date.today()
        )

        col1, col2 = st.columns(2)

        start_time = col1.time_input(
            "Jam mulai",
            value=time(8, 0)
        )

        end_time = col2.time_input(
            "Jam selesai",
            value=time(10, 0)
        )

        submitted = st.form_submit_button(
            "Tambah Jadwal Sibuk"
        )

        if submitted:

            try:

                start = datetime.combine(
                    selected_date, start_time
                )

                end = datetime.combine(
                    selected_date, end_time
                )

                add_busy_slot(
                    member_id,
                    title,
                    start,
                    end
                )

                st.success(
                    "Jadwal sibuk berhasil ditambahkan."
                )

            except ValueError as error:
                st.error(str(error))

    st.write("Daftar Jadwal Sibuk")

    slots = list_busy_slots()

    if not slots:
        st.info("Belum ada jadwal sibuk.")
        return

    for slot in slots:

        col1, col2, col3 = st.columns([2, 3, 1])

        col1.write(
            member_names.get(slot.member_id, "-")
        )

        col2.write(
            f"{slot.title} | "
            f"{slot.start_time:%d/%m/%Y %H:%M} - "
            f"{slot.end_time:%d/%m/%Y %H:%M}"
        )

        if col3.button(
            "Hapus",
            key=f"delete_slot_{slot.id}"
        ):

            delete_busy_slot(slot.id)
            st.rerun()

def render_import_ics():

    members = list_team_members()

    if not members:
        st.info("Tambahkan anggota tim terlebih dahulu.")
        return

    member_names = {
        member.id: member.name
        for member in members
    }

    member_id = st.selectbox(
        "Pilih anggota tujuan",
        options=list(member_names.keys()),
        format_func=lambda x: member_names[x],
        key="ics_member"
    )

    col1, col2 = st.columns(2)

    start_date = col1.date_input(
        "Tanggal awal import",
        value=date.today(),
        key="ics_start"
    )

    end_date = col2.date_input(
        "Tanggal akhir import",
        value=date.today() + timedelta(days=7),
        key="ics_end"
    )

    uploaded_file = st.file_uploader(
        "Upload file kalender (.ics)",
        type=["ics"]
    )

    if uploaded_file is not None:

        try:

            slots = parse_ics_busy_slots(
                uploaded_file.getvalue(),
                start_date,
                end_date
            )

            if not slots:
                st.info(
                    "Tidak ada jadwal dalam rentang tanggal tersebut."
                )
                return

            st.write("Pratinjau Jadwal")

            st.dataframe([
                {
                    "Kegiatan": slot["title"],
                    "Mulai": slot["start_time"],
                    "Selesai": slot["end_time"]
                }
                for slot in slots
            ])

            if st.button("Simpan Jadwal Import"):

                existing = {
                    (
                        slot.title,
                        slot.start_time,
                        slot.end_time
                    )
                    for slot in list_busy_slots([member_id])
                }

                count = 0

                for slot in slots:

                    identity = (
                        slot["title"],
                        slot["start_time"],
                        slot["end_time"]
                    )

                    if identity not in existing:

                        add_busy_slot(
                            member_id,
                            slot["title"],
                            slot["start_time"],
                            slot["end_time"],
                            source="ics_import"
                        )

                        existing.add(identity)
                        count += 1

                st.success(
                    f"{count} jadwal baru berhasil diimport."
                )

        except ValueError as error:
            st.error(str(error))

def render_free_slots():

    st.subheader("Cari Slot Kosong Bersama")

    if "meeting_success" in st.session_state:

        st.success(
            st.session_state.pop("meeting_success")
        )

    members = list_team_members()

    if not members:
        st.info("Tambahkan anggota tim terlebih dahulu.")
        return

    member_names = {
        member.id: member.name
        for member in members
    }

    selected_members = st.multiselect(
        "Pilih anggota rapat",
        options=list(member_names.keys()),
        default=list(member_names.keys()),
        format_func=lambda x: member_names[x]
    )

    col1, col2 = st.columns(2)

    start_date = col1.date_input(
        "Tanggal awal pencarian",
        value=date.today(),
        key="search_start"
    )

    end_date = col2.date_input(
        "Tanggal akhir pencarian",
        value=date.today() + timedelta(days=7),
        key="search_end"
    )

    col3, col4 = st.columns(2)

    work_start = col3.time_input(
        "Jam operasional mulai",
        value=time(8, 0)
    )

    work_end = col4.time_input(
        "Jam operasional selesai",
        value=time(21, 0)
    )

    min_duration = st.selectbox(
        "Durasi minimum rapat (menit)",
        options=[30, 60, 90, 120],
        index=1
    )

    if st.button("Cari Slot Kosong", type="primary"):

        try:

            slots = find_common_free_slots(
                selected_members,
                start_date,
                end_date,
                work_start,
                work_end,
                min_duration
            )

            st.session_state["meeting_free_slots"] = slots

            st.session_state["meeting_selected_members"] = (
                selected_members
            )

        except ValueError as error:

            st.session_state.pop("meeting_free_slots", None)

            st.error(str(error))

    if "meeting_free_slots" in st.session_state:

        slots = st.session_state["meeting_free_slots"]

        if not slots:
            st.warning("Tidak ditemukan slot kosong bersama.")
            return

        st.success(
            f"Ditemukan {len(slots)} slot kosong bersama."
        )

        st.caption(
            "Cari ulang jika jadwal atau pilihan anggota berubah."
        )

        current_day = None

        for slot in slots:

            if slot.start_time.date() != current_day:

                current_day = slot.start_time.date()

                st.markdown(
                    f"### {current_day:%d/%m/%Y}"
                )

            with st.container(border=True):

                st.write(
                    f"**{slot.start_time:%H:%M} - "
                    f"{slot.end_time:%H:%M} WIB**"
                )

                st.caption(
                    f"Durasi: {slot.duration_minutes} menit"
                )

                if (
                    selected_members
                    == st.session_state[
                        "meeting_selected_members"
                    ]
                ):

                    render_schedule_meeting(
                        slot,
                        selected_members
                    )

def render_schedule_meeting(slot, member_ids):

    slot_key = slot.start_time.strftime("%Y%m%d%H%M")

    with st.form(f"meeting_form_{slot_key}"):

        title = st.text_input(
            "Judul rapat",
            key=f"meeting_title_{slot_key}"
        )

        duration = st.number_input(
            "Durasi rapat (menit)",
            min_value=1,
            max_value=slot.duration_minutes,
            value=min(60, slot.duration_minutes),
            step=1,
            key=f"meeting_duration_{slot_key}"
        )

        submitted = st.form_submit_button(
            "Jadwalkan Rapat di Slot Ini"
        )

        if submitted:

            try:

                if not title.strip():
                    raise ValueError(
                        "Judul rapat tidak boleh kosong."
                    )

                start = slot.start_time

                end = start + timedelta(
                    minutes=int(duration)
                )

                members = list_team_members()

                existing_ids = {
                    member.id for member in members
                }

                if not set(member_ids).issubset(existing_ids):
                    raise ValueError(
                        "Daftar anggota berubah. Cari ulang slot."
                    )

                for busy in list_busy_slots(member_ids):

                    if (
                        busy.start_time < end
                        and busy.end_time > start
                    ):
                        raise ValueError(
                            "Jadwal sudah tidak kosong. "
                            "Silakan cari ulang."
                        )

                create_activity(
                    title=title.strip(),
                    course_or_context="Rapat Kelompok",
                    activity_type="meeting",
                    deadline=start,
                    estimated_minutes=int(duration),
                    difficulty=3,
                    notes="Dibuat melalui Sinkronisasi Rapat"
                )

                for member_id in member_ids:

                    add_busy_slot(
                        member_id,
                        title.strip(),
                        start,
                        end
                    )

                st.session_state.pop(
                    "meeting_free_slots", None
                )

                st.session_state["meeting_success"] = (
                    f"Rapat {title} berhasil dijadwalkan."
                )

                st.rerun()

            except ValueError as error:
                st.error(str(error))