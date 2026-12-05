import time
import requests

BASE = "http://10.151.40.110:8000/api/v1"

# 1. Authenticate as admin
auth = requests.post(f"{BASE}/auth/login", json={"username": "admin", "password": "admin123"})
token = auth.json().get("access_token") or auth.json().get("token")
headers = {"Authorization": f"Bearer {token}"}

# 2. Trigger the built-in 'honeypot_scan' breach scenario
print("[1] Launching 'honeypot_scan' attack scenario...")
res = requests.post(f"{BASE}/demo/scenarios/honeypot_scan", headers=headers)
print(f"    Status: {res.status_code} -> {res.text}\n")

# 3. Give backend/worker/consumer.py + ai/rules.py time to process the telemetry
print("[2] Waiting 3 seconds for AI worker to process honeypot telemetry...")
time.sleep(3)

# 4. Verify Honeypot Hits, Honeytokens, Incidents, and Mobile Pending Actions
for label, endpoint in [
    ("Honeypot Hits", "/honeypot/hits"),
    ("Honeytoken Status", "/honeypot/honeytokens"),
    ("Active Incidents", "/incidents"),
    ("Pending Mobile Actions", "/actions/pending"),
]:
    r = requests.get(f"{BASE}{endpoint}", headers=headers)
    print(f"[3] {label} ({r.status_code}):\n    {r.text}\n")
