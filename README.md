# Remote Haptic Guide

A gesture-based remote navigation prototype that translates hand gestures into directional haptic feedback for a walker using the bHaptics TactSuit Pro.

**Academic project** · MSc in Human–Computer Interaction · University of Patras · Interactive Technologies · Academic year 2026–2027

**Current status:** Working software prototype with a virtual haptic vest. Physical hardware integration and user evaluation are pending.

## 1. Project Overview

The project explores how a human guide can communicate navigation instructions to a walker without relying on visual or verbal feedback. The guide performs hand gestures in front of a webcam. The system recognizes the gestures, validates their stability, transmits commands over UDP, and maps the commands to distinct haptic patterns.

The intended final system uses a bHaptics TactSuit Pro vest. The current version includes a custom graphical simulator, allowing software development and end-to-end testing without access to the physical vest.

The main design objective is to create distinct, intuitive haptic cues that can be recognized quickly and with minimal cognitive effort. This objective has not yet been validated with participants.

## 2. System Architecture

```mermaid
flowchart TD
    subgraph Guide[Guide computer]
        A[Webcam] --> B[MediaPipe Gesture Recognizer]
        B --> C[Gesture classification]
        C --> D[0.5 s stability filter]
        D --> E[UDP sender]
    end
    E -->|UDP commands| F
    subgraph Walker[Walker computer]
        F[UDP receiver] --> G[Command-to-pattern mapping]
        G --> H[Virtual TactSuit Pro]
        G -.-> I[Physical TactSuit Pro - planned]
    end
```

The prototype has two modes, selected with `--mode` when starting each application:

- **`single`** (default): guide and walker run on the same computer and communicate over UDP on `127.0.0.1:5005`. Each confirmed gesture is sent once as an event.
- **`mqtt`**: guide and walker run on separate computers, possibly on different networks, and communicate through an MQTT broker (see [section 8.4](#84-two-computer-mode-mqtt)). The guide sends its current command state continuously, and the vest stops if it loses the guide.

## 3. Gesture Commands

| Gesture | Command | Intended action |
| --- | --- | --- |
| Index finger pointing left | `LEFT` | Turn left |
| Index finger pointing right | `RIGHT` | Turn right |
| Open palm | `STOP` | Stop moving |
| Closed fist | `FORWARD` | Move forward |
| No hand or unrecognized gesture | `NONE` | No command transmitted |

The implementation combines the pretrained MediaPipe Gesture Recognizer with geometric rules based on hand landmarks. In particular, the vector between landmarks 5 (index finger base) and 8 (index fingertip) determines pointing direction in the mirrored camera frame. Joint angles help distinguish extended and folded fingers.

### Gesture validation

- A recognized command must remain stable for at least 0.5 seconds before it is transmitted.
- Holding the same gesture does not continuously transmit duplicate commands.
- A neutral state lasting at least 0.3 seconds rearms the previous command, allowing it to be issued again.
- Invalid or unrecognized gestures do not generate UDP messages.

`NONE` is an internal recognition state, not a safety stop command.

## 4. Haptic Pattern Design

The current patterns are initial design proposals implemented in the virtual vest. Left and right refer to the **wearer's** left and right sides.

| Command | Motor region | Temporal pattern | Nominal duration |
| --- | --- | --- | ---: |
| `LEFT` | Left side, front and back | Two 200 ms pulses, separated by a 150 ms pause | 550 ms |
| `RIGHT` | Right side, front and back | Two 200 ms pulses, separated by a 150 ms pause | 550 ms |
| `STOP` | Entire front panel | Continuous activation | 600 ms |
| `FORWARD` | Back panel | Four consecutive rows, bottom to top, 150 ms per row | 600 ms |

The simulator represents 32 motor locations, with 16 on the front and 16 on the back. The layout is schematic and is not an authoritative hardware motor-index map. Pattern intensity, timing, physical motor mapping, and perceptual distinguishability require validation with the actual vest.

## 5. Technologies

| Technology | Purpose |
| --- | --- |
| Python 3.12 (64-bit) | Development environment used for the current prototype |
| OpenCV | Webcam capture and gesture visualization |
| MediaPipe Tasks | Hand landmark tracking and pretrained gesture recognition |
| NumPy | Vector and joint-angle calculations |
| Python `socket` | UDP communication |
| Tkinter | Virtual vest graphical interface and pattern animation |
| Git & GitHub | Version control and team collaboration |
| bHaptics SDK (planned) | Physical haptic vest integration |

## 6. Project Structure

```text
RemoteHapticGuide/
├── camera_test.py          # Webcam test
├── hand_tracking.py         # Hand landmarks and gesture recognition test
├── gesture_control.py       # Command classification, validation and transmission
├── sender.py                # UDP sender
├── receiver.py              # Standalone UDP receiver for console testing
├── virtual_vest.py          # Graphical vest simulator (UDP or MQTT)
├── protocol.py              # MQTT mode: message format, topics, timing, state logic
├── mqtt_link.py             # MQTT mode: broker connection, presence and reconnection
├── fake_guide.py            # MQTT mode: test guide without a camera
├── .env.example             # MQTT mode: broker settings template
├── requirements.txt         # Python dependencies
├── .gitignore               # Local files excluded from version control
└── README.md                # Project documentation
```

The local virtual environment (`.venv/`) and the downloaded `gesture_recognizer.task` model are excluded from version control.

## 7. Installation

The following instructions target Windows PowerShell, matching the development environment used for the prototype. Python 3.12 and Git should be installed. Visual Studio Code is recommended.

### 7.1 Clone the repository

```powershell
git clone https://github.com/Loucas02/RemoteHapticGuide.git
cd RemoteHapticGuide
```

If the repository is private, access must first be granted by its owner.

### 7.2 Create a virtual environment

```powershell
py -3.12 -m venv .venv
```

### 7.3 Install dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

These commands use the virtual environment directly and do not require changing PowerShell execution policies.

### 7.4 Download the MediaPipe model

Run the following command from the root of the project:

```powershell
curl.exe -L --fail "https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task" -o gesture_recognizer.task
```

The model must be located in the same directory as `gesture_control.py` and `hand_tracking.py`.

## 8. Running the Prototype

### 8.1 Run the virtual vest

Open a terminal in the project directory and run:

```powershell
.\.venv\Scripts\python.exe virtual_vest.py
```

The application displays front and back views of the virtual vest, 32 schematic motor indicators, manual test buttons, the last command, and a timestamped command history.

### 8.2 Run gesture control

Open a second terminal in the same directory and run:

```powershell
.\.venv\Scripts\python.exe gesture_control.py
```

Perform a supported gesture and hold it for at least 0.5 seconds. The corresponding haptic pattern should animate in the virtual vest.

To stop gesture control, focus the camera window and press `Q`. Close the simulator window to stop the virtual vest.

### 8.3 Optional standalone tests

```powershell
.\.venv\Scripts\python.exe camera_test.py
.\.venv\Scripts\python.exe hand_tracking.py
.\.venv\Scripts\python.exe receiver.py
```

Run these independently as needed. Do not run `receiver.py` and `virtual_vest.py` simultaneously: both listen on UDP port `5005`. Likewise, avoid running multiple webcam applications at the same time.

### 8.4 Two-computer mode (MQTT)

Both computers connect **outbound** to a cloud MQTT broker, so firewalls, NAT and Wi-Fi client isolation do not matter, and the two computers can be on different networks.

#### Broker setup

1. Create a free cluster on [HiveMQ Cloud](https://www.hivemq.com/products/mqtt-cloud-broker/) or [EMQX Cloud Serverless](https://www.emqx.com/en/cloud/serverless-mqtt).
2. Create one username and password for the project in the cluster's access settings.
3. Copy the cluster's host name and the **WebSocket over TLS** port and path from its overview page. On HiveMQ Cloud this is typically port `8884` with path `/mqtt`; on EMQX Serverless typically port `8084` with path `/mqtt`. Check the console, as these may change.

Do not use a public test broker: anyone could publish `STOP` or `LEFT` to the vest.

Supported broker URLs:

| URL | Transport | Typical use |
| --- | --- | --- |
| `wss://host:port/mqtt` | WebSocket over TLS | Cloud broker; most likely to pass restrictive networks |
| `mqtts://host:8883` | MQTT over TLS | Cloud broker when port 8883 is open |
| `mqtt://localhost:1883` | Plain MQTT | Local Mosquitto broker for offline testing |
| `ws://host:port/mqtt` | Plain WebSocket | Local testing only |

Port `443` is used by default for `wss://` when no port is given, but free-tier brokers usually listen on other ports. If a university network blocks the broker's port, a phone hotspot is the simplest fallback.

#### Configuration

Copy `.env.example` to `.env` on **both** computers and fill in the broker URL, credentials and a session code. `.env` is ignored by Git, so credentials stay out of the repository. Environment variables of the same name override `.env`, and `--broker` / `--session` override both.

```text
HAPTIC_MQTT_BROKER=wss://xxxxxxxx.s1.eu.hivemq.cloud:8884/mqtt
HAPTIC_MQTT_USERNAME=haptic
HAPTIC_MQTT_PASSWORD=********
HAPTIC_SESSION=ABC123
```

The session code pairs a guide with a vest: both must use the same code. It may contain letters, digits, `-` and `_`.

#### Running

Walker computer:

```powershell
.\.venv\Scripts\python.exe virtual_vest.py --mode mqtt
```

Guide computer:

```powershell
.\.venv\Scripts\python.exe gesture_control.py --mode mqtt
```

Either can start first. The guide's camera window shows the broker connection, whether the vest is online, and the vest's last reported state. The vest window shows the broker connection, whether the guide is online, the message delay and the number of rejected messages.

#### Testing the vest without a camera

`fake_guide.py` acts as the guide from a terminal:

```powershell
.\.venv\Scripts\python.exe fake_guide.py
```

Type `l`, `r`, `s`, `f` or `n` and press Enter to send LEFT, RIGHT, STOP, FORWARD or NONE. Type `p` to pause the heartbeat (simulates lost messages), `x` to exit without disconnecting (simulates a crash), and `q` to quit. `--script` cycles through all commands automatically.

#### Behaviour in MQTT mode

The guide publishes its **current command state** about 10 times per second and immediately on change. A command is active only while its gesture is held: it becomes active after being held for 0.5 s, and the state returns to `NONE` (no vibration, keep moving) 0.3 s after the hand is lowered.

| State | Vest output |
| --- | --- |
| `LEFT` / `RIGHT` | The double pulse repeats about once per second |
| `STOP` | The entire front panel vibrates continuously |
| `FORWARD` | The back-panel wave plays once when the state begins |
| `NONE` | No vibration |

The vest switches to `STOP` and shows **LINK LOST** when:

- no valid command has arrived for 1 s,
- the guide is reported offline (clean exit, or the broker's Last Will after a crash),
- the vest loses its broker connection, or
- no guide has connected yet (shown as **WAITING FOR GUIDE**).

It resumes following the guide as soon as fresh commands arrive. Both applications reconnect automatically with increasing delays (1–15 s).

Commands carry a sequence number and timestamp. The vest drops out-of-order messages and messages more than 2 s old by the guide's clock. This assumes both computers have their clocks synchronised automatically. If they are not, every command is rejected and the vest stays stopped; `--max-age 0` disables the check.

#### Topics

For session `ABC123`:

| Topic | Publisher | Content |
| --- | --- | --- |
| `haptic/ABC123/cmd` | Guide | `{"cmd": "LEFT", "seq": 42, "run": "…", "ts": …}`, QoS 0, not retained |
| `haptic/ABC123/status` | Vest | State, zone, reason, delay, once per second and on change |
| `haptic/ABC123/guide/online` | Guide | `online` / `offline`, retained, Last Will `offline` |
| `haptic/ABC123/vest/online` | Vest | `online` / `offline`, retained, Last Will `offline` |

Commands are deliberately not retained: a retained command from an earlier session could otherwise reach a vest that has just started.

## 9. Development and Testing

An iterative approach was used to improve gesture recognition. The initial version was sensitive to finger bending, pointing direction, and hand orientation. The second version introduced more tolerant joint-angle thresholds, geometric open-palm detection, and a hand-size-relative pointing threshold.

The following results summarize initial developer-reported functional checks of the current prototype.

| Subsystem | Successful checks | Total checks |
| --- | ---: | ---: |
| Gesture recognition (version 2) | 12 | 12 |
| UDP communication (local loopback) | 8 | 8 |
| Virtual vest | 9 | 9 |
| **Total** | **29** | **29** |

The checks covered valid and invalid gestures, pointing with either hand, stability filtering, duplicate-command suppression, message reception, motor animations, automatic pattern completion, interruption by new commands, and command history.

These are preliminary functional checks, not a formal accuracy benchmark, hardware validation, usability study, or evidence of safe real-world navigation.

## 10. Planned Evaluation

The assignment requires comparing haptic guidance with spoken guidance using a fixed laboratory route with 3–4 obstacles and 3–5 pairs of participants.

The primary planned measures are route completion time and number of obstacle contacts. Additional exploratory measures may include command interpretation errors, command repetitions, perceived ease of use, and participant feedback.

A proposed within-subjects design would allow each pair to experience both guidance conditions, with counterbalanced condition order where feasible. The final protocol will be established before data collection.

Physical trials require prior hardware and safety validation, soft obstacles, an independent safety spotter, and immediate intervention when necessary. The current software prototype must not be used to guide a person who cannot see. Single-computer mode (UDP) has no delivery guarantee or connection-loss handling. MQTT mode stops the vest when the link is lost, but this has only been checked in software, has not been validated with hardware or participants, and there is still no independent emergency stop.

## 11. Roadmap

- [x] Development environment and webcam setup
- [x] MediaPipe hand tracking
- [x] Four gesture commands and temporal validation
- [x] Iterative refinement of gesture recognition
- [x] Local UDP communication
- [x] Initial haptic pattern design
- [x] Virtual TactSuit Pro simulator
- [x] Initial functional checks
- [x] Communication between two computers via MQTT (tested on one machine with a local broker; not yet across two computers or with a cloud broker)
- [x] Heartbeat and connection-loss handling (MQTT mode)
- [ ] Independent emergency-stop mechanism
- [ ] Shared haptic pattern definitions and hardware abstraction
- [ ] Physical bHaptics TactSuit Pro integration
- [ ] Hardware motor mapping and safety validation
- [ ] Pilot testing and haptic pattern refinement
- [ ] Experimental comparison with spoken guidance
- [ ] Results analysis, final report and presentation

## 12. Team

Developed by a three-member student team for the Interactive Technologies course of the MSc in Human–Computer Interaction, University of Patras.

Repository owner: [Loucas02](https://github.com/Loucas02). Additional contributor names can be added by the team.

## 13. Resources

- [MediaPipe Gesture Recognizer](https://ai.google.dev/edge/mediapipe/solutions/vision/gesture_recognizer)
- [OpenCV](https://opencv.org/)
- [Python Tkinter documentation](https://docs.python.org/3/library/tkinter.html)
- [bHaptics Developer Documentation](https://dev-docs.bhaptics.com/)
- [bHaptics Designer](https://designer.bhaptics.com/)

---

Academic research prototype. Not a certified assistive navigation or safety system.
