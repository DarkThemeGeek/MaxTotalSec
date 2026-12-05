"""Login brute-force protection (in memory, one API process; a restart clears it).

Two limits, both answered with 429 Too Many Requests + a Retry-After header:
- per client IP:    at most IP_MAX password checks per IP_WINDOW_S (counts every attempt)
- per username:     USER_MAX_FAILURES failed logins in USER_WINDOW_S -> that username is
                    locked for USER_LOCK_S (a successful login clears its failures)

Generous on purpose: a presenter mistyping once or twice is never blocked.
Requests already refused with 429 are not counted, so a limit always clears on its own.
"""

import ipaddress
import math
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

IP_MAX = 10
IP_WINDOW_S = 60
USER_MAX_FAILURES = 10
USER_WINDOW_S = 5 * 60
USER_LOCK_S = 60

_lock = threading.Lock()
_ip_attempts: dict[str, deque] = defaultdict(deque)      # ip -> times of recent attempts
_user_failures: dict[str, deque] = defaultdict(deque)    # username -> times of recent failures
_user_locked_until: dict[str, float] = {}


_PROXY_NET = ipaddress.ip_network("172.16.0.0/12")   # Docker's internal networks (our nginx proxies)


def client_ip(request: Request) -> str:
    """The real client address. Behind our nginx proxies (console :3000, phone app :8090) the
    direct peer is the proxy container, so use the X-Real-IP header it sets. The header is only
    trusted when the peer is inside Docker's network, so a direct client (e.g. on port 8000)
    can't fake it to dodge the limit."""
    peer = request.client.host if request.client else "unknown"
    forwarded = request.headers.get("x-real-ip")
    try:
        from_proxy = ipaddress.ip_address(peer) in _PROXY_NET
    except ValueError:
        from_proxy = False
    if forwarded and from_proxy:
        return forwarded.strip()[:64]
    return peer


def _too_many(message: str, retry_after: float) -> HTTPException:
    return HTTPException(429, message, headers={"Retry-After": str(max(1, math.ceil(retry_after)))})


def check_and_count(ip: str, username: str) -> None:
    """Call BEFORE checking the password. Raises 429 if this IP or username is throttled;
    otherwise counts the attempt for the IP."""
    now = time.monotonic()
    with _lock:
        until = _user_locked_until.get(username, 0)
        if until > now:
            raise _too_many("too many failed logins for this user, try again later", until - now)

        attempts = _ip_attempts[ip]
        while attempts and attempts[0] <= now - IP_WINDOW_S:
            attempts.popleft()
        if len(attempts) >= IP_MAX:
            raise _too_many("too many login attempts, try again later", attempts[0] + IP_WINDOW_S - now)
        attempts.append(now)


def record_failure(username: str) -> None:
    now = time.monotonic()
    with _lock:
        failures = _user_failures[username]
        while failures and failures[0] <= now - USER_WINDOW_S:
            failures.popleft()
        failures.append(now)
        if len(failures) >= USER_MAX_FAILURES:
            _user_locked_until[username] = now + USER_LOCK_S
            failures.clear()


def record_success(username: str) -> None:
    with _lock:
        _user_failures.pop(username, None)
        _user_locked_until.pop(username, None)


def reset() -> None:
    """Forget everything (used by tests)."""
    with _lock:
        _ip_attempts.clear()
        _user_failures.clear()
        _user_locked_until.clear()
