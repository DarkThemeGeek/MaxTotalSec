# MaxTotalSec — Physical Layer Mobile App

Cross-platform phone app (React Native + Expo) that acts as the **physical
security layer** for the two-day integrated security demo. It authenticates a
user over **Bluetooth Low Energy**, then publishes physical-layer events
(badge swipes, door opens, camera motion, failed auth) to the same MQTT event
bus used by the honeypot network and behavioral AI engine.

## How it fits the two-day plan

| Plan component | This app's role |
|---|---|
| Physical sensors (Role C) | Phone = the user's Bluetooth badge; publishes badge/door/camera events |
| Event bus (MQTT) | Publishes to `sec/events/physical`; subscribes to `sec/commands/physical` |
| Event schema | `timestamp, source_layer: "physical", entity {type,id}, event_type, details` |
| Correlation input | Physical events flow into the same store as digital + AI events |

## Prerequisites

- Node.js 18+
- [Expo CLI](https://docs.expo.dev/workflow/expo-cli/) (`npm i -g expo-cli`) or use `npx expo`
- The Expo Go app on your phone (iOS App Store / Google Play)
- A Mosquitto broker with the WebSockets plugin (for live MQTT). See `mosquitto.conf` below.

## One-command startup

```bash
cd mobile
npm install
npx expo start
```

Then scan the QR code with Expo Go. The app runs in **Simulation Mode** by
default, so no Bluetooth hardware is required for the day-2 demo.

## MQTT broker (Mosquitto)

The rest of your system (honeypots, AI engine, dashboard) should already be
running a Mosquitto broker. The broker URL is resolved dynamically by
`getBrokerUrl()` in `src/config.ts` — **nothing is hardcoded**:

1. **LAN mode (recommended, no config needed):** run `npx expo start --lan --port 8083`.
   The app auto-detects your PC's LAN IP from Expo's host URI and connects to
   `ws://<pc-ip>:9001`. Just make sure the phone and PC are on the same Wi-Fi.

2. **Tunnel mode:** the phone can't reach your PC's LAN IP directly, so set an
   env var in your terminal before starting (PowerShell):

```powershell
$env:EXPO_PUBLIC_MQTT_BROKER="ws://192.168.1.100:9001"
npx expo start --tunnel --port 8083
```

Replace `192.168.1.100` with your PC's actual LAN IP. This is a runtime env var
— no code changes required.

### mosquitto.conf

A minimal broker config that exposes MQTT (1883) and WebSockets (9001):

```conf
# mosquitto.conf
listener 1883
listener 9001
protocol websockets
allow_anonymous true
```

Run it:

```bash
docker run -it -p 1883:1883 -p 9001:9001 \
  -v $(pwd)/mosquitto.conf:/mosquitto/config/mosquitto.conf \
  eclipse-mosquitto:2
```

Or install Mosquitto locally and point the config at `mosquitto.conf`.

## App flow

1. **Auth screen** — pick a simulated user (`user_01` … `user_20`), enter a 4+
   digit PIN, tap **Authenticate via Bluetooth**.
2. The app runs a simulated BLE challenge-response handshake with a badge
   reader and publishes a `ble_auth` event (low severity on success, high on
   failure).
3. On success you reach the **Physical Layer** dashboard where you can:
   - Badge swipe / open door / camera motion (publishes events)
   - Force an anomalous-access event for the demo attack scenarios
   - View the live physical event feed, color-coded by severity
   - Log out (disconnects MQTT + BLE)

## Bluetooth — simulation vs real

- **Simulation mode (default):** Works on any phone with no BLE hardware.
  Scanning, connect, and auth are faked with realistic delays. This is what
  you demo on day 2.
- **Real BLE mode:** Set `simulation.enabled = false` in `src/config.ts` and
  wire `expo-bluetooth` (or `react-native-ble-plx` via a dev client) into
  `src/services/bluetoothService.ts`. The iOS/Android `Info.plist` /
  Bluetooth permission keys are already declared in `app.json`.

## Project structure

```
mobile/
├── App.tsx                  # Navigation container
├── app.json                 # Expo config + Bluetooth permissions
├── package.json
├── src/
│   ├── types/index.ts       # Shared event & entity types (matches plan schema)
│   ├── config.ts            # MQTT broker URL, BLE UUIDs, simulated users/zones
│   ├── services/
│   │   ├── mqttService.ts   # MQTT.js client (publish/subscribe)
│   │   ├── bluetoothService.ts # BLE scan/connect/auth (+ simulation)
│   │   └── eventService.ts  # Builds & publishes physical SecurityEvents
│   ├── screens/
│   │   ├── AuthScreen.tsx
│   │   ├── PhysicalLayerScreen.tsx
│   │   └── SimulationScreen.tsx
│   └── components/
│       ├── EventCard.tsx
│       ├── StatusBadge.tsx
│       └── UserPicker.tsx
└── README.md
```

## Demo tips for day 2

- Keep the app on a phone next to the dashboard laptop so the audience can
  see events appear in both places simultaneously.
- Use the **Simulation** screen to force `badge_swipe` and high-severity
  `anomalous_access` events during the credential-theft and insider-leak
  scenarios.
- Failed Bluetooth auth publishes a `high`-severity event — great for showing
  the correlation rule *"badge-in with no digital session"* or *"impossible
  travel between badge and VPN"*.

## License

MIT — part of the MaxTotalSec demo system.
