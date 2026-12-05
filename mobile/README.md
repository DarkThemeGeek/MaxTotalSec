# MaxTotalSec — Physical Layer Mobile App

React Native + Expo app for the physical security layer: pick a demo user and a
door, enter a PIN, and authenticate by proving proximity to a BLE badge reader
with an Ed25519 challenge-response handshake. **Every badge tap is published to
the control room** (MQTT over WebSockets), where the backend stores it and the
behavioral AI scores it. A **Control room** screen lets a responder approve or
reject the proposed actions.

## Run it as a web app (the demo way: nothing to install on the phone)

From the repository root:

```bash
./start-mobile-docker.sh     # prints a QR code for http://<laptop IP>:8090
```

- **Open it:** scan the QR code with the phone camera, or type the address in any browser (Android or iPhone).
- **How it's built:** `mobile/Dockerfile` builds the app with `npx expo export --platform web`, and nginx serves it (`mobile/nginx.conf`, port 8090).
- **Addresses:** nginx forwards `/api/` to the API and `/mqtt` to Mosquitto's WebSocket port. The app uses the **same address as the page**, so nothing is hard-coded and nothing needs configuring (`src/services/network.ts`). Over https it uses `wss://` automatically.
- **Bluetooth:** in the browser it is always simulated (virtual reader, same Ed25519 protocol).
- **After a code change:** `docker compose up -d --build mobile`.

**The phone can't open the page?** The Wi-Fi probably blocks phone-to-laptop traffic.
- **Phone hotspot (preferred):** use a phone hotspot and run the script again.
- **Public link (backup):** run `./start-tunnel.sh`. While the link is up, anyone who has it can use the phone app; stop it with `docker compose stop tunnel`.

## Run it natively (developers only: Expo Go, Node.js on the laptop)

> The Expo Go app in the stores only supports the newest Expo SDK; this app uses SDK 51, so
> the store version of Expo Go may refuse it. Use the web app for the demo.

Start the backend first (from the repository root): `docker compose up -d --build`.

```bash
cd mobile
npm install
npx expo start --lan --port 8083
```

Scan the QR code with Expo Go. The app starts in **simulation mode**: a virtual
reader runs the same crypto protocol as real hardware, so no BLE device is
needed. Phone and computer must be on the same Wi-Fi.

`./start-all.sh` (Linux/macOS) or `.\start-all.ps1` (Windows) do this for you.

> Do **not** install `expo-dev-client` for this flow. Its presence makes
> `expo start` produce a development-build QR URL (`exp+...://expo-development-client/...`)
> that Expo Go cannot open — it captures the code and drops you back to the
> Expo Go menu.

## Event bus and API address (important)

On the phone, `localhost` is the phone itself, so the app must use the
**laptop's Wi-Fi IP**:

| What | Default | Override |
|---|---|---|
| Event bus (Mosquitto, MQTT over WebSockets) | `ws://<laptop IP>:9001` | `EXPO_PUBLIC_MQTT_URL` in `mobile/.env`, or the **Event bus** field on the login screen |
| API (approvals) | `http://<laptop IP>:8000/api/v1` | `EXPO_PUBLIC_API_URL` in `mobile/.env`, or the **API** field on the Control room login |

- **Default:** the app uses the IP Expo already serves it from (the address in the QR code), so on the same Wi-Fi it works without any setup.
- **Find the laptop IP:** `ipconfig getifaddr en0` (macOS) or `ipconfig` (Windows).
- **Tunnel mode or a hotspot:** set the addresses yourself, e.g.:

```bash
cp .env.example .env
# EXPO_PUBLIC_MQTT_URL=ws://192.168.1.23:9001
# EXPO_PUBLIC_API_URL=http://192.168.1.23:8000/api/v1
```
Restart Expo after changing `.env`. Some campus or guest Wi-Fi networks block device-to-device traffic; use a phone hotspot then.

## What a badge tap sends

Topic `secsys/physical/{zone}/{reader}`, e.g. `secsys/physical/server_room/reader_02`:

```json
{ "timestamp": "2026-12-05T10:34:51.123Z", "source_layer": "physical", "source_id": "reader_02",
  "entity": { "type": "user", "id": "u-andrei" }, "event_type": "badge_in",
  "details": { "method": "ble", "success": true, "reader_id": "reader_02",
               "zone_id": "server_room", "signature_valid": true } }
```

- **Fields:**
  - `success`: whether the BLE challenge-response succeeded.
  - `signature_valid`: `false` when the reader or badge could not prove its identity (unknown reader, replayed response). The AI scores that as a cloned badge (90).
- **When it's sent:** failed taps are sent too.
- **If the broker is down:** login still works and the screen shows "Badge tap NOT sent".
- **Users and zones:** the same as the backend (`docs/users.json`, `db/init.sql`):

| Zone | Reader |
|---|---|
| `office_a` | `reader_01` |
| `server_room` | `reader_02` |
| `office_b` | `reader_03` |
| `lab` | `reader_04` |

## App flow

1. **Auth screen:**
   - Pick a user (buttons show the name, events send the id, e.g. `u-andrei`) and a door.
   - Check the event bus address, enter a 4–8 digit PIN, and tap **Authenticate via Bluetooth**.
2. **The handshake:** the app scans and connects (to the virtual reader in simulation) and runs the challenge-response. It checks:
   - reader identity
   - nonce freshness
   - replay/counter
   - signal strength
   - failed-attempt lockout
3. **The badge tap is published**, and the result appears on the screen.
4. **Physical Layer screen:** shows the user, door, whether the tap reached the control room, the verified reader, signal strength, and any BLE security signals.
5. **Control room screen** (button on both screens):
   - Log in as `responder / responder123`.
   - See the actions waiting for approval; the list refreshes every 10 s.
   - Open an incident to see its risk score, the AI summary and the timeline with reasons.
   - **Approve** or **Reject** an action.

The PIN is verified locally and never sent over BLE or the network. The phone's
long-term signing seed lives in Expo SecureStore (Keystore-backed on Android).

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

## Project structure

```
mobile/
├── App.tsx                    # Auth -> PhysicalLayer / ControlRoom navigation
├── app.json                   # Expo config + BLE permissions plugin
├── .env.example               # Reader key, event bus and API addresses
├── plugins/withBlePermissions.js  # Android BLE permission manifest entries
├── tools/reader-keygen.js     # Generate a reader keypair for real BLE
└── src/
    ├── config.ts              # BLE UUIDs, policies, users, zones, network
    ├── services/
    │   ├── bluetoothService.ts  # Scan/connect, simulation, orchestration
    │   ├── bleAuth.ts           # Challenge/response, replay + threat checks
    │   ├── badgeEvents.ts       # Badge tap -> contract event -> MQTT topic
    │   ├── mqttPublisher.ts     # Minimal MQTT 3.1.1 publish over WebSockets
    │   ├── network.ts           # Laptop address (env or Expo host)
    │   ├── api.ts               # REST client: login, approvals, incidents
    │   ├── blePermissions.ts    # Android/iOS permissions
    │   └── crypto.ts            # Ed25519, nonces, PIN storage
    ├── screens/               # AuthScreen, PhysicalLayerScreen, ControlRoomScreen
    ├── components/            # StatusBadge, UserPicker
    └── types/                 # Shared types
```

## Not done yet

- Expo push notifications (`POST /devices/push-token`): needs `expo-notifications`
  and an Expo project id. Until then the Control room screen refreshes every 10 s.

`mosquitto.conf` here is a leftover; the broker used by the demo is
`mosquitto/mosquitto.conf` in the repository root (started by docker compose).
