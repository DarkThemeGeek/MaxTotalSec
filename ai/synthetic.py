"""Generate NORMAL (non-attack) synthetic security events.

20 fake users x 30 days of: badge swipes (physical), logins and file downloads (digital).
Some users sometimes work evenings (from home) or weekends, so "normal" has realistic variety.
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
# (name, usual start hour, average download MB, works evenings?, works weekends?)
USER_HABITS = [
    ("alice", 8, 20, False, False),   ("bogdan", 9, 50, True, False),
    ("carmen", 9, 10, False, False),  ("dan", 10, 80, True, True),
    ("elena", 8, 30, False, True),    ("florin", 9, 40, False, False),
    ("gabriela", 8, 15, True, False), ("horia", 11, 120, True, True),
    ("ioana", 9, 25, False, False),   ("jean", 7, 35, False, False),
    ("kira", 10, 60, False, True),    ("liviu", 8, 20, False, False),
    ("mara", 9, 45, True, False),     ("nicu", 12, 90, True, True),
    ("oana", 8, 10, False, False),    ("paul", 9, 30, False, False),
    ("raluca", 10, 55, False, False), ("sorin", 8, 25, True, False),
    ("tudor", 9, 70, False, True),    ("vlad", 9, 40, False, False),
]
ZONES = ["office-a", "office-b", "lab"]

# IDs are user_01 ... user_20 to match the phone app's badge IDs;
# the readable name ("Elena") goes into details.display_name of every event.
USERS = [
    {"id": f"user_{i + 1:02d}", "name": name.capitalize(), "start_hour": start, "avg_mb": avg,
     "device": f"laptop-user_{i + 1:02d}", "ip": f"10.0.0.{11 + i}", "home_ip": f"192.168.{i}.10",
     "zone": ZONES[i % len(ZONES)],
     "evening_chance": 0.25 if evenings else 0.0,      # chance per weekday of an evening session
     "weekend_chance": 0.35 if weekends else 0.03}     # chance per weekend day of coming in
    for i, (name, start, avg, evenings, weekends) in enumerate(USER_HABITS)
]

# Fixed Monday start date; 30 days = a bit more than 4 weeks.
START_DATE = datetime(2026, 11, 2, tzinfo=timezone.utc)
DAYS = 30


# --- 2. One helper that builds an event in the shared schema ---------------
def make_event(ts, layer, source_id, user, event_type, details):
    return {
        "id": str(uuid.UUID(int=random.getrandbits(128), version=4)),  # seeded uuid
        "timestamp": ts.isoformat().replace("+00:00", "Z"),  # ISO 8601 UTC
        "source_layer": layer,          # "physical" or "digital"
        "source_id": source_id,         # which system produced it
        "entity": {"type": "user", "id": user["id"]},   # e.g. "user_05"
        "event_type": event_type,
        "severity": 0,                  # normal traffic = no severity
        "details": {"display_name": user["name"], **details},  # e.g. "Elena", for readable output
    }


def download_size(avg_mb):
    """Realistic sizes: usually near the average, sometimes 2-3x bigger, rarely much bigger.
    (A "log-normal" distribution: its average is avg_mb, with a long tail of big files.)"""
    sigma = 0.5
    return round(avg_mb * random.lognormvariate(-sigma**2 / 2, sigma), 1)


def downloads(user, start, n, window_minutes, ip):
    """n downloads at random moments within window_minutes after start."""
    return [
        make_event(start + timedelta(minutes=random.randint(15, window_minutes)),
                   "digital", "file-server", user, "file_download",
                   {"file": f"doc-{random.randint(1, 200)}.pdf",
                    "size_mb": download_size(user["avg_mb"]),
                    "device": user["device"], "ip": ip})
        for _ in range(n)
    ]


def login(user, ts, ip):
    return make_event(ts, "digital", "vpn-gateway", user, "login",
                      {"device": user["device"], "ip": ip, "country": "RO", "success": True})


# --- 3. One normal office day for one user ---------------------------------
def office_day(user, day):
    # Arrive at the usual hour, give or take ~20 minutes.
    arrive = day + timedelta(hours=user["start_hour"], minutes=random.randint(-20, 20))
    badge = make_event(arrive, "physical", f"reader-{user['zone']}", user,
                       "badge_swipe", {"zone": user["zone"], "result": "granted"})
    login_time = arrive + timedelta(minutes=random.randint(3, 10))
    return ([badge, login(user, login_time, user["ip"])]
            + downloads(user, login_time, random.randint(2, 5), 8 * 60, user["ip"]))


# --- 4. An evening session from home (no badge: they're not in the office) -
def evening_session(user, day):
    start = day + timedelta(hours=random.randint(19, 21), minutes=random.randint(0, 59))
    return [login(user, start, user["home_ip"])] + downloads(user, start, random.randint(1, 3), 90, user["home_ip"])


# --- 5. Loop over all days and users, then save ----------------------------
def generate():
    events = []
    for d in range(DAYS):
        day = START_DATE + timedelta(days=d)
        is_weekend = day.weekday() >= 5  # 5 = Saturday, 6 = Sunday
        for user in USERS:
            if is_weekend:
                if random.random() < user["weekend_chance"]:
                    events.extend(office_day(user, day))
            else:
                events.extend(office_day(user, day))
                if random.random() < user["evening_chance"]:
                    events.extend(evening_session(user, day))
    events.sort(key=lambda e: e["timestamp"])  # chronological order
    return events


def main():
    events = generate()
    out = Path("data/events.json")
    out.parent.mkdir(exist_ok=True)  # create data/ if missing
    out.write_text(json.dumps(events, indent=2))
    print(f"Saved {len(events)} events for {len(USERS)} users over {DAYS} days to {out}")


# Only runs when executed directly, NOT when the backend imports this file.
if __name__ == "__main__":
    main()
