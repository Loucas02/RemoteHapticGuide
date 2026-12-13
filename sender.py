
import socket
import time
import uuid

from config import (
    TARGET_IP,
    UDP_PORT,
    HEARTBEAT_INTERVAL,
    ACK_TIMEOUT
)

TARGET_PORT = UDP_PORT
TARGET = (TARGET_IP, TARGET_PORT)

last_heartbeat = float("-inf")
emergency_latched = False

pending_commands = {}

sock = socket.socket(
    socket.AF_INET,
    socket.SOCK_DGRAM
)

sock.setblocking(False)


def send_packet(message):

    try:
        sock.sendto(message.encode("utf-8"), TARGET)
        return True

    except OSError as error:
        print(f"UDP ERROR: {error}", flush=True)
        return False


def transmit_command(command):

    command_id = uuid.uuid4().hex

    message = f"CMD|{command_id}|{command}"

    if send_packet(message):

        pending_commands[command_id] = (
            command,
            time.monotonic()
        )

        print(f"UDP SENT: {command}", flush=True)


def send_command(command):

    if emergency_latched and command != "STOP":

        print(
            f"BLOCKED LOCALLY: {command}",
            flush=True
        )
        return

    transmit_command(command)


def send_emergency_stop():

    global emergency_latched

    emergency_latched = True

    transmit_command("EMERGENCY_STOP")

    print(
        "EMERGENCY STOP - MOVEMENT LOCKED",
        flush=True
    )


def receive_acknowledgments():

    while True:

        try:
            data, address = sock.recvfrom(1024)

        except BlockingIOError:
            break

        except OSError:
            break

        if address != TARGET:
            continue

        message = data.decode(
            "utf-8", errors="replace"
        )

        parts = message.split("|")

        if len(parts) != 3:
            continue

        message_type, command_id, status = parts

        if message_type != "ACK":
            continue

        if command_id not in pending_commands:
            continue

        command, sent_at = pending_commands.pop(
            command_id
        )

        rtt = (time.monotonic() - sent_at) * 1000

        print(
            f"ACK: {command} | "
            f"{status} | RTT: {rtt:.1f} ms",
            flush=True
        )


def check_ack_timeouts():

    now = time.monotonic()

    for command_id, value in list(
        pending_commands.items()
    ):

        command, sent_at = value

        if now - sent_at >= ACK_TIMEOUT:

            print(
                f"ACK TIMEOUT: {command}",
                flush=True
            )

            del pending_commands[command_id]


def send_heartbeat():

    global last_heartbeat

    receive_acknowledgments()
    check_ack_timeouts()

    now = time.monotonic()

    if now - last_heartbeat >= HEARTBEAT_INTERVAL:

        if emergency_latched:
            send_packet("HEARTBEAT_LOCKED")

        else:
            send_packet("HEARTBEAT")

        last_heartbeat = now
