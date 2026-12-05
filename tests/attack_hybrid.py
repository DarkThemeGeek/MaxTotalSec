from datetime import datetime, timezone
import time
import requests

BASE = "http://10.151.40.110:8000/api/v1"

# 1. Authenticate as admin
auth = requests.post(f"{BASE}/auth/login", json={"username": "admin", "password": "admin123"})
token = auth.json().get("access_token") or auth.json().get("token")
headers = {"Authorization": f"Bearer {token}"}

# 2. Reset previous test alerts so the new attacks stand out cleanly on your phone
requests.post(f"{BASE}/demo/reset", headers=headers)
print("[0] Demo state reset.\n")

# ==============================================================================
# ATTACK 1: Physical-Digital "Impossible Travel" + Insider Exfiltration
# Simulates a cloned employee badge swiping into a building door at the exact
# same time their credentials log in from another country and dump sensitive data.
# ==============================================================================
print("[1] Launching 'impossible_travel' (physical badge + remote login anomaly)...")
r1 = requests.post(f"{BASE}/demo/scenarios/impossible_travel", headers=headers)
print(f"    Status: {r1.status_code} -> {r1.text}")

print("[2] Launching 'insider' (abnormal bulk file download & privilege abuse)...")
r2 = requests.post(f"{BASE}/demo/scenarios/insider", headers=headers)
print(f"    Status: {r2.status_code} -> {r2.text}\n")

# ==============================================================================
# ATTACK 2: Honeytoken Canary Tripwire (Stealing Fake AWS Keys & Client CSV)
# Simulates an attacker finding your decoy .env file and using the planted
# AWS_SECRET_ACCESS_KEY (ht-aws-key) to exfiltrate clients_2026_full.csv.
# ==============================================================================
print("[3] Tripping armed honeytokens ('ht-aws-key' & 'ht-clients-csv')...")
now = datetime.now(timezone.utc).isoformat()

canary_events = [
    {
        "topic": "secsys/honeytoken/triggered",
        "event_type": "honeytoken_used",
        "honeytoken_id": "ht-aws-key",
        "token_id": "ht-aws-key",
        "source": "91.214.124.88",
        "ip": "91.214.124.88",
        "user": "analyst",
        "entity_type": "user",
        "entity_id": "analyst",
        "severity": "critical",
        "timestamp": now,
        "details": {"trap": "AWS_SECRET_ACCESS_KEY read from decoy .env and used via STS"},
    },
    {
        "topic": "secsys/honeytoken/triggered",
        "event_type": "honeytoken_file_access",
        "honeytoken_id": "ht-clients-csv",
        "token_id": "ht-clients-csv",
        "source": "91.214.124.88",
        "ip": "91.214.124.88",
        "user": "analyst",
        "entity_type": "user",
        "entity_id": "analyst",
        "severity": "critical",
        "timestamp": now,
        "details": {"file": "clients_2026_full.csv", "bytes_exfiltrated": 48291040},
    },
]

for ev in canary_events:
    res = requests.post(f"{BASE}/events/ingest", json=ev, headers=headers)
    print(f"    Ingested {ev['honeytoken_id']} -> {res.status_code}")

# 3. Wait for backend/worker/consumer.py + ai/rules.py to correlate all events
print("\n[4] Waiting 3 seconds for AI worker to correlate physical + digital threats...")
time.sleep(3)

# 4. Inspect the resulting incidents, honeytoken status, and mobile approval actions
for label, endpoint in [
    ("Honeytoken Status", "/honeypot/honeytokens"),
    ("Correlated Incidents", "/incidents"),
    ("Pending Mobile Actions", "/actions/pending"),
]:
    out = requests.get(f"{BASE}{endpoint}", headers=headers)
    print(f"\n[5] {label} ({out.status_code}):\n    {out.text}")
