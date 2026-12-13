"""Wire format and state logic shared by the guide and the vest in MQTT mode."""

import json
import time
import uuid

# EMERGENCY_STOP is latched: once the guide sends it, it keeps sending it
# instead of its gesture state, and the vest stays on STOP until restarted.
COMMANDS = ("LEFT", "RIGHT", "STOP", "FORWARD", "NONE", "EMERGENCY_STOP")

HEARTBEAT_INTERVAL = 0.1
CMD_TIMEOUT = 1.0
MAX_MESSAGE_AGE = 2.0
STATUS_INTERVAL = 1.0


def topics(session):
    base = f"haptic/{session}"
    return {
        "cmd": f"{base}/cmd",
        "status": f"{base}/status",
        "guide_online": f"{base}/guide/online",
        "vest_online": f"{base}/vest/online",
    }


class CommandEncoder:
    """Stamps outgoing commands with a per-run id and a sequence number."""

    def __init__(self):
        self.run_id = uuid.uuid4().hex[:8]
        self.seq = 0

    def encode(self, command):
        self.seq += 1
        return json.dumps({
            "cmd": command,
            "seq": self.seq,
            "run": self.run_id,
            "ts": time.time(),
        })


def decode_command(payload):
    """Returns the message dict, or None if it is not a valid command."""
    try:
        message = json.loads(payload)
    except (ValueError, TypeError):
        return None

    if not isinstance(message, dict):
        return None
    if message.get("cmd") not in COMMANDS:
        return None
    if not isinstance(message.get("seq"), int):
        return None
    if not isinstance(message.get("ts"), (int, float)):
        return None

    return message


class CommandFilter:
    """Drops out-of-order and stale commands.

    The age check compares the guide's wall clock with ours, so it assumes
    both laptops are NTP-synced. With skewed clocks every message is
    rejected and the vest stays in its safe state, which is the failure
    direction we want. max_age=0 disables the check.
    """

    def __init__(self, max_age=MAX_MESSAGE_AGE):
        self.max_age = max_age
        self.run_id = None
        self.last_seq = 0

    def accept(self, message, now=None):
        now = time.time() if now is None else now

        if self.max_age and now - message["ts"] > self.max_age:
            return False, "stale"

        # A new run id means the guide restarted and its sequence reset.
        if message.get("run") != self.run_id:
            self.run_id = message.get("run")
            self.last_seq = message["seq"]
            return True, "ok"

        if message["seq"] <= self.last_seq:
            return False, "out of order"

        self.last_seq = message["seq"]
        return True, "ok"


class HeldGestureTracker:
    """Turns per-frame gesture guesses into a command state.

    A gesture becomes the state once held for hold_time. The state returns
    to NONE once no gesture has been seen for release_time. Switching
    directly between two gestures keeps the old state until the new one
    has been held for hold_time.
    """

    def __init__(self, hold_time, release_time):
        self.hold_time = hold_time
        self.release_time = release_time
        self.state = "NONE"
        self.candidate = "NONE"
        self.candidate_since = None

    def update(self, detected, now):
        if detected != self.candidate or self.candidate_since is None:
            self.candidate = detected
            self.candidate_since = now

        elapsed = now - self.candidate_since

        if self.candidate == "NONE":
            if elapsed >= self.release_time:
                self.state = "NONE"
        elif elapsed >= self.hold_time:
            self.state = self.candidate

        return self.state

    def progress(self, now):
        if self.candidate == "NONE" or self.candidate_since is None:
            return 0.0
        return min((now - self.candidate_since) / self.hold_time, 1.0)
