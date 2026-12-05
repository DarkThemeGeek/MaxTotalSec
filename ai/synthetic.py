"""Generate NORMAL (non-attack) synthetic security events.

5 fake users x 7 days of: badge swipes (physical), logins and file downloads (digital).
Every event follows the shared event schema in CLAUDE.md.

Run from the project root:
    python3 ai/synthetic.py
"""

import json
import random
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

# A fixed "seed" makes the random numbers the same every run -> reproducible data.
random.seed(42)

# --- 1. Fake users and their normal habits ---------------------------------
# Each user has a usual start hour, laptop, IP address, office zone and
# typical download size. Normal events stay close to these habits.
USERS = [
    {"id": "alice", "start_hour": 8,  "device": "laptop-alice", "ip": "10.0.0.11", "zone": "office-a", "avg_mb": 20},
    {"id": "bogdan", "start_hour": 9, "device": "laptop-bogdan", "ip": "10.0.0.12", "zone": "office-a", "avg_mb": 50},
    {"id": "carmen", "start_hour": 9, "device": "laptop-carmen", "ip": "10.0.0.13", "zone": "office-b", "avg_mb": 10},
    {"id": "dan",    "start_hour": 10, "device": "laptop-dan",   "ip": "10.0.0.14", "zone": "lab",      "avg_mb": 80},
    {"id": "elena",  "start_hour": 8,  "device": "laptop-elena", "ip": "10.0.0.15", "zone": "office-b", "avg_mb": 30},
]

# Fixed Monday start date so the 7 days always include a weekend.
START_DATE = datetime(2026, 11, 23, tzinfo=timezone.utc)
DAYS = 7


# --- 2. One helper that builds an event in the shared schema ---------------
def make_event(ts, layer, source_id, user_id, event_type, details):
    return {
        "id": str(uuid.UUID(int=random.getrandbits(128), version=4)),  # seeded uuid
        "timestamp": ts.isoformat().replace("+00:00", "Z"),  # ISO 8601 UTC
        "source_layer": layer,          # "physical" or "digital"
        "source_id": source_id,         # which system produced it
        "entity": {"type": "user", "id": user_id},
        "event_type": event_type,
        "severity": 0,                  # normal traffic = no severity
        "details": details,
    }


# --- 3. One normal workday for one user ------------------------------------
def workday_events(user, day):
    events = []

    # Arrive at the usual hour, give or take ~20 minutes.
    arrive = day + timedelta(hours=user["start_hour"], minutes=random.randint(-20, 20))

    # a) Badge swipe at the office door (physical layer).
    events.append(make_event(arrive, "physical", f"reader-{user['zone']}", user["id"],
                             "badge_swipe", {"zone": user["zone"], "result": "granted"}))

    # b) Login a few minutes later from the usual laptop (digital layer).
    login = arrive + timedelta(minutes=random.randint(3, 10))
    events.append(make_event(login, "digital", "vpn-gateway", user["id"], "login",
                             {"device": user["device"], "ip": user["ip"],
                              "country": "RO", "success": True}))

    # c) 2-5 downloads spread over the next ~8 working hours,
    #    each roughly the user's usual size.
    for _ in range(random.randint(2, 5)):
        t = login + timedelta(minutes=random.randint(15, 8 * 60))
        size = round(max(1, random.gauss(user["avg_mb"], user["avg_mb"] * 0.3)), 1)
        events.append(make_event(t, "digital", "file-server", user["id"], "file_download",
                                 {"file": f"doc-{random.randint(1, 50)}.pdf", "size_mb": size,
                                  "device": user["device"]}))
    return events


# --- 4. Loop over all days and users, then save ----------------------------
def generate():
    events = []
    for d in range(DAYS):
        day = START_DATE + timedelta(days=d)
        is_weekend = day.weekday() >= 5  # 5 = Saturday, 6 = Sunday
        for user in USERS:
            # Most people don't work weekends; ~10% chance they do.
            if is_weekend and random.random() > 0.1:
                continue
            events.extend(workday_events(user, day))
    events.sort(key=lambda e: e["timestamp"])  # chronological order
    return events


def main():
    events = generate()
    out = Path("data/events.json")
    out.parent.mkdir(exist_ok=True)  # create data/ if missing
    out.write_text(json.dumps(events, indent=2))
    print(f"Saved {len(events)} events to {out}")


# Only runs when executed directly, NOT when the backend imports this file.
if __name__ == "__main__":
    main()
