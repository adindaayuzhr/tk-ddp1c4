"""Halaman 4: Ekspor Kalender (.ics) ke Google Calendar / Apple Calendar."""

from __future__ import annotations

from datetime import datetime, timedelta

import streamlit as st

from services.activity_service import list_activities_with_scores
from services.ics_service import export_activities_to_ics
from services.subtask_service import (
    get_all_remaining_minutes,
    get_subtasks_for_activity,
)
from ui.styles import (
    render_card_header,
    render_empty_state_card,
    render_page_header,
)


def render_export_page() -> None:
    """Entry point halaman Ekspor Kalender (.ics)."""
    render_page_header(
        title="Ekspor Kalender",
        subtitle="Ekspor aktivitas ke Google Calendar atau Apple Calendar.",
    )

    remaining_map = get_all_remaining_minutes()

    items = list_activities_with_scores(
        include_completed=False,
        remaining_minutes_map=remaining_map,
    )

    items = [item for item in items if item["activity"].deadline >= datetime.now()]

    if not items:
        render_empty_state_card(
            title="Belum Ada Aktivitas Mendatang",
            message=(
                "Tambahkan aktivitas baru di halaman 'Tugas & Fokus' atau muat data contoh "
                "dari sidebar agar dapat diekspor ke file .ics."
            ),
        )
        return

    # Layer 2: Kartu Pilihan Mode Ekspor
    with st.container(border=True):
        render_card_header(
            title="Mode Ekspor",
            subtitle="Pilih seluruh aktivitas aktif mendatang atau tentukan aktivitas tertentu.",
            icon="calendar",
        )

        mode = st.radio(
            "Mode ekspor",
            ["Semua Aktivitas Aktif", "Pilih Aktivitas Tertentu"],
            horizontal=True,
            label_visibility="collapsed",
        )

        selected_items = items

        if mode == "Pilih Aktivitas Tertentu":
            st.markdown('<div class="ak-perforated-divider"></div>', unsafe_allow_html=True)
            activity_names = {item["activity"].id: item["activity"].title for item in items}

            selected_ids = st.multiselect(
                "Pilih aktivitas",
                options=list(activity_names.keys()),
                format_func=lambda x: activity_names[x],
            )

            selected_items = [item for item in items if item["activity"].id in selected_ids]

    if not selected_items:
        st.warning("Pilih minimal satu aktivitas.")
        return

    export_items = []
    preview = []

    for item in selected_items:
        activity = item["activity"]

        export_item = item.copy()
        export_item["subtasks"] = get_subtasks_for_activity(activity.id)
        export_items.append(export_item)

        minutes = item["effective_minutes"]

        if activity.activity_type == "meeting":
            start = activity.deadline
            end = start + timedelta(minutes=max(1, activity.estimated_minutes))
        else:
            end = activity.deadline
            start = end - timedelta(minutes=max(1, minutes))

        preview.append(
            {
                "Aktivitas": activity.title,
                "Prioritas": item["tier"],
                "Skor": round(float(item["score"]), 1),
                "Waktu Mulai": start.strftime("%d/%m/%Y %H:%M"),
                "Waktu Selesai": end.strftime("%d/%m/%Y %H:%M"),
            }
        )

    # Layer 3: Perforated Schedule Pass — Pratinjau Kalender
    with st.container(border=True):
        render_card_header(
            title="Pratinjau Kalender",
            right_badge=f"Total aktivitas: {len(export_items)}",
            icon="spark",
        )

        st.dataframe(preview, width="stretch", hide_index=True)

        st.markdown('<div class="ak-perforated-divider"></div>', unsafe_allow_html=True)

        try:
            ics_data = export_activities_to_ics(export_items)
            col_spec, col_dl = st.columns([2.6, 1.4], vertical_alignment="center")
            with col_spec:
                st.markdown(
                    "<p style=\"font-family:'JetBrains Mono',monospace;font-size:12px;color:#94A3B8;margin:0;\">"
                    "antiketeteran_jadwal.ics • RFC 5545 • Termasuk VALARM (60 menit sebelum)"
                    "</p>",
                    unsafe_allow_html=True,
                )
            with col_dl:
                st.download_button(
                    label="⬇ Unduh Kalender (.ics)",
                    data=ics_data,
                    file_name="antiketeteran_jadwal.ics",
                    mime="text/calendar",
                    type="primary",
                    width="stretch",
                )
        except ValueError as error:
            st.error(str(error))

    # Layer 4: Blue Sticky Note Card — Cara Import ke Google Calendar
    st.markdown(
        """
        <div class="ak-guide-card">
            <h3 style="font-family:'Bricolage Grotesque',sans-serif;font-size:19px;font-weight:700;color:#F1F5F9;margin:0;">
                Cara Import ke Google Calendar
            </h3>
            <div class="ak-guide-steps">
                <div class="ak-guide-step">
                    <span class="ak-step-num">1</span>
                    <p style="font-size:13.5px;color:#F1F5F9;margin:0;line-height:1.45;">
                        Buka Google Calendar, lalu masuk ke Settings.
                    </p>
                </div>
                <div class="ak-guide-step">
                    <span class="ak-step-num">2</span>
                    <p style="font-size:13.5px;color:#F1F5F9;margin:0;line-height:1.45;">
                        Pilih Import &amp; Export dan pilih file .ics.
                    </p>
                </div>
                <div class="ak-guide-step">
                    <span class="ak-step-num">3</span>
                    <p style="font-size:13.5px;color:#F1F5F9;margin:0;line-height:1.45;">
                        Pilih kalender tujuan, kemudian klik Import.
                    </p>
                </div>
            </div>
            <a class="ak-gcal-link" href="https://calendar.google.com/" target="_blank" rel="noopener noreferrer">
                <span>Buka Google Calendar</span>
                <span>↗</span>
            </a>
        </div>
        """,
        unsafe_allow_html=True,
    )
