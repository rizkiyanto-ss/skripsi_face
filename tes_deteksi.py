import time
import warnings
warnings.filterwarnings("ignore")

import cv2
import face_recognition

NOMOR_KAMERA = 2
SKALA = 0.5          # perkecil gambar untuk deteksi (0.5 = setengah ukuran)
LEWATI_FRAME = 2     # deteksi dijalankan tiap 2 gambar

cam = cv2.VideoCapture(NOMOR_KAMERA, cv2.CAP_DSHOW)
cam.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
cam.set(cv2.CAP_PROP_BUFFERSIZE, 1)

if not cam.isOpened():
    print("Kamera tidak bisa dibuka")
    raise SystemExit

kotak = []
nomor = 0
waktu_lalu = time.time()

while True:
    ok, frame = cam.read()
    if not ok:
        print("Gagal membaca gambar dari kamera")
        break

    if nomor % LEWATI_FRAME == 0:
        kecil = cv2.resize(frame, (0, 0), fx=SKALA, fy=SKALA)
        rgb = cv2.cvtColor(kecil, cv2.COLOR_BGR2RGB)
        lokasi = face_recognition.face_locations(rgb)
        kotak = [(int(t / SKALA), int(r / SKALA), int(b / SKALA), int(l / SKALA))
                 for (t, r, b, l) in lokasi]
    nomor += 1

    for (top, right, bottom, left) in kotak:
        cv2.rectangle(frame, (left, top), (right, bottom), (0, 255, 0), 2)

    sekarang = time.time()
    fps = 1 / (sekarang - waktu_lalu)
    waktu_lalu = sekarang
    cv2.putText(frame, f"FPS: {fps:.0f}", (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

    cv2.imshow("Tes deteksi wajah (q = keluar)", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cam.release()
cv2.destroyAllWindows()