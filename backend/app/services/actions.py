"""Response actions and the human approval flow (docs/API_CONTRACT.md, "Actions and approvals").

- Low-impact actions run immediately. High-impact ones (on senior users) wait for a responder.
- Actions the SYSTEM proposes for an incident always wait for a human (human-in-the-loop).
- Every executed/reversed action is published on secsys/actions/{id}/result,
  so the honeypot (block_ip) and the physical simulator / phone app (disable_badge, lock_zone) can react.
"""

import logging
from datetime import timedelta

from backend.app.config import settings
from backend.app.repositories import actions as actions_repo
from backend.app.repositories import badges, entities, events, push_tokens, zones

log = logging.getLogger(__name__)

ACTION_TYPES = {"revoke_session", "block_ip", "disable_badge", "lock_zone"}
SENIOR_ROLES = {"sysadmin", "executive"}


class ActionError(ValueError):
    """Raised for impossible requests (wrong state, unknown type). The API turns it into HTTP 409/400."""


def _is_high_impact(conn, action_type: str, target: str) -> bool:
    if action_type in ("revoke_session", "disable_badge"):
        user = entities.get(conn, "user", target)
        return bool(user and user.get("role") in SENIOR_ROLES)
    return False


def _apply(conn, action: dict, undo: bool = False) -> None:
    """The real effect in our own database (the rest is done by whoever listens on MQTT)."""
    if action["type"] == "disable_badge":
        badges.set_status_for(conn, action["target"], "active" if undo else "disabled")
    elif action["type"] == "lock_zone":
        zones.set_locked(conn, action["target"], not undo)
    # block_ip / revoke_session: enforced by the honeypot / session owner listening on MQTT.


def _announce(action: dict, publish) -> None:
    if publish:
        publish(f"secsys/actions/{action['id']}/result", {
            "action_id": action["id"], "type": action["type"], "target": action["target"],
            "status": action["status"], "incident_id": action["incident_id"],
            "reversible": action["reversible"],
        })


def create(conn, *, type: str, target: str, incident_id=None, reason: str | None = None,
           requested_by: str, publish=None) -> dict:
    """Manual action from the console/phone. Low impact -> executed now; high impact -> pending."""
    if type not in ACTION_TYPES:
        raise ActionError(f"unknown action type {type!r}")
    high = _is_high_impact(conn, type, target)
    action = actions_repo.create(conn, type=type, target=target, incident_id=incident_id, reason=reason,
                                 status="pending_approval" if high else "executed",
                                 high_impact=high, reversible=True, requested_by=requested_by)
    if action["status"] == "executed":
        _apply(conn, action)
        _announce(action, publish)
    else:
        _notify_pending(conn, action)
    return action


def approve(conn, action_id, username: str, publish=None) -> dict:
    action = actions_repo.get(conn, action_id)
    if action is None:
        raise LookupError("action not found")
    if action["status"] != "pending_approval":
        raise ActionError(f"action is {action['status']}, not pending_approval")
    action = actions_repo.set_status(conn, action_id, "executed", username)
    _apply(conn, action)
    _announce(action, publish)
    return action


def reject(conn, action_id, username: str) -> dict:
    action = actions_repo.get(conn, action_id)
    if action is None:
        raise LookupError("action not found")
    if action["status"] != "pending_approval":
        raise ActionError(f"action is {action['status']}, not pending_approval")
    return actions_repo.set_status(conn, action_id, "rejected", username)


def reverse(conn, action_id, username: str, publish=None) -> dict:
    action = actions_repo.get(conn, action_id)
    if action is None:
        raise LookupError("action not found")
    if action["status"] != "executed" or not action["reversible"]:
        raise ActionError("only executed, reversible actions can be reversed")
    action = actions_repo.set_status(conn, action_id, "reversed", username)
    _apply(conn, action, undo=True)
    _announce(action, publish)
    return action


def _notify_pending(conn, action: dict) -> None:
    from backend.app.services import push
    push.notify(push_tokens.all_tokens(conn), "Approval needed",
                f"{action['type'].replace('_', ' ')} on {action['target']}",
                {"kind": "action_pending", "action_id": str(action["id"])})


def _is_ip(value: str) -> bool:
    import ipaddress
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


def _propose_for_source(conn, incident: dict) -> list[dict]:
    """Incident about a device/IP (e.g. a honeypot scanner): propose blocking that IP."""
    etype, eid = incident["entity_type"], incident["entity_id"]
    since = incident["last_event_at"] - timedelta(minutes=settings.incident_window_min)
    ip = eid if _is_ip(eid) else events.latest_ip_for_entity(conn, etype, eid, since)
    if not ip or actions_repo.exists_open(conn, incident["id"], "block_ip", ip):
        return []
    return [actions_repo.create(conn, type="block_ip", target=ip, incident_id=incident["id"],
                                reason="Source attacked our decoys: block it at the firewall",
                                status="pending_approval", high_impact=False, reversible=True,
                                requested_by="system")]


def _is_public_ip(value: str) -> bool:
    """True for internet addresses; False for private/internal ones (10.x, 172.16-31.x, 192.168.x, ...)."""
    import ipaddress
    try:
        return ipaddress.ip_address(value).is_global
    except ValueError:
        return False


def _incident_signals(conn, incident: dict) -> dict:
    """What happened in this incident, from its linked events (event types + AI reasons)."""
    timeline = events.for_incident(conn, incident["id"])
    reasons = [str(r).lower() for e in timeline for r in (e.get("reasons") or [])]
    return {
        "travel": any(r.startswith("impossible travel") for r in reasons),
        # Insider data leak: bait file opened, data sent to an AI site, or a bulk download.
        "insider": any(e["event_type"] == "honeytoken_access" for e in timeline)
                   or any(r.startswith(("shadow ai", "honeytoken", "download")) for r in reasons),
    }


def propose_for_incident(conn, incident: dict) -> list[dict]:
    """System-proposed responses for an incident. Always pending: a human approves them.

    - impossible travel      -> revoke_session (VPN), + disable_badge if physical, + block_ip if external
    - insider / honeytoken   -> revoke_session + disable_badge
    - device / honeypot      -> block_ip (see _propose_for_source)
    """
    if incident["entity_type"] != "user":
        return _propose_for_source(conn, incident)
    user = incident["entity_id"]
    signals = _incident_signals(conn, incident)

    if signals["travel"]:
        revoke_reason = "Impossible travel: revoke the VPN session and verify with the user"
    elif signals["insider"]:
        revoke_reason = "Possible insider data leak: end the user's active sessions"
    else:
        revoke_reason = "Suspicious activity: end the user's active sessions"
    proposals = [("revoke_session", user, revoke_reason)]

    if badges.is_active_for_user(conn, user):
        if "physical" in (incident.get("layers") or []):
            proposals.append(("disable_badge", user, "Physical layer involved: disable the user's badge"))
        elif signals["insider"]:
            proposals.append(("disable_badge", user, "Possible insider data leak: disable the badge until reviewed"))

    since = incident["last_event_at"] - timedelta(minutes=settings.incident_window_min)
    ip = events.latest_ip_for_entity(conn, "user", user, since)
    if ip and _is_public_ip(ip):
        proposals.append(("block_ip", ip, "External IP seen in this incident"))

    created = []
    for type, target, reason in proposals:
        if actions_repo.exists_open(conn, incident["id"], type, target):
            continue
        action = actions_repo.create(conn, type=type, target=target, incident_id=incident["id"], reason=reason,
                                     status="pending_approval", high_impact=_is_high_impact(conn, type, target),
                                     reversible=True, requested_by="system")
        created.append(action)
    return created
