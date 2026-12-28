import time
import warnings
warnings.filterwarnings("ignore")

import cv2
import face_recognition

NOMOR_KAMERA = 2

cam = cv2.VideoCapture(NOMOR_KAMERA, cv2.CAP_DSHOW)
cam.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

for _ in range(15):          # pemanasan kamera
    cam.read()

# 1. Kecepatan kamera saja
n, mulai = 0, time.time()
while time.time() - mulai < 3:
    cam.read()
    n += 1
print(f"1. FPS kamera saja: {n / 3:.1f}")

ok, frame = cam.read()
rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

# 2. Waktu mencari wajah untuk beberapa pengaturan
for skala, upsample in [(1.0, 1), (0.5, 1), (0.5, 0), (0.25, 0)]:
    kecil = cv2.resize(rgb, (0, 0), fx=skala, fy=skala)
    t = time.time()
    for _ in range(5):
        lokasi = face_recognition.face_locations(kecil, number_of_times_to_upsample=upsample)
    ms = (time.time() - t) / 5 * 1000
    print(f"2. Cari wajah skala {skala}, upsample {upsample}: {ms:.0f} ms, wajah ditemukan: {len(lokasi)}")

# 3. Waktu menghitung encoding (gambar penuh)
lokasi = face_recognition.face_locations(rgb)
if lokasi:
    t = time.time()
    for _ in range(5):
        face_recognition.face_encodings(rgb, lokasi)
    print(f"3. Hitung encoding: {(time.time() - t) / 5 * 1000:.0f} ms")
else:
    print("3. Wajah tidak terlihat, ulangi dengan wajah di depan kamera")

cam.release()