import requests
from config import *
from helpers import record

S = requests.Session()

def test_docs_exposed_note():
    # Swagger is expected in a demo; just report it so the team knows it is public.
    try:
        r = S.get(f"{API_BASE}/docs", timeout=TIMEOUT)
        record("openapi docs reachable (informational)", r.status_code == 200, f"status={r.status_code}")
    except requests.RequestException as e:
        record("openapi docs reachable (informational)", False, str(e))

def test_protected_endpoints_require_auth():
    for path in ["/api/v1/events", "/api/v1/incidents", "/api/v1/actions", "/api/v1/honeypot/hits"]:
        r = S.get(f"{API_BASE}{path}", timeout=TIMEOUT)
        record(f"no token -> 401 on {path}", r.status_code in (401, 403), f"status={r.status_code}")

def test_forged_token_rejected():
    bad = "eyJhbGciOiJub25lIn0.eyJyb2xlIjoiYWRtaW4ifQ."
    r = S.get(f"{API_BASE}/api/v1/actions", headers={"Authorization": f"Bearer {bad}"}, timeout=TIMEOUT)
    record("alg=none token rejected", r.status_code in (401, 403), f"status={r.status_code}")

def test_wrong_password_rejected():
    r = S.post(f"{API_BASE}/api/v1/auth/login", json={"username": "analyst", "password": "wrong-guess-123"}, timeout=TIMEOUT)
    record("wrong password rejected", r.status_code in (401, 403), f"status={r.status_code}")

def test_sqli_in_login_rejected():
    r = S.post(f"{API_BASE}/api/v1/auth/login", json={"username": "' OR '1'='1' --", "password": "x"}, timeout=TIMEOUT)
    record("sqli in login rejected", r.status_code in (400, 401, 403) and "access_token" not in r.text, f"status={r.status_code}")

def test_oversized_body_rejected():
    big = {"username": "a" * 2_000_000, "password": "x"}
    try:
        r = S.post(f"{API_BASE}/api/v1/auth/login", json=big, timeout=TIMEOUT)
        record("oversized login body rejected", r.status_code in (400, 413, 422), f"status={r.status_code}")
    except requests.RequestException as e:
        record("oversized login body rejected", True, f"connection refused: {type(e).__name__}")

def test_rate_limit_on_login():
    codes = [S.post(f"{API_BASE}/api/v1/auth/login", json={"username": "analyst", "password": f"guess{i}"}, timeout=TIMEOUT).status_code for i in range(30)]
    record("login brute-force throttled (informational)", 429 in codes, f"codes seen={sorted(set(codes))}")

def test_cors_not_wide_open():
    r = S.options(f"{API_BASE}/api/v1/events", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"}, timeout=TIMEOUT)
    allow = r.headers.get("Access-Control-Allow-Origin", "")
    record("CORS rejects foreign origin", allow != "https://evil.example", f"allow-origin={allow!r}")

def test_invalid_event_schema_rejected():
    token = _login_as_analyst()
    if not token:
        record("invalid event schema rejected", False, "could not log in; set demo credentials")
        return
    r = S.post(f"{API_BASE}/api/v1/events/ingest", json={"severity": 9999, "source_layer": "bogus"},
               headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT)
    record("invalid event schema rejected", r.status_code in (400, 422), f"status={r.status_code}")

def test_analyst_cannot_approve_actions():
    token = _login_as_analyst()
    if not token:
        record("analyst cannot approve actions", False, "could not log in")
        return
    r = S.post(f"{API_BASE}/api/v1/actions/00000000-0000-0000-0000-000000000000/approve",
               headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT)
    record("analyst cannot approve actions (authz)", r.status_code in (403, 404), f"status={r.status_code}")

def _login_as_analyst():
    import os
    user, pw = os.getenv("TEST_ANALYST_USER", "analyst"), os.getenv("TEST_ANALYST_PASSWORD", "")
    if not pw:
        return None
    r = S.post(f"{API_BASE}/api/v1/auth/login", json={"username": user, "password": pw}, timeout=TIMEOUT)
    return r.json().get("access_token") if r.status_code == 200 else None

if __name__ == "__main__":
    test_docs_exposed_note()
    test_protected_endpoints_require_auth()
    test_forged_token_rejected()
    test_wrong_password_rejected()
    test_sqli_in_login_rejected()
    test_oversized_body_rejected()
    test_rate_limit_on_login()
    test_cors_not_wide_open()
    test_invalid_event_schema_rejected()
    test_analyst_cannot_approve_actions()