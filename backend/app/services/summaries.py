"""Advisory incident summaries, written by the AI teammate's ai.summarize.summarize().

We only translate our database rows into the input format documented in docs/AI_INPUT.md
("Summaries") and store the result in incidents.summary. The summary never triggers an action.
With ANTHROPIC_API_KEY set (in .env, never committed) Claude writes the middle line;
without it a template is used, which works offline.
"""

import os
from datetime import timezone

from backend.app.repositories import events as events_repo
from backend.app.repositories import incidents as incidents_repo


def _event_for_ai(row: dict) -> dict:
    """events table row -> backend-format event + its score and reasons (what summarize() reads)."""
    return {
        "id": str(row["id"]),
        "timestamp": row["timestamp"].astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_layer": row["source_layer"],
        "source_id": row["source_id"],
        "entity": {"type": row["entity_type"], "id": row["entity_id"]},
        "event_type": row["event_type"],
        "severity": row["severity"],
        "details": row["details"],
        "final": row["risk_score"] or 0,
        "reasons": row["reasons"] or [],
    }


def summarize_incident(conn, incident_id) -> dict | None:
    from ai.summarize import summarize   # imported here so the API starts even if ai/ has a problem

    incident = incidents_repo.get(conn, incident_id)
    if incident is None:
        return None
    payload = {
        "id": str(incident["id"])[:8],
        "user": incident["entity_id"],
        "title": incident["title"],
        "score": incident["severity"],
        "layers": incident["layers"],
        "events": [_event_for_ai(e) for e in events_repo.for_incident(conn, incident_id)],
    }
    text = summarize(payload)
    incidents_repo.set_summary(conn, incident_id, text)
    return {"incident_id": incident["id"], "summary": text,
            "llm_enabled": bool(os.environ.get("ANTHROPIC_API_KEY"))}
