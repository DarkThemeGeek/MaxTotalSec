import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  can, makeApi, type Action, type Entity, type Honeytoken, type HoneypotHit, type Incident,
  type IncidentDetail as Detail, type SecEvent, type Session, type Zone,
} from "../api";
import { useLive, type LiveMessage } from "../useLive";
import { Panel } from "./bits";
import { IncidentDetail } from "./IncidentDetail";
import { Shield } from "./Login";
import { Deception, IncidentList, LiveFeed, RiskList, Zones } from "./Panels";

const SCENARIOS = [
  { id: "impossible_travel", label: "Impossible travel", hint: "physical + digital" },
  { id: "insider", label: "Insider + shadow AI", hint: "digital + AI" },
  { id: "honeypot_scan", label: "Honeypot attack", hint: "deception" },
];

export function Dashboard({ session, onLogout }: { session: Session; onLogout: () => void }) {
  const api = useMemo(() => makeApi(session.token), [session.token]);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [events, setEvents] = useState<SecEvent[]>([]);
  const [users, setUsers] = useState<Entity[]>([]);
  const [zones, setZones] = useState<Zone[]>([]);
  const [pending, setPending] = useState<Action[]>([]);
  const [tokens, setTokens] = useState<Honeytoken[]>([]);
  const [hits, setHits] = useState<HoneypotHit[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [fresh, setFresh] = useState<Set<string>>(new Set());
  const [toast, setToast] = useState<string | null>(null);
  const selectedRef = useRef(selected);
  selectedRef.current = selected;

  const names = useMemo(
    () => Object.fromEntries(users.map((u) => [u.id, u.display_name ?? u.id])),
    [users],
  );

  const refresh = useCallback(async () => {
    const [inc, ev, us, zs, tk, ht] = await Promise.all([
      api.incidents(), api.events(), api.users(), api.zones(), api.honeytokens(), api.hits(),
    ]);
    setIncidents(inc); setEvents(ev); setUsers(us); setZones(zs); setTokens(tk); setHits(ht);
    if (can(session.role, "responder")) setPending(await api.pending());
    else setPending((await api.actions()).filter((a) => a.status === "pending_approval"));
    const id = selectedRef.current ?? inc.find((i) => i.status !== "resolved")?.id ?? null;
    if (id) {
      setSelected(id);
      setDetail(await api.incident(id));
    } else {
      setDetail(null);
    }
  }, [api, session.role]);

  // Many live messages arrive in bursts: refresh at most every 400 ms.
  const timer = useRef<number | undefined>(undefined);
  const scheduleRefresh = useCallback(() => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => refresh().catch(() => {}), 400);
  }, [refresh]);

  useEffect(() => { refresh().catch(() => {}); }, [refresh]);

  const onLive = useCallback((m: LiveMessage) => {
    if (m.type === "event") {
      setEvents((prev) => [m.data, ...prev.filter((e) => e.id !== m.data.id)].slice(0, 80));
      setFresh((prev) => new Set(prev).add(m.data.id));
      window.setTimeout(() => setFresh((prev) => { const n = new Set(prev); n.delete(m.data.id); return n; }), 2500);
    }
    if (m.type === "incident" && m.data.is_new) {
      setSelected(m.data.id);
      setToast(`New incident · risk ${m.data.severity} · ${m.data.title}`);
      window.setTimeout(() => setToast(null), 5000);
    }
    scheduleRefresh();
  }, [scheduleRefresh]);

  const live = useLive(session.token, onLive);

  const select = async (id: string) => {
    setSelected(id);
    setDetail(await api.incident(id));
  };

  const runScenario = async (id: string) => {
    try {
      const r = await api.runScenario(id);
      setToast(`Scenario started · ${r.events} events incoming`);
      window.setTimeout(() => setToast(null), 3000);
    } catch (e) {
      setToast(e instanceof Error ? e.message : "Could not start scenario");
    }
  };

  const reset = async () => {
    if (!window.confirm("Reset the demo? All events, incidents and actions will be deleted.")) return;
    await api.reset();
    setSelected(null);
    setDetail(null);
    await refresh();
  };

  const toggleZone = async (z: Zone) => {
    await (z.locked ? api.unlockZone(z.id) : api.lockZone(z.id));
    await refresh();
  };

  const open = incidents.filter((i) => i.status !== "resolved");
  const critical = open.filter((i) => i.severity >= 70).length;
  const physical = open.filter((i) => i.layers.includes("physical")).length;

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <Shield />
          <div>
            <div className="brand-name">MaxTotalSec</div>
            <div className="brand-sub">physical · digital · AI defense</div>
          </div>
        </div>
        <div className={`live ${live ? "live-on" : ""}`}><span className="live-dot" />{live ? "LIVE" : "reconnecting…"}</div>
        <span className="grow" />
        {can(session.role, "responder") && (
          <div className="scenarios">
            <span className="muted small">Run scenario</span>
            {SCENARIOS.map((s) => (
              <button key={s.id} className="btn btn-sm btn-scn" title={s.hint} onClick={() => runScenario(s.id)}>
                ▶ {s.label}
              </button>
            ))}
            {can(session.role, "admin") && <button className="btn btn-sm btn-ghost" onClick={reset}>Reset</button>}
          </div>
        )}
        <div className="user">
          <span>{session.username}</span>
          <span className="role">{session.role}</span>
          <button className="btn btn-sm btn-ghost" onClick={onLogout}>Sign out</button>
        </div>
      </header>

      <div className="kpis">
        <Kpi label="Open incidents" value={open.length} />
        <Kpi label="Critical (≥ 70)" value={critical} tone={critical ? "alert" : undefined} />
        <Kpi label="Awaiting approval" value={pending.length} tone={pending.length ? "amber" : undefined} />
        <Kpi label="Physical layer involved" value={physical} />
        <Kpi label="Events (latest)" value={events.length} />
        <Kpi label="Honeytokens triggered" value={tokens.filter((t) => t.status === "triggered").length}
             tone={tokens.some((t) => t.status === "triggered") ? "alert" : undefined} />
      </div>

      <main className="grid">
        <Panel title="Incidents" className="p-incidents" right={<span className="muted small">{incidents.length}</span>}>
          <IncidentList incidents={incidents} selected={selected} names={names} onSelect={select} />
        </Panel>
        <Panel title="Incident" className="p-detail">
          <IncidentDetail detail={detail} names={names} role={session.role} api={api}
                          onChanged={() => refresh().catch(() => {})} />
        </Panel>
        <Panel title="Live feed" className="p-feed" right={<span className="muted small">newest first</span>}>
          <LiveFeed events={events} fresh={fresh} names={names} />
        </Panel>
        <Panel title="Physical · zones" className="p-zones">
          <Zones zones={zones} canAct={can(session.role, "responder")} onToggle={toggleZone} />
        </Panel>
        <Panel title="User risk" className="p-risk">
          <RiskList users={users} />
        </Panel>
        <Panel title="Deception · honeypot & honeytokens" className="p-deception">
          <Deception tokens={tokens} hits={hits} />
        </Panel>
      </main>

      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}

function Kpi({ label, value, tone }: { label: string; value: number; tone?: "alert" | "amber" }) {
  return (
    <div className={`kpi ${tone ? `kpi-${tone}` : ""}`}>
      <div className="kpi-value">{value}</div>
      <div className="kpi-label">{label}</div>
    </div>
  );
}
