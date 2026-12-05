"""The ingestion pipeline for one MQTT message:

normalize -> enrich (zone location) -> store -> AI score -> entity risk -> incident correlation
"""

import logging
from datetime import timedelta

from backend.app.config import settings
from backend.app.repositories import entities, events, honeytokens, incidents, zones
from backend.app.services import scoring
from backend.app.services.normalizer import normalize, parse_timestamp

log = logging.getLogger(__name__)

# The order we present layers in (mentor feedback): physical -> digital -> AI.
LAYER_ORDER = ["physical", "digital", "ai"]


def _enrich_location(conn, event: dict) -> None:
    """Badge events often only say which zone/reader. Add the zone's city and coordinates,
    so the AI can check impossible travel (it needs lat/lon)."""
    d = event["details"]
    if "lat" in d and "lon" in d:
        return
    zone = None
    if d.get("zone_id"):
        zone = zones.get(conn, d["zone_id"])
    if zone is None and d.get("reader_id"):
        zone = zones.get_by_reader(conn, d["reader_id"])
    if zone is None:
        return
    d.setdefault("zone_id", zone["id"])
    d.setdefault("city", zone["city"])
    d.setdefault("country", "RO")
    if zone["lat"] is not None:
        d["lat"], d["lon"] = zone["lat"], zone["lon"]


# A rule at least this strong (impossible travel 85, cloned badge 90, honeytoken 100, see ai/rules.py)
# names the incident better than whatever opened it.
STRONG_RULE = 80


def _incident_title(event: dict, analysis: dict) -> str:
    reasons = analysis.get("reasons") or []
    if reasons:
        first = reasons[0]
        return first[0].upper() + first[1:]
    return f"High-risk {event['event_type']} by {event['entity']['id']}"


def _correlate(conn, event: dict, risk: float | None, analysis: dict) -> dict | None:
    """Red event -> open an incident (or join the open one). Amber event -> join an open one.
    The returned incident has an extra key "is_new" (True when this event opened it)."""
    if risk is None:
        return None
    etype, eid = event["entity"]["type"], event["entity"]["id"]
    at = parse_timestamp(event["timestamp"])
    window_start = at - timedelta(minutes=settings.incident_window_min)
    layer = event["source_layer"]
    window_end = at + timedelta(minutes=settings.incident_window_min)
    open_incident = incidents.find_open_for_entity(conn, etype, eid, window_start, window_end)

    strong = (analysis.get("rule") or 0) >= STRONG_RULE
    new_title = _incident_title(event, analysis) if strong else None

    if risk >= settings.risk_threshold:
        if open_incident:
            incident = incidents.attach(conn, open_incident["id"], round(risk), layer, at, new_title)
        else:
            # New incident: pull in this entity's earlier amber/red events from the window,
            # so the timeline shows e.g. the Cluj badge-in before the Sao Paulo login.
            earlier = events.recent_risky_ids(conn, etype, eid, window_start, at, settings.amber_threshold)
            layers = sorted({row["source_layer"] for row in earlier} | {layer}, key=LAYER_ORDER.index)
            incident = incidents.create(conn, _incident_title(event, analysis), round(risk),
                                        etype, eid, layers, at)
            for row in earlier:
                incidents.link_event(conn, incident["id"], row["id"])
            incidents.link_event(conn, incident["id"], event["id"])
            return {**incident, "is_new": True}
    elif risk >= settings.amber_threshold and open_incident:
        incident = incidents.attach(conn, open_incident["id"], round(risk), layer, at, new_title)
    else:
        return None

    incidents.link_event(conn, incident["id"], event["id"])
    return {**incident, "is_new": False}


def ingest(conn, topic: str, payload) -> tuple[dict | None, dict | None]:
    """Process one message. Returns (stored_event, incident_or_None).
    stored_event is None when the event was a duplicate (same id seen before)."""
    event = normalize(topic, payload)
    _enrich_location(conn, event)
    entities.ensure(conn, event["entity"]["type"], event["entity"]["id"])

    analysis = scoring.analyze(event)
    risk = analysis.get("final")
    reasons = analysis.get("reasons") or []

    if not events.insert(conn, event, risk, reasons):
        log.info("Duplicate event %s ignored", event["id"])
        return None, None

    entities.refresh_risk(conn, event["entity"]["type"], event["entity"]["id"],
                          parse_timestamp(event["timestamp"]))
    if event["details"].get("honeytoken_id"):
        honeytokens.mark_triggered(conn, event["details"]["honeytoken_id"], parse_timestamp(event["timestamp"]))
    incident = _correlate(conn, event, risk, analysis)

    stored = {**event, "risk_score": risk, "reasons": reasons,
              "rules_fired": analysis.get("rules_fired") or []}
    return stored, incident
