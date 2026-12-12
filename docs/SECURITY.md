# Security

The API was tested against the OWASP Top 10 for web apps, APIs and LLM apps.

| Control | Implementation |
|---|---|
| Authentication | JWT (HS256) with a configurable lifetime (`TOKEN_HOURS`, default 12) |
| Authorization | Role checks on every route (`require("responder")`, `require("admin")`) |
| Brute-force protection | `services/login_guard.py`: max 10 password checks per IP per minute; repeated failures lock the username for a while; `429` with `Retry-After` |
| Request size limit | `limits.py`: outermost ASGI middleware, rejects bodies over 64 KB with `413` before parsing |
| SQL injection | Parameterized queries throughout the repositories |
| Prompt injection | See [AI.md](AI.md#llm-incident-summaries) |
| Honeypot isolation | No command execution, canned responses only, decoy credentials |
| BLE | Pinned reader key, nonce freshness, replay counter, lockout, fail-closed without a key |

| Test | Result |
|---|---|
| Requests without a token; an analyst trying to approve actions | Blocked |
| SQL injection in the login form | Rejected |
| Forged JWT | Rejected |
| 30 password guesses in a row | Blocked after 10 per minute |
| Database login with default credentials | Rejected |
| 2 MB request body | `413` (64 KB limit) |
| "Ignore previous instructions" in event data | Flagged; score unchanged |

> **Before any real deployment,** change `JWT_SECRET`, `POSTGRES_PASSWORD` and the demo account passwords, and don't expose ports 5432 or 1883 publicly.

---

[← Back to README](../README.md)
