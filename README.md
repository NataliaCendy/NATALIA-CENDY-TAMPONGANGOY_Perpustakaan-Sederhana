# Perpustakaan Sederhana (Python + Tkinter + MySQL XAMPP)

Aplikasi perpustakaan desktop untuk Windows. Berjalan lokal sebagai program desktop, tanpa browser dan tanpa framework web.

## Fitur
- **Dashboard**: jumlah judul, stok tersedia, anggota, buku sedang dipinjam, jumlah terlambat, 5 peminjaman terbaru, dan buku dengan stok menipis (2 atau kurang).
- **Peminjaman**: pilih anggota dan buku, atur lama pinjam (1 sampai 30 hari), kembalikan buku. Denda dihitung otomatis per hari keterlambatan. Transaksi memakai `SELECT ... FOR UPDATE`, `COMMIT`, dan `ROLLBACK`.
- **Buku**: tambah, lihat, cari, ubah, hapus. Kode unik, stok tidak boleh negatif.
- **Anggota**: tambah, lihat, cari, ubah, hapus.
- **Riwayat**: cari anggota atau buku, filter tanggal (YYYY-MM-DD), total denda sesuai filter. Nama buku dan anggota disimpan sebagai salinan, jadi riwayat tetap utuh walau datanya dihapus.
- **Pengaturan**: nama perpustakaan, denda per hari, batas pinjam per anggota, dan dialog konfigurasi MySQL (`db_config.json`).

## 1. Persyaratan
Windows 10/11, Python 3.11 atau lebih baru (centang *Add python.exe to PATH*, modul `tkinter` ikut terpasang), dan XAMPP (MySQL/MariaDB).

## 2. Menjalankan MySQL
Buka XAMPP Control Panel, klik **Start** pada baris MySQL sampai hijau (port default 3306).

## 3. Mengimpor database
Lewat phpMyAdmin (`http://localhost/phpmyadmin`, jalankan Apache juga): tab **Import**, pilih `database/perpustakaan_sederhana.sql`, klik **Go**.

Atau lewat PowerShell:
```powershell
Get-Content .\database\perpustakaan_sederhana.sql -Raw | C:\xampp\mysql\bin\mysql.exe -u root
```
Skrip membuat tabel `buku`, `anggota`, `peminjaman`, `settings`, lalu mengisi 8 buku dan 3 anggota contoh (tanpa data peminjaman palsu).

## 4. Koneksi database
Default: host `localhost`, port `3306`, database `perpustakaan_sederhana`, user `root`, password kosong. Ubah lewat salah satu cara:
- tombol **Konfigurasi DB** di aplikasi (tersimpan ke `db_config.json`),
- salin `db_config.example.json` menjadi `db_config.json` lalu edit,
- variabel lingkungan `PERPUS_DB_HOST`, `PERPUS_DB_PORT`, `PERPUS_DB_NAME`, `PERPUS_DB_USER`, `PERPUS_DB_PASSWORD`.

## 5. Instal dan jalankan
```powershell
cd perpustakaan_sederhana
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

Pintasan: F1 Dashboard, F2 Peminjaman, F3 Buku, F4 Riwayat, F5 Refresh, F6 Anggota, F7 Pengaturan, F9 Pinjamkan (di halaman Peminjaman).

## 6. Membuat file .exe
```powershell
pyinstaller --noconfirm --windowed --onefile --name Perpustakaan_Sederhana --collect-submodules mysql.connector --hidden-import mysql.connector.locales.eng.client_error main.py
```
Hasilnya ada di `dist\Perpustakaan_Sederhana.exe`. File .exe tidak membawa server MySQL, jadi MySQL XAMPP harus berjalan sebelum aplikasi dibuka.
