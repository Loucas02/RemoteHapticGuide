
import socket

TARGET_IP = "127.0.0.1"
TARGET_PORT = 5005

sock = socket.socket(
    socket.AF_INET,
    socket.SOCK_DGRAM
)


def send_command(command):

    message = command.encode("utf-8")

    sock.sendto(
        message,
        (TARGET_IP, TARGET_PORT)
    )

    print(f"UDP SENT: {command}", flush=True)
