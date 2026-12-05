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


def list_events(conn, *, source_layer=None, entity_id=None, event_type=None, since=None,
                min_severity=None, before=None, limit: int = 50) -> list[dict]:
    """Newest first. `min_severity` filters on the AI risk (or the source severity if unscored).
    `before` is the pagination cursor: only events older than that timestamp."""
    where, params = [], []
    for column, value in (("source_layer", source_layer), ("entity_id", entity_id), ("event_type", event_type)):
        if value:
            where.append(f"{column} = %s")
            params.append(value)
    if since:
        where.append("timestamp >= %s")
        params.append(since)
    if before:
        where.append("timestamp < %s")
        params.append(before)
    if min_severity is not None:
        where.append("COALESCE(risk_score, severity) >= %s")
        params.append(min_severity)
    sql = "SELECT * FROM events"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY timestamp DESC, id LIMIT %s"
    params.append(limit)
    return conn.execute(sql, params).fetchall()


def get(conn, event_id) -> dict | None:
    return conn.execute("SELECT * FROM events WHERE id = %s", (event_id,)).fetchone()


def for_incident(conn, incident_id) -> list[dict]:
    """The incident's timeline, oldest first."""
    return conn.execute(
        """
        SELECT e.* FROM events e
        JOIN incident_events ie ON ie.event_id = e.id
        WHERE ie.incident_id = %s
        ORDER BY e.timestamp
        """,
        (incident_id,),
    ).fetchall()


def recent_for_entity(conn, entity_type: str, entity_id: str, limit: int = 20) -> list[dict]:
    return conn.execute(
        "SELECT * FROM events WHERE entity_type = %s AND entity_id = %s ORDER BY timestamp DESC LIMIT %s",
        (entity_type, entity_id, limit),
    ).fetchall()


def latest_ip_for_entity(conn, entity_type: str, entity_id: str, since: datetime) -> str | None:
    row = conn.execute(
        """
        SELECT details->>'ip' AS ip FROM events
        WHERE entity_type = %s AND entity_id = %s AND timestamp >= %s AND details ? 'ip'
        ORDER BY timestamp DESC LIMIT 1
        """,
        (entity_type, entity_id, since),
    ).fetchone()
    return row["ip"] if row else None
