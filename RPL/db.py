"""Akses database MySQL/MariaDB (XAMPP) untuk Perpustakaan Sederhana."""
import json
import os
import sys
from contextlib import contextmanager
from datetime import date, timedelta

import mysql.connector

BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
CONFIG_FILE = os.path.join(BASE, "db_config.json")
DEFAULT = {"host": "localhost", "port": 3306, "database": "perpustakaan_sederhana", "user": "root", "password": ""}
ENV = {"host": "PERPUS_DB_HOST", "port": "PERPUS_DB_PORT", "database": "PERPUS_DB_NAME",
       "user": "PERPUS_DB_USER", "password": "PERPUS_DB_PASSWORD"}


class AppError(Exception):
    """Pesan yang aman ditampilkan ke pengguna (tanpa password)."""


def load_config():
    cfg = dict(DEFAULT)
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass
    for k, env in ENV.items():
        if os.environ.get(env) is not None:
            cfg[k] = os.environ[env]
    return cfg


def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def connect(cfg=None):
    cfg = cfg or load_config()
    try:
        return mysql.connector.connect(
            host=cfg["host"], port=int(cfg["port"]), database=cfg["database"], user=cfg["user"],
            password=cfg["password"], connection_timeout=5, charset="utf8mb4")
    except (mysql.connector.Error, ValueError):
        raise AppError("Tidak bisa terhubung ke MySQL. Pastikan MySQL di XAMPP sudah Start, "
                       "database sudah diimpor, dan pengaturan koneksi benar.") from None


@contextmanager
def cursor(write=False):
    conn = connect()
    cur = conn.cursor(dictionary=True)
    try:
        yield cur
        if write:
            conn.commit()
    except mysql.connector.Error as e:
        conn.rollback()
        raise AppError("Kode sudah dipakai." if e.errno == 1062 else f"Kesalahan database (kode {e.errno}).") from None
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def _teks(v, label, maks):
    v = (v or "").strip()
    if not v:
        raise AppError(f"{label} wajib diisi.")
    if len(v) > maks:
        raise AppError(f"{label} maksimal {maks} karakter.")
    return v


def _angka(v, label, minimal=0, maksimal=None):
    try:
        n = int(str(v).strip())
    except ValueError:
        raise AppError(f"{label} harus berupa angka bulat.") from None
    if n < minimal or (maksimal is not None and n > maksimal):
        raise AppError(f"{label} harus antara {minimal} dan {maksimal}." if maksimal is not None
                       else f"{label} tidak boleh kurang dari {minimal}.")
    return n


# ---------- Pengaturan ----------
def get_settings():
    s = {"nama_perpustakaan": "Perpustakaan Sederhana", "denda_per_hari": "1000", "maks_pinjam": "3"}
    with cursor() as c:
        c.execute("SELECT nama, nilai FROM settings")
        s.update({r["nama"]: r["nilai"] for r in c.fetchall()})
    return s


def save_settings(nama, denda, maks):
    rows = [("nama_perpustakaan", _teks(nama, "Nama perpustakaan", 80)),
            ("denda_per_hari", str(_angka(denda, "Denda per hari", 0))),
            ("maks_pinjam", str(_angka(maks, "Maksimal pinjam", 1, 20)))]
    with cursor(True) as c:
        c.executemany("REPLACE INTO settings (nama, nilai) VALUES (%s, %s)", rows)


# ---------- Buku ----------
def cari_buku(q="", tersedia=False):
    like = f"%{q.strip()}%"
    sql = "SELECT * FROM buku WHERE (kode LIKE %s OR judul LIKE %s OR penulis LIKE %s OR kategori LIKE %s)"
    with cursor() as c:
        c.execute(sql + (" AND stok > 0" if tersedia else "") + " ORDER BY judul", (like,) * 4)
        return c.fetchall()


def simpan_buku(id_, d):
    v = (_teks(d["kode"], "Kode", 20), _teks(d["judul"], "Judul", 120), _teks(d["penulis"], "Penulis", 80),
         _teks(d["kategori"], "Kategori", 40), _angka(d["tahun"], "Tahun", 1000, 2100), _angka(d["stok"], "Stok", 0))
    with cursor(True) as c:
        if id_:
            c.execute("UPDATE buku SET kode=%s, judul=%s, penulis=%s, kategori=%s, tahun=%s, stok=%s WHERE id=%s", v + (id_,))
        else:
            c.execute("INSERT INTO buku (kode, judul, penulis, kategori, tahun, stok) VALUES (%s,%s,%s,%s,%s,%s)", v)


def hapus_buku(id_):
    with cursor(True) as c:
        c.execute("SELECT COUNT(*) n FROM peminjaman WHERE buku_id=%s AND status='dipinjam'", (id_,))
        if c.fetchone()["n"]:
            raise AppError("Buku masih dipinjam, belum bisa dihapus.")
        c.execute("DELETE FROM buku WHERE id=%s", (id_,))


# ---------- Anggota ----------
def cari_anggota(q=""):
    like = f"%{q.strip()}%"
    with cursor() as c:
        c.execute("SELECT * FROM anggota WHERE kode LIKE %s OR nama LIKE %s ORDER BY nama", (like, like))
        return c.fetchall()


def simpan_anggota(id_, d):
    v = (_teks(d["kode"], "Kode", 20), _teks(d["nama"], "Nama", 80), (d.get("telepon") or "").strip()[:20])
    with cursor(True) as c:
        if id_:
            c.execute("UPDATE anggota SET kode=%s, nama=%s, telepon=%s WHERE id=%s", v + (id_,))
        else:
            c.execute("INSERT INTO anggota (kode, nama, telepon) VALUES (%s,%s,%s)", v)


def hapus_anggota(id_):
    with cursor(True) as c:
        c.execute("SELECT COUNT(*) n FROM peminjaman WHERE anggota_id=%s AND status='dipinjam'", (id_,))
        if c.fetchone()["n"]:
            raise AppError("Anggota masih meminjam buku, belum bisa dihapus.")
        c.execute("DELETE FROM anggota WHERE id=%s", (id_,))


# ---------- Peminjaman ----------
def pinjam(anggota_id, buku_id, hari):
    hari = _angka(hari, "Lama pinjam", 1, 30)
    if not anggota_id or not buku_id:
        raise AppError("Pilih anggota dan buku terlebih dahulu.")
    maks = int(get_settings()["maks_pinjam"])
    with cursor(True) as c:  # transaksi: kunci baris buku agar stok tidak balapan
        c.execute("SELECT * FROM buku WHERE id=%s FOR UPDATE", (buku_id,))
        b = c.fetchone()
        c.execute("SELECT * FROM anggota WHERE id=%s", (anggota_id,))
        a = c.fetchone()
        if not a or not b:
            raise AppError("Data anggota atau buku tidak ditemukan.")
        if b["stok"] < 1:
            raise AppError("Stok buku habis.")
        c.execute("SELECT COUNT(*) n FROM peminjaman WHERE anggota_id=%s AND status='dipinjam'", (anggota_id,))
        if c.fetchone()["n"] >= maks:
            raise AppError(f"Anggota sudah meminjam {maks} buku (batas maksimal).")
        hari_ini = date.today()
        tempo = hari_ini + timedelta(days=hari)
        c.execute("INSERT INTO peminjaman (buku_id, anggota_id, judul_buku, nama_anggota, tgl_pinjam, jatuh_tempo) "
                  "VALUES (%s,%s,%s,%s,%s,%s)", (buku_id, anggota_id, b["judul"], a["nama"], hari_ini, tempo))
        c.execute("UPDATE buku SET stok = stok - 1 WHERE id=%s", (buku_id,))
        return tempo


def kembalikan(pinjam_id):
    per_hari = int(get_settings()["denda_per_hari"])
    with cursor(True) as c:
        c.execute("SELECT * FROM peminjaman WHERE id=%s AND status='dipinjam' FOR UPDATE", (pinjam_id,))
        p = c.fetchone()
        if not p:
            raise AppError("Peminjaman tidak ditemukan atau sudah dikembalikan.")
        denda = max(0, (date.today() - p["jatuh_tempo"]).days) * per_hari
        c.execute("UPDATE peminjaman SET status='kembali', tgl_kembali=%s, denda=%s WHERE id=%s",
                  (date.today(), denda, pinjam_id))
        if p["buku_id"]:
            c.execute("UPDATE buku SET stok = stok + 1 WHERE id=%s", (p["buku_id"],))
        return denda


def daftar_peminjaman(status=None, q="", dari="", sampai="", limit=None):
    sql = "SELECT * FROM peminjaman WHERE (judul_buku LIKE %s OR nama_anggota LIKE %s)"
    par = [f"%{q.strip()}%"] * 2
    if status:
        sql += " AND status=%s"
        par.append(status)
    for op, v in ((">=", dari), ("<=", sampai)):
        if v.strip():
            try:
                date.fromisoformat(v.strip())
            except ValueError:
                raise AppError("Format tanggal harus YYYY-MM-DD.") from None
            sql += f" AND tgl_pinjam {op} %s"
            par.append(v.strip())
    sql += " ORDER BY id DESC" + (f" LIMIT {int(limit)}" if limit else "")
    with cursor() as c:
        c.execute(sql, par)
        return c.fetchall()


def ringkasan():
    with cursor() as c:
        c.execute("""SELECT (SELECT COUNT(*) FROM buku) judul,
                            (SELECT COALESCE(SUM(stok), 0) FROM buku) stok,
                            (SELECT COUNT(*) FROM anggota) anggota,
                            (SELECT COUNT(*) FROM peminjaman WHERE status='dipinjam') dipinjam,
                            (SELECT COUNT(*) FROM peminjaman WHERE status='dipinjam' AND jatuh_tempo < CURDATE()) terlambat""")
        return c.fetchone()