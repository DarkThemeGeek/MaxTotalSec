"""Thin wrapper around the Behavioral AI (ai/ package, owned by B).

- init() trains the model at startup (models/ is not on GitHub, see docs/AI_INPUT.md).
- analyze() never crashes the pipeline: if the AI fails, the event is still stored, unscored.
Only the worker calls this: the AI remembers each user's last location (impossible travel),
so events must be scored by ONE process, in time order.
"""

import json
import logging
from pathlib import Path

from backend.app.config import settings

log = logging.getLogger(__name__)
_ready = False

UNSCORED = {"final": None, "anomaly": None, "rule": None, "rules_fired": [], "reasons": []}


def init() -> None:
    global _ready
    from ai.model import train

    path = Path(settings.training_data)
    events = json.loads(path.read_text(encoding="utf-8"))
    log.info("Training the AI on %s normal events from %s ...", len(events), path)
    train([], events)
    _ready = True
    log.info("AI ready")


def analyze(event: dict) -> dict:
    """-> {final, anomaly, rule, rules_fired, reasons} (see docs/AI_INPUT.md)."""
    if not _ready:
        return dict(UNSCORED)
    try:
        from ai.model import analyze_event
        return analyze_event(event)
    except Exception:
        log.exception("AI failed on event %s, storing it unscored", event.get("id"))
        return dict(UNSCORED)


def retrain(conn) -> int:
    """Retrain on the synthetic history + live events that were NOT suspicious (risk < amber),
    so the model learns this week's normal behaviour without learning the attacks.
    Called by the worker (the only process that scores). Returns how many events were used."""
    global _ready
    from ai.model import train
    from backend.app.services.summaries import _event_for_ai

    base = json.loads(Path(settings.training_data).read_text(encoding="utf-8"))
    rows = conn.execute(
        "SELECT * FROM events WHERE risk_score IS NOT NULL AND risk_score < %s ORDER BY timestamp",
        (settings.amber_threshold,),
    ).fetchall()
    live = [{k: v for k, v in _event_for_ai(r).items() if k not in ("final", "reasons")} for r in rows]
    train([], base + live)
    _ready = True
    log.info("AI retrained on %s synthetic + %s live normal events", len(base), len(live))
    return len(base) + len(live)
