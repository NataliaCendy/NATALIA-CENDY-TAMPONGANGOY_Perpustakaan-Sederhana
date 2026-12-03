CREATE DATABASE IF NOT EXISTS perpustakaan_sederhana CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE perpustakaan_sederhana;

CREATE TABLE IF NOT EXISTS buku (
  id INT AUTO_INCREMENT PRIMARY KEY,
  kode VARCHAR(20) NOT NULL UNIQUE,
  judul VARCHAR(120) NOT NULL,
  penulis VARCHAR(80) NOT NULL,
  kategori VARCHAR(40) NOT NULL DEFAULT 'Umum',
  tahun SMALLINT NOT NULL,
  stok INT NOT NULL DEFAULT 0,
  CHECK (stok >= 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS anggota (
  id INT AUTO_INCREMENT PRIMARY KEY,
  kode VARCHAR(20) NOT NULL UNIQUE,
  nama VARCHAR(80) NOT NULL,
  telepon VARCHAR(20) NOT NULL DEFAULT ''
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS peminjaman (
  id INT AUTO_INCREMENT PRIMARY KEY,
  buku_id INT NULL,
  anggota_id INT NULL,
  judul_buku VARCHAR(120) NOT NULL,
  nama_anggota VARCHAR(80) NOT NULL,
  tgl_pinjam DATE NOT NULL,
  jatuh_tempo DATE NOT NULL,
  tgl_kembali DATE NULL,
  denda INT NOT NULL DEFAULT 0,
  status ENUM('dipinjam','kembali') NOT NULL DEFAULT 'dipinjam',
  FOREIGN KEY (buku_id) REFERENCES buku(id) ON DELETE SET NULL,
  FOREIGN KEY (anggota_id) REFERENCES anggota(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS settings (
  nama VARCHAR(40) PRIMARY KEY,
  nilai VARCHAR(200) NOT NULL
) ENGINE=InnoDB;

INSERT IGNORE INTO settings (nama, nilai) VALUES
  ('nama_perpustakaan', 'Perpustakaan Teduh'), ('denda_per_hari', '1000'), ('maks_pinjam', '3');

INSERT IGNORE INTO buku (kode, judul, penulis, kategori, tahun, stok) VALUES
  ('B001', 'Laskar Pelangi', 'Andrea Hirata', 'Novel', 2005, 4),
  ('B002', 'Bumi Manusia', 'Pramoedya Ananta Toer', 'Sastra', 1980, 3),
  ('B003', 'Negeri 5 Menara', 'A. Fuadi', 'Novel', 2009, 5),
  ('B004', 'Filosofi Teras', 'Henry Manampiring', 'Pengembangan diri', 2018, 2),
  ('B005', 'Cantik Itu Luka', 'Eka Kurniawan', 'Sastra', 2002, 2),
  ('B006', 'Atomic Habits', 'James Clear', 'Pengembangan diri', 2018, 6),
  ('B007', 'Sapiens', 'Yuval Noah Harari', 'Sejarah', 2011, 3),
  ('B008', 'Pulang', 'Tere Liye', 'Novel', 2015, 4);

INSERT IGNORE INTO anggota (kode, nama, telepon) VALUES
  ('A001', 'Sari Wulandari', '081200000001'),
  ('A002', 'Budi Santoso', '081200000002'),
  ('A003', 'Maya Putri', '081200000003');