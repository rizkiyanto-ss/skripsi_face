import json

import mysql.connector
import numpy as np

KONFIGURASI = {
    "host": "localhost",
    "user": "root",
    "password": "",         
    "database": "akses_perpustakaan",
}


def koneksi():
    return mysql.connector.connect(**KONFIGURASI)


def tambah_pengguna(nomor_identitas, nama, kategori, prodi=None, fakultas=None, uid_kartu=None):
    # PASTIKAN uid_kartu yang kosong diubah menjadi None (NULL)
    if uid_kartu is None or str(uid_kartu).strip() == "":
        uid_kartu = None
        
    db = koneksi()
    cur = db.cursor()
    cur.execute("SELECT id_pengguna FROM pengguna WHERE nomor_identitas = %s", (nomor_identitas,))
    baris = cur.fetchone()
    
    if baris:
        id_pengguna = baris[0]
        # Jika pengguna sudah ada, update datanya
        cur.execute(
            "UPDATE pengguna SET nama=%s, kategori=%s, prodi=%s, fakultas=%s, uid_kartu=%s WHERE id_pengguna=%s",
            (nama, kategori, prodi, fakultas, uid_kartu, id_pengguna))
    else:
        # Jika pengguna baru
        cur.execute(
            "INSERT INTO pengguna (nomor_identitas, nama, kategori, prodi, fakultas, uid_kartu) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (nomor_identitas, nama, kategori, prodi, fakultas, uid_kartu))
        id_pengguna = cur.lastrowid
        
    db.commit()
    cur.close()
    db.close()
    return id_pengguna


def simpan_encoding(id_pengguna, encoding):
    """Simpan satu encoding wajah (128 angka, bukan foto)."""
    teks = json.dumps([float(x) for x in encoding])
    db = koneksi()
    cur = db.cursor()
    cur.execute("INSERT INTO data_wajah (id_pengguna, encoding) VALUES (%s, %s)",
                (id_pengguna, teks))
    db.commit()
    cur.close()
    db.close()


def ambil_semua_encoding():
    """Kembalikan (daftar id_pengguna, daftar nama, daftar encoding numpy)."""
    db = koneksi()
    cur = db.cursor()
    cur.execute(
        "SELECT p.id_pengguna, p.nama, w.encoding "
        "FROM data_wajah w JOIN pengguna p ON p.id_pengguna = w.id_pengguna "
        "WHERE p.aktif = 1")
    id_list, nama_list, enc_list = [], [], []
    for id_pengguna, nama, teks in cur.fetchall():
        id_list.append(id_pengguna)
        nama_list.append(nama)
        enc_list.append(np.array(json.loads(teks)))
    cur.close()
    db.close()
    return id_list, nama_list, enc_list


def catat_kunjungan(id_pengguna, jalur, tujuan=None, jarak_wajah=None,
                    waktu_proses_ms=None):
    db = koneksi()
    cur = db.cursor()
    cur.execute(
        "INSERT INTO kunjungan (id_pengguna, jalur, tujuan, jarak_wajah, waktu_proses_ms) "
        "VALUES (%s, %s, %s, %s, %s)",
        (id_pengguna, jalur, tujuan, jarak_wajah, waktu_proses_ms))
    db.commit()
    cur.close()
    db.close()


def catat_ditolak(jalur, alasan, uid_kartu=None, jarak_wajah=None):
    db = koneksi()
    cur = db.cursor()
    cur.execute(
        "INSERT INTO log_ditolak (jalur, alasan, uid_kartu, jarak_wajah) "
        "VALUES (%s, %s, %s, %s)",
        (jalur, alasan, uid_kartu, jarak_wajah))
    db.commit()
    cur.close()
    db.close()


def nama_pengguna(id_pengguna):
    db = koneksi()
    cur = db.cursor()
    cur.execute("SELECT nama FROM pengguna WHERE id_pengguna = %s AND aktif = 1",
                (id_pengguna,))
    baris = cur.fetchone()
    cur.close()
    db.close()
    return baris[0] if baris else None


def cari_pengguna_uid(uid_kartu):
    """Cari pengguna dari UID kartu RFID. Kembalikan (id, nama) atau None."""
    db = koneksi()
    cur = db.cursor()
    cur.execute("SELECT id_pengguna, nama FROM pengguna WHERE uid_kartu = %s AND aktif = 1",
                (uid_kartu,))
    baris = cur.fetchone()
    cur.close()
    db.close()
    return baris
def cari_id_pengguna(nomor_identitas):
    """Cari ID pengguna berdasarkan NIM/NIDN."""
    db = koneksi()
    cur = db.cursor()
    cur.execute("SELECT id_pengguna FROM pengguna WHERE nomor_identitas = %s", (nomor_identitas,))
    baris = cur.fetchone()
    cur.close()
    db.close()
    return baris[0] if baris else None