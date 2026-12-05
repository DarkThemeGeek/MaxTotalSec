/**
 * Small client for the MaxTotalSec REST API (docs/API_CONTRACT.md), used by the
 * Control room screen: login, pending approvals, incident detail, AI summary,
 * approve / reject. The token lives in memory only (logout = close the app).
 */

export interface PendingAction {
  id: string;
  type: string;            // revoke_session | block_ip | disable_badge | lock_zone
  target: string;
  incident_id: string | null;
  reason: string | null;
  status: string;
  high_impact: boolean;
}

export interface TimelineEvent {
  timestamp: string;
  event_type: string;
  source_layer: string;
  risk_score: number | null;
  reasons: string[];
}

export interface IncidentDetail {
  id: string;
  title: string;
  severity: number;
  status: string;
  entity_type: string;
  entity_id: string;
  layers: string[];
  summary: string | null;
  timeline: TimelineEvent[];
  actions: PendingAction[];
}

let baseUrl = '';
let token = '';
let role = '';

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(baseUrl + path, {
    method,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  if (!response.ok) {
    // API errors look like {"error": "code", "message": "..."}
    throw new Error(data?.message || `HTTP ${response.status}`);
  }
  return data as T;
}

export const api = {
  isLoggedIn: () => token !== '',
  role: () => role,

  async login(apiUrl: string, username: string, password: string): Promise<string> {
    baseUrl = apiUrl.replace(/\/+$/, '');
    const result = await call<{ access_token: string; role: string }>('POST', '/auth/login', {
      username,
      password,
    });
    token = result.access_token;
    role = result.role;
    return role;
  },

  logout() {
    token = '';
    role = '';
  },

  pendingActions: () => call<PendingAction[]>('GET', '/actions/pending'),
  incident: (id: string) => call<IncidentDetail>('GET', `/incidents/${id}`),
  summarize: (id: string) => call<{ summary?: string }>('POST', `/ai/summarize/${id}`),
  approve: (id: string) => call<PendingAction>('POST', `/actions/${id}/approve`),
  reject: (id: string) => call<PendingAction>('POST', `/actions/${id}/reject`),
};
