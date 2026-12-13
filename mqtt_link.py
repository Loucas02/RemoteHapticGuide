"""MQTT connection shared by the guide, the vest and the fake guide.

paho-mqtt runs its network loop on a background thread. Callbacks only push
events onto a queue; the GUI loops drain it with poll() on their own thread.
"""

import json
import os
import queue
import re
import uuid
from pathlib import Path
from urllib.parse import urlparse

import certifi
import paho.mqtt.client as mqtt

from protocol import topics

ENV_FILE = Path(__file__).parent / ".env"

DEFAULT_PORTS = {"mqtt": 1883, "mqtts": 8883, "ws": 80, "wss": 443}

SESSION_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def load_env_file(path=ENV_FILE):
    """Minimal KEY=VALUE reader; real environment variables take priority."""
    if not path.exists():
        return

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def add_mqtt_arguments(parser):
    parser.add_argument(
        "--broker",
        help="Broker URL, e.g. wss://host:8884/mqtt, mqtts://host:8883 or "
             "mqtt://localhost:1883 (default: $HAPTIC_MQTT_BROKER)",
    )
    parser.add_argument(
        "--session",
        help="Pairing code; guide and vest must use the same one "
             "(default: $HAPTIC_SESSION)",
    )


def link_from_args(args, role):
    load_env_file()

    broker = args.broker or os.environ.get("HAPTIC_MQTT_BROKER")
    session = args.session or os.environ.get("HAPTIC_SESSION")

    if not broker:
        raise SystemExit("MQTT mode needs --broker or HAPTIC_MQTT_BROKER")
    if not session:
        raise SystemExit("MQTT mode needs --session or HAPTIC_SESSION")
    if not SESSION_PATTERN.match(session):
        raise SystemExit(
            "Session code may only contain letters, digits, '-' and '_'"
        )

    return MqttLink(
        broker_url=broker,
        session=session,
        role=role,
        username=os.environ.get("HAPTIC_MQTT_USERNAME"),
        password=os.environ.get("HAPTIC_MQTT_PASSWORD"),
    )


class MqttLink:

    def __init__(self, broker_url, session, role, username=None,
                 password=None):
        if role not in ("guide", "vest"):
            raise ValueError(f"Unknown role: {role}")

        url = urlparse(broker_url)
        if url.scheme not in DEFAULT_PORTS:
            raise SystemExit(
                f"Unsupported broker scheme '{url.scheme}'; "
                "use mqtt, mqtts, ws or wss"
            )
        if not url.hostname:
            raise SystemExit(f"No host in broker URL: {broker_url}")

        self.host = url.hostname
        self.port = url.port or DEFAULT_PORTS[url.scheme]
        self.role = role
        self.peer = "vest" if role == "guide" else "guide"
        self.topics = topics(session)
        self.session = session
        self.events = queue.Queue()
        self.connected = False

        use_tls = url.scheme in ("mqtts", "wss")
        use_ws = url.scheme in ("ws", "wss")

        if username and not use_tls and self.host not in (
            "localhost", "127.0.0.1", "::1"
        ):
            print(
                "WARNING: sending broker credentials without TLS",
                flush=True,
            )

        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"haptic-{role}-{session}-{uuid.uuid4().hex[:6]}",
            transport="websockets" if use_ws else "tcp",
        )

        if use_ws:
            self.client.ws_set_options(path=url.path or "/mqtt")
        if use_tls:
            # certifi's bundle, because python.org and uv Python builds on
            # macOS do not see the system's trusted certificates.
            self.client.tls_set(ca_certs=certifi.where())
        if username:
            self.client.username_pw_set(username, password)

        self.presence_topic = self.topics[f"{role}_online"]
        self.client.will_set(
            self.presence_topic, "offline", qos=1, retain=True
        )
        self.client.reconnect_delay_set(min_delay=1, max_delay=15)

        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

    def describe(self):
        return f"{self.host}:{self.port} session {self.session}"

    def start(self):
        # connect_async + loop_start retries the first connection and
        # reconnects with backoff after any later drop.
        self.client.connect_async(self.host, self.port, keepalive=5)
        self.client.loop_start()

    def close(self):
        if self.connected:
            info = self.client.publish(
                self.presence_topic, "offline", qos=1, retain=True
            )
            info.wait_for_publish(timeout=1.0)
        self.client.disconnect()
        self.client.loop_stop()

    def poll(self):
        """Yields all queued events without blocking."""
        while True:
            try:
                yield self.events.get_nowait()
            except queue.Empty:
                return

    def publish_command(self, payload):
        self.client.publish(self.topics["cmd"], payload, qos=0)

    def publish_status(self, status):
        self.client.publish(
            self.topics["status"], json.dumps(status), qos=0
        )

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            self.events.put(("connection", False, str(reason_code)))
            return

        self.connected = True

        client.publish(self.presence_topic, "online", qos=1, retain=True)
        client.subscribe(self.topics[f"{self.peer}_online"], qos=1)

        if self.role == "vest":
            client.subscribe(self.topics["cmd"], qos=0)
        else:
            client.subscribe(self.topics["status"], qos=0)

        self.events.put(("connection", True, "connected"))

    def _on_disconnect(self, client, userdata, flags, reason_code,
                       properties):
        self.connected = False
        self.events.put(("connection", False, str(reason_code)))

    def _on_message(self, client, userdata, msg):
        payload = msg.payload.decode("utf-8", errors="replace")

        if msg.topic == self.topics[f"{self.peer}_online"]:
            self.events.put(("presence", payload))
        elif msg.topic == self.topics["cmd"]:
            self.events.put(("cmd", payload))
        elif msg.topic == self.topics["status"]:
            try:
                self.events.put(("status", json.loads(payload)))
            except ValueError:
                pass
