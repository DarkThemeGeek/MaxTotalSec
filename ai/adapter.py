"""Adapter: translate backend events into the AI's internal format.

The backend sends e.g. event_type "badge_in" with details.zone_id / success / device_id.
The AI code was written for "badge_swipe" with details.zone / result / device.
normalize() maps the first to the second, so the rest of the AI doesn't need to change.

- Works on both formats: events already in our format pass through unchanged.
- Never deletes anything: extra fields (country, city, lat, lon, ip, method,
  signature_valid, ...) are kept, and the original backend keys stay too.
- Returns a NEW dict; the caller's event is not modified.
"""

EVENT_TYPE_MAP = {
    "badge_in": "badge_swipe",
    "vpn_login": "login",
}

# backend key -> internal key (inside "details")
DETAIL_KEY_MAP = {
    "zone_id": "zone",
    "device_id": "device",
}


def normalize(event: dict) -> dict:
    event = dict(event)                          # shallow copy, so we don't change the caller's dict
    details = dict(event.get("details") or {})

    # 1. Event type names.
    event["event_type"] = EVENT_TYPE_MAP.get(event.get("event_type"), event.get("event_type"))

    # 2. Renamed detail keys (only if the internal key isn't already there).
    for backend_key, internal_key in DETAIL_KEY_MAP.items():
        if backend_key in details and internal_key not in details:
            details[internal_key] = details[backend_key]

    # 3. success (true/false) -> result ("granted"/"denied").
    if "success" in details and "result" not in details:
        details["result"] = "granted" if details["success"] else "denied"

    # 4. Uploads: size_mb -> upload_mb, so the AI doesn't mistake an upload for a download
    #    (features.py reads size_mb as "download size").
    if event["event_type"] == "file_upload" and "size_mb" in details:
        details["upload_mb"] = details.pop("size_mb")

    event["details"] = details
    return event
