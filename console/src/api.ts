// Thin client for the MaxTotalSec API (docs/API_CONTRACT.md). Same origin: /api/v1 is proxied to the backend.

export type Layer = "physical" | "digital" | "ai";
export type Role = "analyst" | "responder" | "admin";

export interface SecEvent {
  id: string;
  timestamp: string;
  source_layer: Layer;
  source_id: string;
  entity_type?: string;
  entity_id?: string;
  entity?: { type: string; id: string };
  event_type: string;
  severity: number;
  risk_score: number | null;
  reasons: string[];
  details: Record<string, unknown>;
}

export interface Incident {
  id: string;
  created_at: string;
  updated_at: string;
  last_event_at: string;
  title: string;
  status: "open" | "acknowledged" | "resolved";
  severity: number;
  entity_type: string;
  entity_id: string;
  layers: Layer[];
  summary: string | null;
  resolution_note: string | null;
}

export interface Action {
  id: string;
  created_at: string;
  type: "revoke_session" | "block_ip" | "disable_badge" | "lock_zone";
  target: string;
  incident_id: string | null;
  reason: string | null;
  status: "executed" | "pending_approval" | "rejected" | "reversed";
  high_impact: boolean;
  reversible: boolean;
  requested_by: string;
  decided_by: string | null;
}

export interface IncidentDetail extends Incident {
  timeline: SecEvent[];
  actions: Action[];
}

export interface Entity {
  type: string;
  id: string;
  display_name: string | null;
  role: string | null;
  risk_score: number;
}

export interface Zone {
  id: string;
  name: string;
  city: string;
  locked: boolean;
  occupied: boolean;
  alert_state: string;
  reader_id: string | null;
}

export interface Honeytoken {
  id: string;
  name: string;
  kind: string;
  status: "armed" | "triggered" | "rotated";
  last_triggered_at: string | null;
}

export interface HoneypotHit {
  id: string;
  timestamp: string;
  source: string;
  event_type: string;
  risk_score: number | null;
  service: string | null;
  ip: string | null;
  command: string | null;
  username: string | null;
}

export interface Session {
  token: string;
  role: Role;
  username: string;
}

const BASE = "/api/v1";
const STORAGE_KEY = "mts.session";

export function loadSession(): Session | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as Session) : null;
  } catch {
    return null;
  }
}

export function saveSession(s: Session | null) {
  try {
    if (s) localStorage.setItem(STORAGE_KEY, JSON.stringify(s));
    else localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* storage unavailable: the session just won't survive a reload */
  }
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

let onUnauthorized: () => void = () => {};
export function setUnauthorizedHandler(fn: () => void) {
  onUnauthorized = fn;
}

async function request<T>(method: string, path: string, token?: string, body?: unknown): Promise<T> {
  const res = await fetch(BASE + path, {
    method,
    headers: {
      ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  if (res.status === 401 && token) onUnauthorized();
  if (!res.ok) {
    let message = `${res.status} ${res.statusText}`;
    try {
      const data = await res.json();
      message = data.message ?? message;
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, message);
  }
  return (await res.json()) as T;
}

export async function login(username: string, password: string): Promise<Session> {
  const data = await request<{ access_token: string; role: Role }>("POST", "/auth/login", undefined, {
    username,
    password,
  });
  return { token: data.access_token, role: data.role, username };
}

export function makeApi(token: string) {
  const get = <T,>(p: string) => request<T>("GET", p, token);
  const post = <T,>(p: string, body?: unknown) => request<T>("POST", p, token, body ?? {});
  return {
    incidents: () => get<{ items: Incident[] }>("/incidents?limit=100").then((r) => r.items),
    incident: (id: string) => get<IncidentDetail>(`/incidents/${id}`),
    events: (limit = 60) => get<{ items: SecEvent[] }>(`/events?limit=${limit}`).then((r) => r.items),
    users: () => get<Entity[]>("/entities?type=user"),
    zones: () => get<Zone[]>("/zones"),
    pending: () => get<Action[]>("/actions/pending"),
    actions: () => get<Action[]>("/actions"),
    honeytokens: () => get<Honeytoken[]>("/honeypot/honeytokens"),
    hits: () => get<HoneypotHit[]>("/honeypot/hits"),
    acknowledge: (id: string) => post<Incident>(`/incidents/${id}/acknowledge`),
    resolve: (id: string, note: string) => post<Incident>(`/incidents/${id}/resolve`, { note }),
    summarize: (id: string) => post<{ summary: string; llm_enabled: boolean }>(`/ai/summarize/${id}`),
    approve: (id: string) => post<Action>(`/actions/${id}/approve`),
    reject: (id: string) => post<Action>(`/actions/${id}/reject`),
    reverse: (id: string) => post<Action>(`/actions/${id}/reverse`),
    lockZone: (id: string) => post(`/zones/${id}/lock`),
    unlockZone: (id: string) => post(`/zones/${id}/unlock`),
    runScenario: (name: string) => post<{ events: number }>(`/demo/scenarios/${name}`),
    reset: () => post("/demo/reset"),
  };
}

export type Api = ReturnType<typeof makeApi>;

export function streamUrl(token: string): string {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${location.host}${BASE}/events/stream?token=${encodeURIComponent(token)}`;
}

export const ROLE_LEVEL: Record<Role, number> = { analyst: 1, responder: 2, admin: 3 };
export const can = (role: Role, needed: Role) => ROLE_LEVEL[role] >= ROLE_LEVEL[needed];
