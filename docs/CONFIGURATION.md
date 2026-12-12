# Configuration

Copy `.env.example` to `.env`. Docker Compose passes it to every service.

| Variable | Default | Description |
|---|---|---|
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `mts` / `mts_dev_pw` / `maxtotalsec` | Database credentials |
| `DATABASE_URL` | `postgresql://mts:mts_dev_pw@postgres:5432/maxtotalsec` | Connection string for the API and the worker |
| `MQTT_HOST` / `MQTT_PORT` | `mosquitto` / `1883` | Event bus |
| `JWT_SECRET` | `change-me-for-demo` | JWT signing key. **Change this** |
| `TOKEN_HOURS` | `12` | Token lifetime |
| `RISK_THRESHOLD` | `70` | Score that opens an incident |
| `AMBER_THRESHOLD` | `50` | Score that joins an existing incident |
| `INCIDENT_WINDOW_MIN` | `15` | Correlation window, in minutes |
| `AI_TRAINING_DATA` | `data/events.json` | Training data for the model at startup |
| `ANTHROPIC_API_KEY` | *(empty)* | Turns on Claude summaries; the template is used without it |
| `MTS_IGNORE_WEEKEND` | `1` in compose | Treat weekends as working days |
| `MTS_IGNORE_HOURS` | `1` in compose | Neutral hour features for live events, so evening demos aren't flagged as "unusual hour" |

Phone app variables (`mobile/.env`, native builds only): `EXPO_PUBLIC_API_URL`, `EXPO_PUBLIC_MQTT_URL`, `EXPO_PUBLIC_READER_PUBLIC_KEY`.

---

[← Back to README](../README.md)
