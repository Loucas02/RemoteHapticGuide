import argparse
import time
import tkinter as tk
import socket
from datetime import datetime

from config import HAPTIC_DURATIONS, CONNECTION_TIMEOUT, RECEIVER_HOST, UDP_PORT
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

parser = argparse.ArgumentParser(description="Walker: vest")
parser.add_argument(
    "--mode",
    choices=["single", "mqtt"],
    default="single",
    help="single: UDP from a guide on this computer (default); "
         "mqtt: through a broker from a guide on another computer",
)
parser.add_argument(
    "--output",
    choices=["virtual", "bhaptics", "both"],
    default="virtual",
    help="virtual: on-screen vest (default); bhaptics: real vest through "
         "the bHaptics SDK and Player; both: the two at once",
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
USE_VIRTUAL = args.output in ("virtual", "both")
USE_BHAPTICS = args.output in ("bhaptics", "both")

HOST = RECEIVER_HOST
PORT = UDP_PORT

BG = "#101827"
PANEL = "#1E293B"
INACTIVE = "#475569"
ACTIVE = "#14B8A6"
STOP_COLOR = "#EF4444"
TEXT = "#F1F5F9"

# ==========================
# OUTPUTS
# ==========================

if USE_BHAPTICS:

    from haptic_output import BhapticsOutput

    bhaptics = BhapticsOutput()
    print("bHaptics: initializing SDK...", flush=True)
    bhaptics.start()
    print("bHaptics: SDK initialized", flush=True)

else:

    bhaptics = None

# ==========================
# CONNECTION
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

OUTPUT_TEXT = {
    "virtual": "Virtual TactSuit Pro | 32 Motors",
    "bhaptics": "bHaptics TactSuit Pro (SDK)",
    "both": "Virtual TactSuit Pro + bHaptics SDK",
}

root = tk.Tk()
root.title(
    "Remote Haptic Guide - Vest"
    + (" (MQTT)" if MQTT_MODE else " (UDP)")
)
root.geometry("850x760" if USE_VIRTUAL else "850x420")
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
    text=OUTPUT_TEXT[args.output],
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

# With only the real vest, the motors still animate off-screen; the
# window then just shows status and history.
if USE_VIRTUAL:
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
connection_label.pack(pady=(0, 5))


def clear_motors():

    for group in motors.values():

        for motor in group:

            canvas.itemconfig(
                motor,
                fill=INACTIVE
            )


def add_log(text):

    timestamp = datetime.now().strftime("%H:%M:%S")

    log.insert(0, f"[{timestamp}] {text}")

    if log.size() > 100:
        log.delete(100, tk.END)


def sdk_text():
    return f" | SDK: {bhaptics.describe()}" if bhaptics else ""


# ==========================
# SDK REQUESTS
# ==========================

# (future, callback) pairs; polled from the Tk loop so that all state
# changes happen on the main thread.
pending_sdk = []


def sdk_play(command, on_status=None):

    if bhaptics is None:
        return

    pending_sdk.append((bhaptics.play(command), on_status))


def sdk_stop():

    if bhaptics is None:
        return

    pending_sdk.append((bhaptics.stop(), None))


def poll_sdk():

    for item in list(pending_sdk):

        future, on_status = item

        if not future.done():
            continue

        pending_sdk.remove(item)

        try:
            status = future.result()
        except Exception as error:
            print(f"SDK ERROR: {error}", flush=True)
            status = "SDK_ERROR"

        if status == "SDK_ERROR":
            add_log("SDK: request failed")

        if on_status is not None:
            on_status(status)


# ==========================
# SINGLE MODE: PATTERN PLAYBACK
# ==========================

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
    """Shows a command and plays it on the virtual vest once."""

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

    add_log(f"{source}: {command}")

    play_pattern(command)


def execute(command, source, on_status=None):
    """Plays a command on every selected output. on_status receives
    "REQUESTED" or "SDK_ERROR" once the outputs have accepted it."""

    activate_command(command, source)

    if bhaptics is not None:
        sdk_play(command, on_status)
    elif on_status is not None:
        on_status("REQUESTED")


# ==========================
# MANUAL TEST BUTTONS
# ==========================

buttons = tk.Frame(root, bg=BG)

# In MQTT mode the guide's heartbeat would override a manual command
# within 100 ms; use fake_guide.py to test patterns instead. In single mode
# the buttons are a local test tool and bypass the link and safety lock.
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
        command=lambda c=command: execute(c, "MANUAL")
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
# SINGLE MODE: UDP PROTOCOL AND SAFETY
# ==========================
# Same protocol and rules as the guide's sender.py: heartbeats, CMD|id|cmd
# with an ACK per command, a watchdog that stops and locks on link loss,
# and an emergency stop that locks until restart.

last_heartbeat = None
guide_connected = False
safety_locked = False
lock_reason = None
emergency_applied = False


def send_ack(address, command_id, status):

    try:
        sock.sendto(
            f"ACK|{command_id}|{status}".encode("utf-8"), address
        )
    except OSError as error:
        add_log(f"ACK SEND ERROR: {error}")


def lock(reason):

    global safety_locked, lock_reason

    safety_locked = True

    if lock_reason is None:
        lock_reason = reason
        add_log(f"SAFETY LOCK: {reason}")


def show_lock():

    if lock_reason is not None:
        command_label.config(
            text=f"{lock_reason.upper()} - LOCKED", fg=STOP_COLOR
        )


def safety_stop(on_status=None):

    execute("STOP", "SAFE", on_status)
    show_lock()


def apply_emergency(on_status=None):

    global emergency_applied

    def done(status):
        global emergency_applied
        emergency_applied = status == "REQUESTED"
        if on_status is not None:
            on_status(status)

    # Set now so repeated locked heartbeats do not queue more STOPs while
    # the SDK request is still running; reset if the request failed.
    emergency_applied = True
    safety_stop(done)


def handle_udp_message(message, address):

    global last_heartbeat, guide_connected

    # HEARTBEAT

    if message in ("HEARTBEAT", "HEARTBEAT_LOCKED"):

        last_heartbeat = time.monotonic()

        if not guide_connected:

            guide_connected = True
            add_log(
                "CONNECTION RESTORED - lock remains" if safety_locked
                else "GUIDE CONNECTED"
            )

        if message == "HEARTBEAT_LOCKED":

            lock("emergency stop")

            if not emergency_applied:
                add_log("EMERGENCY LOCK VIA HEARTBEAT")
                apply_emergency()

        return

    # PARSE COMMAND

    parts = message.split("|")

    if len(parts) != 3 or parts[0] != "CMD":
        add_log("Invalid message")
        return

    _, command_id, command = parts

    # EMERGENCY STOP

    if command == "EMERGENCY_STOP":

        lock("emergency stop")

        if emergency_applied:
            send_ack(address, command_id, "REQUESTED")
        else:
            # The ACK reports the playback request of this STOP.
            apply_emergency(
                lambda status: send_ack(address, command_id, status)
            )

        return

    # COMMAND VALIDATION

    if command not in patterns:
        add_log(f"Invalid command: {command}")
        return

    if not guide_connected and command != "STOP":
        add_log(f"BLOCKED: {command} - no link")
        send_ack(address, command_id, "BLOCKED_NO_LINK")
        return

    if safety_locked and command != "STOP":
        add_log(f"BLOCKED: {command} - safety lock")
        send_ack(address, command_id, "BLOCKED_LOCKED")
        return

    # EXECUTE COMMAND

    def done(status):

        if status == "SDK_ERROR":

            lock("SDK failure")

            if command != "STOP":
                safety_stop()

            show_lock()

        send_ack(address, command_id, status)

    execute(command, "UDP", done)
    show_lock()


def receive_udp():

    global guide_connected

    poll_sdk()

    # CONNECTION WATCHDOG

    if (
        guide_connected
        and last_heartbeat is not None
        and time.monotonic() - last_heartbeat >= CONNECTION_TIMEOUT
    ):

        guide_connected = False
        add_log("CONNECTION LOST - restart required")
        lock("link lost")
        safety_stop()

    # Process a limited number per refresh
    for _ in range(50):

        try:

            data, address = sock.recvfrom(1024)

        except (BlockingIOError, ConnectionResetError):

            break

        message = data.decode(
            "utf-8",
            errors="replace"
        ).strip()

        handle_udp_message(message, address)

    connection_label.config(
        text=(
            f"UDP {HOST}:{PORT} | Guide: "
            f"{'connected' if guide_connected else 'no link'}"
            f" | Lock: {lock_reason or 'none'}"
            + sdk_text()
        ),
        fg=STOP_COLOR if safety_locked else "#94A3B8",
    )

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

# Seconds between replays of the SDK event while a state is held; None
# plays it once. STOP replays back to back to feel continuous.
SDK_REPEAT = {
    "LEFT": HAPTIC_DURATIONS["LEFT"] + LOOP_GAP / 1000,
    "RIGHT": HAPTIC_DURATIONS["RIGHT"] + LOOP_GAP / 1000,
    "STOP": HAPTIC_DURATIONS["STOP"],
    "FORWARD": None,
}

ZONES = {
    "LEFT": "left",
    "RIGHT": "right",
    "STOP": "front",
    "FORWARD": "back",
    "NONE": "none",
}

SAFE_LABELS = {
    "waiting for guide": "WAITING FOR GUIDE",
    "emergency stop": "EMERGENCY STOP - LOCKED",
}

playing = None
sdk_state = None
sdk_next_play = None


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


def sdk_follow_state(now):
    """Plays and replays the SDK event for the current state."""

    global sdk_next_play

    if bhaptics is None or sdk_next_play is None or now < sdk_next_play:
        return

    if sdk_state == "NONE":
        sdk_stop()
        sdk_next_play = None
        return

    sdk_play(sdk_state)

    repeat = SDK_REPEAT[sdk_state]
    sdk_next_play = None if repeat is None else now + repeat


def set_state(state, reason):
    """Plays the pattern for a state; repeated calls with the same state
    leave the running pattern alone."""

    global animation_job, playing, sdk_state, sdk_next_play

    if (state, reason) == playing:
        return

    state_changed = playing is None or state != playing[0]
    playing = (state, reason)

    safe = reason != "guide"

    if safe:
        label = SAFE_LABELS.get(reason, "LINK LOST - STOP")
        command_label.config(text=label, fg=STOP_COLOR)
    else:
        command_label.config(
            text=state,
            fg=STOP_COLOR if state == "STOP" else ACTIVE
        )

    add_log(f"{'SAFE' if safe else 'MQTT'}: {state} ({reason})")

    publish_status()

    if not state_changed:
        return

    if animation_job is not None:
        root.after_cancel(animation_job)
        animation_job = None

    status_label.config(text=f"Status: {ZONES[state]} zone")
    play_state_step(state, 0)

    sdk_state = state
    sdk_next_play = time.monotonic()


# ==========================
# MQTT MODE: SAFETY
# ==========================

broker_connected = False
guide_presence = "unknown"
guide_state = "NONE"
estop_latched = False
last_cmd_time = None
rejected = 0
latency_ms = None
last_status_time = 0.0
command_filter = CommandFilter(max_age=args.max_age)

def target_state(now):

    # Latched until the vest restarts, like the single-mode receiver lock.
    if estop_latched:
        return "STOP", "emergency stop"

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
        "estop": estop_latched,
        "output": args.output,
        "sdk": bhaptics.describe() if bhaptics else None,
        "battery": None,
        "latency_ms": latency_ms,
    })

    last_status_time = time.monotonic()


def handle_command(payload):

    global guide_state, last_cmd_time, rejected, latency_ms, estop_latched

    message = decode_command(payload)

    if message is None:
        rejected += 1
        return

    accepted, _ = command_filter.accept(message)

    if not accepted:
        rejected += 1
        return

    if message["cmd"] == "EMERGENCY_STOP" and not estop_latched:
        estop_latched = True
        print("EMERGENCY STOP RECEIVED - locked until restart", flush=True)

    guide_state = message["cmd"]
    last_cmd_time = time.monotonic()
    latency_ms = round((time.time() - message["ts"]) * 1000)


def receive_mqtt():

    global broker_connected, guide_presence

    poll_sdk()

    for event in link.poll():

        if event[0] == "connection":
            broker_connected = event[1]

        elif event[0] == "presence":
            guide_presence = event[1]

        elif event[0] == "cmd":
            handle_command(event[1])

    now = time.monotonic()

    set_state(*target_state(now))
    sdk_follow_state(now)

    if now - last_status_time >= STATUS_INTERVAL:
        publish_status()

    connection_label.config(
        text=(
            f"Broker: {'connected' if broker_connected else 'disconnected'}"
            f" ({link.describe()}) | Guide: {guide_presence}"
            f" | Delay: {latency_ms if latency_ms is not None else '-'} ms"
            f" | Rejected: {rejected}"
            + sdk_text()
        ),
        fg=STOP_COLOR if estop_latched else "#94A3B8",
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

    if bhaptics is not None:
        bhaptics.close()

    root.destroy()


root.protocol("WM_DELETE_WINDOW", close_app)

if MQTT_MODE:
    link.start()
    receive_mqtt()
else:
    receive_udp()

try:
    root.mainloop()
except KeyboardInterrupt:
    close_app()
