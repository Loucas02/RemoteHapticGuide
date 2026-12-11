
import cv2
import mediapipe as mp
import time
from pathlib import Path

# Load MediaPipe model
model_path = Path(__file__).parent / "gesture_recognizer.task"

options = mp.tasks.vision.GestureRecognizerOptions(
    base_options=mp.tasks.BaseOptions(
        model_asset_buffer=model_path.read_bytes()
    ),
    running_mode=mp.tasks.vision.RunningMode.VIDEO,
    num_hands=1
)

# Hand skeleton connections
connections = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17)
]

# Initialize camera
cap = cv2.VideoCapture(0)

if not cap.isOpened():
    raise RuntimeError("Camera not available")

try:
    with mp.tasks.vision.GestureRecognizer.create_from_options(options) as recognizer:

        while True:
            success, frame = cap.read()

            if not success:
                break

            frame = cv2.flip(frame, 1)
            height, width = frame.shape[:2]

            # Convert image to RGB
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            mp_image = mp.Image(
                image_format=mp.ImageFormat.SRGB,
                data=rgb_frame
            )

            timestamp = time.monotonic_ns() // 1_000_000

            # Recognize hand gestures
            result = recognizer.recognize_for_video(
                mp_image, timestamp
            )

            gesture = "No hand detected"

            for hand in result.hand_landmarks:

                points = [
                    (int(lm.x * width), int(lm.y * height))
                    for lm in hand
                ]

                # Draw hand skeleton
                for start, end in connections:
                    cv2.line(
                        frame,
                        points[start],
                        points[end],
                        (0, 255, 0),
                        2
                    )

                # Draw 21 landmarks
                for index, point in enumerate(points):
                    cv2.circle(frame, point, 5, (0, 0, 255), -1)

                    cv2.putText(
                        frame, str(index), point,
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.4, (255, 255, 255), 1
                    )

            # Display recognized gesture
            if result.gestures and result.gestures[0]:
                category = result.gestures[0][0]
                gesture = f"{category.category_name} ({category.score:.0%})"

            cv2.putText(
                frame,
                gesture,
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9,
                (0, 255, 0),
                2
            )

            cv2.imshow("Remote Guide - Hand Tracking", frame)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

finally:
    cap.release()
    cv2.destroyAllWindows()
