"""Turn any incoming MQTT message into the team's event schema (docs/API_CONTRACT.md):

    { id, timestamp, source_layer, source_id, entity: {type, id}, event_type, severity, details }

It tolerates the known differences between publishers:
- missing id / source_id / timestamp      -> generated or taken from the topic
- severity as text ("high")               -> number (75)
- camelCase detail keys (zoneId, userId)   -> snake_case (zone_id, user_id)
- secsys/honeytoken/{id} topic            -> event_type "honeytoken_access", details.honeytoken = true
- secsys/honeypot/{service} topic          -> details.honeypot = true, details.service = {service}
Pure function: no database, no network. Anything unusable raises InvalidEvent.
"""

import re
import uuid
from datetime import datetime, timezone

VALID_LAYERS = {"digital", "ai", "physical"}
VALID_ENTITY_TYPES = {"user", "device", "zone"}

# Which layer a topic belongs to: secsys/<kind>/...
LAYER_BY_TOPIC = {
    "physical": "physical",
    "digital": "digital",
    "honeypot": "digital",
    "honeytoken": "digital",
    "ai": "ai",
}

SEVERITY_WORDS = {"info": 0, "low": 25, "medium": 50, "high": 75, "critical": 95}

# Other names publishers may use for the same thing -> the name the AI expects.
EVENT_TYPE_ALIASES = {
    "badge_tap": "badge_in",
    "badge_auth": "badge_in",
    "ble_auth": "badge_in",
    "honeytoken_triggered": "honeytoken_access",
}


class InvalidEvent(ValueError):
    """The message can't be turned into an event (it gets logged and dropped)."""


def _snake(key: str) -> str:
    """zoneId -> zone_id, signatureValid -> signature_valid; snake_case stays as it is."""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", key).lower()


def _event_id(value) -> str:
    if value is None:
        return str(uuid.uuid4())
    try:
        return str(uuid.UUID(str(value)))
    except ValueError:
        # Not a UUID (e.g. "evt-42"): derive a stable UUID so duplicates are still detected.
        return str(uuid.uuid5(uuid.NAMESPACE_URL, str(value)))


def parse_timestamp(value) -> datetime:
    """ISO 8601 text or epoch seconds/milliseconds -> timezone-aware UTC datetime."""
    if value is None or value == "":
        return datetime.now(timezone.utc)
    if isinstance(value, (int, float)):
        seconds = value / 1000 if value > 1e12 else value
        return datetime.fromtimestamp(seconds, tz=timezone.utc)
    try:
        ts = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError as exc:
        raise InvalidEvent(f"bad timestamp: {value!r}") from exc
    if ts.tzinfo is None:          # no timezone given -> assume UTC
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def _severity(value) -> int:
    if value is None:
        return 0
    if isinstance(value, str) and not value.strip().lstrip("-").isdigit():
        return SEVERITY_WORDS.get(value.strip().lower(), 0)
    try:
        return max(0, min(100, int(float(value))))
    except (TypeError, ValueError):
        return 0


def normalize(topic: str, payload) -> dict:
    if not isinstance(payload, dict):
        raise InvalidEvent("payload is not a JSON object")

    parts = topic.split("/")                      # e.g. secsys/physical/server_room/reader_02
    kind = parts[1] if len(parts) > 1 else ""

    raw_details = payload.get("details") or {}
    if not isinstance(raw_details, dict):
        raise InvalidEvent("details is not an object")
    details = {_snake(k): v for k, v in raw_details.items()}

    # Layer: from the payload if valid, otherwise from the topic.
    layer = payload.get("source_layer")
    if layer not in VALID_LAYERS:
        layer = LAYER_BY_TOPIC.get(kind, "digital")

    # Physical topics carry the zone: secsys/physical/{zone}/{device}
    if kind == "physical" and len(parts) >= 3 and "zone_id" not in details:
        details["zone_id"] = parts[2]

    # Entity: payload.entity, or fall back to details.user_id.
    entity = payload.get("entity")
    if isinstance(entity, dict) and entity.get("id"):
        entity_type = entity.get("type") if entity.get("type") in VALID_ENTITY_TYPES else "user"
        entity_id = str(entity["id"])
    elif details.get("user_id"):
        entity_type, entity_id = "user", str(details["user_id"])
    else:
        raise InvalidEvent("no entity.id and no details.userId")

    # Honeypot topics: secsys/honeypot/{service}. Tag them so /honeypot/hits can find them.
    if kind == "honeypot":
        details["honeypot"] = True
        if len(parts) >= 3:
            details.setdefault("service", parts[2])

    # Event type (honeytoken topic implies it).
    event_type = payload.get("event_type")
    if kind == "honeytoken":
        event_type = event_type or "honeytoken_access"
        details["honeytoken"] = True
        if len(parts) >= 3:
            details.setdefault("honeytoken_id", parts[2])
    if not event_type:
        raise InvalidEvent("missing event_type")
    event_type = EVENT_TYPE_ALIASES.get(str(event_type), str(event_type))

    source_id = (payload.get("source_id") or details.get("reader_id")
                 or details.get("device_id") or parts[-1] or kind or "unknown")

    ts = parse_timestamp(payload.get("timestamp"))
    return {
        "id": _event_id(payload.get("id")),
        "timestamp": ts.strftime("%Y-%m-%dT%H:%M:%SZ"),   # the AI wants ISO 8601 UTC with Z
        "source_layer": layer,
        "source_id": str(source_id),
        "entity": {"type": entity_type, "id": entity_id},
        "event_type": event_type,
        "severity": _severity(payload.get("severity")),
        "details": details,
    }
