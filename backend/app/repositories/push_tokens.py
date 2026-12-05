"""SQL for Expo push tokens registered by the phone app."""


def upsert(conn, token: str, username: str) -> None:
    conn.execute(
        """
        INSERT INTO push_tokens (token, username) VALUES (%s, %s)
        ON CONFLICT (token) DO UPDATE SET username = EXCLUDED.username, created_at = now()
        """,
        (token, username),
    )


def all_tokens(conn) -> list[str]:
    return [row["token"] for row in conn.execute("SELECT token FROM push_tokens").fetchall()]
