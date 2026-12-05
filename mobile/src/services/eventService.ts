/**
 * Builds and publishes physical-layer security events to the shared MQTT
 * event bus. Every event follows the single JSON schema from the plan:
 *
 *   timestamp, source_layer: 'physical', entity {type, id}, event_type, details
 */

import { SecurityEvent, PhysicalEventDetails, Severity } from '../types';
import { mqttService } from './mqttService';
import { CONFIG, getBrokerUrl } from '../config';

export class EventService {
  static buildPhysicalEvent(
    entityType: 'user' | 'zone' | 'device',
    entityId: string,
    event_type: string,
    details: Record<string, any>,
    severity: Severity = 'low'
  ): SecurityEvent {
    return {
      timestamp: new Date().toISOString(),
      source_layer: 'physical',
      entity: { type: entityType, id: entityId },
      event_type,
      details: {
        ...details,
        method: 'ble',
        source: 'mobile_app',
        broker: getBrokerUrl(),
      },
      severity,
    };
  }

  /** Publish a generic physical event to the event bus. */
  static async publish(event: SecurityEvent): Promise<void> {
    await mqttService.publish(CONFIG.mqtt.topicEvents, event);
    console.log('[Physical Event]', JSON.stringify(event));
  }

  /** BLE authentication event (high severity when it fails). */
  static async publishAuth(userId: string, success: boolean, readerId?: string) {
    const event = this.buildPhysicalEvent(
      'user',
      userId,
      'ble_auth',
      {
        reader_id: readerId || 'reader_01',
        success,
        method: 'ble',
      },
      success ? 'low' : 'high'
    );
    await this.publish(event);
    return event;
  }

  /** Badge swipe through a reader tied to a zone. */
  static async publishBadgeSwipe(userId: string, zoneId: string, readerId?: string) {
    const event = this.buildPhysicalEvent(
      'user',
      userId,
      'badge_swipe',
      {
        zone_id: zoneId,
        reader_id: readerId || 'reader_01',
        method: 'ble',
        success: true,
      },
      'low'
    );
    await this.publish(event);
    return event;
  }

  /** Door opened after successful auth. */
  static async publishDoorOpen(userId: string, zoneId: string) {
    const event = this.buildPhysicalEvent(
      'user',
      userId,
      'door_open',
      {
        zone_id: zoneId,
        method: 'ble',
        action: 'unlock_and_open',
      },
      'low'
    );
    await this.publish(event);
    return event;
  }

  /** Camera motion flag in a zone. */
  static async publishCameraMotion(zoneId: string) {
    const event = this.buildPhysicalEvent(
      'zone',
      zoneId,
      'camera_motion',
      {
        zone_id: zoneId,
        motion_detected: true,
        source: 'camera',
      },
      'medium'
    );
    await this.publish(event);
    return event;
  }

  /** Off-hours / anomalous physical access (for demo attack scenarios). */
  static async publishAnomalousAccess(userId: string, zoneId: string, reason: string) {
    const event = this.buildPhysicalEvent(
      'user',
      userId,
      'badge_swipe',
      {
        zone_id: zoneId,
        method: 'ble',
        success: true,
        anomaly: true,
        reason,
      },
      'high'
    );
    await this.publish(event);
    return event;
  }
}
