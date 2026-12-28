import cv2

DAFTAR = [1, 2, 3, 4]   # nomor DSHOW yang tadi BERHASIL

for i in DAFTAR:
    cam = cv2.VideoCapture(i, cv2.CAP_DSHOW)
    print(f"Menampilkan kamera {i}. Tekan n = berikutnya, q = keluar")
    while True:
        ok, frame = cam.read()
        if not ok:
            print(f"Kamera {i} tidak bisa dibaca")
            break
        cv2.putText(frame, f"Kamera {i}", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        cv2.imshow("Pilih kamera", frame)
        tombol = cv2.waitKey(1) & 0xFF
        if tombol == ord("n"):
            break
        if tombol == ord("q"):
            cam.release()
            cv2.destroyAllWindows()
            raise SystemExit
    cam.release()

cv2.destroyAllWindows()