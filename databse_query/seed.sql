-- =========================================================
-- SEED DATA: akses_perpustakaan
-- Seluruh data di bawah adalah DATA DUMMY untuk pengujian.
-- Tidak ada nama/NIM/UID/encoding wajah dari database asli.
-- Jalankan setelah schema.sql.
-- =========================================================

USE `akses_perpustakaan`;

START TRANSACTION;

-- Data admin tidak dibuat otomatis karena password harus
-- dibuat melalui mekanisme hash aplikasi (misalnya setup_admin.py).
-- Tambahkan akun admin melalui aplikasi agar hash sesuai.

-- Pengguna dummy untuk pengujian
INSERT INTO `pengguna`
  (`nomor_identitas`, `nama`, `kategori`, `prodi`, `fakultas`, `uid_kartu`, `aktif`)
VALUES
  ('DUMMY001', 'Pengguna Demo Satu', 'mahasiswa',
   'Program Studi Contoh', 'Fakultas Contoh', 'A1B2C3D4', 1),
  ('DUMMY002', 'Pengguna Demo Dua', 'mahasiswa',
   'Program Studi Contoh', 'Fakultas Contoh', 'B2C3D4E5', 1),
  ('DUMMY003', 'Pengguna Demo Tiga', 'dosen',
   'Program Studi Contoh', 'Fakultas Contoh', NULL, 1);

-- Contoh kunjungan. ID pengguna diambil berdasarkan nomor identitas dummy.
INSERT INTO `kunjungan`
  (`id_pengguna`, `waktu`, `jalur`, `tujuan`, `jarak_wajah`, `waktu_proses_ms`)
SELECT `id_pengguna`, CURRENT_TIMESTAMP, 'RFID',
       'Pengujian database', NULL, NULL
FROM `pengguna`
WHERE `nomor_identitas` = 'DUMMY001';

INSERT INTO `kunjungan`
  (`id_pengguna`, `waktu`, `jalur`, `tujuan`, `jarak_wajah`, `waktu_proses_ms`)
SELECT `id_pengguna`, CURRENT_TIMESTAMP, 'WAJAH',
       'Pengujian database', 0.42, 850
FROM `pengguna`
WHERE `nomor_identitas` = 'DUMMY002';

-- Contoh log akses ditolak
INSERT INTO `log_ditolak`
  (`waktu`, `jalur`, `alasan`, `uid_kartu`, `jarak_wajah`)
VALUES
  (CURRENT_TIMESTAMP, 'RFID', 'Kartu dummy tidak terdaftar',
   'FFFFFFFF', NULL);

COMMIT;

-- Catatan:
-- Tabel data_wajah sengaja kosong. Daftarkan wajah melalui
-- prosedur aplikasi dengan persetujuan pemilik data.
