/**
 * Shared types for the MaxTotalSec physical-layer mobile app.
 *
 * The event schema here intentionally matches the two-day plan's single JSON
 * event schema so the phone app plugs straight into the same event bus:
 *
 *   timestamp, source_layer, entity {type, id}, event_type, details
 */

export type EventSourceLayer = 'digital' | 'ai' | 'physical';

export type EntityType = 'user' | 'device' | 'zone';

export type Severity = 'low' | 'medium' | 'high' | 'critical';

export interface SecurityEvent {
  timestamp: string;
  source_layer: EventSourceLayer;
  entity: {
    type: EntityType;
    id: string;
  };
  event_type: string;
  details: Record<string, any>;
  severity?: Severity;
}

export interface PhysicalEventDetails {
  userId: string;
  readerId?: string;
  zoneId?: string;
  method: 'ble' | 'badge' | 'manual';
  success: boolean;
  location?: string;
}

export interface AuthState {
  authenticated: boolean;
  userId: string | null;
  method: 'none' | 'ble' | 'pin';
}

export interface BleDevice {
  id: string;
  name: string;
  rssi: number;
}

export interface SimulatedUser {
  id: string;
  name: string;
  role: string;
  zone: string;
}
