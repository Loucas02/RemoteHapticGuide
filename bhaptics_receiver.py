
import asyncio
import socket
import os
import time

from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

import bhaptics_python

from config import (
    RECEIVER_HOST,
    UDP_PORT,
    CONNECTION_TIMEOUT,
    HAPTIC_EVENTS
)

HOST = RECEIVER_HOST
PORT = UDP_PORT

load_dotenv(Path(__file__).parent / ".env")

APP_ID = os.getenv("BHAPTICS_APP_ID")
API_KEY = os.getenv("BHAPTICS_API_KEY")

EVENTS = HAPTIC_EVENTS


def log(message):

    timestamp = datetime.now().strftime(
        "%H:%M:%S.%f"
    )[:-3]

    print(f"[{timestamp}] {message}", flush=True)


async def play_command(command):

    try:

        await bhaptics_python.stop_all()

        request_id = await bhaptics_python.play_event(
            EVENTS[command]
        )

        log(f"EVENT: {EVENTS[command]}")
        log(f"REQUEST ID: {request_id}")

        if request_id == -1:
            return "SDK_ERROR"

        return "REQUESTED"

    except Exception as error:

        log(f"SDK ERROR: {error}")
        return "SDK_ERROR"


async def safety_stop():

    log("FAIL-SAFE ACTIVATED")

    status = await play_command("STOP")

    log(f"Safety STOP: {status}")

    return status


async def send_ack(
    loop, sock, address, command_id, status
):

    message = f"ACK|{command_id}|{status}"

    try:

        await loop.sock_sendto(
            sock,
            message.encode("utf-8"),
            address
        )

        log(f"ACK SENT: {status}")

    except OSError as error:

        log(f"ACK SEND ERROR: {error}")


async def main():

    print("=" * 50)
    print("REMOTE HAPTIC GUIDE - ACK RECEIVER")
    print("=" * 50)

    if not APP_ID or not API_KEY:

        log("ERROR: Missing credentials")
        return

    initialized = await bhaptics_python.registry_and_initialize(
        APP_ID,
        API_KEY,
        ""
    )

    if not initialized:

        log("SDK initialization failed")
        return

    log("bHaptics SDK initialized successfully")

    sock = socket.socket(
        socket.AF_INET,
        socket.SOCK_DGRAM
    )

    last_heartbeat = None
    connected = False
    safety_locked = False
    emergency_applied = False

    try:

        sock.bind((HOST, PORT))
        sock.setblocking(False)

        loop = asyncio.get_running_loop()

        log(f"Listening on {HOST}:{PORT}")
        log("Waiting for guide connection...")

        while True:

            now = time.monotonic()

            # CONNECTION WATCHDOG

            if connected and last_heartbeat is not None:

                if now - last_heartbeat >= CONNECTION_TIMEOUT:

                    connected = False
                    safety_locked = True

                    log("CONNECTION LOST")

                    await safety_stop()

                    log("Movement commands blocked")
                    log("Restart required")

            # RECEIVE MESSAGE

            try:

                data, address = await asyncio.wait_for(
                    loop.sock_recvfrom(sock, 1024),
                    timeout=0.1
                )

            except asyncio.TimeoutError:
                continue

            message = data.decode(
                "utf-8",
                errors="replace"
            ).strip()

            # HEARTBEAT

            if message in (
                "HEARTBEAT",
                "HEARTBEAT_LOCKED"
            ):

                last_heartbeat = time.monotonic()

                if not connected:

                    connected = True

                    if safety_locked:

                        log("CONNECTION RESTORED")
                        log("Safety lock remains active")

                    else:

                        log("GUIDE CONNECTED")

                if message == "HEARTBEAT_LOCKED":

                    safety_locked = True

                    if not emergency_applied:

                        log("EMERGENCY LOCK VIA HEARTBEAT")

                        status = await safety_stop()

                        emergency_applied = (
                            status == "REQUESTED"
                        )

                continue

            # PARSE COMMAND

            parts = message.split("|")

            if len(parts) != 3:

                log("Invalid message")
                continue

            message_type, command_id, command = parts

            if message_type != "CMD":
                continue

            # EMERGENCY STOP

            if command == "EMERGENCY_STOP":

                safety_locked = True

                log("EMERGENCY STOP RECEIVED")

                if not emergency_applied:

                    status = await safety_stop()

                    emergency_applied = (
                        status == "REQUESTED"
                    )

                else:

                    status = "REQUESTED"

                log("EMERGENCY LOCK ACTIVE")

                await send_ack(
                    loop, sock, address,
                    command_id, status
                )

                continue

            # COMMAND VALIDATION

            if command not in EVENTS:

                log("Invalid command")
                continue

            if not connected and command != "STOP":

                log(f"BLOCKED: {command} - No link")

                await send_ack(
                    loop, sock, address,
                    command_id, "BLOCKED_NO_LINK"
                )

                continue

            if safety_locked and command != "STOP":

                log(f"BLOCKED: {command} - Safety lock")

                await send_ack(
                    loop, sock, address,
                    command_id, "BLOCKED_LOCKED"
                )

                continue

            # EXECUTE COMMAND

            log(f"RECEIVED: {command}")

            status = await play_command(command)

            if status == "SDK_ERROR":

                safety_locked = True

                log("SDK failure - Safety lock active")

                if command != "STOP":
                    await safety_stop()

            # SEND ACK

            await send_ack(
                loop, sock, address,
                command_id, status
            )

    finally:

        sock.close()

        try:
            await bhaptics_python.stop_all()

        finally:
            await bhaptics_python.close()

        log("Receiver disconnected")


if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("\nReceiver stopped.")
