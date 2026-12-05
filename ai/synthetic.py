"""Generate NORMAL (non-attack) synthetic security events, in the BACKEND's event format.

20 users (from docs/users.json) x 30 days of: badge_in (physical), vpn_login and
file_download (digital). Employees work 08:00-18:00 Romania time; some sometimes
work evenings (from home) or weekends, so "normal" has realistic variety.
Timestamps are stored in UTC (Romania is UTC+2 in winter, UTC+3 in summer).

Run from the project root:
    python3 ai/synthetic.py
"""

import json
import random
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

# A fixed "seed" makes the random numbers the same every run -> reproducible data.
random.seed(42)

LOCAL_TZ = ZoneInfo("Europe/Bucharest")   # handles UTC+2 / UTC+3 (summer time) for us
WORK_END_HOUR = 18                         # employees leave by 18:00 local time

# Office in Cluj-Napoca.
CITY, COUNTRY, OFFICE_LAT, OFFICE_LON = "Cluj-Napoca", "RO", 46.7712, 23.6236

# Zone -> badge reader in that zone.
READERS = {"office_a": "reader_01", "server_room": "reader_02", "office_b": "reader_03", "lab": "reader_04"}
ZONES = list(READERS)

# --- 1. Users (shared list) and their habits (synthetic-only) ---------------
# The user list is the team's single source of truth: docs/users.json.
USERS_FILE = Path("docs/users.json")

# Optional habits per user id:
# (usual start hour local, average download MB, works evenings?, works weekends?)
# Users not listed here get DEFAULT_HABITS.
DEFAULT_HABITS = (9, 30, False, False)
HABITS = {
    "u-alice": (8, 20, False, False),   "u-andrei": (8, 35, False, False),
    "u-bogdan": (9, 50, True, False),   "u-carmen": (9, 10, False, False),
    "u-dan": (10, 80, True, True),      "u-elena": (8, 30, False, True),
    "u-florin": (9, 40, False, False),  "u-gabriela": (8, 15, True, False),
    "u-horia": (10, 120, True, True),   "u-ioana": (9, 25, False, False),
    "u-kira": (10, 60, False, True),    "u-liviu": (8, 20, False, False),
    "u-mara": (9, 45, True, False),     "u-nicu": (10, 90, True, True),
    "u-oana": (8, 10, False, False),    "u-paul": (9, 30, False, False),
    "u-raluca": (10, 55, False, False), "u-sorin": (8, 25, True, False),
    "u-tudor": (9, 70, False, True),    "u-vlad": (9, 40, False, False),
}


def load_users():
    shared = json.loads(USERS_FILE.read_text())
    users = []
    for i, u in enumerate(shared):
        start, avg, evenings, weekends = HABITS.get(u["id"], DEFAULT_HABITS)
        users.append({
            "id": u["id"], "name": u["display_name"], "start_hour": start, "avg_mb": avg,
            "device": f"laptop-{u['id']}", "ip": f"10.0.0.{11 + i}", "home_ip": f"86.120.{i}.10",
            "zone": ZONES[i % len(ZONES)],
            # Home: somewhere in Cluj, a few km from the office.
            "home_lat": round(OFFICE_LAT + random.uniform(-0.03, 0.03), 4),
            "home_lon": round(OFFICE_LON + random.uniform(-0.04, 0.04), 4),
            "evening_chance": 0.25 if evenings else 0.0,    # chance per weekday of an evening session
            "weekend_chance": 0.6 if weekends else 0.03,    # chance per weekend day of coming in
        })
    return users


# Fixed Monday start date (local midnight); 30 days = a bit more than 4 weeks.
START_DATE = datetime(2026, 11, 2, tzinfo=LOCAL_TZ)
DAYS = 30


# --- 2. One helper that builds an event in the shared schema ---------------
def make_event(ts, layer, source_id, user, event_type, details):
    return {
        "id": str(uuid.UUID(int=random.getrandbits(128), version=4)),  # seeded uuid
        # Local time -> UTC, written as ISO 8601 with "Z".
        "timestamp": ts.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        "source_layer": layer,          # "physical" or "digital"
        "source_id": source_id,         # which system produced it
        "entity": {"type": "user", "id": user["id"]},   # e.g. "u-elena"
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
        make_event(start + timedelta(minutes=random.randint(15, max(15, window_minutes))),
                   "digital", "file_server", user, "file_download",
                   {"file": f"doc-{random.randint(1, 200)}.pdf",
                    "size_mb": download_size(user["avg_mb"]),
                    "device_id": user["device"], "ip": ip})
        for _ in range(n)
    ]


def vpn_login(user, ts, ip, lat, lon):
    return make_event(ts, "digital", "vpn_gateway", user, "vpn_login",
                      {"success": True, "ip": ip, "city": CITY, "country": COUNTRY,
                       "lat": lat, "lon": lon, "device_id": user["device"]})


def badge_in(user, ts):
    reader = READERS[user["zone"]]
    return make_event(ts, "physical", reader, user, "badge_in",
                      {"method": "ble", "success": True, "reader_id": reader, "zone_id": user["zone"],
                       "city": CITY, "country": COUNTRY, "lat": OFFICE_LAT, "lon": OFFICE_LON,
                       "signature_valid": True})


# --- 3. One normal office day for one user (times are LOCAL) ----------------
def office_day(user, day):
    # Arrive at the usual hour, give or take ~20 minutes; work until 18:00 at the latest.
    arrive = day + timedelta(hours=user["start_hour"], minutes=random.randint(0, 20))
    login_time = arrive + timedelta(minutes=random.randint(3, 10))
    minutes_left = int((day + timedelta(hours=WORK_END_HOUR) - login_time).total_seconds() // 60)
    return ([badge_in(user, arrive), vpn_login(user, login_time, user["ip"], OFFICE_LAT, OFFICE_LON)]
            + downloads(user, login_time, random.randint(2, 5), minutes_left, user["ip"]))


# --- 4. An evening session from home (no badge: they're not in the office) -
def evening_session(user, day):
    start = day + timedelta(hours=random.randint(19, 21), minutes=random.randint(0, 59))
    return ([vpn_login(user, start, user["home_ip"], user["home_lat"], user["home_lon"])]
            + downloads(user, start, random.randint(1, 3), 90, user["home_ip"]))


# --- 5. Loop over all days and users, then save ----------------------------
def generate():
    users = load_users()
    events = []
    for d in range(DAYS):
        day = START_DATE + timedelta(days=d)   # local midnight
        is_weekend = day.weekday() >= 5        # 5 = Saturday, 6 = Sunday
        for user in users:
            if is_weekend:
                if random.random() < user["weekend_chance"]:
                    events.extend(office_day(user, day))
            else:
                events.extend(office_day(user, day))
                if random.random() < user["evening_chance"]:
                    events.extend(evening_session(user, day))
    events.sort(key=lambda e: e["timestamp"])  # chronological order
    return events, users


def main():
    events, users = generate()
    out = Path("data/events.json")
    out.parent.mkdir(exist_ok=True)  # create data/ if missing
    out.write_text(json.dumps(events, indent=2))
    print(f"Saved {len(events)} events for {len(users)} users over {DAYS} days to {out}")


# Only runs when executed directly, NOT when the backend imports this file.
if __name__ == "__main__":
    main()
