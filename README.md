# AntiKeteteran

Aplikasi web manajemen prioritas, pemecah tugas bertingkat, focus timer Pomodoro, dan sinkronisasi jadwal rapat yang dirancang khusus untuk ritme hidup mahasiswa.

Proyek ini dibuat untuk memenuhi **Tugas Kelompok Dasar-Dasar Pemrograman 1 (DDP 1) — Kelompok C4**, Fakultas Ilmu Komputer Universitas Indonesia (Semester Gasal 2026–2027).

---

## Latar Belakang

Mahasiswa sering mengalami kesulitan menjaga fokus belajar, kebiasaan menunda (*deadliner*), dan kerepotan menyusun jadwal mingguan karena tiga masalah utama:

1. **Paralisis Prioritas:** Tugas kuliah, kuis/ujian, praktikum lab, dan rapat organisasi/kelompok menumpuk di minggu yang sama sehingga sulit menentukan pekerjaan mana yang paling mendesak.
2. **Tugas Besar Terasa Berat & Susah Fokus:** Proyek atau makalah sering ditunda karena tidak dipecah menjadi langkah kecil dengan estimasi waktu yang jelas, serta kurangnya ritme fokus saat mengeksekusinya.
3. **Koordinasi Jadwal Rapat Lambat:** Menentukan waktu rapat kelompok lewat grup chat memakan waktu lama karena jadwal kuliah dan kesibukan setiap anggota berbeda-beda.

**AntiKeteteran** menyatukan solusi untuk ketiga masalah tersebut dalam satu aplikasi web lokal berbasis **Python + Streamlit + SQLite** yang deterministik, ringan, dan berjalan sepenuhnya secara *offline*.

---

## Fitur Utama

### 1. Dashboard Prioritas & Visualisasi Beban Mingguan (`Dashboard`)
- **4 Kartu KPI:** Menampilkan jumlah *Aktivitas Aktif*, aktivitas berstatus *Kritis / Mendesak*, *Total Sisa Beban 7 Hari* (jam), dan *Total Sesi Fokus Selesai*.
- **Antrean *"Kerjakan Ini Dulu"*:** Mengurutkan seluruh aktivitas aktif berdasarkan **Skor Urgensi Otomatis (`0–100`)** yang memperhitungkan jenis aktivitas, kedekatan deadline, estimasi sisa beban kerja (otomatis tersinkron dengan progres sub-task), dan tingkat kesulitan.
- **Tier Prioritas & Aksi Cepat:** Badge warna (`Kritis`, `Tinggi`, `Sedang`, `Rendah`), filter jenis aktivitas, pencarian judul/mata kuliah, progress bar sub-task, dan tombol cepat *"Tandai Selesai"*.
- **Grafik Interaktif Plotly:** Bar chart beban jam kerja 7 hari mendatang dan donut chart distribusi beban berdasarkan jenis aktivitas.

### 2. Pemecah Tugas Bertingkat & Mode Fokus Pomodoro (`Tugas & Fokus`)
- **CRUD Aktivitas Lengkap:** Tambah, lihat detail, edit, tandai selesai/buka kembali, dan hapus aktivitas dengan validasi input ramah pengguna.
- **Pohon Sub-task Rekursif (Hingga 3 Tingkat):** Memecah tugas besar ke struktur pohon `Level 1 → Level 2 → Level 3`. Mencentang parent otomatis menandai seluruh turunannya (*top-down*), dan status parent otomatis diperbarui saat seluruh anaknya selesai (*bottom-up*). Sisa durasi dihitung secara rekursif tanpa *double-counting* dan langsung memperbarui skor urgensi di Dashboard.
- **Focus Timer (Pomodoro):** Timer countdown non-blocking menggunakan `@st.fragment(run_every="1s")` dengan preset **Fokus 25 menit**, **Istirahat 5 menit**, dan **Demo Cepat 1 menit**, kontrol *Mulai / Jeda / Reset / Selesaikan & Catat Sesi*, opsi menandai sub-task selesai, serta riwayat sesi fokus yang terhubung ke KPI Dashboard.

### 3. Sinkronisasi Rapat Bersama (`Sinkronisasi Rapat`)
- **Manajemen Anggota & Jadwal Sibuk:** Tambah/hapus anggota tim serta input jadwal sibuk melalui **Input Manual** maupun **Import File `.ics`** (misalnya ekspor jadwal kuliah atau Google Calendar).
- **Pencari Slot Kosong Bersama ($O(n \log n)$):** Menggabungkan jadwal sibuk seluruh anggota terpilih menggunakan algoritma *interval merging* lalu menemukan celah waktu kosong bersama sesuai rentang tanggal, jam operasional harian, dan durasi minimum rapat (`30/60/90/120` menit).
- **Jadwalkan Rapat 1-Klik:** Langsung membuat aktivitas `Rapat` baru di tabel `activities` (muncul di Dashboard & Ekspor Kalender) sekaligus menandai slot tersebut sebagai sibuk untuk semua anggota peserta rapat.

### 4. Ekspor Kalender Standar `.ics` (`Ekspor Kalender`)
- Mengekspor seluruh aktivitas mendatang atau aktivitas pilihan ke file **`antiketeteran_jadwal.ics`** berformat standar **iCalendar RFC 5545**.
- Setiap event memuat `SUMMARY` berlabel prioritas (`[KRITIS] ...`), jadwal `DTSTART`/`DTEND` zona waktu WIB, deskripsi skor & checklist sub-task (`[x]` / `[ ]`), serta pengingat otomatis `VALARM` 60 menit sebelumnya.
- Dilengkapi pratinjau tabel dan panduan singkat impor ke Google Calendar / Apple Calendar.

### 5. Kontrol Data Cepat di Sidebar
- **Muat Data Contoh:** Mengisi database lokal dengan skenario realistis mahasiswa Fasilkom UI (8 aktivitas beragam jenis, pohon sub-task 3 tingkat, 3 anggota tim dengan jadwal sibuk, dan 3 riwayat sesi fokus) secara idempotent.
- **Reset Data:** Mengembalikan seluruh data ke kondisi contoh awal dengan konfirmasi ringan sebelum menimpa data.

---

## Arsitektur & Struktur Proyek

Aplikasi menggunakan pemisahan tanggung jawab (*separation of concerns*) agar logika inti terpisah dari antarmuka Streamlit dan mudah diuji secara otomatis:

```text
tk-ddp1c4/
├── app.py                     # Entry point Streamlit, navigasi 4 halaman & kontrol sidebar
├── README.md                  # Dokumentasi publik proyek
├── requirements.txt           # Daftar dependensi Python minimal
├── data/
│   └── .gitkeep               # Lokasi database SQLite lokal (data/antiketeteran.db)
├── database/
│   ├── __init__.py
│   ├── db.py                  # Koneksi SQLite (PRAGMA foreign_keys = ON) & init_db() 5 tabel
│   └── seed.py                # Data contoh mahasiswa (seed_sample_data & reset_and_seed)
├── models/
│   ├── __init__.py
│   ├── activity.py            # OOP Hierarchy: Activity (ABC) -> Assignment, QuizExam, LabTask, Meeting
│   ├── subtask.py             # Dataclass SubTask & SubTaskNode (struktur pohon)
│   └── schedule.py            # Dataclass TeamMember, BusySlot & TimeSlot
├── services/
│   ├── __init__.py
│   ├── activity_service.py    # CRUD Activity & ranking skor urgensi
│   ├── subtask_service.py     # CRUD SubTask, tree builder, agregasi & cascade rekursif
│   ├── pomodoro_service.py    # Helper timer, pencatatan & ringkasan sesi fokus
│   ├── scheduler_service.py   # CRUD jadwal anggota & algoritma interval merging O(n log n)
│   └── ics_service.py         # Export jadwal ke .ics & import jadwal sibuk dari .ics
├── ui/
│   ├── __init__.py
│   ├── styles.py              # Label jenis aktivitas, warna badge prioritas & helper format waktu
│   ├── dashboard_page.py      # Halaman 1: Dashboard prioritas & grafik Plotly
│   ├── tasks_page.py          # Halaman 2: Manajemen aktivitas, pohon sub-task & Pomodoro
│   ├── meeting_sync_page.py   # Halaman 3: Sinkronisasi jadwal rapat & import .ics
│   └── export_page.py         # Halaman 4: Pratinjau & unduh file kalender .ics
└── tests/
    ├── __init__.py
    ├── test_scoring.py        # Unit test OOP Activity, skor urgensi, CRUD & seed data
    ├── test_subtasks.py       # Unit test pohon sub-task 3 tingkat, agregasi & cascade rekursif
    ├── test_pomodoro.py       # Unit test helper timer & pencatatan sesi Pomodoro
    ├── test_scheduler.py      # Unit test merge interval & pencari slot kosong bersama
    └── test_ics.py            # Unit test export & import file .ics (termasuk konversi WIB)
```

### Skema Database SQLite (`data/antiketeteran.db`)
Database lokal dibuat otomatis saat aplikasi pertama kali dijalankan melalui `init_db()` dengan `PRAGMA foreign_keys = ON`:
- `activities`: Menyimpan daftar aktivitas (`assignment`, `quiz_exam`, `lab`, `meeting`), deadline WIB, estimasi menit, tingkat kesulitan (`1–5`), catatan, dan status selesai.
- `subtasks`: Menyimpan sub-task bertingkat dengan relasi `activity_id` (`ON DELETE CASCADE`) dan self-reference `parent_id` (`ON DELETE CASCADE`).
- `focus_sessions`: Mencatat riwayat sesi Pomodoro per aktivitas dan opsional sub-task (`ON DELETE SET NULL`).
- `team_members`: Menyimpan daftar anggota tim (nama unik dan peran).
- `busy_slots`: Menyimpan interval sibuk anggota dari input manual maupun impor `.ics`.

---

## Konsep DDP 1 & Hal Baru yang Diterapkan

| Kategori | Konsep / Teknologi | Penerapan di AntiKeteteran |
|---|---|---|
| **Konsep DDP 1** | **OOP (*ABC*, *Inheritance*, *Polymorphism*)** | Kelas abstrak `Activity` diturunkan menjadi `Assignment`, `QuizExam`, `LabTask`, dan `Meeting` dengan bobot (`base_weight`) dan `get_subclass_bonus()` polimorfik di `models/activity.py`. |
| **Konsep DDP 1** | **Rekursi & Struktur Pohon (*Tree*)** | `build_subtask_tree()`, `calculate_node_stats()`, dan cascade status di `services/subtask_service.py` memproses sub-task bertingkat secara rekursif tanpa *double-counting*. |
| **Konsep DDP 1** | **Modularisasi, Struktur Data & Validasi** | Pemisahan paket `database/`, `models/`, `services/`, `ui/`, `tests/`, penggunaan `@dataclass`, `dict`/`list`, *type hints*, *docstrings*, serta validasi input yang rapi. |
| **Hal Baru** | **Web App Interaktif (`Streamlit`)** | Antarmuka web multi-halaman dan countdown Pomodoro non-blocking menggunakan `@st.fragment(run_every="1s")` + `st.session_state`. |
| **Hal Baru** | **Database Relasional (`SQLite` / `sqlite3`)** | Persistensi 5 tabel dengan *foreign key*, query berparameter (`?`) yang aman dari SQL injection, dan normalisasi waktu lokal WIB. |
| **Hal Baru** | **Algoritma *Interval Merging* $O(n \log n)$** | Penggabungan jadwal sibuk tumpang tindih lintas anggota dan perhitungan komplemen slot kosong bersama di `services/scheduler_service.py`. |
| **Hal Baru** | **Standar iCalendar RFC 5545 (`.ics`)** | Import & export file `.ics` lengkap dengan konversi zona waktu ke WIB serta pengingat `VALARM` melalui pustaka `icalendar`. |
| **Hal Baru** | **Visualisasi Data (`Plotly` + `Pandas`)** | Grafik bar beban kerja 7 hari mendatang dan donut chart distribusi beban aktivitas pada halaman Dashboard. |
| **Hal Baru** | **Automated Unit Testing (`pytest`)** | 65 unit test terisolasi menggunakan `tmp_path` untuk memverifikasi seluruh logika bisnis tanpa menjalankan server web. |

---

## Cara Instalasi & Menjalankan

### Prasyarat
- **Python 3.10+**
- **pip** (manajer paket Python)

### Langkah Instalasi

1. **Clone repositori dan masuk ke direktori proyek:**
   ```bash
   git clone <URL-REPOSITORI-GITHUB>
   cd tk-ddp1c4
   ```

2. **Buat dan aktifkan virtual environment (disarankan):**
   - **macOS / Linux:**
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```
   - **Windows (PowerShell):**
     ```powershell
     python -m venv .venv
     .venv\Scripts\Activate.ps1
     ```

3. **Install seluruh dependensi:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Jalankan aplikasi Streamlit:**
   ```bash
   streamlit run app.py
   ```

5. Buka alamat lokal yang ditampilkan di terminal (biasanya `http://localhost:8501`).
   > **Tips Demo Cepat:** Klik tombol **Muat Data Contoh** di sidebar kiri untuk langsung mengisi data realistis mahasiswa Fasilkom UI dan mencoba seluruh halaman aplikasi.

---

## Cara Menjalankan Unit Test

Seluruh logika inti aplikasi dapat diuji secara otomatis menggunakan `pytest`:

```bash
pytest -v
```

Untuk menjalankan pengujian per modul secara terpisah:

```bash
pytest tests/test_scoring.py -v    # OOP Activity, skor urgensi, CRUD & seed data (32 test)
pytest tests/test_subtasks.py -v   # Pohon sub-task rekursif & cascade status (3 test)
pytest tests/test_pomodoro.py -v   # Helper timer & pencatatan sesi fokus (3 test)
pytest tests/test_scheduler.py -v  # Interval merging & slot kosong bersama (14 test)
pytest tests/test_ics.py -v        # Export & import file kalender .ics (13 test)
```

Total keseluruhan: **65 unit test**.

---

## Pembagian Kontribusi Tim — Kelompok C4

| Anggota | Fokus Modul | Kontribusi Utama |
|---|---|---|
| **Owen / Adinda** | Foundation, Core OOP, Urgency Engine, Dashboard & Integrasi Final | Membangun fondasi repo (`requirements.txt`, `database/db.py`, `ui/styles.py`, skeleton `app.py`), hierarki OOP `Activity` & rumus skor urgensi (`models/activity.py`), layanan CRUD + seed data (`services/activity_service.py`, `database/seed.py`), halaman Dashboard & grafik Plotly (`ui/dashboard_page.py`), unit test scoring (`tests/test_scoring.py`), serta menyelesaikan integrasi final `app.py`, QA end-to-end, dan dokumentasi `README.md`. |
| **Adit** | Sub-task Tree, Pomodoro & Halaman Tugas | Merancang model dan layanan pohon sub-task rekursif (`models/subtask.py`, `services/subtask_service.py`), layanan pencatatan & statistik sesi fokus (`services/pomodoro_service.py`), halaman *Tugas & Fokus* lengkap dengan pohon sub-task 3 tingkat dan Pomodoro timer non-blocking (`ui/tasks_page.py`), serta unit test (`tests/test_subtasks.py`, `tests/test_pomodoro.py`). |
| **Irsyad** | Team Scheduler, `.ics` Import/Export & Halaman Rapat/Ekspor | Merancang model jadwal & algoritma *interval merging* $O(n \log n)$ (`models/schedule.py`, `services/scheduler_service.py`), layanan parsing & generate file kalender `.ics` RFC 5545 (`services/ics_service.py`), halaman *Sinkronisasi Rapat* (`ui/meeting_sync_page.py`) dan *Ekspor Kalender* (`ui/export_page.py`), serta unit test (`tests/test_scheduler.py`, `tests/test_ics.py`). |
