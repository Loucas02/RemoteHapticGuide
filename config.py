
# ==========================
# NETWORK CONFIGURATION
# ==========================

TARGET_IP = "127.0.0.1"
RECEIVER_HOST = "127.0.0.1"
UDP_PORT = 5005


# ==========================
# SAFETY CONFIGURATION
# ==========================

HEARTBEAT_INTERVAL = 0.5
CONNECTION_TIMEOUT = 2.0
ACK_TIMEOUT = 1.0


# ==========================
# GESTURE CONFIGURATION
# ==========================

HOLD_TIME = 0.5
RESET_TIME = 0.3


# ==========================
# BHAPTICS EVENTS
# ==========================

HAPTIC_EVENTS = {
    "LEFT": "navigate_left",
    "RIGHT": "navigate_right",
    "STOP": "navigate_stop",
    "FORWARD": "navigate_forward"
}


# ==========================
# HAPTIC PATTERN SETTINGS
# ==========================

HAPTIC_DURATIONS = {
    "LEFT": 0.56,
    "RIGHT": 0.56,
    "STOP": 0.60,
    "FORWARD": 0.64
}

HAPTIC_INTENSITIES = {
    "LEFT": 70,
    "RIGHT": 70,
    "STOP": 80,
    "FORWARD": 70
}


# ==========================
# APPLICATION INFORMATION
# ==========================

APP_NAME = "Remote Haptic Guide"
APP_VERSION = "0.2.0"
