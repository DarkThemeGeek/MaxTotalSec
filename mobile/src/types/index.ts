/** Shared types for the MaxTotalSec mobile app (BLE badge + event bus). */

export type Severity = 'low' | 'medium' | 'high' | 'critical';

export interface BleDevice {
  /** Transport address (Android MAC/UUID). Never trusted as identity. */
  id: string;
  name: string;
  rssi: number;
  /** Reader id proven by a signed challenge-response, once authenticated. */
  readerId?: string;
}

/** Security signals the BLE layer can detect. */
export type BleThreatType =
  | 'unknown_device'
  | 'replay_detected'
  | 'repeated_failures'
  | 'weak_signal';

export interface BleThreat {
  type: BleThreatType;
  severity: Severity;
  readerId: string;
  details: Record<string, any>;
}

export type BleConnectionState =
  | 'idle'
  | 'scanning'
  | 'connecting'
  | 'authenticating'
  | 'connected'
  | 'failed'
  | 'disconnected';

export interface SimulatedUser {
  /** Backend id, e.g. "u-andrei" (sent in events). */
  id: string;
  /** Display name, e.g. "Andrei" (shown on buttons). */
  name: string;
  role: string;
  /** Default zone id, e.g. "server_room". */
  zone: string;
}

/** A door with a badge reader (same ids as the backend's zones table). */
export interface Zone {
  id: string;
  name: string;
  readerId: string;
}
