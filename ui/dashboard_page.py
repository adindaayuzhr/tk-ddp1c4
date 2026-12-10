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
    MONTH_NAMES_ID,
    PLOTLY_ACTIVITY_COLORS,
    WEEKDAY_NAMES_ID,
    format_deadline_relative,
    format_minutes,
    format_short_date_id,
    render_deadline_pill,
    render_difficulty_dots,
    render_empty_state_card,
    render_kpi_card,
    render_page_header,
    render_score_pill,
    render_section_header,
    render_tier_badge,
    style_plotly_figure,
)

ACTIVITY_TYPE_COLORS: dict[str, str] = PLOTLY_ACTIVITY_COLORS


def _format_short_date_id(target_date: date) -> str:
    """Memformat tanggal menjadi label singkat bahasa Indonesia, mis. 'Sen, 7 Des'."""
    return format_short_date_id(target_date)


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
    """Menampilkan baris 4 Index-Tab KPI Card di bagian atas Dashboard."""
    active_count = len(active_items)
    critical_count = sum(1 for item in active_items if item["tier"] == "Kritis")
    weekly_hours = round(weekly_minutes / 60.0, 1)

    focus_sessions = int(
        focus_summary.get("total_sessions", focus_summary.get("session_count", 0))
    )
    focus_minutes = int(focus_summary.get("total_minutes", 0))

    col_active, col_critical, col_load, col_focus = st.columns(4, gap="medium")
    with col_active:
        render_kpi_card(
            label="Aktivitas Aktif",
            value=str(active_count),
            variant="default",
            icon="book",
        )
    with col_critical:
        render_kpi_card(
            label="Kritis / Mendesak",
            value=str(critical_count),
            subtitle="Skor ≥ 75 atau terlambat",
            variant="critical",
            icon="flame",
        )
    with col_load:
        render_kpi_card(
            label="Sisa Beban 7 Hari",
            value=f"{weekly_hours:.1f} jam",
            variant="navy",
            icon="hourglass",
        )
    with col_focus:
        render_kpi_card(
            label="Sesi Fokus Selesai",
            value=f"{focus_sessions} sesi",
            subtitle=f"Total waktu fokus tercatat: {format_minutes(focus_minutes)}",
            variant="sky",
            icon="timer",
        )


def _render_priority_queue(
    active_items: list[dict[str, Any]],
    now: datetime,
) -> None:
    """Menampilkan daftar 'Kerjakan Ini Dulu' lengkap dengan filter, progres sub-task, dan tombol cepat."""
    render_section_header(
        "Kerjakan Ini Dulu",
        "Diurutkan otomatis dari skor urgensi tertinggi berdasarkan jenis aktivitas, "
        "kedekatan deadline, sisa beban kerja, dan tingkat kesulitan.",
    )

    if not active_items:
        st.success("Semua aktivitas saat ini sudah selesai. Kerja bagus!")
        return

    type_options = ["all", *ACTIVITY_TYPE_LABELS.keys()]
    with st.container(border=True):
        col_filter, col_search = st.columns([1, 2], gap="medium")
        with col_filter:
            selected_type = st.selectbox(
                "Filter Jenis Aktivitas",
                options=type_options,
                format_func=lambda key: (
                    "Semua Jenis" if key == "all" else ACTIVITY_TYPE_LABELS.get(key, key)
                ),
                key="dashboard_type_filter",
                label_visibility="collapsed",
            )
        with col_search:
            search_query = st.text_input(
                "Cari Judul atau Mata Kuliah",
                placeholder="Cari judul atau mata kuliah... Contoh: DDP 1, Kuis, Rapat",
                key="dashboard_search_query",
                label_visibility="collapsed",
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
            is_overdue = bool(item.get("is_overdue", False))
            effective_minutes = int(item["effective_minutes"])

            type_label = ACTIVITY_TYPE_LABELS.get(activity.activity_type, activity.activity_type)
            course_text = f" • {activity.course_or_context}" if activity.course_or_context else ""
            deadline_rel = format_deadline_relative(activity.deadline, now=now)
            deadline_str = _format_deadline_display(activity.deadline)

            tier_slug = tier.lower()
            card_key = (
                f"dashboard_card_{tier_slug}_{activity.id}"
                if activity.id is not None
                else None
            )

            with st.container(border=True, key=card_key):
                col_info, col_action = st.columns([3.8, 1.2], vertical_alignment="center")

                with col_info:
                    badge_html = render_tier_badge(tier)
                    score_html = render_score_pill(score, is_critical=(tier == "Kritis"))
                    type_meta = escape(f"{type_label}{course_text}")
                    deadline_pill = render_deadline_pill(deadline_rel, is_overdue=is_overdue)
                    diff_dots = render_difficulty_dots(activity.difficulty, tier=tier)

                    st.markdown(
                        f"""
                        <div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;">
                            {badge_html}
                            {score_html}
                            <span style="font-size:13px;color:#94A3B8;">{type_meta}</span>
                        </div>
                        <div class="ak-task-title">{escape(activity.title)}</div>
                        <div class="ak-task-meta">
                            <span class="ak-task-meta-item">Deadline: {escape(deadline_str)}</span>
                            {deadline_pill}
                            <span class="ak-task-meta-item">Sisa beban: <b style="color:#F1F5F9;font-family:'JetBrains Mono',monospace;">{escape(format_minutes(effective_minutes))}</b></span>
                            <span class="ak-task-meta-item">Kesulitan: {diff_dots}</span>
                        </div>
                        """,
                        unsafe_allow_html=True,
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
                        "✓ Tandai Selesai",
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
    """Menampilkan 2 grafik Plotly bertema Midnight Study Desk: beban 7 hari dan distribusi jenis."""
    render_section_header("Visualisasi Beban Mingguan")

    col_bar, col_donut = st.columns(2, gap="large")

    # Grafik 1: Bar Chart beban jam kerja 7 hari mendatang per tanggal deadline
    with col_bar:
        with st.container(border=True):
            st.markdown(
                """
                <div style="margin-bottom:4px;">
                    <p style="font-family:'Bricolage Grotesque',sans-serif;font-size:16.5px;font-weight:600;color:#F1F5F9;margin:0;">
                        Beban Kerja 7 Hari Mendatang
                    </p>
                    <p style="font-size:13px;color:#94A3B8;margin:2px 0 0 0;">
                        Estimasi jam belajar terjadwal per hari (WIB)
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )

            upcoming_dates = [today + timedelta(days=offset) for offset in range(7)]
            minutes_by_date: dict[date, int] = {day: 0 for day in upcoming_dates}

            for item in active_items:
                deadline_date = item["activity"].deadline.date()
                if deadline_date in minutes_by_date:
                    minutes_by_date[deadline_date] += int(item["effective_minutes"])

            hours_list = [round(minutes_by_date[day] / 60.0, 2) for day in upcoming_dates]
            max_hours = max(hours_list) if hours_list else 0.0
            bar_colors = [
                "#60A5FA" if (h == max_hours and h > 0) else "#3B82F6"
                for h in hours_list
            ]

            df_weekly = pd.DataFrame(
                {
                    "Tanggal": [_format_short_date_id(day) for day in upcoming_dates],
                    "Sisa Beban (Jam)": hours_list,
                }
            )

            fig_weekly = px.bar(
                df_weekly,
                x="Tanggal",
                y="Sisa Beban (Jam)",
                text=[f"{h:.1f}j" if h > 0 else "0j" for h in hours_list],
            )
            fig_weekly.update_traces(
                marker_color=bar_colors,
                marker_line_width=0,
                marker_cornerradius=6,
                textposition="outside",
                textfont={"family": "JetBrains Mono, monospace", "size": 11, "color": "#93C5FD"},
                cliponaxis=False,
            )
            style_plotly_figure(fig_weekly, height=300)
            fig_weekly.update_layout(
                xaxis_title="",
                yaxis_title="",
                showlegend=False,
                margin={"t": 28, "b": 12, "l": 12, "r": 12},
                xaxis={
                    "showgrid": False,
                    "linecolor": "#263B63",
                    "tickfont": {"family": "DM Sans, sans-serif", "color": "#94A3B8", "size": 11.5},
                },
                yaxis={
                    "showgrid": True,
                    "gridcolor": "#1E2D4A",
                    "griddash": "dash",
                    "zerolinecolor": "#263B63",
                    "ticksuffix": "j",
                    "tickfont": {"family": "JetBrains Mono, monospace", "color": "#94A3B8", "size": 11},
                },
            )
            st.plotly_chart(fig_weekly, width="stretch", config={"displayModeBar": False})

            if overdue_before_today > 0:
                st.markdown(
                    f"""
                    <div style="display:flex;align-items:center;gap:8px;padding-top:10px;border-top:1px solid #1E2D4A;">
                        <span style="width:8px;height:8px;border-radius:9999px;background:#EF4444;flex-shrink:0;"></span>
                        <span style="font-size:12.5px;color:#94A3B8;">
                            Catatan: {overdue_before_today} aktivitas terlambat sebelum hari ini tidak masuk grafik 7 hari mendatang.
                        </span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    # Grafik 2: Donut Chart distribusi beban jam per jenis aktivitas
    with col_donut:
        with st.container(border=True):
            st.markdown(
                """
                <div style="margin-bottom:4px;">
                    <p style="font-family:'Bricolage Grotesque',sans-serif;font-size:16.5px;font-weight:600;color:#F1F5F9;margin:0;">
                        Distribusi Beban per Jenis Aktivitas
                    </p>
                    <p style="font-size:13px;color:#94A3B8;margin:2px 0 0 0;">
                        Proporsi total jam aktif berdasarkan kategori
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )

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
                total_active_hours = sum(row["Sisa Beban (Jam)"] for row in chart_rows)

                fig_types = px.pie(
                    df_types,
                    names="Jenis Aktivitas",
                    values="Sisa Beban (Jam)",
                    hole=0.62,
                    color="Jenis Aktivitas",
                    color_discrete_map=ACTIVITY_TYPE_COLORS,
                )
                fig_types.update_traces(
                    textposition="inside",
                    textinfo="percent",
                    textfont={"family": "JetBrains Mono, monospace", "size": 11.5, "color": "#0B1120"},
                    marker={"line": {"color": "#111A2E", "width": 2}},
                    hovertemplate="<b>%{label}</b><br>%{value:.1f} jam (%{percent})<extra></extra>",
                )
                style_plotly_figure(fig_types, height=300)
                fig_types.update_layout(
                    legend={
                        "orientation": "v",
                        "yanchor": "middle",
                        "y": 0.5,
                        "xanchor": "left",
                        "x": 1.02,
                        "font": {"family": "DM Sans, sans-serif", "color": "#F1F5F9", "size": 12.5},
                        "title": {"text": ""},
                    },
                    annotations=[
                        {
                            "text": (
                                f"<b style='font-size:18px;color:#F1F5F9;'>{total_active_hours:.1f}j</b>"
                                f"<br><span style='font-size:11px;color:#94A3B8;'>Total Aktif</span>"
                            ),
                            "x": 0.5,
                            "y": 0.5,
                            "font": {"family": "JetBrains Mono, monospace", "color": "#F1F5F9"},
                            "showarrow": False,
                        }
                    ],
                    margin={"t": 20, "b": 12, "l": 12, "r": 12},
                )
                st.plotly_chart(fig_types, width="stretch", config={"displayModeBar": False})

                st.markdown(
                    """
                    <div style="padding-top:10px;border-top:1px solid #1E2D4A;">
                        <span style="font-size:12.5px;color:#94A3B8;">
                            Distribusi dihitung dari sisa beban efektif seluruh aktivitas aktif.
                        </span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


def render_dashboard_page() -> None:
    """Entry point halaman Dashboard AntiKeteteran."""
    now = datetime.now()
    today = now.date()

    render_page_header(
        title="Dashboard Prioritas & Beban Kerja",
        subtitle="Pantau aktivitas paling mendesak dan sebaran beban belajar minggu ini.",
        handwritten_note="Selesaikan yang merah dulu ya!",
        now=now,
    )

    # Ambil sisa menit dari pohon sub-task agar skor urgensi selalu sinkron
    remaining_map = get_all_remaining_minutes()
    all_items = list_activities_with_scores(
        include_completed=True,
        remaining_minutes_map=remaining_map,
        now=now,
    )

    # Empty state ramah apabila database masih kosong sama sekali
    if not all_items:
        render_empty_state_card(
            title="Belum Ada Aktivitas di Meja Belajarmu",
            message=(
                "Klik tombol 'Muat Data Contoh' di sidebar kiri untuk mencoba fitur dengan "
                "data mahasiswa realistis, atau tambahkan aktivitas baru di halaman 'Tugas & Fokus'."
            ),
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
