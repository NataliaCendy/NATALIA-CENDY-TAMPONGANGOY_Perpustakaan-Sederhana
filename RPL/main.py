import colorsys
import tkinter as tk
from datetime import date
from tkinter import messagebox, ttk

import db

INK, BRASS, BG, MUTED = "#12353a", "#b9852c", "#eef3f0", "#5c7478"
LINE, OK, OKBG, WARN, WARNBG, SHELF = "#d3e0dc", "#1f6b4a", "#dcf0e5", "#8a4b0c", "#fbe7c8", "#8a6a43"


def rupiah(n):
    return "Rp" + f"{int(n):,}".replace(",", ".")


def hue(teks):
    h = 0
    for ch in teks:
        h = (h * 31 + ord(ch)) % 360
    return h


def warna(h, terang=0.33, jenuh=0.45):
    r, g, b = colorsys.hls_to_rgb(h / 360, terang, jenuh)
    return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))


def coba(fn, *args):
    """Jalankan fungsi database; tampilkan pesan jika gagal. Mengembalikan (berhasil, hasil)."""
    try:
        return True, fn(*args)
    except db.AppError as e:
        messagebox.showerror("Perhatian", str(e))
        return False, None


def status_teks(p):
    if p["status"] == "kembali":
        return "Kembali"
    return "Terlambat" if p["jatuh_tempo"] < date.today() else "Dipinjam"


def buat_tabel(parent, kolom, tinggi=8):
    f = ttk.Frame(parent, style="Isi.TFrame")
    t = ttk.Treeview(f, columns=[k for k, _, _ in kolom], show="headings", height=tinggi, selectmode="browse")
    for k, judul, w in kolom:
        t.heading(k, text=judul)
        t.column(k, width=w, anchor="w")
    sb = ttk.Scrollbar(f, orient="vertical", command=t.yview)
    t.configure(yscrollcommand=sb.set)
    t.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    t.tag_configure("telat", foreground="#b3261e")
    return f, t


def isi_tabel(t, baris, kolom, tag=None):
    t.delete(*t.get_children())
    for r in baris:
        nilai = tuple("" if r.get(k) is None else str(r[k]) for k in kolom)
        t.insert("", "end", iid=str(r["id"]), values=nilai, tags=(tag(r),) if tag else ())


class Halaman(ttk.Frame):
    def __init__(self, master, judul=None):
        super().__init__(master, style="Isi.TFrame", padding=18)
        if judul:
            ttk.Label(self, text=judul, style="Judul.TLabel").pack(anchor="w", pady=(0, 12))

    def refresh(self):
        pass


# ---------- Rak buku (halaman utama) ----------
class Gulir(ttk.Frame):
    """Area yang bisa digulir vertikal; isinya ditaruh di self.isi."""

    def __init__(self, master, saat_lebar_berubah):
        super().__init__(master, style="Isi.TFrame")
        self.saat_lebar_berubah = saat_lebar_berubah
        self.c = tk.Canvas(self, bg=BG, highlightthickness=0)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.c.yview)
        self.c.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.c.pack(side="left", fill="both", expand=True)
        self.isi = tk.Frame(self.c, bg=BG)
        self.jendela = self.c.create_window((0, 0), window=self.isi, anchor="nw")
        self.isi.bind("<Configure>", lambda _e: self.c.configure(scrollregion=self.c.bbox("all")))
        self.c.bind("<Configure>", self.ubah_lebar)

    def ubah_lebar(self, e):
        self.c.itemconfigure(self.jendela, width=e.width)
        self.saat_lebar_berubah(e.width)


class Rak(Halaman):
    def __init__(self, master):
        super().__init__(master)
        self.semua, self.kartu, self.filter, self.kol = [], {}, "semua", 0
        self.nama = tk.Label(self, text="Perpustakaan", font=("Georgia", 26, "bold"), bg=BG, fg=INK)
        self.nama.pack(anchor="w")
        tk.Label(self, text="Koleksi bacaan untuk dipinjam, dibaca, dan dikembalikan. Klik punggung buku untuk melihat kartunya.",
                 bg=BG, fg=MUTED).pack(anchor="w", pady=(2, 10))

        # rak punggung buku
        self.rak = tk.Canvas(self, height=186, bg=BG, highlightthickness=0)
        self.rak.pack(fill="x")
        gulir_x = ttk.Scrollbar(self, orient="horizontal", command=self.rak.xview)
        self.rak.configure(xscrollcommand=gulir_x.set)
        gulir_x.pack(fill="x")
        self.stat = tk.Label(self, text="", bg=BG, fg=MUTED)
        self.stat.pack(anchor="w", pady=(6, 10))

        # pencarian, filter, tombol tambah
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", pady=(0, 10))
        self.q = tk.StringVar()
        ttk.Entry(bar, textvariable=self.q, width=30).pack(side="left", padx=(0, 4))
        tk.Label(bar, text="Cari judul, penulis, atau kategori", bg=BG, fg=MUTED).pack(side="left", padx=(0, 14))
        self.chip = {}
        for kunci, teks in (("semua", "Semua"), ("tersedia", "Tersedia"), ("habis", "Habis")):
            b = tk.Button(bar, text=teks, relief="flat", bd=0, padx=14, pady=5, font=("Segoe UI", 10, "bold"),
                          command=lambda k=kunci: self.setel(k))
            b.pack(side="left", padx=(0, 6))
            self.chip[kunci] = b
        ttk.Button(bar, text="Tambah buku", style="Aksen.TButton",
                   command=lambda: dialog_buku(self, None, self.refresh)).pack(side="right")
        self.warnai()
        self.q.trace_add("write", lambda *_: self.tampilkan())

        # kartu buku
        self.gulir = Gulir(self, self.tata)
        self.gulir.pack(fill="both", expand=True)
        self.bind_all("<MouseWheel>", self.roda)

    def roda(self, e):
        if self.winfo_ismapped():
            self.gulir.c.yview_scroll(int(-e.delta / 120), "units")

    def warnai(self):
        for k, b in self.chip.items():
            aktif = k == self.filter
            b.config(bg=INK if aktif else "white", fg="white" if aktif else INK, activebackground=INK,
                     activeforeground="white")

    def setel(self, kunci):
        self.filter = kunci
        self.warnai()
        self.tampilkan()

    def refresh(self):
        ok1, buku = coba(db.cari_buku, "")
        ok2, r = coba(db.ringkasan)
        if not (ok1 and ok2):
            return
        try:
            self.nama.config(text=db.get_settings()["nama_perpustakaan"])
        except db.AppError:
            pass
        self.semua = buku
        self.stat.config(text=f"{r['judul']} judul di rak, {int(r['stok'])} eksemplar tersedia, "
                              f"{r['dipinjam']} sedang dipinjam.")
        self.gambar_rak()
        self.tampilkan()

    def gambar_rak(self):
        c = self.rak
        c.delete("all")
        x, dasar = 10, 174
        for b in self.semua:
            h = 110 + (len(b["judul"]) * 7 + int(b["tahun"])) % 40
            habis = b["stok"] < 1
            tag = f"b{b['id']}"
            warna_buku = "#8d9a9c" if habis else warna(hue(b["judul"]))
            bayangan = "#6f7b7d" if habis else warna(hue(b["judul"]), 0.22)
            c.create_rectangle(x, dasar - h, x + 34, dasar, fill=warna_buku, outline="", tags=(tag,))
            c.create_rectangle(x + 27, dasar - h, x + 34, dasar, fill=bayangan, outline="", tags=(tag,))
            judul = b["judul"] if len(b["judul"]) <= 15 else b["judul"][:14] + "..."
            c.create_text(x + 15, dasar - h / 2, text=judul, angle=90, fill="white",
                          font=("Segoe UI", 9, "bold"), tags=(tag,))
            c.tag_bind(tag, "<Button-1>", lambda _e, i=b["id"]: self.sorot(i))
            c.tag_bind(tag, "<Enter>", lambda _e: c.config(cursor="hand2"))
            c.tag_bind(tag, "<Leave>", lambda _e: c.config(cursor=""))
            x += 37
        lebar = max(x + 10, c.winfo_width())
        c.create_rectangle(0, dasar, lebar, dasar + 10, fill=SHELF, outline="")
        c.configure(scrollregion=(0, 0, lebar, 186))

    def tampilkan(self):
        q = self.q.get().strip().lower()
        daftar = []
        for b in self.semua:
            if self.filter == "tersedia" and b["stok"] < 1:
                continue
            if self.filter == "habis" and b["stok"] >= 1:
                continue
            if q and q not in f"{b['kode']} {b['judul']} {b['penulis']} {b['kategori']}".lower():
                continue
            daftar.append(b)
        for w in self.gulir.isi.winfo_children():
            w.destroy()
        self.kartu, self.kol = {}, 0
        if not daftar:
            tk.Label(self.gulir.isi, text="Tidak ada buku yang cocok. Ubah kata kunci atau klik Tambah buku.",
                     bg=BG, fg=MUTED, pady=40).pack(fill="x")
            return
        for b in daftar:
            self.kartu[b["id"]] = self.buat_kartu(self.gulir.isi, b)
        self.tata(self.gulir.c.winfo_width())

    def tata(self, lebar):
        if not self.kartu:
            return
        kol = max(1, lebar // 250)
        if kol == self.kol:
            return
        self.kol = kol
        for i, f in enumerate(self.kartu.values()):
            f.grid(row=i // kol, column=i % kol, padx=8, pady=8, sticky="nsew")
        for j in range(12):
            self.gulir.isi.columnconfigure(j, weight=1 if j < kol else 0, uniform="k" if j < kol else "")

    def buat_kartu(self, parent, b):
        h = hue(b["judul"])
        habis = b["stok"] < 1
        k = tk.Frame(parent, bg="white", highlightbackground=LINE, highlightthickness=1)
        sampul = tk.Frame(k, bg=warna(h), height=130)
        sampul.pack(fill="x")
        sampul.pack_propagate(False)
        tk.Frame(sampul, bg=warna(h, 0.22), width=8).pack(side="left", fill="y")
        isi = tk.Frame(sampul, bg=warna(h), padx=12, pady=12)
        isi.pack(side="left", fill="both", expand=True)
        tk.Label(isi, text=b["judul"], bg=warna(h), fg="white", font=("Georgia", 13, "bold"),
                 wraplength=170, justify="left", anchor="w").pack(anchor="w")
        tk.Label(isi, text=b["penulis"], bg=warna(h), fg="#e6f0ed", font=("Segoe UI", 9)).pack(anchor="w", pady=(6, 0))
        badan = tk.Frame(k, bg="white", padx=12, pady=10)
        badan.pack(fill="x")
        meta = tk.Frame(badan, bg="white")
        meta.pack(fill="x")
        tk.Label(meta, text=f"{b['kategori']}, {b['tahun']}", bg="white", fg=MUTED).pack(side="left")
        tk.Label(meta, text="Habis" if habis else f"Tersedia ({b['stok']})", font=("Segoe UI", 9, "bold"),
                 bg=WARNBG if habis else OKBG, fg=WARN if habis else OK, padx=8, pady=1).pack(side="right")
        tombol = tk.Frame(badan, bg="white")
        tombol.pack(fill="x", pady=(10, 0))
        ttk.Button(tombol, text="Pinjam", style="Aksen.TButton", state="disabled" if habis else "normal",
                   command=lambda: dialog_pinjam(self, b, self.refresh)).pack(side="left")
        ttk.Button(tombol, text="Ubah", command=lambda: dialog_buku(self, b, self.refresh)).pack(side="left", padx=6)
        ttk.Button(tombol, text="Hapus", command=lambda: self.hapus(b)).pack(side="left")
        return k

    def hapus(self, b):
        if messagebox.askyesno("Konfirmasi", f"Hapus buku \"{b['judul']}\"?"):
            ok, _ = coba(db.hapus_buku, b["id"])
            if ok:
                self.refresh()

    def sorot(self, id_):
        k = self.kartu.get(id_)
        if not k:
            self.q.set("")
            self.setel("semua")
            k = self.kartu.get(id_)
            if not k:
                return
        self.update_idletasks()
        self.gulir.c.yview_moveto(k.winfo_y() / max(1, self.gulir.isi.winfo_height()))
        k.configure(highlightbackground=BRASS, highlightthickness=3)
        self.after(1600, lambda: k.winfo_exists() and k.configure(highlightbackground=LINE, highlightthickness=1))


def dialog_buku(parent, buku, selesai):
    win = tk.Toplevel(parent)
    win.title("Ubah buku" if buku else "Tambah buku")
    win.configure(bg=BG, padx=20, pady=16)
    win.transient(parent.winfo_toplevel())
    win.grab_set()
    v = {}
    for i, (k, label) in enumerate([("kode", "Kode"), ("judul", "Judul"), ("penulis", "Penulis"),
                                    ("kategori", "Kategori"), ("tahun", "Tahun terbit"), ("stok", "Stok")]):
        ttk.Label(win, text=label, style="Muted.TLabel").grid(row=i, column=0, sticky="w", pady=4)
        v[k] = tk.StringVar(value=str(buku[k]) if buku else ("1" if k == "stok" else ""))
        ttk.Entry(win, textvariable=v[k], width=34).grid(row=i, column=1, padx=(12, 0))

    def simpan():
        ok, _ = coba(db.simpan_buku, buku["id"] if buku else None, {k: x.get() for k, x in v.items()})
        if ok:
            win.destroy()
            selesai()

    tombol = ttk.Frame(win, style="Isi.TFrame")
    tombol.grid(row=6, column=0, columnspan=2, sticky="e", pady=(14, 0))
    ttk.Button(tombol, text="Batal", command=win.destroy).pack(side="left")
    ttk.Button(tombol, text="Simpan buku", style="Aksen.TButton", command=simpan).pack(side="left", padx=(8, 0))


def dialog_pinjam(parent, buku, selesai):
    ok, anggota = coba(db.cari_anggota, "")
    if not ok:
        return
    if not anggota:
        messagebox.showinfo("Belum ada anggota", "Tambahkan anggota dulu lewat menu Anggota.")
        return
    peta = {f"{a['kode']} - {a['nama']}": a["id"] for a in anggota}
    win = tk.Toplevel(parent)
    win.title("Pinjamkan buku")
    win.configure(bg=BG, padx=20, pady=16)
    win.transient(parent.winfo_toplevel())
    win.grab_set()
    tk.Label(win, text=buku["judul"], bg=BG, fg=INK, font=("Georgia", 15, "bold"), wraplength=330,
             justify="left").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
    a, hari = tk.StringVar(), tk.StringVar(value="7")
    ttk.Label(win, text="Anggota", style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=4)
    ttk.Combobox(win, textvariable=a, values=list(peta), state="readonly", width=30).grid(row=1, column=1, padx=(12, 0))
    ttk.Label(win, text="Lama pinjam (hari)", style="Muted.TLabel").grid(row=2, column=0, sticky="w", pady=4)
    ttk.Spinbox(win, from_=1, to=30, textvariable=hari, width=6).grid(row=2, column=1, padx=(12, 0), sticky="w")

    def simpan():
        ok, tempo = coba(db.pinjam, peta.get(a.get()), buku["id"], hari.get())
        if ok:
            win.destroy()
            messagebox.showinfo("Berhasil", f"Buku dipinjamkan. Jatuh tempo: {tempo}.")
            selesai()

    tombol = ttk.Frame(win, style="Isi.TFrame")
    tombol.grid(row=3, column=0, columnspan=2, sticky="e", pady=(14, 0))
    ttk.Button(tombol, text="Batal", command=win.destroy).pack(side="left")
    ttk.Button(tombol, text="Pinjamkan", style="Aksen.TButton", command=simpan).pack(side="left", padx=(8, 0))


# ---------- Halaman lain ----------
class Dashboard(Halaman):
    def __init__(self, master):
        super().__init__(master, "Dashboard")
        kartu = ttk.Frame(self, style="Isi.TFrame")
        kartu.pack(fill="x")
        self.nilai = {}
        for i, (k, label) in enumerate([("judul", "Judul buku"), ("stok", "Stok tersedia"), ("anggota", "Anggota"),
                                        ("dipinjam", "Sedang dipinjam"), ("terlambat", "Terlambat")]):
            f = tk.Frame(kartu, bg="white", highlightbackground=LINE, highlightthickness=1, padx=14, pady=10)
            f.grid(row=0, column=i, padx=(0, 10), sticky="nsew")
            kartu.columnconfigure(i, weight=1)
            self.nilai[k] = tk.Label(f, text="0", font=("Georgia", 24, "bold"), bg="white", fg=INK)
            self.nilai[k].pack(anchor="w")
            tk.Label(f, text=label, bg="white", fg=MUTED).pack(anchor="w")
        ttk.Label(self, text="Peminjaman terbaru", style="Sub.TLabel").pack(anchor="w", pady=(18, 6))
        f, self.t1 = buat_tabel(self, [("tgl_pinjam", "Tanggal", 100), ("nama_anggota", "Anggota", 180),
                                       ("judul_buku", "Buku", 280), ("status", "Status", 100)], 5)
        f.pack(fill="x")
        ttk.Label(self, text="Stok menipis (2 atau kurang)", style="Sub.TLabel").pack(anchor="w", pady=(18, 6))
        f, self.t2 = buat_tabel(self, [("kode", "Kode", 90), ("judul", "Judul", 300), ("stok", "Stok", 60)], 5)
        f.pack(fill="x")

    def refresh(self):
        ok, r = coba(db.ringkasan)
        if not ok:
            return
        for k, label in self.nilai.items():
            label.config(text=str(int(r[k])))
        _, pinjam = coba(db.daftar_peminjaman, None, "", "", "", 5)
        pinjam = [dict(p, status=status_teks(p)) for p in (pinjam or [])]
        isi_tabel(self.t1, pinjam, ["tgl_pinjam", "nama_anggota", "judul_buku", "status"],
                  lambda p: "telat" if p["status"] == "Terlambat" else "")
        _, buku = coba(db.cari_buku, "")
        isi_tabel(self.t2, [b for b in (buku or []) if b["stok"] <= 2][:5], ["kode", "judul", "stok"])


class Crud(Halaman):
    def __init__(self, master, judul, kolom, fields, ambil, simpan, hapus):
        super().__init__(master, judul)
        self.keys = [k for k, _, _ in kolom]
        self.ambil, self.simpan_fn, self.hapus_fn, self.id = ambil, simpan, hapus, None
        bar = ttk.Frame(self, style="Isi.TFrame")
        bar.pack(fill="x")
        self.q = tk.StringVar()
        e = ttk.Entry(bar, textvariable=self.q, width=36)
        e.pack(side="left")
        e.bind("<KeyRelease>", lambda _e: self.refresh())
        ttk.Label(bar, text="  Cari kode atau nama", style="Muted.TLabel").pack(side="left")
        f, self.t = buat_tabel(self, kolom, 9)
        f.pack(fill="both", expand=True, pady=10)
        self.t.bind("<<TreeviewSelect>>", self.pilih)
        form = ttk.Frame(self, style="Isi.TFrame")
        form.pack(fill="x")
        self.v = {}
        for i, (k, label) in enumerate(fields):
            ttk.Label(form, text=label, style="Muted.TLabel").grid(row=0, column=i, sticky="w")
            self.v[k] = tk.StringVar()
            ttk.Entry(form, textvariable=self.v[k], width=14).grid(row=1, column=i, padx=(0, 8), sticky="ew")
            form.columnconfigure(i, weight=1)
        tombol = ttk.Frame(self, style="Isi.TFrame")
        tombol.pack(fill="x", pady=(10, 0))
        ttk.Button(tombol, text="Simpan", style="Aksen.TButton", command=self.simpan).pack(side="left")
        ttk.Button(tombol, text="Baru", command=self.baru).pack(side="left", padx=6)
        ttk.Button(tombol, text="Hapus", command=self.hapus).pack(side="left")

    def refresh(self):
        ok, baris = coba(self.ambil, self.q.get())
        if ok:
            isi_tabel(self.t, baris, self.keys)

    def pilih(self, _e):
        sel = self.t.selection()
        if sel:
            self.id = int(sel[0])
            for k, val in zip(self.keys, self.t.item(sel[0], "values")):
                if k in self.v:
                    self.v[k].set(val)

    def baru(self):
        self.id = None
        for x in self.v.values():
            x.set("")
        self.t.selection_remove(self.t.selection())

    def simpan(self):
        ok, _ = coba(self.simpan_fn, self.id, {k: x.get() for k, x in self.v.items()})
        if ok:
            self.baru()
            self.refresh()

    def hapus(self):
        if self.id is None:
            messagebox.showinfo("Pilih data", "Klik satu baris di tabel dulu.")
        elif messagebox.askyesno("Konfirmasi", "Hapus data ini?"):
            ok, _ = coba(self.hapus_fn, self.id)
            if ok:
                self.baru()
                self.refresh()


class Peminjaman(Halaman):
    def __init__(self, master):
        super().__init__(master, "Peminjaman dan pengembalian")
        form = ttk.Frame(self, style="Isi.TFrame")
        form.pack(fill="x")
        self.a, self.b, self.hari = tk.StringVar(), tk.StringVar(), tk.StringVar(value="7")
        for i, t in enumerate(("Anggota", "Buku yang tersedia", "Lama (hari)")):
            ttk.Label(form, text=t, style="Muted.TLabel").grid(row=0, column=i, sticky="w")
        self.cb_a = ttk.Combobox(form, textvariable=self.a, state="readonly", width=28)
        self.cb_b = ttk.Combobox(form, textvariable=self.b, state="readonly", width=42)
        self.cb_a.grid(row=1, column=0, padx=(0, 8))
        self.cb_b.grid(row=1, column=1, padx=(0, 8))
        ttk.Spinbox(form, from_=1, to=30, textvariable=self.hari, width=6).grid(row=1, column=2, padx=(0, 8))
        ttk.Button(form, text="Pinjamkan (F9)", style="Aksen.TButton", command=self.pinjam).grid(row=1, column=3)
        ttk.Label(self, text="Sedang dipinjam", style="Sub.TLabel").pack(anchor="w", pady=(18, 6))
        f, self.t = buat_tabel(self, [("tgl_pinjam", "Dipinjam", 95), ("jatuh_tempo", "Jatuh tempo", 95),
                                      ("nama_anggota", "Anggota", 170), ("judul_buku", "Buku", 250),
                                      ("status", "Status", 90)], 11)
        f.pack(fill="both", expand=True)
        ttk.Button(self, text="Kembalikan buku terpilih", command=self.kembalikan).pack(anchor="w", pady=(10, 0))

    def refresh(self):
        ok1, anggota = coba(db.cari_anggota, "")
        ok2, buku = coba(db.cari_buku, "", True)
        if not (ok1 and ok2):
            return
        self.map_a = {f"{x['kode']} - {x['nama']}": x["id"] for x in anggota}
        self.map_b = {f"{x['kode']} - {x['judul']} (stok {x['stok']})": x["id"] for x in buku}
        self.cb_a["values"], self.cb_b["values"] = list(self.map_a), list(self.map_b)
        self.a.set("")
        self.b.set("")
        _, aktif = coba(db.daftar_peminjaman, "dipinjam")
        aktif = [dict(p, status=status_teks(p)) for p in (aktif or [])]
        isi_tabel(self.t, aktif, ["tgl_pinjam", "jatuh_tempo", "nama_anggota", "judul_buku", "status"],
                  lambda p: "telat" if p["status"] == "Terlambat" else "")

    def pinjam(self):
        ok, tempo = coba(db.pinjam, self.map_a.get(self.a.get()), self.map_b.get(self.b.get()), self.hari.get())
        if ok:
            messagebox.showinfo("Berhasil", f"Buku dipinjamkan. Jatuh tempo: {tempo}.")
            self.refresh()

    def kembalikan(self):
        sel = self.t.selection()
        if not sel:
            messagebox.showinfo("Pilih data", "Klik satu peminjaman di tabel dulu.")
            return
        ok, denda = coba(db.kembalikan, int(sel[0]))
        if ok:
            messagebox.showinfo("Dikembalikan", f"Denda: {rupiah(denda)}" if denda else "Dikembalikan tepat waktu.")
            self.refresh()


class Riwayat(Halaman):
    def __init__(self, master):
        super().__init__(master, "Riwayat peminjaman")
        bar = ttk.Frame(self, style="Isi.TFrame")
        bar.pack(fill="x")
        self.q, self.dari, self.sampai = tk.StringVar(), tk.StringVar(), tk.StringVar()
        for label, var, w in (("Cari anggota atau buku", self.q, 28), ("Dari (YYYY-MM-DD)", self.dari, 15),
                              ("Sampai (YYYY-MM-DD)", self.sampai, 15)):
            box = ttk.Frame(bar, style="Isi.TFrame")
            box.pack(side="left", padx=(0, 10))
            ttk.Label(box, text=label, style="Muted.TLabel").pack(anchor="w")
            ttk.Entry(box, textvariable=var, width=w).pack()
        ttk.Button(bar, text="Terapkan", style="Aksen.TButton", command=self.refresh).pack(side="left", anchor="s")
        self.total = ttk.Label(self, style="Sub.TLabel")
        self.total.pack(anchor="w", pady=(12, 6))
        f, self.t = buat_tabel(self, [("tgl_pinjam", "Dipinjam", 90), ("nama_anggota", "Anggota", 150),
                                      ("judul_buku", "Buku", 220), ("jatuh_tempo", "Jatuh tempo", 90),
                                      ("tgl_kembali", "Kembali", 90), ("denda", "Denda", 80),
                                      ("status", "Status", 80)], 14)
        f.pack(fill="both", expand=True)

    def refresh(self):
        ok, baris = coba(db.daftar_peminjaman, None, self.q.get(), self.dari.get(), self.sampai.get())
        if not ok:
            return
        self.total.config(text=f"{len(baris)} peminjaman, total denda {rupiah(sum(p['denda'] for p in baris))}")
        baris = [dict(p, status=status_teks(p), denda=rupiah(p["denda"])) for p in baris]
        isi_tabel(self.t, baris, ["tgl_pinjam", "nama_anggota", "judul_buku", "jatuh_tempo", "tgl_kembali",
                                  "denda", "status"], lambda p: "telat" if p["status"] == "Terlambat" else "")


class Pengaturan(Halaman):
    def __init__(self, master, app):
        super().__init__(master, "Pengaturan")
        self.app, self.v = app, {}
        for k, label in [("nama_perpustakaan", "Nama perpustakaan"), ("denda_per_hari", "Denda per hari (Rp)"),
                         ("maks_pinjam", "Maksimal buku per anggota")]:
            ttk.Label(self, text=label, style="Muted.TLabel").pack(anchor="w", pady=(8, 0))
            self.v[k] = tk.StringVar()
            ttk.Entry(self, textvariable=self.v[k], width=40).pack(anchor="w")
        tombol = ttk.Frame(self, style="Isi.TFrame")
        tombol.pack(anchor="w", pady=16)
        ttk.Button(tombol, text="Simpan pengaturan", style="Aksen.TButton", command=self.simpan).pack(side="left")
        ttk.Button(tombol, text="Konfigurasi DB", command=lambda: dialog_db(self)).pack(side="left", padx=8)

    def refresh(self):
        ok, s = coba(db.get_settings)
        if ok:
            for k, x in self.v.items():
                x.set(s[k])

    def simpan(self):
        ok, _ = coba(db.save_settings, *[self.v[k].get() for k in ("nama_perpustakaan", "denda_per_hari", "maks_pinjam")])
        if ok:
            self.app.perbarui_judul()
            messagebox.showinfo("Tersimpan", "Pengaturan disimpan.")


def dialog_db(master):
    win = tk.Toplevel(master)
    win.title("Konfigurasi database")
    win.configure(bg=BG, padx=18, pady=16)
    win.transient(master.winfo_toplevel())
    win.grab_set()
    cfg, v = db.load_config(), {}
    for i, (k, label) in enumerate([("host", "Host"), ("port", "Port"), ("database", "Database"),
                                    ("user", "Username"), ("password", "Password")]):
        ttk.Label(win, text=label, style="Muted.TLabel").grid(row=i, column=0, sticky="w", pady=3)
        v[k] = tk.StringVar(value=str(cfg[k]))
        ttk.Entry(win, textvariable=v[k], width=28, show="*" if k == "password" else "").grid(row=i, column=1, padx=(10, 0))

    def ambil():
        return {k: (x.get() if k == "password" else x.get().strip()) for k, x in v.items()}

    def uji():
        ok, _ = coba(lambda c: db.connect(c).close(), ambil())
        if ok:
            messagebox.showinfo("Koneksi", "Koneksi berhasil.", parent=win)

    def simpan():
        try:
            db.save_config(ambil())
        except OSError:
            messagebox.showerror("Perhatian", "File db_config.json tidak bisa ditulis.", parent=win)
            return
        win.destroy()

    tombol = ttk.Frame(win, style="Isi.TFrame")
    tombol.grid(row=5, column=0, columnspan=2, pady=(14, 0), sticky="e")
    ttk.Button(tombol, text="Uji koneksi", command=uji).pack(side="left")
    ttk.Button(tombol, text="Simpan", style="Aksen.TButton", command=simpan).pack(side="left", padx=(8, 0))
    win.wait_window()


MENU = [("rak", "Rak buku", "F1"), ("dashboard", "Dashboard", "F2"), ("pinjam", "Peminjaman", "F3"),
        ("riwayat", "Riwayat", "F4"), ("anggota", "Anggota", "F6"), ("setelan", "Pengaturan", "F7")]


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Perpustakaan Sederhana")
        self.geometry("1180x720")
        self.minsize(1000, 620)
        self.configure(bg=BG)
        self.gaya()
        side = tk.Frame(self, bg=INK, width=210)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        self.judul = tk.Label(side, text="Perpustakaan", font=("Georgia", 17, "bold"), bg=INK, fg="white",
                              wraplength=180, justify="left")
        self.judul.pack(anchor="w", padx=18, pady=(22, 18))
        isi = ttk.Frame(self, style="Isi.TFrame")
        isi.pack(side="left", fill="both", expand=True)
        self.hal = {
            "rak": Rak(isi), "dashboard": Dashboard(isi), "pinjam": Peminjaman(isi), "riwayat": Riwayat(isi),
            "anggota": Crud(isi, "Data anggota", [("kode", "Kode", 90), ("nama", "Nama", 260), ("telepon", "Telepon", 150)],
                            [("kode", "Kode"), ("nama", "Nama"), ("telepon", "Telepon")],
                            db.cari_anggota, db.simpan_anggota, db.hapus_anggota),
            "setelan": Pengaturan(isi, self),
        }
        self.tombol, self.aktif = {}, None
        for kunci, nama, f in MENU:
            b = tk.Button(side, text=f"{nama}   ({f})", anchor="w", relief="flat", bd=0, padx=18, pady=9,
                          bg=INK, fg="white", activebackground="#1d4a50", activeforeground="white",
                          font=("Segoe UI", 10), command=lambda k=kunci: self.tampil(k))
            b.pack(fill="x")
            self.tombol[kunci] = b
            self.bind(f"<{f}>", lambda _e, k=kunci: self.tampil(k))
        tk.Button(side, text="Konfigurasi DB", relief="flat", bd=0, padx=18, pady=9, anchor="w", bg=INK,
                  fg="#d9c08a", activebackground="#1d4a50", activeforeground="white",
                  command=lambda: dialog_db(self)).pack(side="bottom", fill="x", pady=12)
        self.bind("<F5>", lambda _e: self.hal[self.aktif].refresh())
        self.bind("<F9>", lambda _e: self.aktif == "pinjam" and self.hal["pinjam"].pinjam())
        try:
            db.connect().close()
        except db.AppError as e:
            messagebox.showerror("Koneksi database", str(e))
            dialog_db(self)
        self.perbarui_judul()
        self.tampil("rak")

    def gaya(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG, font=("Segoe UI", 10))
        s.configure("Isi.TFrame", background=BG)
        s.configure("Judul.TLabel", background=BG, foreground=INK, font=("Georgia", 20, "bold"))
        s.configure("Sub.TLabel", background=BG, foreground=INK, font=("Georgia", 13, "bold"))
        s.configure("Muted.TLabel", background=BG, foreground=MUTED)
        s.configure("Aksen.TButton", background=BRASS, foreground="white", padding=(14, 6))
        s.map("Aksen.TButton", background=[("active", "#9c6f21"), ("disabled", "#c9c2b4")])
        s.configure("Treeview", rowheight=26, background="white", fieldbackground="white")
        s.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"), background=LINE, foreground=INK)
        s.map("Treeview", background=[("selected", INK)], foreground=[("selected", "white")])

    def perbarui_judul(self):
        try:
            self.judul.config(text=db.get_settings()["nama_perpustakaan"])
        except db.AppError:
            pass

    def tampil(self, kunci):
        for h in self.hal.values():
            h.pack_forget()
        for k, b in self.tombol.items():
            b.config(bg=BRASS if k == kunci else INK, activebackground=BRASS if k == kunci else "#1d4a50")
        self.aktif = kunci
        self.hal[kunci].pack(fill="both", expand=True)
        self.hal[kunci].refresh()


if __name__ == "__main__":
    App().mainloop()