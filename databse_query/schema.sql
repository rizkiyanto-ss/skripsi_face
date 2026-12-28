-- =========================================================
-- DATABASE: akses_perpustakaan
-- Struktur database berdasarkan skema sumber.
-- Tidak berisi data pengguna asli maupun encoding wajah.
-- Kompatibel dengan MySQL/MariaDB (InnoDB).
-- =========================================================

CREATE DATABASE IF NOT EXISTS `akses_perpustakaan`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `akses_perpustakaan`;

-- ---------------------------------------------------------
-- 1. Tabel admin_users
-- ---------------------------------------------------------
CREATE TABLE IF NOT EXISTS `admin_users` (
  `id` INT(11) NOT NULL AUTO_INCREMENT,
  `username` VARCHAR(80) NOT NULL,
  `password_hash` VARCHAR(255) NOT NULL,
  `aktif` TINYINT(1) NOT NULL DEFAULT 1,
  `dibuat` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------
-- 2. Tabel pengguna
-- ---------------------------------------------------------
CREATE TABLE IF NOT EXISTS `pengguna` (
  `id_pengguna` INT(11) NOT NULL AUTO_INCREMENT,
  `nomor_identitas` VARCHAR(30) NOT NULL,
  `nama` VARCHAR(100) NOT NULL,
  `kategori` ENUM('mahasiswa','dosen','karyawan','nonanggota') NOT NULL,
  `prodi` VARCHAR(100) DEFAULT NULL,
  `fakultas` VARCHAR(100) DEFAULT NULL,
  `uid_kartu` VARCHAR(20) DEFAULT NULL,
  `aktif` TINYINT(1) NOT NULL DEFAULT 1,
  `dibuat` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_pengguna`),
  UNIQUE KEY `nomor_identitas` (`nomor_identitas`),
  UNIQUE KEY `uid_kartu` (`uid_kartu`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------
-- 3. Tabel data_wajah
-- Encoding wajah sengaja tidak diisi oleh seed.sql.
-- ---------------------------------------------------------
CREATE TABLE IF NOT EXISTS `data_wajah` (
  `id_wajah` INT(11) NOT NULL AUTO_INCREMENT,
  `id_pengguna` INT(11) NOT NULL,
  `encoding` LONGTEXT NOT NULL,
  `dibuat` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_wajah`),
  KEY `id_pengguna` (`id_pengguna`),
  CONSTRAINT `data_wajah_ibfk_1`
    FOREIGN KEY (`id_pengguna`) REFERENCES `pengguna` (`id_pengguna`)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------
-- 4. Tabel kunjungan
-- ---------------------------------------------------------
CREATE TABLE IF NOT EXISTS `kunjungan` (
  `id_kunjungan` INT(11) NOT NULL AUTO_INCREMENT,
  `id_pengguna` INT(11) NOT NULL,
  `waktu` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `jalur` ENUM('RFID','WAJAH') NOT NULL,
  `tujuan` VARCHAR(100) DEFAULT NULL,
  `jarak_wajah` FLOAT DEFAULT NULL,
  `waktu_proses_ms` INT(11) DEFAULT NULL,
  PRIMARY KEY (`id_kunjungan`),
  KEY `id_pengguna` (`id_pengguna`),
  CONSTRAINT `kunjungan_ibfk_1`
    FOREIGN KEY (`id_pengguna`) REFERENCES `pengguna` (`id_pengguna`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------
-- 5. Tabel log_ditolak
-- ---------------------------------------------------------
CREATE TABLE IF NOT EXISTS `log_ditolak` (
  `id_log` INT(11) NOT NULL AUTO_INCREMENT,
  `waktu` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `jalur` ENUM('RFID','WAJAH') NOT NULL,
  `alasan` VARCHAR(100) NOT NULL,
  `uid_kartu` VARCHAR(20) DEFAULT NULL,
  `jarak_wajah` FLOAT DEFAULT NULL,
  PRIMARY KEY (`id_log`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------
-- 6. Views laporan
-- ---------------------------------------------------------
CREATE OR REPLACE VIEW `laporan_kunjungan` AS
SELECT
  `k`.`id_kunjungan` AS `id_kunjungan`,
  `k`.`waktu` AS `waktu`,
  `p`.`nama` AS `nama_pengguna`,
  `p`.`nomor_identitas` AS `nomor_identitas`,
  `p`.`fakultas` AS `fakultas`,
  `p`.`prodi` AS `prodi`,
  `k`.`jalur` AS `jalur`,
  `k`.`jarak_wajah` AS `jarak_wajah`,
  `k`.`waktu_proses_ms` AS `waktu_proses_ms`
FROM `kunjungan` AS `k`
JOIN `pengguna` AS `p`
  ON `k`.`id_pengguna` = `p`.`id_pengguna`;

CREATE OR REPLACE VIEW `rekap_harian` AS
SELECT
  CAST(`waktu` AS DATE) AS `tanggal`,
  `jalur` AS `jalur`,
  COUNT(*) AS `total_kunjungan`
FROM `kunjungan`
GROUP BY CAST(`waktu` AS DATE), `jalur`;

CREATE OR REPLACE VIEW `rekap_mahasiswa` AS
SELECT
  CAST(`k`.`waktu` AS DATE) AS `tanggal`,
  `p`.`nomor_identitas` AS `nomor_identitas`,
  `p`.`nama` AS `nama`,
  `p`.`kategori` AS `kategori`,
  `k`.`jalur` AS `jalur`,
  MIN(`k`.`waktu`) AS `jam_masuk`,
  MAX(`k`.`waktu`) AS `jam_keluar_terakhir`
FROM `kunjungan` AS `k`
JOIN `pengguna` AS `p`
  ON `k`.`id_pengguna` = `p`.`id_pengguna`
GROUP BY
  CAST(`k`.`waktu` AS DATE),
  `p`.`id_pengguna`,
  `k`.`jalur`;
