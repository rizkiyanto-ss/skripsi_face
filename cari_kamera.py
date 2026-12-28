import cv2

for nama, backend in [("DSHOW", cv2.CAP_DSHOW), ("MSMF", cv2.CAP_MSMF)]:
    for i in range(4):
        cam = cv2.VideoCapture(i, backend)
        if cam.isOpened():
            ok, frame = cam.read()
            if ok:
                print(f"{nama} kamera {i}: BERHASIL, ukuran {frame.shape[1]}x{frame.shape[0]}, kecerahan {frame.mean():.0f}")
            else:
                print(f"{nama} kamera {i}: terbuka tapi tidak bisa baca gambar")
        else:
            print(f"{nama} kamera {i}: tidak ada")
        cam.release()