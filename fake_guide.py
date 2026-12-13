"""Stands in for the guide in MQTT mode, so the vest can be tested without a
camera. Type a command and press Enter; it is published as the guide's state
until you type another one."""

import argparse
import os
import threading
import time

from mqtt_link import add_mqtt_arguments, link_from_args
from protocol import CommandEncoder, HEARTBEAT_INTERVAL

KEYS = {
    "l": "LEFT",
    "r": "RIGHT",
    "s": "STOP",
    "f": "FORWARD",
    "n": "NONE",
}

HELP = """
  l / r / s / f / n   LEFT / RIGHT / STOP / FORWARD / NONE
  e                   emergency stop (latched until restart)
  p                   pause or resume the heartbeat (simulates lost messages)
  x                   crash: exit without disconnecting (tests the Last Will)
  q                   quit cleanly
"""

parser = argparse.ArgumentParser(description="Fake guide for testing the vest")
add_mqtt_arguments(parser)
parser.add_argument(
    "--script",
    action="store_true",
    help="Cycle through every command automatically instead of reading "
         "the keyboard",
)
parser.add_argument(
    "--step",
    type=float,
    default=3.0,
    help="Seconds per command with --script (default: 3)",
)
args = parser.parse_args()

link = link_from_args(args, role="guide")
encoder = CommandEncoder()

state = "NONE"
estop = False
paused = False
running = True


def heartbeat():
    published = None
    last_publish = 0.0
    last_status = None

    while running:
        for event in link.poll():
            if event[0] == "connection":
                print(f"[broker] {'connected' if event[1] else event[2]}",
                      flush=True)
            elif event[0] == "presence":
                print(f"[vest] {event[1]}", flush=True)
            elif event[0] == "status":
                status = event[1]
                key = (status.get("state"), status.get("reason"))
                if key == last_status:
                    continue
                last_status = key
                print(f"[vest status] {status.get('state')} "
                      f"({status.get('reason')}), "
                      f"delay {status.get('latency_ms')} ms", flush=True)

        now = time.monotonic()

        if not paused and (
            state != published or now - last_publish >= HEARTBEAT_INTERVAL
        ):
            link.publish_command(encoder.encode(state))
            published = state
            last_publish = now

        time.sleep(0.02)


print(f"Connecting to {link.describe()}", flush=True)
link.start()
thread = threading.Thread(target=heartbeat, daemon=True)
thread.start()

try:
    if args.script:
        while True:
            for state in KEYS.values():
                print(f"-> {state}", flush=True)
                time.sleep(args.step)
    else:
        print(HELP)
        while True:
            key = input().strip().lower()

            if estop and key in KEYS:
                print("emergency stop is latched; restart to clear",
                      flush=True)
            elif key in KEYS:
                state = KEYS[key]
                print(f"-> {state}", flush=True)
            elif key == "e":
                estop = True
                state = "EMERGENCY_STOP"
                print("-> EMERGENCY_STOP (latched)", flush=True)
            elif key == "p":
                paused = not paused
                print("heartbeat paused" if paused else "heartbeat resumed",
                      flush=True)
            elif key == "x":
                print("crashing without disconnect", flush=True)
                os._exit(1)
            elif key == "q":
                break
            elif key:
                print(HELP)

except (KeyboardInterrupt, EOFError):
    pass

finally:
    running = False
    thread.join(timeout=1.0)
    link.close()
