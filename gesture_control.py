
import argparse
import cv2
import mediapipe as mp
import numpy as np
import time
from pathlib import Path

from mqtt_link import add_mqtt_arguments, link_from_args
from protocol import CommandEncoder, HEARTBEAT_INTERVAL, HeldGestureTracker
from config import HOLD_TIME, RESET_TIME

# ==========================
# SETTINGS
# ==========================

parser = argparse.ArgumentParser(description="Guide: gesture control")
parser.add_argument(
    "--mode",
    choices=["single", "mqtt"],
    default="single",
    help="single: UDP to a vest on this computer (default); "
         "mqtt: through a broker to a vest on another computer",
)
add_mqtt_arguments(parser)
args = parser.parse_args()

MQTT_MODE = args.mode == "mqtt"

MIN_CONFIDENCE = 0.75

model_path = Path(__file__).parent / "gesture_recognizer.task"

options = mp.tasks.vision.GestureRecognizerOptions(
    base_options=mp.tasks.BaseOptions(
        model_asset_buffer=model_path.read_bytes()
    ),
    running_mode=mp.tasks.vision.RunningMode.VIDEO,
    num_hands=1
)

connections = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17)
]

# ==========================
# FINGER ANGLE
# ==========================

def joint_angle(a, b, c):

    ba = a - b
    bc = c - b

    denominator = np.linalg.norm(ba) * np.linalg.norm(bc)

    if denominator < 1e-8:
        return 0

    cosine = np.dot(ba, bc) / denominator

    return np.degrees(
        np.arccos(np.clip(cosine, -1.0, 1.0))
    )


# ==========================
# GESTURE CLASSIFICATION
# ==========================


def recognize_command(result, width, height):

    if not result.hand_landmarks:
        return "NONE"

    if not result.hand_world_landmarks:
        return "NONE"

    hand = result.hand_landmarks[0]

    world = np.array([
        [lm.x, lm.y, lm.z]
        for lm in result.hand_world_landmarks[0]
    ])

    # MediaPipe classification
    gesture_name = "None"
    confidence = 0.0

    if result.gestures and result.gestures[0]:
        category = result.gestures[0][0]
        gesture_name = category.category_name
        confidence = category.score

    # Finger extension detection
    def finger_extended(mcp, pip, dip, tip):

        pip_angle = joint_angle(
            world[mcp], world[pip], world[dip]
        )

        dip_angle = joint_angle(
            world[pip], world[dip], world[tip]
        )

        return pip_angle > 140 and dip_angle > 135

    index_open = finger_extended(5, 6, 7, 8)
    middle_open = finger_extended(9, 10, 11, 12)
    ring_open = finger_extended(13, 14, 15, 16)
    pinky_open = finger_extended(17, 18, 19, 20)

    open_fingers = sum([
        index_open,
        middle_open,
        ring_open,
        pinky_open
    ])

    # ==========================
    # STOP
    # ==========================

    if open_fingers == 4:
        return "STOP"

    if (
        gesture_name == "Open_Palm"
        and confidence >= 0.55
        and open_fingers >= 3
    ):
        return "STOP"

    # ==========================
    # LEFT AND RIGHT
    # ==========================

    if (
        index_open
        and not middle_open
        and not ring_open
        and not pinky_open
    ):

        dx = (hand[8].x - hand[5].x) * width
        dy = (hand[8].y - hand[5].y) * height

        # Estimate hand size
        palm_size = np.hypot(
            (hand[9].x - hand[0].x) * width,
            (hand[9].y - hand[0].y) * height
        )

        # Mostly horizontal direction
        if (
            abs(dx) > 1.15 * abs(dy)
            and abs(dx) > 0.35 * palm_size
        ):

            if dx < 0:
                return "LEFT"
            else:
                return "RIGHT"

    # ==========================
    # FORWARD
    # ==========================

    if (
        gesture_name == "Closed_Fist"
        and confidence >= MIN_CONFIDENCE
        and open_fingers == 0
    ):
        return "FORWARD"

    return "NONE"

# ==========================
# CAMERA AND STATE
# ==========================

cap = cv2.VideoCapture(0)

if not cap.isOpened():
    raise RuntimeError("Camera not available")

candidate = "NONE"
candidate_since = time.monotonic()

last_sent = "NONE"
last_confirmed = "NONE"
last_timestamp = -1

# ==========================
# SINGLE-COMPUTER MODE (UDP)
# ==========================

def single_step(command, now):
    """Sends each confirmed command once, as one event."""

    global candidate, candidate_since, last_sent, last_confirmed

    # Reset timer when gesture changes
    if command != candidate:

        candidate = command
        candidate_since = now

    elapsed = now - candidate_since

    # Rearm after a neutral gesture
    if candidate == "NONE":

        progress = 0

        if elapsed >= RESET_TIME:
            last_sent = "NONE"

    else:

        progress = min(elapsed / HOLD_TIME, 1.0)

        # Confirm stable gesture only once
        if elapsed >= HOLD_TIME:

            if candidate != last_sent:

                last_sent = candidate
                last_confirmed = candidate

                print(
                    f"COMMAND CONFIRMED: {candidate}",
                    flush=True
                )
                send_command(candidate)

    return progress


# ==========================
# TWO-COMPUTER MODE (MQTT)
# ==========================

def mqtt_step(command, now):
    """Publishes the held command as a state, repeated as a heartbeat."""

    global last_confirmed, published_state, last_publish
    global broker_text, vest_presence, vest_status_text

    for event in link.poll():

        if event[0] == "connection":
            broker_text = (
                "connected" if event[1]
                else f"disconnected ({event[2]})"
            )
            print(f"MQTT: {broker_text}", flush=True)

        elif event[0] == "presence":
            vest_presence = event[1]
            print(f"MQTT: vest {vest_presence}", flush=True)

        elif event[0] == "status":
            vest_status_text = (
                f"{event[1].get('state', '?')} "
                f"({event[1].get('reason', '?')})"
            )

    last_confirmed = (
        "EMERGENCY_STOP" if estop_latched
        else tracker.update(command, now)
    )

    # Publishing from the frame loop means a frozen camera or recognizer
    # also stops the heartbeat, so the vest falls back to its safe state.
    changed = last_confirmed != published_state

    if changed or now - last_publish >= HEARTBEAT_INTERVAL:

        if changed:
            print(f"STATE: {last_confirmed}", flush=True)

        link.publish_command(encoder.encode(last_confirmed))
        published_state = last_confirmed
        last_publish = now

    return tracker.progress(now)


if MQTT_MODE:

    link = link_from_args(args, role="guide")
    encoder = CommandEncoder()
    tracker = HeldGestureTracker(HOLD_TIME, RESET_TIME)

    published_state = None
    last_publish = 0.0
    estop_latched = False

    broker_text = "connecting..."
    vest_presence = "unknown"
    vest_status_text = "-"

    print(f"MQTT: connecting to {link.describe()}", flush=True)
    link.start()

else:

    from sender import (
        send_command,
        send_heartbeat,
        send_emergency_stop
    )

# ==========================
# MAIN LOOP
# ==========================

try:

    with mp.tasks.vision.GestureRecognizer.create_from_options(options) as recognizer:

        while True:

            success, frame = cap.read()

            if not success:
                break

            frame = cv2.flip(frame, 1)

            height, width = frame.shape[:2]

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            mp_image = mp.Image(
                image_format=mp.ImageFormat.SRGB,
                data=rgb
            )

            timestamp = time.monotonic_ns() // 1_000_000
            timestamp = max(timestamp, last_timestamp + 1)
            last_timestamp = timestamp

            result = recognizer.recognize_for_video(
                mp_image, timestamp
            )

            command = recognize_command(
                result, width, height
            )

            if not MQTT_MODE:
                send_heartbeat()

            now = time.monotonic()

            progress = (
                mqtt_step(command, now) if MQTT_MODE
                else single_step(command, now)
            )

            # ==========================
            # DRAW HAND
            # ==========================

            for hand in result.hand_landmarks:

                points = [
                    (int(lm.x * width), int(lm.y * height))
                    for lm in hand
                ]

                for start, end in connections:

                    cv2.line(
                        frame,
                        points[start],
                        points[end],
                        (0, 255, 0),
                        2
                    )

                for point in points:

                    cv2.circle(
                        frame, point, 5,
                        (0, 0, 255), -1
                    )

                # Index finger vector
                cv2.arrowedLine(
                    frame,
                    points[5],
                    points[8],
                    (255, 255, 0),
                    3
                )

            # ==========================
            # USER INTERFACE
            # ==========================

            cv2.rectangle(
                frame,
                (0, 0),
                (width, 195 if MQTT_MODE else 135),
                (25, 25, 25),
                -1
            )

            cv2.putText(
                frame,
                f"Detected: {command}",
                (15, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (255, 255, 255),
                2
            )

            cv2.putText(
                frame,
                f"{'Sending' if MQTT_MODE else 'Last confirmed'}: "
                f"{last_confirmed}",
                (15, 65),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 0),
                2
            )

            # Progress bar
            bar_width = min(300, width - 30)

            cv2.rectangle(
                frame,
                (15, 85),
                (15 + bar_width, 105),
                (75, 75, 75),
                -1
            )

            cv2.rectangle(
                frame,
                (15, 85),
                (15 + int(bar_width * progress), 105),
                (0, 200, 0),
                -1
            )

            cv2.putText(
                frame,
                f"Validation: {int(progress * 100)}%",
                (15, 127),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                1
            )

            if MQTT_MODE:

                vest_ok = vest_presence == "online"

                cv2.putText(
                    frame,
                    f"Broker: {broker_text} | Vest: {vest_presence}",
                    (15, 157),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (0, 255, 0) if vest_ok else (0, 0, 255),
                    1
                )

                cv2.putText(
                    frame,
                    f"Vest status: {vest_status_text}",
                    (15, 182),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 255, 255),
                    1
                )

            cv2.imshow(
                "Remote Haptic Guide - Gesture Control",
                frame
            )

            key = cv2.waitKey(1) & 0xFF

            if key == ord("e"):

                if MQTT_MODE:
                    if not estop_latched:
                        estop_latched = True
                        print(
                            "EMERGENCY STOP - MOVEMENT LOCKED",
                            flush=True
                        )
                else:
                    send_emergency_stop()

            elif key == ord("q"):
                break

finally:

    cap.release()
    cv2.destroyAllWindows()

    if MQTT_MODE:
        link.close()
