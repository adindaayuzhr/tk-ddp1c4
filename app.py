"""Entry point utama aplikasi web Streamlit AntiKeteteran."""

from __future__ import annotations

from collections.abc import Callable

import streamlit as st

from database.db import init_db
from database.seed import reset_and_seed, seed_sample_data
from ui.dashboard_page import render_dashboard_page
from ui.export_page import render_export_page
from ui.meeting_sync_page import render_meeting_sync_page
from ui.styles import inject_global_css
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
    "pomo_preset_minutes",
    "pomo_is_running",
    "pomo_started_at",
    "pomo_accumulated_seconds",
    "pomo_target_display",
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
    """Merender sidebar Hardcover Navy-to-Crimson Notebook Spine dan mengembalikan halaman aktif."""
    st.sidebar.markdown(
        """
        <div class="ak-sidebar-ribbon" aria-hidden="true"></div>
        <div class="ak-sidebar-brand">
            <div class="ak-sidebar-brand-row">
                <div class="ak-brand-icon" aria-hidden="true">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                         stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/>
                        <path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>
                    </svg>
                    <span class="ak-brand-dot"></span>
                </div>
                <h1 class="ak-brand-title">AntiKeteteran</h1>
            </div>
            <p class="ak-brand-tagline">
                Manajemen Prioritas, Pemecah Tugas &amp; Sinkronisasi Rapat Mahasiswa
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    selected_page = st.sidebar.radio(
        "Navigasi",
        options=list(PAGES.keys()),
        label_visibility="collapsed",
        key="nav_page_radio",
    )

    st.sidebar.markdown(
        '<p class="ak-sidebar-section-label">Pengelolaan Data</p>',
        unsafe_allow_html=True,
    )

    if st.sidebar.button("Muat Data Contoh", width="stretch", key="sidebar_load_sample"):
        inserted = seed_sample_data()
        if inserted:
            st.session_state["sidebar_feedback"] = ("success", "Data contoh berhasil dimuat!")
            st.rerun()
        else:
            st.session_state["sidebar_feedback"] = (
                "info",
                "Database sudah memiliki data. Gunakan Reset Data untuk memuat ulang data contoh.",
            )
            st.rerun()

    if st.sidebar.button("Reset Data", width="stretch", key="sidebar_reset_trigger"):
        st.session_state["confirm_reset_data"] = not bool(
            st.session_state.get("confirm_reset_data", False)
        )
        st.rerun()

    if st.session_state.get("confirm_reset_data", False):
        st.sidebar.markdown(
            '<div class="ak-reset-confirm-banner">'
            "Semua data saat ini akan dihapus lalu diisi ulang dengan data contoh awal."
            "</div>",
            unsafe_allow_html=True,
        )
        col_yes, col_cancel = st.sidebar.columns(2)
        with col_yes:
            if st.button("Ya, Reset", width="stretch", key="sidebar_confirm_reset"):
                reset_and_seed()
                _clear_transient_session_state()
                st.session_state["confirm_reset_data"] = False
                st.session_state["sidebar_feedback"] = (
                    "success",
                    "Data berhasil direset ke data contoh awal.",
                )
                st.rerun()
        with col_cancel:
            if st.button("Batal", width="stretch", key="sidebar_cancel_reset"):
                st.session_state["confirm_reset_data"] = False
                st.rerun()

    _render_sidebar_feedback()

    st.sidebar.markdown(
        """
        <div class="ak-sidebar-footer">
            <p class="ak-sidebar-footer-title">Kelompok C4 — DDP 1 Fasilkom UI</p>
            <p class="ak-sidebar-footer-members">Owen/Adinda • Adit • Irsyad</p>
            <p class="ak-sidebar-footer-sem">Semester Gasal 2026–2027</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    return selected_page


def main() -> None:
    """Menjalankan konfigurasi halaman, tema global, inisialisasi DB, dan merender halaman aktif."""
    st.set_page_config(
        page_title="AntiKeteteran",
        page_icon="📚",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    init_db()
    inject_global_css()

    selected_page = _render_sidebar()
    PAGES[selected_page]()


if __name__ == "__main__":
    main()
