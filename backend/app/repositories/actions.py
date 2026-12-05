"""SQL for the actions table (response actions + approval flow)."""


def create(conn, *, type: str, target: str, incident_id, reason: str | None, status: str,
           high_impact: bool, reversible: bool, requested_by: str) -> dict:
    return conn.execute(
        """
        INSERT INTO actions (type, target, incident_id, reason, status, high_impact, reversible, requested_by)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (type, target, incident_id, reason, status, high_impact, reversible, requested_by),
    ).fetchone()


def get(conn, action_id) -> dict | None:
    return conn.execute("SELECT * FROM actions WHERE id = %s", (action_id,)).fetchone()


def list_actions(conn, status: str | None = None, incident_id=None, limit: int = 100) -> list[dict]:
    where, params = [], []
    if status:
        where.append("status = %s")
        params.append(status)
    if incident_id:
        where.append("incident_id = %s")
        params.append(incident_id)
    sql = "SELECT * FROM actions"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY created_at DESC LIMIT %s"
    params.append(limit)
    return conn.execute(sql, params).fetchall()


def set_status(conn, action_id, status: str, decided_by: str | None = None) -> dict | None:
    return conn.execute(
        """
        UPDATE actions SET status = %s,
               decided_by = COALESCE(%s, decided_by),
               decided_at = CASE WHEN %s::text IS NULL THEN decided_at ELSE now() END
        WHERE id = %s RETURNING *
        """,
        (status, decided_by, decided_by, action_id),
    ).fetchone()


def exists_open(conn, incident_id, type: str, target: str) -> bool:
    """Avoid proposing the same action twice for one incident."""
    row = conn.execute(
        """
        SELECT 1 FROM actions WHERE incident_id = %s AND type = %s AND target = %s
          AND status IN ('pending_approval', 'executed')
        """,
        (incident_id, type, target),
    ).fetchone()
    return row is not None
