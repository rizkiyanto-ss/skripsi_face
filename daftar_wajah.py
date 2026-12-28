import warnings
warnings.filterwarnings("ignore")

import cv2
import face_recognition

import db

NOMOR_KAMERA = 0      # ganti sesuai hasil cari_kamera.py
JUMLAH_SAMPEL = 5
KATEGORI = {"1": "mahasiswa", "2": "dosen", "3": "karyawan", "4": "nonanggota"}

print("=== Pendaftaran wajah ===")
nomor_identitas = input("Nomor identitas (NIM/NIDN/NIK): ").strip()
nama = input("Nama: ").strip()
print("Kategori: 1=mahasiswa  2=dosen  3=karyawan  4=nonanggota")
kategori = KATEGORI.get(input("Pilih kategori (1-4): ").strip(), "mahasiswa")
prodi = input("Program studi (kosongkan kalau tidak ada): ").strip() or None

if not nomor_identitas or not nama:
    print("Nomor identitas dan nama wajib diisi")
    raise SystemExit

cam = cv2.VideoCapture(NOMOR_KAMERA, cv2.CAP_DSHOW)
cam.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

if not cam.isOpened():
    print("Kamera tidak bisa dibuka")
    raise SystemExit

sampel = []
while len(sampel) < JUMLAH_SAMPEL:
    ok, frame = cam.read()
    if not ok:
        break
    tampil = frame.copy()
    teks = f"{nama}: {len(sampel)}/{JUMLAH_SAMPEL}  SPASI=ambil  q=selesai"
    cv2.putText(tampil, teks, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    cv2.imshow("Daftar wajah", tampil)

    tombol = cv2.waitKey(1) & 0xFF
    if tombol == ord("q"):
        break
    if tombol == 32:  # tombol spasi
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        lokasi = face_recognition.face_locations(rgb)
        if len(lokasi) != 1:
            print("Harus tepat satu wajah di gambar. Coba lagi.")
            continue
        enc = face_recognition.face_encodings(rgb, lokasi)[0]
        sampel.append(enc)
        print(f"Sampel {len(sampel)} diambil")

cam.release()
cv2.destroyAllWindows()

if sampel:
    id_pengguna = db.tambah_pengguna(nomor_identitas, nama, kategori, prodi)
    for enc in sampel:
        db.simpan_encoding(id_pengguna, enc)
    print(f"{len(sampel)} sampel untuk '{nama}' (id {id_pengguna}) disimpan di database")
else:
    print("Tidak ada sampel yang disimpan")