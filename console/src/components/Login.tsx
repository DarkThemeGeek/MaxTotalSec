import { useState } from "react";
import { login, type Session } from "../api";

const DEMO = [
  { user: "analyst", pass: "analyst123", note: "read, acknowledge" },
  { user: "responder", pass: "responder123", note: "+ approve actions" },
  { user: "admin", pass: "admin123", note: "+ reset demo" },
];

export function Login({ onLogin }: { onLogin: (s: Session) => void }) {
  const [username, setUsername] = useState("responder");
  const [password, setPassword] = useState("responder123");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      onLogin(await login(username, password));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login">
      <form className="login-card" onSubmit={submit}>
        <div className="brand brand-lg">
          <Shield />
          <div>
            <div className="brand-name">MaxTotalSec</div>
            <div className="brand-sub">Multi-layer defense control room</div>
          </div>
        </div>
        <label>
          Username
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" />
        </label>
        <label>
          Password
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
                 autoComplete="current-password" />
        </label>
        {error && <div className="error">{error}</div>}
        <button className="btn btn-primary" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
        <div className="demo-accounts">
          <span className="muted">Demo accounts</span>
          {DEMO.map((d) => (
            <button type="button" key={d.user} className="chip-btn"
                    onClick={() => { setUsername(d.user); setPassword(d.pass); }}>
              <b>{d.user}</b> <span className="muted">{d.note}</span>
            </button>
          ))}
        </div>
      </form>
    </div>
  );
}

export function Shield() {
  return (
    <svg className="shield" viewBox="0 0 32 32" aria-hidden>
      <path d="M16 2 4 7v8c0 7.5 5.1 13.4 12 15 6.9-1.6 12-7.5 12-15V7z" />
      <path d="M11 16.5l3.5 3.5L21.5 12" className="shield-check" />
    </svg>
  );
}
