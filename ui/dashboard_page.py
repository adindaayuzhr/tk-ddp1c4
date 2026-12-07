"""Halaman 1: Dashboard prioritas aktivitas dan visualisasi beban mingguan."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from html import escape
from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st

from services.activity_service import (
    list_activities_with_scores,
    set_activity_completed,
)
from services.pomodoro_service import get_focus_summary
from services.subtask_service import (
    get_activity_subtask_stats,
    get_all_remaining_minutes,
)
from ui.styles import (
    ACTIVITY_TYPE_LABELS,
    format_deadline_relative,
    format_minutes,
    render_tier_badge,
)

WEEKDAY_NAMES_ID: tuple[str, ...] = (
    "Sen",
    "Sel",
    "Rab",
    "Kam",
    "Jum",
    "Sab",
    "Min",
)
MONTH_NAMES_ID: tuple[str, ...] = (
    "",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "Mei",
    "Jun",
    "Jul",
    "Agu",
    "Sep",
    "Okt",
    "Nov",
    "Des",
)
ACTIVITY_TYPE_COLORS: dict[str, str] = {
    "Tugas Kuliah": "#2563EB",
    "Kuis / Ujian": "#DC2626",
    "Praktikum Lab": "#EA580C",
    "Rapat": "#16A34A",
}


def _format_short_date_id(target_date: date) -> str:
    """Memformat tanggal menjadi label singkat bahasa Indonesia, mis. 'Sen, 7 Des'."""
    weekday = WEEKDAY_NAMES_ID[target_date.weekday()]
    month = MONTH_NAMES_ID[target_date.month]
    return f"{weekday}, {target_date.day} {month}"


def _format_deadline_display(deadline: datetime) -> str:
    """Memformat deadline lengkap untuk tampilan kartu aktivitas."""
    return f"{_format_short_date_id(deadline.date())} • {deadline.strftime('%H:%M')} WIB"


def _calculate_weekly_workload(
    active_items: list[dict[str, Any]],
    today: date,
) -> tuple[int, int]:
    """Menghitung total menit beban 7 hari ke depan dan jumlah aktivitas terlambat sebelum hari ini."""
    end_date = today + timedelta(days=6)
    weekly_minutes = 0
    overdue_before_today = 0

    for item in active_items:
        deadline_date = item["activity"].deadline.date()
        if today <= deadline_date <= end_date:
            weekly_minutes += int(item["effective_minutes"])
        elif deadline_date < today:
            overdue_before_today += 1

    return weekly_minutes, overdue_before_today


def _filter_activities(
    active_items: list[dict[str, Any]],
    selected_type: str,
    search_query: str,
) -> list[dict[str, Any]]:
    """Menyaring daftar aktivitas aktif berdasarkan jenis dan kata kunci pencarian."""
    keyword = search_query.strip().lower()
    filtered: list[dict[str, Any]] = []

    for item in active_items:
        activity = item["activity"]
        if selected_type != "all" and activity.activity_type != selected_type:
            continue
        if keyword:
            haystack = f"{activity.title} {activity.course_or_context}".lower()
            if keyword not in haystack:
                continue
        filtered.append(item)

    return filtered


def _render_kpi_cards(
    active_items: list[dict[str, Any]],
    weekly_minutes: int,
    focus_summary: dict[str, Any],
) -> None:
    """Menampilkan baris 4 kartu metrik KPI utama di bagian atas Dashboard."""
    active_count = len(active_items)
    critical_count = sum(1 for item in active_items if item["tier"] == "Kritis")
    weekly_hours = round(weekly_minutes / 60.0, 1)

    # Kompatibel dengan key 'session_count' (pomodoro_service) maupun 'total_sessions'
    focus_sessions = int(
        focus_summary.get("total_sessions", focus_summary.get("session_count", 0))
    )
    focus_minutes = int(focus_summary.get("total_minutes", 0))

    col_active, col_critical, col_load, col_focus = st.columns(4)
    col_active.metric("Aktivitas Aktif", active_count)
    col_critical.metric("Kritis / Mendesak", critical_count)
    col_load.metric("Sisa Beban 7 Hari", f"{weekly_hours:.1f} jam")
    col_focus.metric(
        "Sesi Fokus Selesai",
        f"{focus_sessions} sesi",
        help=f"Total waktu fokus tercatat: {format_minutes(focus_minutes)}",
    )


def _render_priority_queue(
    active_items: list[dict[str, Any]],
    now: datetime,
) -> None:
    """Menampilkan daftar 'Kerjakan Ini Dulu' lengkap dengan filter, progres sub-task, dan tombol cepat."""
    st.subheader("Kerjakan Ini Dulu")
    st.caption(
        "Diurutkan otomatis dari skor urgensi tertinggi berdasarkan jenis aktivitas, "
        "kedekatan deadline, sisa beban kerja, dan tingkat kesulitan."
    )

    if not active_items:
        st.success("Semua aktivitas saat ini sudah selesai. Kerja bagus!")
        return

    type_options = ["all", *ACTIVITY_TYPE_LABELS.keys()]
    col_filter, col_search = st.columns([1, 2])
    with col_filter:
        selected_type = st.selectbox(
            "Filter Jenis Aktivitas",
            options=type_options,
            format_func=lambda key: (
                "Semua Jenis" if key == "all" else ACTIVITY_TYPE_LABELS.get(key, key)
            ),
            key="dashboard_type_filter",
        )
    with col_search:
        search_query = st.text_input(
            "Cari Judul atau Mata Kuliah",
            placeholder="Contoh: DDP 1, Kuis, Rapat...",
            key="dashboard_search_query",
        )

    filtered_items = _filter_activities(active_items, selected_type, search_query)
    list_placeholder = st.empty()
    if not filtered_items:
        list_placeholder.info(
            "Tidak ada aktivitas aktif yang cocok dengan filter atau pencarian saat ini."
        )
        return

    with list_placeholder.container():
        for item in filtered_items:
            activity = item["activity"]
            score = float(item["score"])
            tier = str(item["tier"])
            effective_minutes = int(item["effective_minutes"])

            type_label = ACTIVITY_TYPE_LABELS.get(activity.activity_type, activity.activity_type)
            course_text = f" • {activity.course_or_context}" if activity.course_or_context else ""
            deadline_rel = format_deadline_relative(activity.deadline, now=now)
            deadline_str = _format_deadline_display(activity.deadline)

            card_key = f"dashboard_card_{activity.id}" if activity.id is not None else None
            with st.container(border=True, key=card_key):
                col_info, col_action = st.columns([3.5, 1.5], vertical_alignment="center")

                with col_info:
                    badge_html = render_tier_badge(tier)
                    header_meta = escape(f"Skor {score:.1f}/100 • {type_label}{course_text}")
                    st.markdown(
                        f"{badge_html} &nbsp; <span style='font-size: 0.9rem; color: #6B7280;'>"
                        f"{header_meta}</span>",
                        unsafe_allow_html=True,
                    )
                    st.markdown(f"**{activity.title}**")
                    st.caption(
                        f"Deadline: {deadline_str} ({deadline_rel}) | "
                        f"Sisa beban: {format_minutes(effective_minutes)} | "
                        f"Kesulitan: {activity.difficulty}/5"
                    )

                    # Slot konsisten agar widget progress bar bersih saat filter/pencarian berubah
                    progress_slot = st.empty()
                    subtask_stats = (
                        get_activity_subtask_stats(activity.id)
                        if activity.id is not None
                        else {"has_subtasks": False}
                    )
                    if subtask_stats["has_subtasks"]:
                        progress_ratio = min(1.0, max(0.0, subtask_stats["progress_pct"] / 100.0))
                        progress_text = (
                            f"Progres sub-task: {subtask_stats['progress_pct']:.0f}% "
                            f"({format_minutes(subtask_stats['completed_minutes'])} / "
                            f"{format_minutes(subtask_stats['total_minutes'])})"
                        )
                        progress_slot.progress(progress_ratio, text=progress_text)
                    else:
                        progress_slot.empty()

                with col_action:
                    if activity.id is not None and st.button(
                        "Tandai Selesai",
                        key=f"dashboard_complete_{activity.id}",
                        width="stretch",
                    ):
                        set_activity_completed(activity.id, True)
                        st.rerun()


def _render_workload_charts(
    active_items: list[dict[str, Any]],
    today: date,
    overdue_before_today: int,
) -> None:
    """Menampilkan 2 grafik Plotly ringan: beban 7 hari mendatang dan distribusi per jenis."""
    st.subheader("Visualisasi Beban Mingguan")

    col_bar, col_donut = st.columns(2)

    # Grafik 1: Bar Chart beban jam kerja 7 hari mendatang per tanggal deadline
    with col_bar:
        upcoming_dates = [today + timedelta(days=offset) for offset in range(7)]
        minutes_by_date: dict[date, int] = {day: 0 for day in upcoming_dates}

        for item in active_items:
            deadline_date = item["activity"].deadline.date()
            if deadline_date in minutes_by_date:
                minutes_by_date[deadline_date] += int(item["effective_minutes"])

        df_weekly = pd.DataFrame(
            {
                "Tanggal": [_format_short_date_id(day) for day in upcoming_dates],
                "Sisa Beban (Jam)": [
                    round(minutes_by_date[day] / 60.0, 2) for day in upcoming_dates
                ],
            }
        )

        fig_weekly = px.bar(
            df_weekly,
            x="Tanggal",
            y="Sisa Beban (Jam)",
            title="Beban Kerja 7 Hari Mendatang",
            text_auto=".1f",
            color_discrete_sequence=["#2563EB"],
        )
        fig_weekly.update_traces(textposition="outside", cliponaxis=False)
        fig_weekly.update_layout(
            xaxis_title="",
            yaxis_title="Jam",
            margin={"t": 50, "b": 20, "l": 20, "r": 20},
            height=340,
        )
        st.plotly_chart(fig_weekly)

        if overdue_before_today > 0:
            st.caption(
                f"Catatan: {overdue_before_today} aktivitas terlambat sebelum hari ini "
                "tidak masuk grafik 7 hari mendatang."
            )

    # Grafik 2: Donut Chart distribusi beban jam per jenis aktivitas
    with col_donut:
        minutes_by_type: dict[str, int] = {}
        for item in active_items:
            activity_type = item["activity"].activity_type
            label = ACTIVITY_TYPE_LABELS.get(activity_type, activity_type)
            minutes_by_type[label] = minutes_by_type.get(label, 0) + int(item["effective_minutes"])

        chart_rows = [
            {"Jenis Aktivitas": label, "Sisa Beban (Jam)": round(minutes / 60.0, 2)}
            for label, minutes in minutes_by_type.items()
            if minutes > 0
        ]

        if not chart_rows:
            st.info("Belum ada sisa beban jam kerja aktif untuk ditampilkan pada grafik distribusi.")
        else:
            df_types = pd.DataFrame(chart_rows)
            fig_types = px.pie(
                df_types,
                names="Jenis Aktivitas",
                values="Sisa Beban (Jam)",
                hole=0.45,
                title="Distribusi Beban per Jenis Aktivitas",
                color="Jenis Aktivitas",
                color_discrete_map=ACTIVITY_TYPE_COLORS,
            )
            fig_types.update_traces(textposition="inside", textinfo="percent+label")
            fig_types.update_layout(
                legend_title_text="Jenis",
                margin={"t": 50, "b": 20, "l": 20, "r": 20},
                height=340,
            )
            st.plotly_chart(fig_types)


def render_dashboard_page() -> None:
    """Entry point halaman Dashboard AntiKeteteran."""
    st.title("Dashboard Prioritas & Beban Kerja")
    st.caption("Pantau aktivitas paling mendesak dan sebaran beban belajar minggu ini.")

    now = datetime.now()
    today = now.date()

    # Ambil sisa menit dari pohon sub-task agar skor urgensi selalu sinkron
    remaining_map = get_all_remaining_minutes()
    all_items = list_activities_with_scores(
        include_completed=True,
        remaining_minutes_map=remaining_map,
        now=now,
    )

    # Empty state ramah apabila database masih kosong sama sekali
    if not all_items:
        st.info(
            "Belum ada data aktivitas di database. Klik tombol **Muat Data Contoh** "
            "di sidebar kiri untuk mencoba fitur dengan data mahasiswa realistis, "
            "atau tambahkan aktivitas baru di halaman **Tugas & Fokus**."
        )
        return

    active_items = [item for item in all_items if not item["activity"].is_completed]
    weekly_minutes, overdue_before_today = _calculate_weekly_workload(active_items, today)
    focus_summary = get_focus_summary()

    _render_kpi_cards(active_items, weekly_minutes, focus_summary)
    st.divider()
    _render_priority_queue(active_items, now)
    st.divider()
    _render_workload_charts(active_items, today, overdue_before_today)
