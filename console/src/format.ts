// Display helpers: Romania time, readable labels, score levels.
import type { Layer, SecEvent } from "./api";

const TZ = "Europe/Bucharest";

export const time = (iso: string) =>
  new Date(iso).toLocaleTimeString("en-GB", { timeZone: TZ, hour: "2-digit", minute: "2-digit" });

export const dateTime = (iso: string) =>
  new Date(iso).toLocaleString("en-GB", {
    timeZone: TZ, day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit",
  });

export type Level = "alert" | "amber" | "low" | "none";
export const level = (score: number | null | undefined): Level =>
  score == null ? "none" : score >= 70 ? "alert" : score >= 50 ? "amber" : "low";

export const LAYER_ORDER: Layer[] = ["physical", "digital", "ai"];
export const sortLayers = (layers: Layer[]) =>
  [...layers].sort((a, b) => LAYER_ORDER.indexOf(a) - LAYER_ORDER.indexOf(b));

const EVENT_LABELS: Record<string, string> = {
  badge_in: "Badge in",
  vpn_login: "VPN login",
  file_download: "File download",
  file_upload: "File upload",
  honeytoken_access: "Honeytoken used",
  honeypot_connect: "Honeypot probe",
  honeypot_auth_attempt: "Honeypot login",
  honeypot_command: "Honeypot command",
  honeypot_blocked: "Blocked at firewall",
};
export const eventLabel = (t: string) => EVENT_LABELS[t] ?? t.replace(/_/g, " ");

const ACTION_LABELS: Record<string, string> = {
  revoke_session: "Revoke session",
  block_ip: "Block IP",
  disable_badge: "Disable badge",
  lock_zone: "Lock zone",
};
export const actionLabel = (t: string) => ACTION_LABELS[t] ?? t;

export const entityOf = (e: SecEvent) => e.entity_id ?? e.entity?.id ?? "?";

/** One short line of the most useful details, e.g. "São Paulo, BR · 200.147.67.142". */
export function detailLine(e: SecEvent): string {
  const d = e.details as Record<string, string | number | boolean | undefined>;
  const parts: string[] = [];
  if (d.zone_id) parts.push(String(d.zone_id).replace(/_/g, " "));
  if (d.city) parts.push(d.country ? `${d.city}, ${d.country}` : String(d.city));
  if (d.file) parts.push(String(d.file));
  if (d.size_mb) parts.push(`${d.size_mb} MB`);
  if (d.domain) parts.push(`→ ${d.domain}`);
  if (d.command) parts.push(`$ ${d.command}`);
  if (d.username && e.event_type.startsWith("honeypot")) parts.push(`user ${d.username}`);
  // Skip private IPs, and the IP when it already is the entity (honeypot attacker).
  if (d.ip && !String(d.ip).startsWith("10.") && String(d.ip) !== entityOf(e)) parts.push(String(d.ip));
  if (d.device_id && String(d.device_id).includes("unknown")) parts.push(String(d.device_id));
  if (d.signature_valid === false) parts.push("INVALID badge signature");
  return parts.join(" · ");
}
