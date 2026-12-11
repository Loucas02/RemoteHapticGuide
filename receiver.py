
import socket
from datetime import datetime

HOST = "0.0.0.0"
PORT = 5005

VALID_COMMANDS = {
    "LEFT",
    "RIGHT",
    "STOP",
    "FORWARD"
}

sock = socket.socket(
    socket.AF_INET,
    socket.SOCK_DGRAM
)

sock.bind((HOST, PORT))

print("==============================")
print("REMOTE HAPTIC GUIDE - RECEIVER")
print("==============================")
print(f"Listening on port {PORT}...")
print("Waiting for commands...\n")

try:
    while True:

        data, address = sock.recvfrom(1024)

        command = data.decode(
            "utf-8", errors="replace"
        ).strip()

        timestamp = datetime.now().strftime(
            "%H:%M:%S"
        )

        if command in VALID_COMMANDS:

            print(
                f"[{timestamp}] RECEIVED: {command}",
                flush=True
            )

        else:

            print(
                f"[{timestamp}] INVALID COMMAND: {command}"
            )

except KeyboardInterrupt:
    print("\nReceiver stopped.")

finally:
    sock.close()
