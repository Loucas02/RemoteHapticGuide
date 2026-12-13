
import argparse
import time
import tkinter as tk
import socket
from datetime import datetime

from mqtt_link import add_mqtt_arguments, link_from_args
from protocol import (
    CMD_TIMEOUT,
    MAX_MESSAGE_AGE,
    STATUS_INTERVAL,
    CommandFilter,
    decode_command,
)

# ==========================
# SETTINGS
# ==========================

parser = argparse.ArgumentParser(description="Walker: virtual vest")
parser.add_argument(
    "--mode",
    choices=["single", "mqtt"],
    default="single",
    help="single: UDP from a guide on this computer (default); "
         "mqtt: through a broker from a guide on another computer",
)
add_mqtt_arguments(parser)
parser.add_argument(
    "--max-age",
    type=float,
    default=MAX_MESSAGE_AGE,
    help="Reject commands older than this many seconds by the guide's "
         f"clock; 0 disables (default: {MAX_MESSAGE_AGE})",
)
args = parser.parse_args()

MQTT_MODE = args.mode == "mqtt"

HOST = "127.0.0.1"
PORT = 5005

BG = "#101827"
PANEL = "#1E293B"
INACTIVE = "#475569"
ACTIVE = "#14B8A6"
STOP_COLOR = "#EF4444"
TEXT = "#F1F5F9"

# ==========================
# UDP CONNECTION
# ==========================

if MQTT_MODE:

    link = link_from_args(args, role="vest")

else:

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((HOST, PORT))
    sock.setblocking(False)

# ==========================
# MAIN WINDOW
# ==========================

root = tk.Tk()
root.title(
    "Remote Haptic Guide - Virtual TactSuit Pro"
    + (" (MQTT)" if MQTT_MODE else "")
)
root.geometry("850x760")
root.configure(bg=BG)

tk.Label(
    root,
    text="REMOTE HAPTIC GUIDE",
    font=("Segoe UI", 22, "bold"),
    bg=BG,
    fg=TEXT
).pack(pady=(15, 5))

tk.Label(
    root,
    text="Virtual TactSuit Pro | 32 Motors",
    font=("Segoe UI", 12),
    bg=BG,
    fg="#94A3B8"
).pack()

command_label = tk.Label(
    root,
    text="WAITING FOR COMMAND",
    font=("Segoe UI", 22, "bold"),
    bg=BG,
    fg=TEXT
)
command_label.pack(pady=10)

# ==========================
# VIRTUAL VEST
# ==========================

canvas = tk.Canvas(
    root,
    width=720,
    height=350,
    bg=BG,
    highlightthickness=0
)
canvas.pack()

motors = {"FRONT": [], "BACK": []}


def draw_vest(cx, side):

    canvas.create_text(
        cx, 20,
        text=side,
        fill=TEXT,
        font=("Segoe UI", 13, "bold")
    )

    # Vest outline
    canvas.create_polygon(
        cx - 65, 50,
        cx - 30, 65,
        cx, 90,
        cx + 30, 65,
        cx + 65, 50,
        cx + 110, 110,
        cx + 85, 145,
        cx + 85, 310,
        cx - 85, 310,
        cx - 85, 145,
        cx - 110, 110,
        fill=PANEL,
        outline="#64748B",
        width=2
    )

    # 16 virtual motors per side
    for row in range(4):

        for col in range(4):

            x = cx - 54 + col * 36
            y = 130 + row * 48

            motor = canvas.create_oval(
                x - 13, y - 13,
                x + 13, y + 13,
                fill=INACTIVE,
                outline="#94A3B8",
                width=1
            )

            motors[side].append(motor)

    left_text = "R" if side == "FRONT" else "L"
    right_text = "L" if side == "FRONT" else "R"

    canvas.create_text(
        cx - 60, 332,
        text=left_text,
        fill=TEXT
    )

    canvas.create_text(
        cx + 60, 332,
        text=right_text,
        fill=TEXT
    )


draw_vest(180, "FRONT")
draw_vest(540, "BACK")

# ==========================
# MOTOR GROUPS
# ==========================

ALL_FRONT = motors["FRONT"]

LEFT_MOTORS = [
    motor
    for i, motor in enumerate(motors["FRONT"])
    if i % 4 >= 2
] + [
    motor
    for i, motor in enumerate(motors["BACK"])
    if i % 4 < 2
]

RIGHT_MOTORS = [
    motor
    for i, motor in enumerate(motors["FRONT"])
    if i % 4 < 2
] + [
    motor
    for i, motor in enumerate(motors["BACK"])
    if i % 4 >= 2
]

# ==========================
# HAPTIC PATTERNS
# ==========================

patterns = {
    "LEFT": [
        (LEFT_MOTORS, 200),
        ([], 150),
        (LEFT_MOTORS, 200)
    ],

    "RIGHT": [
        (RIGHT_MOTORS, 200),
        ([], 150),
        (RIGHT_MOTORS, 200)
    ],

    "STOP": [
        (ALL_FRONT, 600)
    ],

    "FORWARD": [
        (motors["BACK"][12:16], 150),
        (motors["BACK"][8:12], 150),
        (motors["BACK"][4:8], 150),
        (motors["BACK"][0:4], 150)
    ]
}

animation_job = None

status_label = tk.Label(
    root,
    text="Status: Idle",
    font=("Segoe UI", 11),
    bg=BG,
    fg="#94A3B8"
)
status_label.pack(pady=5)

connection_label = tk.Label(
    root,
    text="",
    font=("Segoe UI", 10),
    bg=BG,
    fg="#94A3B8"
)

if MQTT_MODE:
    connection_label.pack(pady=(0, 5))


def clear_motors():

    for group in motors.values():

        for motor in group:

            canvas.itemconfig(
                motor,
                fill=INACTIVE
            )


def play_pattern(command, index=0):

    global animation_job

    animation_job = None
    clear_motors()

    pattern = patterns[command]

    if index >= len(pattern):

        status_label.config(
            text="Status: Pattern completed"
        )
        return

    active_motors, duration = pattern[index]

    color = (
        STOP_COLOR if command == "STOP"
        else ACTIVE
    )

    for motor in active_motors:

        canvas.itemconfig(motor, fill=color)

    status_label.config(
        text=f"Status: {len(active_motors)}/32 motors active"
    )

    animation_job = root.after(
        duration,
        lambda: play_pattern(command, index + 1)
    )


def activate_command(command, source="UDP"):

    global animation_job

    if command not in patterns:
        return

    # Cancel previous pattern
    if animation_job is not None:

        root.after_cancel(animation_job)
        animation_job = None

    command_label.config(
        text=command,
        fg=STOP_COLOR if command == "STOP" else ACTIVE
    )

    timestamp = datetime.now().strftime("%H:%M:%S")

    log.insert(
        0,
        f"[{timestamp}] {source}: {command}"
    )

    if log.size() > 100:
        log.delete(100, tk.END)

    play_pattern(command)


# ==========================
# MANUAL TEST BUTTONS
# ==========================

buttons = tk.Frame(root, bg=BG)

# In MQTT mode the guide's heartbeat would override a manual command
# within 100 ms; use fake_guide.py to test patterns instead.
if not MQTT_MODE:
    buttons.pack(pady=10)

for command in ["LEFT", "RIGHT", "STOP", "FORWARD"]:

    tk.Button(
        buttons,
        text=command,
        font=("Segoe UI", 11, "bold"),
        width=13,
        bg=STOP_COLOR if command == "STOP" else PANEL,
        fg=TEXT,
        relief="flat",
        command=lambda c=command: activate_command(
            c, "MANUAL"
        )
    ).pack(side="left", padx=5)

# ==========================
# COMMAND LOG
# ==========================

tk.Label(
    root,
    text="COMMAND HISTORY",
    bg=BG,
    fg=TEXT,
    font=("Segoe UI", 11, "bold")
).pack(pady=5)

log = tk.Listbox(
    root,
    width=85,
    height=6,
    bg=PANEL,
    fg=TEXT,
    font=("Consolas", 10),
    highlightthickness=0
)
log.pack(pady=5)

# ==========================
# RECEIVE UDP MESSAGES
# ==========================

def receive_udp():

    # Process a limited number per refresh
    for _ in range(50):

        try:

            data, address = sock.recvfrom(1024)

            command = data.decode(
                "utf-8",
                errors="replace"
            ).strip()

            activate_command(command)

        except BlockingIOError:

            break

    root.after(20, receive_udp)


# ==========================
# MQTT MODE: STATE PLAYBACK
# ==========================

LOOP_GAP = 450

# (steps, repeat). A step duration of None holds the motors on.
STATE_PATTERNS = {
    "LEFT": (patterns["LEFT"] + [([], LOOP_GAP)], True),
    "RIGHT": (patterns["RIGHT"] + [([], LOOP_GAP)], True),
    "STOP": ([(ALL_FRONT, None)], False),
    "FORWARD": (patterns["FORWARD"], False),
    "NONE": ([], False),
}

ZONES = {
    "LEFT": "left",
    "RIGHT": "right",
    "STOP": "front",
    "FORWARD": "back",
    "NONE": "none",
}

playing = None


def play_state_step(state, index):

    global animation_job

    animation_job = None
    clear_motors()

    steps, repeat = STATE_PATTERNS[state]

    if index >= len(steps):

        if not repeat or not steps:
            return

        index = 0

    active_motors, duration = steps[index]

    color = STOP_COLOR if state == "STOP" else ACTIVE

    for motor in active_motors:
        canvas.itemconfig(motor, fill=color)

    if duration is not None:
        animation_job = root.after(
            duration,
            lambda: play_state_step(state, index + 1)
        )


def set_state(state, reason):
    """Plays the pattern for a state; repeated calls with the same state
    leave the running pattern alone."""

    global animation_job, playing

    if (state, reason) == playing:
        return

    state_changed = playing is None or state != playing[0]
    playing = (state, reason)

    safe = reason != "guide"

    if safe:
        label = "WAITING FOR GUIDE" if reason == "waiting for guide" \
            else "LINK LOST - STOP"
        command_label.config(text=label, fg=STOP_COLOR)
    else:
        command_label.config(
            text=state,
            fg=STOP_COLOR if state == "STOP" else ACTIVE
        )

    timestamp = datetime.now().strftime("%H:%M:%S")
    log.insert(
        0,
        f"[{timestamp}] {'SAFE' if safe else 'MQTT'}: {state} ({reason})"
    )

    if log.size() > 100:
        log.delete(100, tk.END)

    publish_status()

    if not state_changed:
        return

    if animation_job is not None:
        root.after_cancel(animation_job)
        animation_job = None

    status_label.config(text=f"Status: {ZONES[state]} zone")
    play_state_step(state, 0)


# ==========================
# MQTT MODE: SAFETY
# ==========================

broker_connected = False
guide_presence = "unknown"
guide_state = "NONE"
last_cmd_time = None
rejected = 0
latency_ms = None
last_status_time = 0.0
command_filter = CommandFilter(max_age=args.max_age)

def target_state(now):

    if not broker_connected:
        return "STOP", "broker disconnected"

    if guide_presence == "offline":
        return "STOP", "guide offline"

    if last_cmd_time is None:
        return "STOP", "waiting for guide"

    if now - last_cmd_time > CMD_TIMEOUT:
        return "STOP", "no commands from guide"

    return guide_state, "guide"


def publish_status():

    global last_status_time

    if not MQTT_MODE or playing is None:
        return

    state, reason = playing

    link.publish_status({
        "state": state,
        "zone": ZONES[state],
        "reason": reason,
        "ok": reason == "guide",
        "battery": None,
        "latency_ms": latency_ms,
    })

    last_status_time = time.monotonic()


def handle_command(payload):

    global guide_state, last_cmd_time, rejected, latency_ms

    message = decode_command(payload)

    if message is None:
        rejected += 1
        return

    accepted, _ = command_filter.accept(message)

    if not accepted:
        rejected += 1
        return

    guide_state = message["cmd"]
    last_cmd_time = time.monotonic()
    latency_ms = round((time.time() - message["ts"]) * 1000)


def receive_mqtt():

    global broker_connected, guide_presence

    for event in link.poll():

        if event[0] == "connection":
            broker_connected = event[1]

        elif event[0] == "presence":
            guide_presence = event[1]

        elif event[0] == "cmd":
            handle_command(event[1])

    now = time.monotonic()

    set_state(*target_state(now))

    if now - last_status_time >= STATUS_INTERVAL:
        publish_status()

    connection_label.config(
        text=(
            f"Broker: {'connected' if broker_connected else 'disconnected'}"
            f" ({link.describe()}) | Guide: {guide_presence}"
            f" | Delay: {latency_ms if latency_ms is not None else '-'} ms"
            f" | Rejected: {rejected}"
        )
    )

    root.after(20, receive_mqtt)


# ==========================
# CLEAN EXIT
# ==========================

def close_app():

    if MQTT_MODE:
        link.close()
    else:
        sock.close()

    root.destroy()


root.protocol("WM_DELETE_WINDOW", close_app)

if MQTT_MODE:
    link.start()
    receive_mqtt()
else:
    receive_udp()

root.mainloop()
