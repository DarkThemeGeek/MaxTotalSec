"""SQL for the events table. No business logic here."""

from datetime import datetime

from psycopg.types.json import Jsonb


def insert(conn, event: dict, risk: float | None, reasons: list[str]) -> bool:
    """Store one normalized event. Returns False if this id was already stored."""
    cur = conn.execute(
        """
        INSERT INTO events (id, timestamp, source_layer, source_id, entity_type, entity_id,
                            event_type, severity, risk_score, reasons, details)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (id) DO NOTHING
        """,
        (
            event["id"], event["timestamp"], event["source_layer"], event["source_id"],
            event["entity"]["type"], event["entity"]["id"], event["event_type"], event["severity"],
            None if risk is None else round(risk), Jsonb(reasons), Jsonb(event["details"]),
        ),
    )
    return cur.rowcount == 1


def recent_risky_ids(conn, entity_type: str, entity_id: str, since: datetime, until: datetime,
                     min_risk: float) -> list[dict]:
    """Earlier risky events of the same entity, so a new incident gets its full timeline."""
    return conn.execute(
        """
        SELECT id, source_layer FROM events
        WHERE entity_type = %s AND entity_id = %s
          AND timestamp >= %s AND timestamp <= %s AND risk_score >= %s
        ORDER BY timestamp
        """,
        (entity_type, entity_id, since, until, min_risk),
    ).fetchall()
