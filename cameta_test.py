
import cv2

cap = cv2.VideoCapture(0)

if not cap.isOpened():
    print("Error: Camera not available.")
    exit()

while True:
    success, frame = cap.read()

    if not success:
        break

    frame = cv2.flip(frame, 1)
    cv2.imshow("Remote Haptic Guide - Camera Test", frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()
