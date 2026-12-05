# MaxTotalSec — Physical Layer Mobile App

React Native + Expo app for the physical security layer: pick a demo user,
enter a PIN, and authenticate by proving proximity to a BLE badge reader with
an Ed25519 challenge-response handshake. All results and threat signals are
shown locally on the phone — nothing is published to an event bus.

## Run it (Expo Go)

```bash
cd mobile
npm install
npx expo start --lan --port 8083
```

Scan the QR code with Expo Go. The app starts in **simulation mode**: a virtual
reader runs the same crypto protocol as real hardware, so no BLE device is
needed. Phone and computer must be on the same Wi-Fi; use `--tunnel` otherwise.

`./start-all.sh` (Linux/macOS) or `.\start-all.ps1` (Windows) do this for you.

> Do **not** install `expo-dev-client` for this flow. Its presence makes
> `expo start` produce a development-build QR URL (`exp+...://expo-development-client/...`)
> that Expo Go cannot open — it captures the code and drops you back to the
> Expo Go menu.

## Real Bluetooth (development build)

Expo Go does not include the native `react-native-ble-plx` module. To test real
BLE, build a development client:

```bash
cd mobile
npm install expo-dev-client
npx expo run:android        # or: npx expo run:ios
npx expo start --dev-client --port 8083
```

Then turn simulation off in the app's BLE toggle. Set
`EXPO_PUBLIC_READER_PUBLIC_KEY` to the reader's Ed25519 public key (generate a
keypair with `node tools/reader-keygen.js`). Without a pinned key, real-BLE auth
fails closed.

## App flow

1. **Auth screen** — select a simulated user (`user_01` … `user_20`), enter a
   4–8 digit PIN, tap **Authenticate via Bluetooth**.
2. The app scans/connects (virtual reader in simulation), runs the
   challenge-response handshake, and checks reader identity, nonce freshness,
   replay/counter, signal strength, and failed-attempt lockout.
3. **Physical Layer screen** — shows the authenticated user, verified reader,
   signal strength, environment, and any locally detected security threats.
   **Logout** disconnects and returns to the auth screen.

The PIN is verified locally and never sent over BLE. The phone's long-term
signing seed lives in Expo SecureStore (Keystore-backed on Android).

## Project structure

```
mobile/
├── App.tsx                    # Auth -> PhysicalLayer navigation
├── app.json                   # Expo config + BLE permissions plugin
├── metro.config.js            # Default Expo Metro config
├── plugins/withBlePermissions.js  # Android BLE permission manifest entries
├── tools/reader-keygen.js     # Generate a reader keypair for real BLE
└── src/
    ├── config.ts              # BLE UUIDs, policies, simulated users
    ├── services/
    │   ├── bluetoothService.ts  # Scan/connect, simulation, orchestration
    │   ├── bleAuth.ts           # Challenge/response, replay + threat checks
    │   ├── blePermissions.ts    # Android/iOS permissions
    │   └── crypto.ts            # Ed25519, nonces, PIN storage
    ├── screens/               # AuthScreen, PhysicalLayerScreen
    ├── components/            # StatusBadge, UserPicker
    └── types/                 # Shared types
```

## Legacy MQTT files

`mosquitto.conf` and `backend/` belong to the earlier MQTT event-bus design.
The current app does not publish events, so they are unused.
