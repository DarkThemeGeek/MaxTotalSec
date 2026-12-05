/** Shared types for the Bluetooth-only MaxTotalSec mobile app. */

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
  id: string;
  name: string;
  role: string;
  zone: string;
}
