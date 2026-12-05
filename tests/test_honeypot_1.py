import socket
import requests
from config import *
from helpers import record, port_open

def test_ports_reachable():
    record("honeypot ssh port open", port_open(HOST, HONEYPOT_SSH_PORT))
    record("honeypot http port open", port_open(HOST, HONEYPOT_HTTP_PORT))

def test_ssh_banner_is_fake():
    try:
        with socket.create_connection((HOST, HONEYPOT_SSH_PORT), timeout=TIMEOUT) as s:
            banner = s.recv(256).decode(errors="ignore")
        record("ssh decoy sends a banner", banner.startswith("SSH-"), banner.strip()[:60])
    except OSError as e:
        record("ssh decoy sends a banner", False, str(e))

def test_ssh_login_attempts_do_not_crash():
    # Repeated fake logins should be absorbed, not crash the decoy.
    ok = True
    for i in range(10):
        try:
            with socket.create_connection((HOST, HONEYPOT_SSH_PORT), timeout=TIMEOUT) as s:
                s.sendall(f"root:password{i}\n".encode())
                s.recv(128)
        except OSError:
            ok = False
    record("ssh decoy survives 10 login attempts", ok)
    record("decoy still reachable afterwards", port_open(HOST, HONEYPOT_SSH_PORT))

def test_http_admin_paths_respond():
    for path in ["/admin", "/login", "/wp-admin", "/.env"]:
        try:
            r = requests.get(f"http://{HOST}:{HONEYPOT_HTTP_PORT}{path}", timeout=TIMEOUT)
            record(f"decoy http {path} responds", r.status_code < 500, f"status={r.status_code}")
        except requests.RequestException as e:
            record(f"decoy http {path} responds", False, str(e))

def test_http_sql_injection_payload_not_executed():
    # Decoy must not reflect or execute injected input.
    payload = "' OR '1'='1' -- "
    try:
        r = requests.get(f"http://{HOST}:{HONEYPOT_HTTP_PORT}/login", params={"user": payload}, timeout=TIMEOUT)
        record("sqli payload not reflected verbatim", payload not in r.text)
    except requests.RequestException as e:
        record("sqli payload not reflected verbatim", False, str(e))

def test_path_traversal_contained():
    try:
        r = requests.get(f"http://{HOST}:{HONEYPOT_HTTP_PORT}/../../etc/passwd", timeout=TIMEOUT)
        record("path traversal returns no system file", "root:x:0:0" not in r.text)
    except requests.RequestException as e:
        record("path traversal returns no system file", False, str(e))

if __name__ == "__main__":
    test_ports_reachable()
    test_ssh_banner_is_fake()
    test_ssh_login_attempts_do_not_crash()
    test_http_admin_paths_respond()
    test_http_sql_injection_payload_not_executed()
    test_path_traversal_contained()