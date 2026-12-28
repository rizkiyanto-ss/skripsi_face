import cv2

cam = cv2.VideoCapture(2)
while True:
    ok, frame = cam.read()
    if not ok:
        print("Webcam tidak terbaca")
        break
    cv2.imshow("Tes webcam (tekan q untuk keluar)", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break
cam.release()
cv2.destroyAllWindows()