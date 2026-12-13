# Remote Haptic Guide

A gesture-based remote navigation prototype that translates hand gestures into directional haptic feedback for a walker using the bHaptics TactSuit Pro.

**Academic project** · MSc in Human–Computer Interaction · University of Patras · Interactive Technologies · Academic year 2026–2027

**Current status (13 December 2026):** Working end-to-end software prototype. The guide and walker can run on one computer (UDP, with heartbeat, acknowledgments and emergency-stop locks) or on two computers (MQTT through a cloud broker, with heartbeat, link-loss STOP and a latched emergency stop). The walker application drives a virtual on-screen vest, the real vest through the official bHaptics SDK, or both. Physical hardware testing and participant evaluation are pending.

## 1. Project Overview

The project explores how a human guide can communicate navigation instructions to a walker without relying on visual or verbal feedback. The guide performs hand gestures in front of a webcam. The system recognizes the gestures, validates their stability, transmits commands over UDP, and maps the commands to distinct haptic patterns.

The intended final system uses a bHaptics TactSuit Pro vest. Four custom patterns have been created in the official bHaptics Designer, mapped to events in the Developer Portal, deployed and successfully requested from Python. The official Player Visualizer has been used to verify visual playback without the physical vest.

The Tkinter virtual vest and the bHaptics SDK are two outputs of the same walker application (`virtual_vest.py --output virtual|bhaptics|both`), so the full system can be tested without the physical vest or the bHaptics Player.

The main design objective is to create distinct, intuitive haptic cues that can be recognized quickly and with minimal cognitive effort. This objective has not yet been validated with participants.

## 2. System Architecture

```mermaid
flowchart TD
    subgraph Guide[Guide computer]
        A[Webcam] --> B[MediaPipe Gesture Recognizer]
        B --> C[Gesture classification]
        C --> D[0.5 s stability filter]
        D --> E[UDP sender]
        K[Keyboard E - Emergency STOP] --> E
        B --> H[Heartbeat and ACK polling]
        H --> E
        E --> L[ACK status and RTT logging]
    end
    E -->|single: UDP commands, heartbeat, ACK| F
    E -->|mqtt: state + heartbeat via broker| F
    subgraph Walker[Walker computer]
        F[virtual_vest.py receiver] --> S[Watchdog and safety lock]
        S --> G[Output switch --output]
        G --> X[On-screen virtual vest]
        G --> I[Official bHaptics Python SDK]
        I --> P[bHaptics Player]
        P --> V[Official Visualizer - tested]
        P -.-> T[Physical TactSuit Pro - pending validation]
    end
```

The prototype has two modes, selected with `--mode` when starting each application:

- **`single`** (default): guide and walker run on the same computer and communicate over UDP on `127.0.0.1:5005`. Each confirmed gesture is sent once as an event.
- **`mqtt`**: guide and walker run on separate computers, possibly on different networks, and communicate through an MQTT broker (see [section 8.5](#85-two-computer-mode-mqtt)). The guide sends its current command state continuously, and the vest stops if it loses the guide.

The walker application, `virtual_vest.py`, also selects its output with `--output`:

- **`virtual`** (default): on-screen vest only. No bHaptics account, Player or vest needed.
- **`bhaptics`**: the real vest through the bHaptics SDK and Player (needs the credentials in Section 7.5).
- **`both`**: both at once, for example to watch the on-screen vest while testing the real one.

Modes and outputs combine freely, e.g. `virtual_vest.py --mode mqtt --output both`. The older `receiver.py` is a separate legacy console tool that only understands plain command strings.

## 3. Gesture Commands

| Gesture / input | Command | Intended action |
| --- | --- | --- |
| Index finger pointing left | `LEFT` | Turn left |
| Index finger pointing right | `RIGHT` | Turn right |
| Open palm | `STOP` | Stop moving |
| Closed fist | `FORWARD` | Move forward |
| No hand or unrecognized gesture | `NONE` | No directional command transmitted |
| Keyboard `E` (camera window focused) | `EMERGENCY_STOP` | Request STOP and lock movement commands |

The implementation combines the pretrained MediaPipe Gesture Recognizer with geometric rules based on hand landmarks. In particular, the vector between landmarks 5 (index finger base) and 8 (index fingertip) determines pointing direction in the mirrored camera frame. Joint angles help distinguish extended and folded fingers.

### Gesture validation

- A recognized gesture command must remain stable for at least 0.5 seconds before it is transmitted.
- Holding the same gesture does not continuously transmit duplicate commands.
- A neutral state lasting at least 0.3 seconds rearms the previous command, allowing it to be issued again.
- Invalid or unrecognized gestures do not generate directional commands; heartbeat messages continue during normal camera processing.
- Video timestamps are generated using a monotonic clock and constrained to be strictly increasing, avoiding duplicate or non-increasing MediaPipe input timestamps.

`NONE` is an internal recognition state, not a safety stop command. Emergency STOP bypasses gesture stability validation but depends on a responsive camera loop and keyboard focus.

## 4. Haptic Pattern Design

The official patterns were created in bHaptics Designer and deployed as four named events in the Developer Portal. Left and right refer to the **wearer's** intended left and right sides.

| Command | SDK event | Motor region | Temporal pattern | Nominal duration | Designed intensity |
| --- | --- | --- | --- | ---: | ---: |
| `LEFT` | `navigate_left` | Left side, front and back | Two 200 ms pulses, separated by a 160 ms pause | 560 ms | 70% |
| `RIGHT` | `navigate_right` | Right side, front and back | Two 200 ms pulses, separated by a 160 ms pause | 560 ms | 70% |
| `STOP` | `navigate_stop` | Entire front panel | Continuous activation | 600 ms | 80% |
| `FORWARD` | `navigate_forward` | Back panel | Four consecutive rows, bottom to top, 160 ms per row | 640 ms | 70% |

`EMERGENCY_STOP` and the connection-loss fail-safe use the same `navigate_stop` event as the ordinary STOP gesture. Their control behavior differs because they also activate a movement lock.

The durations above reflect the official Designer patterns. The on-screen virtual vest uses the earlier 550 ms left/right patterns (150 ms pause) and 600 ms forward pattern (150 ms per row). Synchronizing these implementations is planned. The simulator represents 32 schematic motor locations, with 16 on the front and 16 on the back. Its layout is not an authoritative hardware motor-index map. The actual motor mapping, intensity, timing, comfort and perceptual distinguishability require validation with the physical vest.

## 5. Technologies

| Technology | Purpose |
| --- | --- |
| Python 3.12 (64-bit) | Development environment used for the current prototype |
| OpenCV | Webcam capture and gesture visualization |
| MediaPipe Tasks | Hand landmark tracking and pretrained gesture recognition |
| NumPy | Vector and joint-angle calculations |
| Python `socket` | Bidirectional UDP communication |
| Python `asyncio` | Asynchronous UDP receiver and SDK operations |
| Python `time`, `uuid` | Timing, command IDs and ACK tracking |
| Tkinter | Walker window and virtual vest pattern animation |
| `paho-mqtt` | Two-computer mode through an MQTT broker |
| `python-dotenv` | Local loading of bHaptics credentials |
| `bhaptics-python` | Official Python SDK (`bhaptics_python` import) |
| bHaptics Designer | Custom haptic pattern authoring |
| bHaptics Developer Portal | Event mapping, application credentials and deployment |
| bHaptics Player / Visualizer | Official SDK playback and visual verification |
| Git & GitHub | Version control and team collaboration |

## 6. Project Structure

```text
RemoteHapticGuide/
├── camera_test.py           # Webcam test
├── hand_tracking.py         # Hand landmarks and recognition test
├── gesture_control.py       # Recognition, validation, heartbeat and keyboard input
├── sender.py                # Single mode: UDP commands, ACK tracking, heartbeat and local lock
├── receiver.py              # Legacy standalone console UDP receiver
├── virtual_vest.py          # Walker app: receiver, safety logic, virtual and/or real vest output
├── haptic_output.py         # bHaptics SDK output (async SDK on a background thread)
├── bhaptics_test.py         # Independent official SDK event playback test
├── config.py                # Central configuration (network, timing, events)
├── protocol.py              # MQTT mode: message format, topics, timing, state logic
├── mqtt_link.py             # MQTT mode: broker connection, presence and reconnection
├── fake_guide.py            # MQTT mode: test guide without a camera
├── .env.example             # Broker settings template
├── requirements.txt         # Python dependencies
├── .gitignore               # Local files excluded from version control
└── README.md                # Project documentation
```

Local-only files include `.venv/`, `.env` and `gesture_recognizer.task`. Do not commit credentials, the virtual environment or the downloaded model. The official Designer patterns and deployed event configuration currently reside in the bHaptics platform, not in this Git repository.

Central configuration, shared haptic definitions, reusable gesture/safety modules and unified dashboards are planned; they are not part of this milestone.

## 7. Installation

The following instructions target Windows PowerShell, matching the development environment used for the prototype. Python 3.12 and Git should be installed. Visual Studio Code is recommended.

### 7.1 Clone the repository

```powershell
git clone https://github.com/Loucas02/RemoteHapticGuide.git
cd RemoteHapticGuide
```

If the repository is private, access must first be granted by its owner. If the latest milestone is still on a development branch, switch to that branch after cloning or use the merged `main` branch once available.

### 7.2 Create a virtual environment

```powershell
py -3.12 -m venv .venv
```

### 7.3 Install dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

These commands use the virtual environment directly and do not require changing PowerShell execution policies. The requirements must include `opencv-python`, `mediapipe`, `numpy`, `bhaptics-python` and `python-dotenv` (plus their resolved dependencies).

### 7.4 Download the MediaPipe model

Run the following command from the root of the project:

```powershell
curl.exe -L --fail "https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task" -o gesture_recognizer.task
```

The model must be located in the same directory as `gesture_control.py` and `hand_tracking.py`.

### 7.5 Configure bHaptics

1. Install and open the official [bHaptics Player](https://www.bhaptics.com/).
2. Obtain authorized access to the team's deployed `RemoteHapticGuide` application, or create an equivalent application using the [Developer Portal](https://developer.bhaptics.com/) and [Designer](https://designer.bhaptics.com/).
3. Ensure that the deployed application contains the four event identifiers listed in Section 4, with the appropriate patterns mapped to each event.
4. Obtain the App ID and an authorized API key. Create a local `.env` file in the project root using the following template:

```dotenv
BHAPTICS_APP_ID=your_app_id
BHAPTICS_API_KEY=your_api_key
```

Replace the placeholders with authorized credentials. Keep `.env` private and transfer credentials to authorized teammates only through a secure channel. Check that Git ignores the file:

```powershell
git check-ignore -v .env
git ls-files -- .env
```

The first command should identify an ignore rule; the second should produce no output. Save and deploy any event changes in the Developer Portal before using them from Python. Do not share API keys in GitHub, screenshots or documentation.

## 8. Running the Prototype

### 8.1 Run the walker application

In a terminal in the project directory, run one of:

```powershell
.\.venv\Scripts\python.exe virtual_vest.py                     # on-screen vest only
.\.venv\Scripts\python.exe virtual_vest.py --output bhaptics   # real vest via SDK
.\.venv\Scripts\python.exe virtual_vest.py --output both       # both
```

For `bhaptics` and `both`, open bHaptics Player (and its Visualizer, if no physical vest is connected) first. The application initializes the SDK, listens on `127.0.0.1:5005` and waits for the guide heartbeat. Its window shows the link state, any safety lock, the SDK health and a command history.

The manual LEFT / RIGHT / STOP / FORWARD buttons (single mode only) play a pattern on the selected outputs directly. They are a local test tool and bypass the link check and safety lock.

### 8.2 Run gesture control

Open a second terminal in the same directory:

```powershell
.\.venv\Scripts\python.exe gesture_control.py
```

Hold a supported gesture for at least 0.5 seconds. The matching official event should be requested and displayed in the Visualizer. The sender terminal reports the ACK status and measured round-trip time.

| Key | Action |
| --- | --- |
| `E` | Activate Emergency STOP and local movement lock |
| `Q` | Close the gesture-control application |
| Close the vest window | Stop the walker application and close the SDK connection |

The camera window must have focus for `E` and `Q`. After a safety lock, restarting the guide alone does not clear the receiver lock. For the current **software-only test procedure**, restart both applications after verifying that it is appropriate to resume. A dedicated reset and re-arming workflow is planned.

### 8.3 Test official events independently

```powershell
.\.venv\Scripts\python.exe bhaptics_test.py
```

With Player open, use the test menu: `1` for LEFT, `2` for RIGHT, `3` for STOP, `4` for FORWARD, `5` to stop vibrations and `Q` to exit. Run independently of the walker application.

### 8.4 Run other tools independently

```powershell
.\.venv\Scripts\python.exe camera_test.py
.\.venv\Scripts\python.exe hand_tracking.py
.\.venv\Scripts\python.exe receiver.py
```

Choose one tool at a time as appropriate. The legacy `receiver.py` expects plain command strings, not the current `CMD|id|command` protocol.

Do not run multiple UDP receivers on port `5005`, multiple webcam applications at the same time, or competing SDK playback scripts.

### 8.5 Two-computer mode (MQTT)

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

Walker computer (add `--output bhaptics` or `--output both` for the real vest):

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

Type `l`, `r`, `s`, `f` or `n` and press Enter to send LEFT, RIGHT, STOP, FORWARD or NONE. Type `e` for a latched emergency stop, `p` to pause the heartbeat (simulates lost messages), `x` to exit without disconnecting (simulates a crash), and `q` to quit. `--script` cycles through all commands automatically.

#### Behaviour in MQTT mode

The guide publishes its **current command state** about 10 times per second and immediately on change. A command is active only while its gesture is held: it becomes active after being held for 0.5 s, and the state returns to `NONE` (no vibration, keep moving) 0.3 s after the hand is lowered.

| State | Vest output |
| --- | --- |
| `LEFT` / `RIGHT` | The double pulse repeats about once per second |
| `STOP` | The entire front panel vibrates continuously |
| `FORWARD` | The back-panel wave plays once when the state begins |
| `NONE` | No vibration |

With `--output bhaptics` or `both`, the SDK event for the state is requested when the state begins and requested again while it is held: LEFT / RIGHT about once per second, STOP back to back so that it feels continuous, and FORWARD once.

The vest switches to `STOP` and shows **LINK LOST** when:

- no valid command has arrived for 1 s,
- the guide is reported offline (clean exit, or the broker's Last Will after a crash),
- the vest loses its broker connection, or
- no guide has connected yet (shown as **WAITING FOR GUIDE**).

It resumes following the guide as soon as fresh commands arrive. Both applications reconnect automatically with increasing delays (1–15 s).

**Emergency stop:** pressing `E` in the guide's camera window latches the guide, which then publishes `EMERGENCY_STOP` as its state instead of its gestures. Because it is repeated with every heartbeat, a single lost message does not matter. On receipt the vest shows **EMERGENCY STOP - LOCKED** and holds STOP until the vest application is restarted, even if the guide disconnects or reconnects. Restart both applications to clear it.

Commands carry a sequence number and timestamp. The vest drops out-of-order messages and messages more than 2 s old by the guide's clock. This assumes both computers have their clocks synchronised automatically. If they are not, every command is rejected and the vest stays stopped; `--max-age 0` disables the check.

#### Topics

For session `ABC123`:

| Topic | Publisher | Content |
| --- | --- | --- |
| `haptic/ABC123/cmd` | Guide | `{"cmd": "LEFT", "seq": 42, "run": "…", "ts": …}`, QoS 0, not retained |
| `haptic/ABC123/status` | Vest | State, zone, reason, emergency lock, output, SDK health, delay, once per second and on change |
| `haptic/ABC123/guide/online` | Guide | `online` / `offline`, retained, Last Will `offline` |
| `haptic/ABC123/vest/online` | Vest | `online` / `offline`, retained, Last Will `offline` |

Commands are deliberately not retained: a retained command from an earlier session could otherwise reach a vest that has just started.

## 9. Communication, Safety and Development Testing

### 9.1 UDP protocol

| Message | Example | Direction |
| --- | --- | --- |
| Heartbeat | `HEARTBEAT` | Guide → receiver |
| Locked heartbeat | `HEARTBEAT_LOCKED` | Guide → receiver |
| Command | `CMD\|<unique-id>\|LEFT` | Guide → receiver |
| Acknowledgment | `ACK\|<unique-id>\|REQUESTED` | Receiver → guide |

Command IDs are generated with UUIDs. The sender matches returned ACKs to pending commands and checks for timeouts without blocking the camera loop. Movement commands are not automatically retransmitted.

| Status | Meaning |
| --- | --- |
| `REQUESTED` | Receiver reports an accepted SDK playback request, or an emergency request already applied |
| `BLOCKED_LOCKED` | Movement blocked by the receiver safety lock |
| `BLOCKED_NO_LINK` | Movement blocked because the receiver has no active heartbeat |
| `SDK_ERROR` | SDK request failure detected by the receiver |
| `ACK TIMEOUT` | Sender did not receive/process a matching ACK within the configured timeout (local diagnostic, not a wire status) |

The SDK request result and ACK do not confirm physical vibration, human perception or movement. The reported RTT includes transport, receiver processing, SDK request handling and sender polling; it is not the physical haptic response latency.

### 9.2 Safety and reliability mechanisms

| Mechanism | Current behavior |
| --- | --- |
| Heartbeat | Sent every 0.5 s from the camera processing loop while responsive |
| Connection watchdog | Detects missing heartbeats after a nominal 2 s timeout |
| Connection-loss fail-safe | Requests STOP and latches the receiver movement lock |
| Emergency STOP | Keyboard `E` sends a dedicated command and latches the sender lock; receiver latches its own lock on receipt |
| Locked heartbeat | Repeatedly communicates the emergency state even if the original emergency packet is lost |
| Movement lock | Rejects LEFT, RIGHT and FORWARD; STOP remains available |
| Reconnection | Restored heartbeat does not automatically clear the receiver lock |
| SDK failure | Detected playback failures activate the receiver lock; a failed movement request triggers an attempted STOP |
| ACK timeout | Reports missing confirmation after a nominal 1 s; does not yet automatically lock the guide |

These are experimental software safeguards, not certified safety mechanisms. UDP does not guarantee delivery, order or uniqueness. The receiver does not yet implement robust command deduplication, packet freshness/session authentication or comprehensive loss/reordering handling. Watchdog and emergency processing can be delayed by SDK calls, and Bluetooth/physical vest disconnection is not yet monitored. No mechanism physically stops a walker. Receiver restart clears its in-memory lock; a controlled re-arming workflow is still needed.

### 9.3 Development history and test results

An iterative approach was used to improve gesture recognition. The initial version was sensitive to finger bending, pointing direction and hand orientation. The second version introduced more tolerant joint-angle thresholds, geometric open-palm detection and a hand-size-relative pointing threshold. Strictly increasing MediaPipe timestamps were subsequently added following a runtime timestamp error during integration; the developer reported successful operation after the fix.

The following results summarize developer-reported functional checks through 11 December 2026:

| Subsystem / test suite | Successful checks | Total checks |
| --- | ---: | ---: |
| Gesture recognition (version 2) | 12 | 12 |
| UDP communication (initial local loopback) | 8 | 8 |
| Legacy virtual vest | 9 | 9 |
| Official bHaptics SDK and Visualizer | 8 | 8 |
| Heartbeat and connection-loss fail-safe | 9 | 9 |
| ACK integration, RTT and emergency-lock regression | 12 | 12 |
| **Total recorded checklist results** | **58** | **58** |

The latest checks included successful SDK initialization, all four official events, visual playback, shutdown, connection and reconnection handling, automatic STOP requests after guide shutdown, emergency locking, rejection of movement after restarting only the guide, ACK status, RTT and missing-ACK diagnostics. End-to-end camera-to-Visualizer operation was also reported successful, but no separate completed numerical checklist is included in the total.

The count combines successive, partly overlapping manual test suites on the local development setup. It is not a formal accuracy benchmark, statistical reliability estimate, automated test-suite result, physical hardware validation, usability study or evidence of safe real-world navigation. Legacy simulator and initial UDP results refer to their earlier implementations, not compatibility with the current protocol.

## 10. Planned Evaluation

The assignment requires comparing haptic guidance with spoken guidance using a fixed laboratory route with 3–4 obstacles and 3–5 pairs of participants.

The primary planned measures are route completion time and number of obstacle contacts. Additional exploratory measures may include command interpretation errors, command repetitions, perceived ease of use, participant feedback, safety interventions and command/ACK timing. Automated CSV logging and an evaluation dashboard are planned, not implemented.

A proposed within-subjects design would allow each pair to experience both guidance conditions, with counterbalanced condition order where feasible. The final protocol will be established before data collection.

Physical trials require prior hardware and safety validation, soft obstacles, an independent safety spotter with an independent means of stopping the participant, and immediate intervention when necessary. Do not use the current prototype to guide a person who cannot see. Complete controlled hardware checks, fault-injection tests and stationary perceptual pilot tests before considering supervised walking trials.

## 11. Roadmap

### Completed software milestones

- [x] Development environment and webcam setup
- [x] MediaPipe hand tracking and four gesture commands
- [x] Temporal validation, gesture refinement and timestamp fix
- [x] Local UDP communication and initial functional checks
- [x] Custom virtual TactSuit Pro simulator
- [x] Official bHaptics Designer patterns and Developer Portal event deployment
- [x] Python SDK integration and official Player Visualizer tests
- [x] End-to-end gesture-to-official-Visualizer integration
- [x] Heartbeat, connection-loss detection and fail-safe STOP prototype
- [x] Emergency STOP and sender/receiver movement locks
- [x] ACK protocol, timeout diagnostics and RTT measurement
- [x] Two-computer communication via MQTT (cloud broker), with heartbeat, link-loss STOP and latched emergency stop
- [x] Unified walker application with virtual, SDK or combined output in both modes

### Next software milestones

- [ ] Move MQTT timing values into the central configuration
- [ ] Shared haptic pattern definitions (virtual vest timings still differ slightly from the Designer patterns)
- [ ] Guide and walker dashboards with connection and safety status
- [ ] Controlled reset/re-arming and additional network/SDK fault handling
- [ ] Evaluation dashboard, trial timing and CSV logging
- [ ] Regression/fault-injection testing

### Hardware and evaluation milestones

- [ ] Connect and test the physical bHaptics TactSuit Pro
- [ ] Validate motor mapping, direction, timing, intensity and device disconnection
- [ ] Stationary perceptual pilot testing and pattern refinement
- [ ] Validate safety procedures before supervised walking trials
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
- [bHaptics Python SDK guide](https://dev-docs.bhaptics.com/sdk/python/guide)
- [bHaptics Designer](https://designer.bhaptics.com/)
- [bHaptics Developer Portal](https://developer.bhaptics.com/)

---

Academic research prototype. Not a certified assistive navigation or safety system.
