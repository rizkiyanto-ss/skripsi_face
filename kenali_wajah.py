import multiprocessing as mp
import queue
import time
import warnings
import requests
import numpy as np
import cv2
warnings.filterwarnings("ignore")

import db
from uniface.detection import RetinaFace
from uniface.spoofing import MiniFASNet

# ================= KONFIGURASI =================
NOMOR_KAMERA = 0     
SKALA = 0.5          
AMBANG = 0.5         
URL_API = "http://127.0.0.1:5000/api/wajah"
JEDA_KIRIM = 10.0    

# ===============================================
# PROSES PEKERJA (MENGENALI WAJAH + ANTI-SPOOFING)
# ===============================================
def pekerja(antrian_masuk, antrian_keluar):
    import face_recognition
    
    # Inisialisasi model Anti-Spoofing
    detector = RetinaFace()
    spoofer = MiniFASNet()

    id_list, nama_list, enc_list = db.ambil_semua_encoding()
    if not enc_list:
        print("Belum ada data wajah di database.")
        return

    while True:
        frame = antrian_masuk.get()
        if frame is None:
            break

        # 1. Deteksi Wajah & Liveness (Anti-Spoofing)
        faces = detector.detect(frame)
        is_real = False
        spoof_confidence = 0.0
        
        if len(faces) > 0:
            # Ambil wajah pertama
            face = faces[0]
            result = spoofer.predict(frame, face.bbox)
            is_real = result.is_real
            spoof_confidence = result.confidence

        # 2. Pengenalan Wajah (Face Recognition)
        kecil = cv2.resize(frame, (0, 0), fx=SKALA, fy=SKALA)
        rgb_kecil = cv2.cvtColor(kecil, cv2.COLOR_BGR2RGB)
        lokasi_kecil = face_recognition.face_locations(rgb_kecil)
        lokasi = [(int(t / SKALA), int(r / SKALA), int(b / SKALA), int(l / SKALA))
                  for (t, r, b, l) in lokasi_kecil]

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        encodings = face_recognition.face_encodings(rgb, lokasi)

        baru = []
        for kotak, enc in zip(lokasi, encodings):
            jarak = face_recognition.face_distance(enc_list, enc)
            i = int(np.argmin(jarak))
            
            if jarak[i] < AMBANG:
                # Jika wajah dikenali di database
                if is_real:
                    label = f"{nama_list[i]} (REAL {spoof_confidence:.0%})"
                    warna = (0, 255, 0) # Hijau
                    baru.append((kotak, label, warna, id_list[i], True))
                else:
                    label = f"{nama_list[i]} (FAKE {spoof_confidence:.0%})"
                    warna = (0, 0, 255) # Merah
                    baru.append((kotak, label, warna, id_list[i], False))
            else:
                label = f"Tidak dikenal"
                warna = (0, 0, 255) 
                baru.append((kotak, label, warna, None, False))
                
        antrian_keluar.put(baru)

# ===============================================
# PROGRAM UTAMA
# ===============================================
def main():
    cam = cv2.VideoCapture(NOMOR_KAMERA, cv2.CAP_DSHOW)
    cam.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cam.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    
    if not cam.isOpened():
        print("Kamera tidak bisa dibuka.")
        return

    antrian_masuk = mp.Queue(maxsize=1)
    antrian_keluar = mp.Queue()
    proses = mp.Process(target=pekerja, args=(antrian_masuk, antrian_keluar), daemon=True)
    proses.start()

    hasil = []
    sibuk = False
    waktu_lalu = time.time()
    waktu_kirim = {} 

    print("Sistem Absensi Wajah + MiniFASNet Siap. Tekan 'q' untuk keluar.")

    while True:
        ok, frame = cam.read()
        if not ok:
            break

        if not sibuk:
            try:
                antrian_masuk.put_nowait(frame.copy())
                sibuk = True
            except queue.Full:
                pass
        
        try:
            hasil = antrian_keluar.get_nowait()
            sibuk = False
        except queue.Empty:
            pass

        sekarang = time.time()
        for entri in hasil:
            kotak, label, warna, id_pengguna, is_real = entri
            
            if id_pengguna is not None and is_real:
                # Hanya kirim ke API jika wajah ASLI
                if sekarang - waktu_kirim.get(id_pengguna, 0) >= JEDA_KIRIM:
                    waktu_kirim[id_pengguna] = sekarang
                    try:
                        r = requests.post(URL_API, json={
                            "id_pengguna": id_pengguna,
                            "jarak": 0.0, # Jarak face_recognition tidak dipakai di sini
                        }, timeout=2).json()
                        if r.get("dicatat"):
                            print(f"[API] {r.get('nama')} - Akses Diterima (Wajah Asli)")
                        else:
                            print(f"[API] {r.get('nama')} - Sudah absen hari ini.")
                    except requests.exceptions.RequestException:
                        print("[ERROR] API tidak merespons.")
            
            elif id_pengguna is not None and not is_real:
                # Jika wajah dikenali tapi FAKE (foto), catat penolakan
                if sekarang - waktu_kirim.get("fake", 0) >= JEDA_KIRIM:
                    waktu_kirim["fake"] = sekarang
                    print(f"[SECURITY] Terdeteksi Serangan Spoofing! Wajah Palsu ditolak.")
                    try:
                        requests.post("http://127.0.0.1:5000/api/ditolak", json={
                            "jalur": "WAJAH",
                            "alasan": "Spoofing Terdeteksi"
                        }, timeout=2)
                    except:
                        pass
            
            elif id_pengguna is None:
                # Wajah tidak dikenal
                if sekarang - waktu_kirim.get("tidak_dikenal", 0) >= JEDA_KIRIM:
                    waktu_kirim["tidak_dikenal"] = sekarang
                    try:
                        requests.post("http://127.0.0.1:5000/api/ditolak", json={
                            "jalur": "WAJAH",
                            "alasan": "Tidak dikenal"
                        }, timeout=2)
                        print("[API] Wajah tidak dikenal - Ditolak!")
                    except requests.exceptions.RequestException:
                        pass

        for (top, right, bottom, left), label, warna, _, _ in hasil:
            cv2.rectangle(frame, (left, top), (right, bottom), warna, 2)
            cv2.putText(frame, label, (left, top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, warna, 2)

        cv2.imshow("Absensi Wajah + MiniFASNet (q = keluar)", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cam.release()
    cv2.destroyAllWindows()
    proses.terminate()

if __name__ == "__main__":
    main()