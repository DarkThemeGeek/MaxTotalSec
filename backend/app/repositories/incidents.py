"""SQL for incidents and incident_events."""

from datetime import datetime


def find_open_for_entity(conn, entity_type: str, entity_id: str, since: datetime,
                         until: datetime | None = None) -> dict | None:
    """The newest not-resolved incident of this entity with its last activity in [since, until]."""
    return conn.execute(
        """
        SELECT * FROM incidents
        WHERE entity_type = %s AND entity_id = %s
          AND status <> 'resolved' AND last_event_at >= %s
          AND (%s::timestamptz IS NULL OR last_event_at <= %s::timestamptz)
        ORDER BY last_event_at DESC
        LIMIT 1
        """,
        (entity_type, entity_id, since, until, until),
    ).fetchone()


def create(conn, title: str, severity: int, entity_type: str, entity_id: str,
           layers: list[str], at: datetime) -> dict:
    return conn.execute(
        """
        INSERT INTO incidents (title, severity, entity_type, entity_id, layers, last_event_at)
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (title, severity, entity_type, entity_id, layers, at),
    ).fetchone()


def attach(conn, incident_id, severity: int, layer: str, at: datetime, title: str | None = None) -> dict:
    """Raise severity if needed, add the layer if new, move the time window forward.
    A new title is given when a stronger rule fires (e.g. impossible travel)."""
    return conn.execute(
        """
        UPDATE incidents SET
            title         = COALESCE(%(title)s, title),
            severity      = GREATEST(severity, %(sev)s),
            layers        = CASE WHEN %(layer)s::text = ANY(layers) THEN layers
                                 ELSE ARRAY(SELECT l FROM unnest(array_append(layers, %(layer)s::text)) AS l
                                            ORDER BY array_position(ARRAY['physical','digital','ai'], l)) END,
            last_event_at = GREATEST(last_event_at, %(at)s),
            updated_at    = now()
        WHERE id = %(id)s
        RETURNING *
        """,
        {"sev": severity, "layer": layer, "at": at, "id": incident_id, "title": title},
    ).fetchone()


def link_event(conn, incident_id, event_id) -> None:
    conn.execute(
        "INSERT INTO incident_events (incident_id, event_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
        (incident_id, event_id),
    )


def list_incidents(conn, status: str | None = None, min_severity: int | None = None,
                   before=None, limit: int = 50) -> list[dict]:
    where, params = [], []
    if status:
        where.append("status = %s")
        params.append(status)
    if min_severity is not None:
        where.append("severity >= %s")
        params.append(min_severity)
    if before:
        where.append("created_at < %s")
        params.append(before)
    sql = "SELECT * FROM incidents"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY created_at DESC LIMIT %s"
    params.append(limit)
    return conn.execute(sql, params).fetchall()


def get(conn, incident_id) -> dict | None:
    return conn.execute("SELECT * FROM incidents WHERE id = %s", (incident_id,)).fetchone()


def set_status(conn, incident_id, status: str, note: str | None = None) -> dict | None:
    return conn.execute(
        """
        UPDATE incidents SET status = %s, resolution_note = COALESCE(%s, resolution_note), updated_at = now()
        WHERE id = %s RETURNING *
        """,
        (status, note, incident_id),
    ).fetchone()


def set_summary(conn, incident_id, summary: str) -> dict | None:
    return conn.execute(
        "UPDATE incidents SET summary = %s, updated_at = now() WHERE id = %s RETURNING *",
        (summary, incident_id),
    ).fetchone()
