"""Demo helpers for the pitch: run the 3 scenarios and reset, from the console (no terminal needed)."""

import threading
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException

from backend.app.db import get_conn
from backend.app.security import require
from backend.app.services import bus

router = APIRouter(prefix="/demo", tags=["demo"])

# Who each scenario is about: its previous run is cleared before replaying it.
SCENARIO_ENTITY = {
    "impossible_travel": ("user", "u-andrei"),
    "insider": ("user", "u-elena"),
    "honeypot_scan": ("device", "185.220.101.7"),
}


def _messages(name: str) -> list[tuple[str, dict]]:
    now = datetime.now(timezone.utc)
    if name == "impossible_travel":
        from simulator.impossible_travel import build
        return build(now.strftime("%Y-%m-%d"))                        # 02:00-02:05 UTC today
    if name == "insider":
        from simulator.insider import build
        return build((now - timedelta(days=1)).strftime("%Y-%m-%d"))  # yesterday 21:30-21:55 UTC
    if name == "honeypot_scan":
        from simulator.honeypot_scan import build_from
        return build_from(now - timedelta(minutes=8))                 # the last 8 minutes
    raise HTTPException(404, f"unknown scenario {name!r}")


def _clear_previous_run(conn, entity_type: str, entity_id: str) -> None:
    """Replaying a scenario must not mix with its last run (same fixed timestamps)."""
    conn.execute(
        "DELETE FROM actions WHERE incident_id IN "
        "(SELECT id FROM incidents WHERE entity_type = %s AND entity_id = %s)",
        (entity_type, entity_id))
    conn.execute("DELETE FROM incidents WHERE entity_type = %s AND entity_id = %s", (entity_type, entity_id))
    conn.execute("DELETE FROM events WHERE entity_type = %s AND entity_id = %s", (entity_type, entity_id))
    conn.execute("UPDATE entities SET risk_score = 0 WHERE type = %s AND id = %s", (entity_type, entity_id))
    if entity_type == "user":
        conn.execute("UPDATE badges SET status = 'active' WHERE user_id = %s", (entity_id,))


def _publish_slowly(messages: list[tuple[str, dict]], pause: float) -> None:
    # Forget the AI's short-term memories first (last location, big downloads, honeypot activity),
    # otherwise e.g. the last run's Sao Paulo login makes the new Cluj badge look like travel.
    bus.publish("secsys/control/reset", {"requested_by": "scenario"})
    time.sleep(0.5)
    for topic, event in messages:
        bus.publish(topic, event)
        time.sleep(pause)   # in order, and slow enough to watch the feed live


@router.post("/scenarios/{name}", status_code=202)
def run_scenario(name: str, conn=Depends(get_conn), user=Depends(require("responder"))):
    """name: impossible_travel | insider | honeypot_scan. Safe to run again: the previous run is replaced."""
    messages = _messages(name)
    _clear_previous_run(conn, *SCENARIO_ENTITY[name])
    threading.Thread(target=_publish_slowly, args=(messages, 1.5), daemon=True).start()
    return {"scenario": name, "events": len(messages)}


@router.post("/reset")
def reset(conn=Depends(get_conn), user=Depends(require("admin"))):
    """Clean slate for the next run: events, incidents, actions gone; badges, zones, honeytokens back to
    normal; the worker forgets the AI's short-term memories. Users, zones and badges are kept."""
    conn.execute("TRUNCATE incident_events, actions, incidents, events")
    conn.execute("UPDATE entities SET risk_score = 0, updated_at = now()")
    conn.execute("UPDATE badges SET status = 'active', updated_at = now()")
    conn.execute("UPDATE zones SET locked = false, occupied = false, alert_state = 'normal'")
    conn.execute("UPDATE honeytokens SET status = 'armed', last_triggered_at = NULL")
    bus.publish("secsys/control/reset", {"requested_by": user["username"]})
    return {"reset": True}
