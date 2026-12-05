# MaxTotalSec

Project for PoliHack V.20 — integrated security demo: digital honeypots,
AI-driven behavioral analysis, and a Bluetooth physical layer.

## What runs today

The phone app is **Bluetooth-only**: pick a demo user, enter a PIN, and run an
Ed25519 challenge-response handshake with a badge reader (proximity
verification). Threat signals are shown locally on the phone. There is no MQTT
event bus and no event feed anymore.

`backend/` and `mobile/mosquitto.conf` are leftovers from the earlier MQTT
design. They are kept for reference but are **not started** by the scripts.

## One-command startup (Linux / macOS)

From a shell, in this folder:

```bash
./start-all.sh
```

This installs dependencies on first run (`npm install` in `mobile/`) and starts
Expo in this terminal with a QR code to scan in **Expo Go**. Expo Go runs the
app in simulation mode, so no Bluetooth hardware is needed.

```bash
./start-all.sh --expo-port 8084          # custom Expo port
./start-all.sh --tunnel                  # phone on a different network
./start-all.sh --no-install              # skip npm install
```

To stop it, press Ctrl+C in that terminal, or from another terminal:

```bash
./stop-all.sh                            # stop Expo on port 8083
./stop-all.sh --port 8084 --all          # custom port / any Expo server
```

Phone and computer must be on the same Wi-Fi for LAN mode. Node.js 18+ and npm
are required.

## One-command startup (Windows)

From PowerShell, in this folder:

```powershell
.\start-all.ps1
```

This starts the Expo dev server in this window — scan the QR code with Expo Go.
Use `.\start-all.ps1 -Tunnel` if the phone is on a different network. Stop with
Ctrl+C or `.\stop-all.ps1`.

## Manual startup (any platform)

```bash
cd mobile
npm install
npx expo start --lan --port 8083
```

## Expo Go vs. real Bluetooth

- **Expo Go (default):** simulation mode. A virtual reader runs the same
  Ed25519 challenge-response as real hardware. This is the demo path.
- **Real BLE:** Expo Go does not contain the `react-native-ble-plx` native
  module. You need a development build:

  ```bash
  cd mobile
  npm install expo-dev-client
  npx expo run:android
  npx expo start --dev-client
  ```

  Also set `EXPO_PUBLIC_READER_PUBLIC_KEY` to the reader's Ed25519 public key
  (see `mobile/tools/reader-keygen.js`). Do not install `expo-dev-client` when
  using Expo Go: it makes the QR code a development-build URL that Expo Go
  cannot open (it will just return to the Expo Go menu).

## Project layout

```
├── start-all.sh           # One-command startup (Linux / macOS)
├── stop-all.sh            # Stop Expo (Linux / macOS)
├── start-all.ps1          # One-command startup (Windows)
├── stop-all.ps1           # Stop Expo (Windows)
├── mobile/                # React Native + Expo phone app (physical layer)
│   ├── App.tsx            # Auth -> PhysicalLayer navigation
│   ├── app.json
│   ├── metro.config.js
│   └── src/
│       ├── config.ts      # BLE UUIDs, policies, simulated users
│       ├── services/      # BLE transport, challenge-response, crypto
│       ├── screens/       # Auth, PhysicalLayer
│       └── components/
└── backend/               # Legacy MQTT event consumer (unused by the app)
```

## Data flow (local, on the phone)

```
Phone scans/connects to BLE reader
  -> Ed25519 challenge-response + replay/signal checks
  -> authenticated screen + locally displayed threat signals
```

See `mobile/README.md` for app details.
