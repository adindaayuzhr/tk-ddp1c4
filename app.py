"""Entry point utama aplikasi web Streamlit AntiKeteteran."""

from __future__ import annotations

from collections.abc import Callable

import streamlit as st

from database.db import init_db
from database.seed import reset_and_seed, seed_sample_data
from ui.dashboard_page import render_dashboard_page
from ui.export_page import render_export_page
from ui.meeting_sync_page import render_meeting_sync_page
from ui.tasks_page import render_tasks_page

PAGES: dict[str, Callable[[], None]] = {
    "Dashboard": render_dashboard_page,
    "Tugas & Fokus": render_tasks_page,
    "Sinkronisasi Rapat": render_meeting_sync_page,
    "Ekspor Kalender": render_export_page,
}

TRANSIENT_SESSION_KEYS: tuple[str, ...] = (
    "selected_activity_id",
    "meeting_free_slots",
    "meeting_selected_members",
    "meeting_success",
    "pomo_is_running",
    "pomo_started_at",
    "pomo_accumulated_seconds",
)


def _clear_transient_session_state() -> None:
    """Membersihkan state sementara halaman UI setelah database direset."""
    for key in TRANSIENT_SESSION_KEYS:
        st.session_state.pop(key, None)


def _render_sidebar_feedback() -> None:
    """Menampilkan pesan umpan balik satu kali di sidebar setelah rerun."""
    feedback = st.session_state.pop("sidebar_feedback", None)
    if not feedback:
        return

    level, message = feedback
    if level == "success":
        st.sidebar.success(message)
    else:
        st.sidebar.info(message)


def _render_sidebar() -> str:
    """Merender branding, navigasi 4 halaman, kontrol data, dan info Kelompok C4."""
    st.sidebar.title("📚 AntiKeteteran")
    st.sidebar.caption("Manajemen Prioritas, Pemecah Tugas & Sinkronisasi Rapat Mahasiswa")

    selected_page = st.sidebar.radio("Navigasi", list(PAGES.keys()))

    st.sidebar.divider()
    st.sidebar.markdown("**Pengelolaan Data**")
    _render_sidebar_feedback()

    if st.sidebar.button("Muat Data Contoh", width="stretch"):
        inserted = seed_sample_data()
        if inserted:
            st.session_state["sidebar_feedback"] = (
                "success",
                "Data contoh berhasil dimuat!",
            )
            st.rerun()
        else:
            st.sidebar.info(
                "Database sudah memiliki data. Gunakan Reset Data untuk memuat ulang data contoh."
            )

    if st.sidebar.button("Reset Data", width="stretch"):
        st.session_state["confirm_reset_data"] = True

    if st.session_state.get("confirm_reset_data", False):
        st.sidebar.warning(
            "Semua data saat ini akan dihapus lalu diisi ulang dengan data contoh awal."
        )
        col_confirm, col_cancel = st.sidebar.columns(2)
        if col_confirm.button("Ya, Reset", type="primary", width="stretch"):
            reset_and_seed()
            _clear_transient_session_state()
            st.session_state["confirm_reset_data"] = False
            st.session_state["sidebar_feedback"] = (
                "success",
                "Data berhasil direset ke data contoh awal.",
            )
            st.rerun()
        if col_cancel.button("Batal", width="stretch"):
            st.session_state["confirm_reset_data"] = False
            st.rerun()

    st.sidebar.divider()
    st.sidebar.caption(
        "**Kelompok C4 — DDP 1 Fasilkom UI**  \n"
        "Owen/Adinda • Adit • Irsyad  \n"
        "Semester Gasal 2026–2027"
    )

    return selected_page


def main() -> None:
    """Menjalankan konfigurasi halaman, inisialisasi DB, dan merender halaman aktif."""
    st.set_page_config(
        page_title="AntiKeteteran",
        page_icon="📚",
        layout="wide",
    )

    init_db()

    selected_page = _render_sidebar()
    PAGES[selected_page]()


if __name__ == "__main__":
    main()
