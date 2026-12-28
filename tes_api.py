import requests
import db

URL = "http://127.0.0.1:5000/api"

print("1. Ping API...")
print("  ", requests.get(f"{URL}/ping", timeout=5).json())

d = db.koneksi()
cur = d.cursor()
cur.execute("SELECT id_pengguna, nama FROM pengguna ORDER BY id_pengguna LIMIT 1")
baris = cur.fetchone()
cur.close()
d.close()
if baris is None:
    print("Belum ada pengguna. Jalankan daftar_wajah.py dulu.")
    raise SystemExit
id_pengguna, nama = baris

print(f"2. Kirim kunjungan wajah untuk {nama}...")
r1 = requests.post(f"{URL}/wajah", json={"id_pengguna": id_pengguna, "jarak": 0.35,
                                         "waktu_proses_ms": 120, "tujuan": "UJI API"}, timeout=5).json()
print("  ", r1)

print("3. Kirim lagi segera (harus tidak dicatat dua kali)...")
r2 = requests.post(f"{URL}/wajah", json={"id_pengguna": id_pengguna, "tujuan": "UJI API"}, timeout=5).json()
print("  ", r2)

print("4. Cek perintah buka untuk ESP32 (pertama True, kedua False)...")
print("  ", requests.get(f"{URL}/perintah", timeout=5).json())
print("  ", requests.get(f"{URL}/perintah", timeout=5).json())

print("5. Kartu RFID tidak terdaftar (harus ditolak)...")
print("  ", requests.post(f"{URL}/rfid", json={"uid": "UJI-UID"}, timeout=5).json())

print("6. Wajah tidak dikenal (harus ditolak)...")
print("  ", requests.post(f"{URL}/ditolak", json={"jalur": "WAJAH", "alasan": "UJI API", "jarak": 0.71}, timeout=5).json())

print("7. Membersihkan data uji...")
d = db.koneksi()
cur = d.cursor()
cur.execute("DELETE FROM kunjungan WHERE tujuan = 'UJI API'")
cur.execute("DELETE FROM log_ditolak WHERE alasan = 'UJI API' OR uid_kartu = 'UJI-UID'")
d.commit()
cur.close()
d.close()
print("SELESAI")