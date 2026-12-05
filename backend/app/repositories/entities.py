"""SQL for the entities table (users, devices, zones)."""

from datetime import datetime


def ensure(conn, entity_type: str, entity_id: str) -> None:
    """Create the entity if we have never seen it (e.g. a user not in the seed)."""
    conn.execute(
        "INSERT INTO entities (type, id) VALUES (%s, %s) ON CONFLICT (type, id) DO NOTHING",
        (entity_type, entity_id),
    )


def refresh_risk(conn, entity_type: str, entity_id: str, at: datetime) -> None:
    """Current risk = highest event risk of this entity in the last hour (event time)."""
    conn.execute(
        """
        UPDATE entities SET
            risk_score = COALESCE((
                SELECT MAX(risk_score) FROM events
                WHERE entity_type = %(t)s AND entity_id = %(i)s
                  AND timestamp > %(at)s - INTERVAL '1 hour' AND timestamp <= %(at)s
            ), 0),
            updated_at = now()
        WHERE type = %(t)s AND id = %(i)s
        """,
        {"t": entity_type, "i": entity_id, "at": at},
    )
