# MaxTotalSec

Project for PoliHack V.20 — integrated security demo: digital honeypots,
AI-driven behavioral analysis, and a Bluetooth physical layer.

## One-command startup (Windows)

From PowerShell, in this folder:

```powershell
.\start-all.ps1
```

This starts the whole demo stack:
1. **Mosquitto MQTT broker** (Docker, ports 1883 + 9001)
2. **Backend physical event consumer** in a new window (live event feed + SQLite store)
3. **Expo dev server** in this window — scan the QR code with Expo Go

Phone and PC must be on the same Wi-Fi (LAN mode auto-detects the broker IP).
If the phone is on a different network, use tunnel mode with a public broker:

```powershell
.\start-all.ps1 -Tunnel -BrokerUrl "wss://your-public-broker:8084/mqtt"
```

To stop everything:

```powershell
.\stop-all.ps1
```

## Manual startup

If you prefer to start each piece yourself:

```bash
# 1. Broker
docker run -d --name max-total-sec-mqtt -p 1883:1883 -p 9001:9001 \
  -v mobile/mosquitto.conf:/mosquitto/config/mosquitto.conf eclipse-mosquitto:2

# 2. Backend consumer (terminal 1)
cd backend
pip install -r requirements.txt
python physical_event_consumer.py --host 127.0.0.1 --port 1883

# 3. Phone app (terminal 2)
cd mobile
npm install
npx expo start --lan --port 8083
```

## Project layout

```
├── start-all.ps1          # One-command startup (Windows)
├── stop-all.ps1           # Stop the stack
├── mobile/                # React Native + Expo phone app (physical layer)
│   ├── App.tsx
│   ├── app.json
│   ├── metro.config.js    # Forces mqtt browser bundle for React Native
│   ├── mosquitto.conf
│   └── src/
│       ├── config.ts      # Dynamic broker URL resolution
│       ├── services/      # mqtt, bluetooth, event builders
│       ├── screens/       # Auth, PhysicalLayer, Simulation
│       └── components/
└── backend/               # Event consumer + AI-facing helpers
    ├── physical_event_consumer.py
    ├── requirements.txt
    └── README.md
```

## Data flow

```
Phone (Bluetooth auth) ──MQTT──> Mosquitto ──> physical_event_consumer.py
                                                  ├──> events.db (SQLite)
                                                  ├──> physical_events.jsonl
                                                  └──> AI risk signal (stdout)
```

See `mobile/README.md` for phone app details and `backend/README.md` for how
the AI consumes the events.
