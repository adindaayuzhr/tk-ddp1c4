import streamlit as st

from datetime import datetime, timedelta

from services.activity_service import (
    list_activities_with_scores
)

from services.subtask_service import (
    get_all_remaining_minutes,
    get_subtasks_for_activity
)

from services.ics_service import (
    export_activities_to_ics
)


def render_export_page():

    st.title("Ekspor Kalender")

    st.caption(
        "Ekspor aktivitas ke Google Calendar "
        "atau Apple Calendar."
    )

    remaining_map = get_all_remaining_minutes()

    items = list_activities_with_scores(
        include_completed=False,
        remaining_minutes_map=remaining_map
    )

    items = [
        item for item in items
        if item["activity"].deadline >= datetime.now()
    ]

    if not items:

        st.info(
            "Belum ada aktivitas mendatang "
            "yang dapat diekspor."
        )

        return

    mode = st.radio(
        "Mode ekspor",
        [
            "Semua Aktivitas Aktif",
            "Pilih Aktivitas Tertentu"
        ]
    )

    selected_items = items

    if mode == "Pilih Aktivitas Tertentu":

        activity_names = {
            item["activity"].id: item["activity"].title
            for item in items
        }

        selected_ids = st.multiselect(
            "Pilih aktivitas",
            options=list(activity_names.keys()),
            format_func=lambda x: activity_names[x]
        )

        selected_items = [
            item for item in items
            if item["activity"].id in selected_ids
        ]

    if not selected_items:

        st.warning(
            "Pilih minimal satu aktivitas."
        )

        return

    export_items = []

    preview = []

    for item in selected_items:

        activity = item["activity"]

        export_item = item.copy()

        export_item["subtasks"] = (
            get_subtasks_for_activity(activity.id)
        )

        export_items.append(export_item)

        minutes = item["effective_minutes"]

        if activity.activity_type == "meeting":

            start = activity.deadline

            end = start + timedelta(
                minutes=max(
                    1, activity.estimated_minutes
                )
            )

        else:

            end = activity.deadline

            start = end - timedelta(
                minutes=max(1, minutes)
            )

        preview.append({
            "Aktivitas": activity.title,
            "Prioritas": item["tier"],
            "Skor": item["score"],
            "Waktu Mulai": start.strftime(
                "%d/%m/%Y %H:%M"
            ),
            "Waktu Selesai": end.strftime(
                "%d/%m/%Y %H:%M"
            )
        })

    st.divider()

    st.subheader("Pratinjau Kalender")

    st.write(
        f"Total aktivitas: {len(export_items)}"
    )

    st.dataframe(
        preview,
        hide_index=True
    )

    try:

        ics_data = export_activities_to_ics(
            export_items
        )

        st.download_button(
            label="Unduh Kalender (.ics)",
            data=ics_data,
            file_name="antiketeteran_jadwal.ics",
            mime="text/calendar",
            type="primary"
        )

    except ValueError as error:

        st.error(str(error))

    st.divider()

    st.subheader("Cara Import ke Google Calendar")

    st.markdown("""
    1. Buka Google Calendar, lalu masuk ke Settings.
    2. Pilih Import & Export dan pilih file .ics.
    3. Pilih kalender tujuan, kemudian klik Import.
    """)

    st.markdown(
        "[Buka Google Calendar]"
        "(https://calendar.google.com/)"
    )