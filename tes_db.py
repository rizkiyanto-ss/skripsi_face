import numpy as np
import db

print("1. Menyambung ke database...")
d = db.koneksi()
d.close()
print("   Berhasil tersambung")

print("2. Menambah pengguna uji...")
id_uji = db.tambah_pengguna("TES-001", "Pengguna Uji", "mahasiswa", "Teknologi Informasi")
print(f"   id_pengguna = {id_uji}")

print("3. Menyimpan encoding uji...")
db.simpan_encoding(id_uji, np.random.rand(128))

print("4. Membaca semua encoding...")
ids, namas, encs = db.ambil_semua_encoding()
print(f"   {len(encs)} encoding terbaca, bentuk tiap encoding: {encs[0].shape}")

print("5. Mencatat kunjungan dan penolakan uji...")
db.catat_kunjungan(id_uji, "WAJAH", jarak_wajah=0.35, waktu_proses_ms=120)
db.catat_ditolak("WAJAH", "UJI tes_db", jarak_wajah=0.71)

print("6. Membersihkan data uji...")
d = db.koneksi()
cur = d.cursor()
cur.execute("DELETE FROM kunjungan WHERE id_pengguna = %s", (id_uji,))
cur.execute("DELETE FROM log_ditolak WHERE alasan = 'UJI tes_db'")
cur.execute("DELETE FROM pengguna WHERE id_pengguna = %s", (id_uji,))
d.commit()
cur.close()
d.close()
print("SELESAI: semua tahap berhasil")