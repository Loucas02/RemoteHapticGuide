
import asyncio
import socket
import os

from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

import bhaptics_python

# ==========================
# CONFIGURATION
# ==========================

HOST = "127.0.0.1"
PORT = 5005

load_dotenv(Path(__file__).parent / ".env")

APP_ID = os.getenv("BHAPTICS_APP_ID")
API_KEY = os.getenv("BHAPTICS_API_KEY")

# ==========================
# COMMAND TO EVENT MAPPING
# ==========================

EVENTS = {
    "LEFT": "navigate_left",
    "RIGHT": "navigate_right",
    "STOP": "navigate_stop",
    "FORWARD": "navigate_forward"
}

# ==========================
# MAIN
# ==========================

async def main():

    print("=" * 50)
    print("REMOTE HAPTIC GUIDE - BHAPTICS RECEIVER")
    print("=" * 50)

    if not APP_ID or not API_KEY:

        print("ERROR: Missing credentials.")
        return

    initialized = await bhaptics_python.registry_and_initialize(
        APP_ID,
        API_KEY,
        ""
    )

    if not initialized:

        print("ERROR: SDK initialization failed.")
        return

    print("bHaptics SDK initialized successfully.")

    sock = socket.socket(
        socket.AF_INET,
        socket.SOCK_DGRAM
    )

    try:

        sock.bind((HOST, PORT))
        sock.setblocking(False)

        loop = asyncio.get_running_loop()

        print(f"Listening on {HOST}:{PORT}")
        print("Waiting for gesture commands...")
        print("Press Ctrl+C to exit.\n")

        while True:

            data, address = await loop.sock_recvfrom(
                sock, 1024
            )

            command = data.decode(
                "utf-8",
                errors="replace"
            ).strip()

            timestamp = datetime.now().strftime(
                "%H:%M:%S.%f"
            )[:-3]

            if command not in EVENTS:

                print(f"[{timestamp}] Invalid command")
                continue

            event = EVENTS[command]

            print(
                f"[{timestamp}] RECEIVED: {command}",
                flush=True
            )

            # Stop the previous pattern
            await bhaptics_python.stop_all()

            # Play the official haptic event
            request_id = await bhaptics_python.play_event(
                event
            )

            print(f"EVENT: {event}")
            print(f"REQUEST ID: {request_id}\n")

    finally:

        sock.close()

        try:
            await bhaptics_python.stop_all()
        finally:
            await bhaptics_python.close()

        print("Receiver disconnected.")


if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("\nReceiver stopped.")
