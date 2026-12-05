/**
 * Badge tap -> event in the shared contract format (docs/API_CONTRACT.md),
 * published on secsys/physical/{zone}/{reader}. The backend adds id, severity and
 * the zone's location (city, lat/lon); the AI then scores it.
 *
 * Only type imports here, so this file can also be tested outside the app.
 */

import type { SimulatedUser, Zone } from '../types';
import { publishOnce } from './mqttPublisher';

export interface BadgeTap {
  user: SimulatedUser;
  zone: Zone;
  /** Did the BLE challenge-response succeed? */
  success: boolean;
  /** False if the reader or badge signature could not be verified (cloned/fake). */
  signatureValid: boolean;
  /** Reader id proven over BLE (e.g. "reader_01_sim"), if any. Extra info only. */
  bleReaderId?: string;
  /** Why it failed, if it failed. */
  reason?: string;
}

export function badgeTopic(zone: Zone): string {
  return `secsys/physical/${zone.id}/${zone.readerId}`;
}

export function buildBadgeEvent(tap: BadgeTap, now: Date = new Date()) {
  return {
    timestamp: now.toISOString(), // UTC, e.g. 2026-12-05T10:34:51.123Z
    source_layer: 'physical',
    source_id: tap.zone.readerId,
    entity: { type: 'user', id: tap.user.id }, // "u-andrei", never the display name
    event_type: 'badge_in',
    details: {
      method: 'ble',
      success: tap.success,
      reader_id: tap.zone.readerId,
      zone_id: tap.zone.id,
      signature_valid: tap.signatureValid,
      ...(tap.bleReaderId ? { ble_reader: tap.bleReaderId } : {}),
      ...(tap.reason ? { failure_reason: tap.reason } : {}),
    },
  };
}

/** Publish one badge tap. Returns the topic it was sent to. */
export async function publishBadgeTap(brokerUrl: string, tap: BadgeTap, timeoutMs = 5000): Promise<string> {
  const topic = badgeTopic(tap.zone);
  await publishOnce(brokerUrl, topic, JSON.stringify(buildBadgeEvent(tap)), timeoutMs);
  return topic;
}
