"""Entry point utama aplikasi web Streamlit AntiKeteteran (Skeleton Stage 0)."""

from __future__ import annotations

import importlib
from typing import Callable

import streamlit as st

from database.db import init_db

PAGES: dict[str, tuple[str, str]] = {
    "Dashboard": ("ui.dashboard_page", "render_dashboard_page"),
    "Tugas & Fokus": ("ui.tasks_page", "render_tasks_page"),
    "Sinkronisasi Rapat": ("ui.meeting_sync_page", "render_meeting_sync_page"),
    "Ekspor Kalender": ("ui.export_page", "render_export_page"),
}


def _load_page_renderer(module_name: str, func_name: str) -> Callable[[], None] | None:
    """Memuat fungsi render halaman secara dinamis agar tiap anggota bisa preview paralel."""
    try:
        module = importlib.import_module(module_name)
    except ImportError as exc:
        # Hanya anggap belum tersedia jika modul halaman itu sendiri belum ada
        if getattr(exc, "name", None) == module_name:
            return None
        raise
    return getattr(module, func_name, None)


def _handle_seed_button() -> None:
    """Memanggil seed_sample_data secara aman apabila database/seed.py sudah tersedia."""
    try:
        from database.seed import seed_sample_data
    except ImportError:
        st.sidebar.info("Modul data contoh (`database/seed.py`) belum tersedia di branch ini.")
        return

    inserted = seed_sample_data()
    if inserted:
        st.sidebar.success("Data contoh berhasil dimuat!")
        st.rerun()
    else:
        st.sidebar.info("Database sudah memiliki data.")


def main() -> None:
    """Menjalankan konfigurasi halaman, inisialisasi DB, dan navigasi sidebar."""
    st.set_page_config(
        page_title="AntiKeteteran",
        page_icon="📚",
        layout="wide",
    )

    init_db()

    st.sidebar.title("AntiKeteteran")
    st.sidebar.caption("Manajemen Prioritas & Sinkronisasi Jadwal Mahasiswa")

    selected_page = st.sidebar.radio("Navigasi", list(PAGES.keys()))

    st.sidebar.divider()
    if st.sidebar.button("Muat Data Contoh", use_container_width=True):
        _handle_seed_button()

    module_name, func_name = PAGES[selected_page]
    renderer = _load_page_renderer(module_name, func_name)

    if renderer is None:
        st.title(selected_page)
        st.info(
            f"Halaman **{selected_page}** sedang dikembangkan (`{module_name}.py` belum tersedia)."
        )
    else:
        renderer()


if __name__ == "__main__":
    main()
