import { useState } from "react";
import { can, type Action, type Api, type IncidentDetail as Detail, type Role } from "../api";
import { actionLabel, dateTime, detailLine, eventLabel, level, time } from "../format";
import { Empty, LayerChip, LayerChips, Score, ScoreBar } from "./bits";

interface Props {
  detail: Detail | null;
  names: Record<string, string>;
  role: Role;
  api: Api;
  onChanged: () => void;
}

export function IncidentDetail({ detail, names, role, api, onChanged }: Props) {
  const [busy, setBusy] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");

  if (!detail) return <Empty>Select an incident to see its timeline, AI summary and proposed responses.</Empty>;

  const run = async (key: string, fn: () => Promise<unknown>) => {
    setBusy(key);
    setError("");
    try {
      await fn();
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    } finally {
      setBusy(null);
    }
  };

  const who = names[detail.entity_id] ?? detail.entity_id;
  const lv = level(detail.severity);
  const summaryLines = detail.summary?.split("\n") ?? [];

  return (
    <div className="detail">
      <div className={`detail-head sev-${lv}`}>
        <div className="detail-badge">
          <span>{lv === "alert" ? "ALERT" : lv === "amber" ? "AMBER" : "LOW"}</span>
          <strong>{detail.severity}</strong>
        </div>
        <div className="detail-title">
          <h3>{detail.title}</h3>
          <div className="detail-meta">
            <span className="entity">{who}</span>
            <span className="muted">{detail.entity_type === "user" ? detail.entity_id : detail.entity_type}</span>
            <LayerChips layers={detail.layers} />
            <span className={`status status-${detail.status}`}>{detail.status}</span>
            <span className="muted">opened {dateTime(detail.created_at)}</span>
          </div>
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="detail-grid">
        <div>
          <h4>Timeline <span className="muted">(Romania time)</span></h4>
          <ol className="timeline">
            {detail.timeline.map((e) => (
              <li key={e.id} className={`tl-item tl-${level(e.risk_score)}`}>
                <div className="tl-time">{time(e.timestamp)}</div>
                <div className="tl-body">
                  <div className="tl-row">
                    <LayerChip layer={e.source_layer} />
                    <b>{eventLabel(e.event_type)}</b>
                    <span className="muted" title={detailLine(e)}>{detailLine(e)}</span>
                    <Score value={e.risk_score} />
                  </div>
                  <ScoreBar value={e.risk_score} />
                  {e.reasons?.length > 0 && (
                    <ul className="reasons">
                      {e.reasons.slice(0, 3).map((r) => <li key={r}>{r}</li>)}
                    </ul>
                  )}
                </div>
              </li>
            ))}
          </ol>
        </div>

        <div className="detail-side">
          <div className="ai-box">
            <div className="ai-head">
              <h4>AI analyst summary</h4>
              <button className="btn btn-ai" disabled={busy === "sum"}
                      onClick={() => run("sum", () => api.summarize(detail.id))}>
                {busy === "sum" ? "Thinking…" : detail.summary ? "Regenerate" : "Summarize"}
              </button>
            </div>
            {summaryLines.length ? (
              <div className="ai-text">
                <p className="ai-line1">{summaryLines[0]}</p>
                {summaryLines.slice(1, -1).map((l, i) => <p key={i}>{l}</p>)}
                <p className="ai-advisory">{summaryLines[summaryLines.length - 1]}</p>
              </div>
            ) : (
              <p className="muted">Advisory only. Event text is treated as untrusted data; the AI never acts on its own.</p>
            )}
          </div>

          <h4>Proposed responses</h4>
          {detail.actions.length === 0 && <p className="muted">No actions for this incident.</p>}
          <ul className="actions">
            {detail.actions.map((a) => (
              <ActionRow key={a.id} action={a} role={role} busy={busy}
                         onApprove={() => run(a.id, () => api.approve(a.id))}
                         onReject={() => {
                           if (window.confirm(`Reject ${a.type.replace(/_/g, " ")} on ${a.target}?`)) {
                             run(a.id, () => api.reject(a.id));
                           }
                         }}
                         onReverse={() => run(a.id, () => api.reverse(a.id))} />
            ))}
          </ul>

          <div className="incident-controls">
            {detail.status === "open" && (
              <button className="btn" disabled={busy === "ack"}
                      onClick={() => run("ack", () => api.acknowledge(detail.id))}>Acknowledge</button>
            )}
            {detail.status !== "resolved" ? (
              <div className="resolve">
                <input placeholder="Resolution note (required)" value={note} onChange={(e) => setNote(e.target.value)} />
                <button className="btn" disabled={!note.trim() || busy === "res"}
                        onClick={() => run("res", async () => { await api.resolve(detail.id, note.trim()); setNote(""); })}>
                  Resolve
                </button>
              </div>
            ) : (
              <p className="muted">Resolved: {detail.resolution_note}</p>
            )}
          </div>
          {!can(role, "responder") && (
            <p className="muted small">Signed in as {role}: approving actions needs the responder role.</p>
          )}
        </div>
      </div>
    </div>
  );
}

function ActionRow({ action: a, role, busy, onApprove, onReject, onReverse }: {
  action: Action; role: Role; busy: string | null;
  onApprove: () => void; onReject: () => void; onReverse: () => void;
}) {
  const responder = can(role, "responder");
  return (
    <li className={`action action-${a.status}`}>
      <div className="action-main">
        <b>{actionLabel(a.type)}</b> <code>{a.target}</code>
        {a.high_impact && <span className="tag tag-warn">high impact</span>}
        <div className="muted small">{a.reason}</div>
      </div>
      <div className="action-side">
        <span className={`status status-${a.status}`}>{a.status.replace("_", " ")}</span>
        {a.decided_by && <span className="muted small">by {a.decided_by}</span>}
        {responder && a.status === "pending_approval" && (
          <span className="btn-group">
            <button className="btn btn-approve" disabled={busy === a.id} onClick={onApprove}>Approve</button>
            <button className="btn btn-ghost" disabled={busy === a.id} onClick={onReject}>Reject</button>
          </span>
        )}
        {responder && a.status === "executed" && a.reversible && (
          <button className="btn btn-ghost" disabled={busy === a.id} onClick={onReverse}>Reverse</button>
        )}
      </div>
    </li>
  );
}
