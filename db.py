
import json

import mysql.connector
import numpy as np


# ==========================================
# KONFIGURASI DATABASE
# ==========================================

KONFIGURASI = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "akses_perpustakaan",
}


def koneksi():
    return mysql.connector.connect(**KONFIGURASI)


# ==========================================
# MANAJEMEN PENGGUNA
# ==========================================

def tambah_pengguna(
    nomor_identitas,
    nama,
    kategori,
    prodi=None,
    fakultas=None,
    uid_kartu=None
):
    """
    Registrasi manual pengguna melalui dashboard.
    Fungsi lama tetap dipertahankan.
    """

    if uid_kartu is None or str(uid_kartu).strip() == "":
        uid_kartu = None

    db = koneksi()
    cur = db.cursor()

    try:
        cur.execute(
            "SELECT id_pengguna FROM pengguna WHERE nomor_identitas = %s",
            (nomor_identitas,)
        )

        baris = cur.fetchone()

        if baris:
            id_pengguna = baris[0]

            cur.execute(
                """
                UPDATE pengguna
                SET nama=%s, kategori=%s, prodi=%s,
                    fakultas=%s, uid_kartu=%s
                WHERE id_pengguna=%s
                """,
                (
                    nama,
                    kategori,
                    prodi,
                    fakultas,
                    uid_kartu,
                    id_pengguna
                )
            )

        else:
            cur.execute(
                """
                INSERT INTO pengguna
                (nomor_identitas, nama, kategori, prodi,
                 fakultas, uid_kartu)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    nomor_identitas,
                    nama,
                    kategori,
                    prodi,
                    fakultas,
                    uid_kartu
                )
            )

            id_pengguna = cur.lastrowid

        db.commit()
        return id_pengguna

    except Exception:
        db.rollback()
        raise

    finally:
        cur.close()
        db.close()


# ==========================================
# REGISTRASI OTOMATIS RFID
# ==========================================

def tambah_pendaftaran_rfid(
    nim,
    nama,
    prodi,
    fakultas,
    uid_kartu
):
    """
    Menyimpan pendaftaran RFID baru dengan status menunggu.
    Tidak memperbarui data pengguna yang sudah terdaftar.
    """

    db_conn = koneksi()
    cur = db_conn.cursor()

    try:
        cur.execute(
            """
            SELECT id_pengguna
            FROM pengguna
            WHERE nomor_identitas = %s
               OR uid_kartu = %s
            """,
            (nim, uid_kartu)
        )

        if cur.fetchone():
            return False, "NIM atau UID sudah terdaftar."

        cur.execute(
            """
            INSERT INTO pengguna
            (
                nomor_identitas,
                nama,
                kategori,
                prodi,
                fakultas,
                uid_kartu,
                aktif,
                status_verifikasi
            )
            VALUES (%s, %s, 'mahasiswa', %s, %s, %s, 1, 'menunggu')
            """,
            (nim, nama, prodi, fakultas, uid_kartu)
        )

        db_conn.commit()

        return True, "Pendaftaran menunggu persetujuan admin."

    except Exception:
        db_conn.rollback()
        raise

    finally:
        cur.close()
        db_conn.close()


def ambil_pendaftaran_menunggu():
    """
    Mengambil daftar pendaftaran RFID
    yang belum disetujui admin.
    """

    db_conn = koneksi()
    cur = db_conn.cursor()

    try:
        cur.execute(
            """
            SELECT
                id_pengguna,
                nomor_identitas,
                nama,
                prodi,
                fakultas,
                uid_kartu,
                dibuat
            FROM pengguna
            WHERE status_verifikasi = 'menunggu'
            ORDER BY dibuat DESC
            """
        )

        return cur.fetchall()

    finally:
        cur.close()
        db_conn.close()


# ==========================================
# MANAJEMEN DATA WAJAH
# ==========================================

def simpan_encoding(id_pengguna, encoding):
    """Simpan satu encoding wajah (128 angka, bukan foto)."""

    teks = json.dumps([float(x) for x in encoding])

    db = koneksi()
    cur = db.cursor()

    try:
        cur.execute(
            """
            INSERT INTO data_wajah (id_pengguna, encoding)
            VALUES (%s, %s)
            """,
            (id_pengguna, teks)
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        cur.close()
        db.close()


def ambil_semua_encoding():
    """Kembalikan daftar ID, nama, dan encoding wajah."""

    db = koneksi()
    cur = db.cursor()

    try:
        cur.execute(
            """
            SELECT p.id_pengguna, p.nama, w.encoding
            FROM data_wajah w
            JOIN pengguna p
                ON p.id_pengguna = w.id_pengguna
            WHERE p.aktif = 1
              AND p.status_verifikasi = 'disetujui'
            """
        )

        id_list = []
        nama_list = []
        enc_list = []

        for id_pengguna, nama, teks in cur.fetchall():
            id_list.append(id_pengguna)
            nama_list.append(nama)
            enc_list.append(np.array(json.loads(teks)))

        return id_list, nama_list, enc_list

    finally:
        cur.close()
        db.close()


# ==========================================
# MANAJEMEN KUNJUNGAN
# ==========================================

def catat_kunjungan(
    id_pengguna,
    jalur,
    tujuan=None,
    jarak_wajah=None,
    waktu_proses_ms=None
):
    db = koneksi()
    cur = db.cursor()

    try:
        cur.execute(
            """
            INSERT INTO kunjungan
            (
                id_pengguna,
                jalur,
                tujuan,
                jarak_wajah,
                waktu_proses_ms
            )
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                id_pengguna,
                jalur,
                tujuan,
                jarak_wajah,
                waktu_proses_ms
            )
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        cur.close()
        db.close()


def catat_ditolak(
    jalur,
    alasan,
    uid_kartu=None,
    jarak_wajah=None
):
    db = koneksi()
    cur = db.cursor()

    try:
        cur.execute(
            """
            INSERT INTO log_ditolak
            (jalur, alasan, uid_kartu, jarak_wajah)
            VALUES (%s, %s, %s, %s)
            """,
            (jalur, alasan, uid_kartu, jarak_wajah)
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        cur.close()
        db.close()


# ==========================================
# PENCARIAN PENGGUNA
# ==========================================

def nama_pengguna(id_pengguna):
    db = koneksi()
    cur = db.cursor()

    try:
        cur.execute(
            """
            SELECT nama
            FROM pengguna
            WHERE id_pengguna = %s
              AND aktif = 1
              AND status_verifikasi = 'disetujui'
            """,
            (id_pengguna,)
        )

        baris = cur.fetchone()

        return baris[0] if baris else None

    finally:
        cur.close()
        db.close()


def cari_pengguna_uid(uid_kartu):
    """
    Cari pengguna berdasarkan UID RFID.
    Hanya pengguna aktif dan disetujui yang dapat ditemukan.
    """

    db = koneksi()
    cur = db.cursor()

    try:
        cur.execute(
            """
            SELECT id_pengguna, nama
            FROM pengguna
            WHERE uid_kartu = %s
              AND aktif = 1
              AND status_verifikasi = 'disetujui'
            """,
            (uid_kartu,)
        )

        return cur.fetchone()

    finally:
        cur.close()
        db.close()


def cari_id_pengguna(nomor_identitas):
    """Cari ID pengguna berdasarkan NIM/NIDN."""

    db = koneksi()
    cur = db.cursor()

    try:
        cur.execute(
            """
            SELECT id_pengguna
            FROM pengguna
            WHERE nomor_identitas = %s
            """,
            (nomor_identitas,)
        )

        baris = cur.fetchone()

        return baris[0] if baris else None

    finally:
        cur.close()
        db.close()
