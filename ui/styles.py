"""Design system 'Blue-Ink Study Notebook (Midnight Study Desk)' dan helper UI AntiKeteteran."""

from __future__ import annotations

from datetime import date, datetime
from html import escape
from pathlib import Path
from typing import Any

import streamlit as st

STYLES_CSS_PATH = Path(__file__).resolve().parent.parent / "assets" / "styles.css"

ACTIVITY_TYPE_LABELS: dict[str, str] = {
    "assignment": "Tugas Kuliah",
    "quiz_exam": "Kuis / Ujian",
    "lab": "Praktikum Lab",
    "meeting": "Rapat",
}

TIER_COLORS: dict[str, str] = {
    "Kritis": "#DC2626",
    "Tinggi": "#FBBF24",
    "Sedang": "#3B82F6",
    "Rendah": "#4ADE80",
}

COLORS: dict[str, str] = {
    "paper_canvas": "#0B1120",
    "sheet_white": "#111A2E",
    "note_tint": "#17233E",
    "sky_wash_start": "#13203B",
    "sky_wash_end": "#1A2B50",
    "rule_blue": "#263B63",
    "border_paper": "#1E2D4A",
    "ink_primary": "#F1F5F9",
    "ink_secondary": "#94A3B8",
    "ink_blue": "#93C5FD",
    "cobalt_500": "#3B82F6",
    "cobalt_deep": "#60A5FA",
    "primary_container": "#1E3A8A",
    "on_primary_container": "#DBEAFE",
    "spine_deep": "#0D1F4B",
    "spine_mid": "#153173",
    "spine_light": "#1E449E",
    "red_pen": "#EF4444",
    "crimson_start": "#B91C1C",
    "crimson_end": "#DC2626",
    "red_wash_start": "#2B1218",
    "red_wash_end": "#3A161F",
    "red_border": "#7F1D1D",
    "red_text_dark": "#FCA5A5",
    "amber_pen": "#FBBF24",
    "amber_wash": "#291D0B",
    "sage_pen": "#4ADE80",
    "sage_wash": "#0B2918",
    "sage_border": "#166534",
}

PLOTLY_ACTIVITY_COLORS: dict[str, str] = {
    "Tugas Kuliah": "#3B82F6",
    "Kuis / Ujian": "#EF4444",
    "Praktikum Lab": "#FBBF24",
    "Rapat": "#4ADE80",
}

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

_SVG_ICONS: dict[str, str] = {
    "book": (
        '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/>'
        '<path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/></svg>'
    ),
    "flame": (
        '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 '
        '.5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/></svg>'
    ),
    "hourglass": (
        '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M5 22h14"/><path d="M5 2h14"/>'
        '<path d="M17 22v-4.172a2 2 0 0 0-.586-1.414L12 12l-4.414 4.414A2 2 0 0 0 7 17.828V22"/>'
        '<path d="M7 2v4.172a2 2 0 0 0 .586 1.414L12 12l4.414-4.414A2 2 0 0 0 17 6.172V2"/></svg>'
    ),
    "timer": (
        '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<line x1="10" y1="2" x2="14" y2="2"/><line x1="12" y1="14" x2="15" y2="11"/>'
        '<circle cx="12" cy="14" r="8"/></svg>'
    ),
    "clock": (
        '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>'
    ),
    "calendar": (
        '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="4" width="18" height="18" rx="2" ry="2"/>'
        '<line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/>'
        '<line x1="3" y1="10" x2="21" y2="10"/></svg>'
    ),
    "edit": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/></svg>'
    ),
    "users": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/>'
        '<circle cx="9" cy="7" r="4"/>'
        '<path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>'
    ),
    "tree": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="3" width="6" height="6" rx="1"/>'
        '<rect x="15" y="9" width="6" height="6" rx="1"/>'
        '<rect x="15" y="17" width="6" height="6" rx="1"/>'
        '<path d="M6 9v11h9"/><path d="M6 12h9"/></svg>'
    ),
    "spark": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M8 2v4"/><path d="M16 2v4"/><rect width="18" height="18" x="3" y="4" rx="2"/>'
        '<path d="M3 10h18"/><path d="m9 16 2 2 4-4"/></svg>'
    ),
}


def format_minutes(minutes: int) -> str:
    """Mengubah durasi dalam menit menjadi teks ringkas, mis. 90 -> '1j 30m'."""
    total_minutes = max(0, int(minutes))
    hours, mins = divmod(total_minutes, 60)

    if hours > 0 and mins > 0:
        return f"{hours}j {mins}m"
    if hours > 0:
        return f"{hours}j"
    return f"{mins}m"


def format_short_date_id(target_date: date) -> str:
    """Memformat tanggal menjadi label singkat bahasa Indonesia, mis. 'Kam, 10 Des'."""
    weekday = WEEKDAY_NAMES_ID[target_date.weekday()]
    month = MONTH_NAMES_ID[target_date.month]
    return f"{weekday}, {target_date.day} {month}"


def format_wib_stamp(now: datetime | None = None) -> str:
    """Memformat tanggal hari ini ke stempel WIB, mis. 'Kam, 10 Des 2026 • WIB'."""
    ref = datetime.now() if now is None else now
    weekday = WEEKDAY_NAMES_ID[ref.weekday()]
    month = MONTH_NAMES_ID[ref.month]
    return f"{weekday}, {ref.day} {month} {ref.year} • WIB"


def format_deadline_relative(
    deadline: datetime,
    now: datetime | None = None,
) -> str:
    """Mengubah selisih deadline terhadap waktu sekarang menjadi teks relatif WIB."""
    reference = datetime.now() if now is None else now
    diff_seconds = int((deadline - reference).total_seconds())

    is_overdue = diff_seconds < 0
    abs_seconds = abs(diff_seconds)

    if abs_seconds < 60:
        return "Baru saja lewat" if is_overdue else "Kurang dari 1 menit lagi"

    abs_minutes = abs_seconds // 60
    if abs_minutes < 60:
        unit = f"{abs_minutes} menit"
    else:
        abs_hours = abs_minutes // 60
        if abs_hours < 24:
            unit = f"{abs_hours} jam"
        else:
            abs_days = abs_hours // 24
            unit = f"{abs_days} hari"

    if is_overdue:
        return f"Terlambat {unit}"
    return f"{unit} lagi"


def render_tier_badge(tier: str) -> str:
    """Menghasilkan HTML badge prioritas bergaya Blue-Ink Study Notebook."""
    safe_label = escape(str(tier))
    if tier == "Kritis":
        style = (
            "background: linear-gradient(135deg, #B91C1C 0%, #DC2626 100%); "
            "color: #FFFFFF; border: 1px solid #EF4444;"
        )
    elif tier == "Tinggi":
        style = (
            "background-color: #291D0B; color: #FBBF24; "
            "border: 1px solid rgba(251, 191, 36, 0.35);"
        )
    elif tier == "Sedang":
        style = (
            "background-color: #17233E; color: #93C5FD; "
            "border: 1px solid #263B63;"
        )
    elif tier == "Rendah":
        style = (
            "background-color: #0B2918; color: #4ADE80; "
            "border: 1px solid #166534;"
        )
    else:
        bg_color = TIER_COLORS.get(tier, "#475569")
        style = f"background-color: {bg_color}; color: #FFFFFF; border: 1px solid {bg_color};"

    return (
        f'<span style="{style} padding: 2px 11px; border-radius: 9999px; '
        f"font-family: 'DM Sans', sans-serif; font-size: 11px; font-weight: 700; "
        f'letter-spacing: 0.06em; text-transform: uppercase; display: inline-flex; '
        f'align-items: center; line-height: 1.4;">{safe_label}</span>'
    )


def render_score_pill(score: float, is_critical: bool = False) -> str:
    """Menghasilkan badge skor urgensi monospace (mis. 'Skor 94.5/100')."""
    if is_critical:
        bg, fg, border = "#2B1218", "#FCA5A5", "#7F1D1D"
    else:
        bg, fg, border = "#1E3A8A", "#DBEAFE", "#263B63"
    return (
        f'<span style="background-color: {bg}; color: {fg}; border: 1px solid {border}; '
        f"padding: 2px 10px; border-radius: 9999px; font-family: 'JetBrains Mono', monospace; "
        f'font-size: 12px; font-weight: 600; font-variant-numeric: tabular-nums; '
        f'display: inline-flex; align-items: center; line-height: 1.4;">'
        f"Skor {score:.1f}/100</span>"
    )


def render_deadline_pill(label: str, is_overdue: bool = False) -> str:
    """Menghasilkan pill waktu relatif deadline (merah untuk terlambat, biru lembut untuk normal)."""
    safe_label = escape(label)
    if is_overdue:
        bg, fg, border = "#2B1218", "#FCA5A5", "#7F1D1D"
    else:
        bg, fg, border = "#17233E", "#93C5FD", "#263B63"
    return (
        f'<span style="background-color: {bg}; color: {fg}; border: 1px solid {border}; '
        f"padding: 1px 9px; border-radius: 9999px; font-family: 'JetBrains Mono', monospace; "
        f'font-size: 11.5px; font-weight: 600; font-variant-numeric: tabular-nums; '
        f'display: inline-flex; align-items: center; line-height: 1.4;">{safe_label}</span>'
    )


def render_difficulty_dots(difficulty: int, tier: str = "Sedang") -> str:
    """Menghasilkan indikator 5 titik kesulitan sesuai warna tier."""
    level = max(0, min(5, int(difficulty)))
    fill_color = {
        "Kritis": "#EF4444",
        "Tinggi": "#FBBF24",
        "Sedang": "#3B82F6",
        "Rendah": "#4ADE80",
    }.get(tier, "#3B82F6")

    dots = []
    for idx in range(5):
        color = fill_color if idx < level else "#1E2D4A"
        dots.append(
            f'<span style="display:inline-block;width:7px;height:7px;border-radius:9999px;'
            f'background:{color};margin-right:2px;"></span>'
        )
    return (
        f'<span style="display:inline-flex;align-items:center;gap:4px;">'
        f'<span style="display:inline-flex;align-items:center;">{"".join(dots)}</span>'
        f'<span style="font-family:\'JetBrains Mono\',monospace;font-size:12px;">{level}/5</span>'
        f"</span>"
    )


def render_level_badge(level_num: int) -> str:
    """Menghasilkan pill level Cornell Outline (L1 / L2 / L3)."""
    if level_num == 1:
        style = "background:#3B82F6;color:#0B1120;border:1px solid #60A5FA;"
    elif level_num == 2:
        style = "background:#1E3A8A;color:#DBEAFE;border:1px solid #263B63;"
    else:
        style = "background:#0B1120;color:#94A3B8;border:1px solid #1E2D4A;"
    return (
        f'<span style="{style} padding: 1px 8px; border-radius: 9999px; '
        f"font-family: 'JetBrains Mono', monospace; font-size: 11px; font-weight: 700; "
        f'display: inline-block; letter-spacing: 0.04em;">L{int(level_num)}</span>'
    )


def inject_global_css() -> None:
    """Membaca assets/styles.css dan menginjeksikannya melalui st.html agar tidak diparse Markdown."""
    css = STYLES_CSS_PATH.read_text(encoding="utf-8")
    st.html(f"<style>{css}</style>")


def _render_html_block(markup: str) -> None:
    """Merender blok HTML tanpa baris kosong atau indentasi agar tidak pecah oleh parser Markdown."""
    compact = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(compact, unsafe_allow_html=True)


def render_page_header(
    title: str,
    subtitle: str,
    handwritten_note: str | None = None,
    now: datetime | None = None,
) -> None:
    """Merender header halaman bergaya Blue-Ink Study Notebook dengan stempel WIB."""
    safe_title = escape(title)
    safe_subtitle = escape(subtitle)
    wib_label = escape(format_wib_stamp(now))
    note_html = (
        f'<p class="ak-handwritten">{escape(handwritten_note)}</p>'
        if handwritten_note
        else ""
    )

    _render_html_block(
        f"""
        <div class="ak-page-header">
            <div>
                <h1 class="ak-page-title">{safe_title}</h1>
                <p class="ak-page-subtitle">{safe_subtitle}</p>
            </div>
            <div class="ak-header-right">
                <div class="ak-wib-pill">
                    {_SVG_ICONS["clock"]}
                    <span>{wib_label}</span>
                </div>
                {note_html}
            </div>
        </div>
        """
    )


def render_kpi_card(
    label: str,
    value: str,
    subtitle: str = "",
    variant: str = "default",
    icon: str = "book",
) -> None:
    """Merender Index-Tab KPI Card dengan strip aksen 4px, nilai JetBrains Mono, dan ikon."""
    card_cls = "ak-kpi-card"
    strip_cls = "ak-kpi-strip"
    val_cls = "ak-kpi-value"
    icon_cls = "ak-kpi-icon"

    if variant == "critical":
        card_cls += " ak-kpi-card--critical"
        strip_cls += " ak-kpi-strip--critical"
        val_cls += " ak-kpi-value--critical"
        icon_cls += " ak-kpi-icon--critical"
    elif variant == "navy":
        strip_cls += " ak-kpi-strip--navy"
        val_cls += " ak-kpi-value--blue"
    elif variant == "sky":
        card_cls += " ak-kpi-card--sky"
        strip_cls += " ak-kpi-strip--sky"
        val_cls += " ak-kpi-value--cobalt"
        icon_cls += " ak-kpi-icon--sky"

    sub_html = f'<p class="ak-kpi-sub">{escape(subtitle)}</p>' if subtitle else ""
    icon_svg = _SVG_ICONS.get(icon, _SVG_ICONS["book"])

    _render_html_block(
        f"""
        <div class="{card_cls}">
            <div class="{strip_cls}"></div>
            <div class="ak-kpi-body">
                <div>
                    <p class="ak-kpi-label">{escape(label)}</p>
                    <p class="{val_cls}">{escape(value)}</p>
                    {sub_html}
                </div>
                <div class="{icon_cls}">{icon_svg}</div>
            </div>
        </div>
        """
    )


def render_section_header(title: str, subtitle: str = "") -> None:
    """Merender judul seksi dengan tipografi Bricolage Grotesque."""
    sub_html = f'<p class="ak-section-sub">{escape(subtitle)}</p>' if subtitle else ""
    _render_html_block(
        f"""
        <div class="ak-section-header">
            <h2 class="ak-section-title">{escape(title)}</h2>
            {sub_html}
        </div>
        """
    )


def render_card_header(
    title: str,
    subtitle: str = "",
    icon: str | None = None,
    right_badge: str = "",
) -> None:
    """Merender header sky-wash dengan garis putus-putus di bagian atas kartu notebook."""
    icon_html = _SVG_ICONS.get(icon, "") if icon else ""
    sub_html = f'<p class="ak-card-header-sub">{escape(subtitle)}</p>' if subtitle else ""
    badge_html = (
        f'<span style="background:#1E3A8A;color:#DBEAFE;border:1px solid #263B63;'
        f"padding:3px 11px;border-radius:9999px;font-family:'JetBrains Mono',monospace;"
        f'font-size:12px;font-weight:600;white-space:nowrap;">{escape(right_badge)}</span>'
        if right_badge
        else ""
    )

    _render_html_block(
        f"""
        <div class="ak-card-header">
            <div class="ak-card-header-left">
                {icon_html}
                <div>
                    <p class="ak-card-header-title">{escape(title)}</p>
                    {sub_html}
                </div>
            </div>
            {badge_html}
        </div>
        """
    )


def render_mini_metric_chips(chips: list[tuple[str, str, str]]) -> None:
    """Merender 3 chip metrik kecil (label, value, tone: 'default'|'blue'|'red')."""
    items_html = []
    for label, value, tone in chips:
        val_cls = "ak-mini-chip-val"
        if tone == "blue":
            val_cls += " ak-mini-chip-val--blue"
        elif tone == "red":
            val_cls += " ak-mini-chip-val--red"
        items_html.append(
            f'<div class="ak-mini-chip">'
            f'<p class="ak-mini-chip-label">{escape(label)}</p>'
            f'<p class="{val_cls}">{escape(value)}</p>'
            f"</div>"
        )
    st.markdown(f'<div class="ak-mini-chips">{"".join(items_html)}</div>', unsafe_allow_html=True)


def render_sticky_note(text: str) -> None:
    """Merender catatan dalam gaya Blue Sticky Note."""
    st.markdown(
        f'<div class="ak-sticky-note">{escape(text)}</div>',
        unsafe_allow_html=True,
    )


def render_date_pill(label: str) -> None:
    """Merender pil tanggal monospace bergaya buku catatan."""
    st.markdown(f'<div class="ak-date-pill">{escape(label)}</div>', unsafe_allow_html=True)


def render_slot_slip_header(time_range: str, duration_minutes: int) -> None:
    """Merender bagian atas Perforated Schedule Slip untuk slot rapat kosong."""
    _render_html_block(
        f"""
        <div class="ak-slot-header">
            <span class="ak-slot-time">{escape(time_range)}</span>
            <span class="ak-slot-duration">Durasi: {int(duration_minutes)} menit</span>
        </div>
        """
    )


def render_empty_state_card(title: str, message: str) -> None:
    """Merender empty state ramah bergaya kertas catatan."""
    _render_html_block(
        f"""
        <div class="ak-empty-card">
            <h3 style="font-family:'Bricolage Grotesque',sans-serif;font-size:19px;margin:0 0 8px 0;color:#F1F5F9;">
                {escape(title)}
            </h3>
            <p style="font-size:14px;color:#94A3B8;margin:0 auto;max-width:56ch;line-height:1.55;">
                {escape(message)}
            </p>
        </div>
        """
    )


def style_plotly_figure(fig: Any, height: int = 330) -> Any:
    """Menyelaraskan grafik Plotly dengan tema transparan Midnight Study Desk."""
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={
            "family": "DM Sans, sans-serif",
            "color": "#94A3B8",
            "size": 12,
        },
        hoverlabel={
            "bgcolor": "#0D1F4B",
            "bordercolor": "#3B82F6",
            "font": {"family": "JetBrains Mono, monospace", "color": "#F1F5F9", "size": 12},
        },
        height=height,
    )
    return fig
