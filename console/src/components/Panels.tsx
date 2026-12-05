import type { Entity, Honeytoken, HoneypotHit, Incident, SecEvent, Zone } from "../api";
import { dateTime, detailLine, entityOf, eventLabel, level, time } from "../format";
import { Empty, LayerChip, LayerChips, Score, ScoreBar } from "./bits";

export function IncidentList({ incidents, selected, names, onSelect }: {
  incidents: Incident[]; selected: string | null; names: Record<string, string>; onSelect: (id: string) => void;
}) {
  if (!incidents.length) return <Empty>No incidents. Run a scenario to see the system react.</Empty>;
  return (
    <ul className="inc-list">
      {incidents.map((i) => (
        <li key={i.id}>
          <button className={`inc ${selected === i.id ? "inc-selected" : ""} inc-${level(i.severity)} inc-st-${i.status}`}
                  onClick={() => onSelect(i.id)}>
            <Score value={i.severity} />
            <div className="inc-body">
              <div className="inc-title">{i.title}</div>
              <div className="inc-meta">
                <span>{names[i.entity_id] ?? i.entity_id}</span>
                <LayerChips layers={i.layers} />
                <span className="muted">{time(i.last_event_at)}</span>
                {i.status !== "open" && <span className={`status status-${i.status}`}>{i.status}</span>}
              </div>
            </div>
          </button>
        </li>
      ))}
    </ul>
  );
}

export function LiveFeed({ events, fresh, names }: {
  events: SecEvent[]; fresh: Set<string>; names: Record<string, string>;
}) {
  if (!events.length) return <Empty>Waiting for events…</Empty>;
  return (
    <ul className="feed">
      {events.map((e) => (
        <li key={e.id} className={`feed-item feed-${level(e.risk_score)} ${fresh.has(e.id) ? "feed-fresh" : ""}`}>
          <div className="feed-top">
            <span className="muted mono">{time(e.timestamp)}</span>
            <LayerChip layer={e.source_layer} />
            <b>{names[entityOf(e)] ?? entityOf(e)}</b>
            <span className="grow" />
            <Score value={e.risk_score} />
          </div>
          <div className="feed-what">
            {eventLabel(e.event_type)} <span className="muted">{detailLine(e)}</span>
          </div>
          {e.reasons?.[0] && level(e.risk_score) !== "low" && <div className="feed-reason">{e.reasons[0]}</div>}
        </li>
      ))}
    </ul>
  );
}

export function RiskList({ users }: { users: Entity[] }) {
  const ranked = users.filter((u) => u.risk_score > 0).sort((a, b) => b.risk_score - a.risk_score).slice(0, 8);
  if (!ranked.length) return <Empty>Everyone at baseline.</Empty>;
  return (
    <ul className="risk">
      {ranked.map((u) => (
        <li key={u.id}>
          <span className="risk-name">{u.display_name ?? u.id}<span className="muted small"> {u.role}</span></span>
          <ScoreBar value={u.risk_score} />
          <Score value={u.risk_score} />
        </li>
      ))}
    </ul>
  );
}

export function Zones({ zones, canAct, onToggle }: {
  zones: Zone[]; canAct: boolean; onToggle: (z: Zone) => void;
}) {
  return (
    <ul className="zones">
      {zones.map((z) => (
        <li key={z.id} className={`zone ${z.locked ? "zone-locked" : ""}`}>
          <div>
            <b>{z.name}</b>
            <div className="muted small">{z.reader_id} · {z.city}</div>
          </div>
          <span className={`lock ${z.locked ? "lock-on" : ""}`}>{z.locked ? "LOCKED" : "open"}</span>
          {canAct && (
            <button className="btn btn-ghost btn-sm" onClick={() => onToggle(z)}>{z.locked ? "Unlock" : "Lock"}</button>
          )}
        </li>
      ))}
    </ul>
  );
}

export function Deception({ tokens, hits }: { tokens: Honeytoken[]; hits: HoneypotHit[] }) {
  return (
    <div className="deception">
      <ul className="tokens">
        {tokens.map((t) => (
          <li key={t.id} className={`token token-${t.status}`}>
            <span className="token-dot" />
            <div>
              <b>{t.name}</b>
              <div className="muted small">
                {t.kind} · {t.status}{t.last_triggered_at ? ` ${dateTime(t.last_triggered_at)}` : ""}
              </div>
            </div>
          </li>
        ))}
      </ul>
      <div className="hits">
        {hits.length === 0 && <span className="muted small">No decoy activity.</span>}
        {hits.slice(0, 5).map((h) => (
          <div key={h.id} className="hit mono">
            <span className="muted">{time(h.timestamp)}</span> {h.source} → {h.service}{" "}
            <span className="muted">{h.command ? `$ ${h.command}` : eventLabel(h.event_type)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

