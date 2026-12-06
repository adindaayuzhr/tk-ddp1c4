"""Konstanta label, warna prioritas, dan helper format ringan untuk UI AntiKeteteran."""

from __future__ import annotations

from datetime import datetime
from html import escape

ACTIVITY_TYPE_LABELS: dict[str, str] = {
    "assignment": "Tugas Kuliah",
    "quiz_exam": "Kuis / Ujian",
    "lab": "Praktikum Lab",
    "meeting": "Rapat",
}

TIER_COLORS: dict[str, str] = {
    "Kritis": "#DC2626",
    "Tinggi": "#EA580C",
    "Sedang": "#2563EB",
    "Rendah": "#16A34A",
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
    """Menghasilkan HTML badge prioritas untuk st.markdown(..., unsafe_allow_html=True)."""
    bg_color = TIER_COLORS.get(tier, "#6B7280")
    safe_label = escape(str(tier))
    return (
        f'<span style="background-color: {bg_color}; color: #FFFFFF; '
        f"padding: 2px 10px; border-radius: 999px; font-size: 0.8rem; "
        f'font-weight: 600; display: inline-block;">{safe_label}</span>'
    )
