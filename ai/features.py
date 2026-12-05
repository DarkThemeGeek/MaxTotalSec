"""Turn one event (a dict) into a few numbers the AI model can learn from.

Models can't read text like "2026-11-23T07:54:00Z", only numbers.
So each event becomes a small dict of numeric "features".
"""

from datetime import datetime

# Working hours are 08:00-17:59. Anything outside counts as "off hours".
# Note: timestamps are in UTC, and synthetic.py also uses UTC hours.
WORK_START = 8
WORK_END = 18


def extract_features(event: dict) -> dict:
    # 1. Parse the timestamp text into a datetime object.
    #    ("Z" means UTC; older Python versions need it written as "+00:00".)
    ts = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))

    # 2. Hour of day: 0-23.
    hour = ts.hour

    # 3. Off hours: 1 if outside working hours, else 0.
    is_off_hours = 1 if (hour < WORK_START or hour >= WORK_END) else 0

    # 4. Weekend: weekday() gives Monday=0 ... Sunday=6, so 5 and 6 are the weekend.
    is_weekend = 1 if ts.weekday() >= 5 else 0

    # 5. Download size in MB. Only file_download events have one; others get 0.
    download_mb = float(event.get("details", {}).get("size_mb", 0))

    return {
        "hour_of_day": hour,
        "is_off_hours": is_off_hours,
        "is_weekend": is_weekend,
        "download_mb": download_mb,
    }
