/**
 * MQTT client wrapper for publishing physical-layer events to the shared
 * event bus and listening for commands (e.g. lock door, disable badge).
 *
 * Uses MQTT.js over WebSocket. Your Mosquitto broker needs the websockets
 * plugin enabled and listening on the port configured in src/config.ts.
 */

import mqtt, { IClientOptions, MqttClient } from 'mqtt';
import { SecurityEvent } from '../types';
import { CONFIG } from '../config';

class MqttService {
  private client: MqttClient | null = null;
  private connected = false;
  private connecting = false;
  private messageHandlers: Array<(topic: string, message: string) => void> = [];
  private connectResolve!: () => void;
  private connectReject!: (err: Error) => void;

  connect(url?: string, options?: IClientOptions): Promise<void> {
    if (this.connected || this.connecting) {
      return new Promise((resolve, reject) => {
        if (this.connected) resolve();
        else {
          this.onceConnected(resolve, reject);
        }
      });
    }

    this.connecting = true;
    const brokerUrl = url || CONFIG.mqtt.brokerUrl;

    return new Promise((resolve, reject) => {
      this.connectResolve = resolve;
      this.connectReject = reject;

      try {
        this.client = mqtt.connect(brokerUrl, {
          clientId: CONFIG.mqtt.clientId,
          keepalive: CONFIG.mqtt.keepalive,
          clean: CONFIG.mqtt.clean,
          ...options,
        });

        this.client.on('connect', () => {
          this.connected = true;
          this.connecting = false;
          this.connectResolve();
        });

        this.client.on('error', (err: Error) => {
          this.connecting = false;
          this.connectReject(err);
        });

        this.client.on('close', () => {
          this.connected = false;
          this.connecting = false;
        });

        this.client.on('message', (_topic, message) => {
          const payload = message.toString();
          this.messageHandlers.forEach((h) => h(_topic, payload));
        });
      } catch (err) {
        this.connecting = false;
        reject(err as Error);
      }
    });
  }

  onceConnected(resolve: () => void, reject: (err: Error) => void) {
    const interval = setInterval(() => {
      if (this.connected) {
        clearInterval(interval);
        resolve();
      } else if (!this.connecting && !this.client) {
        clearInterval(interval);
        reject(new Error('MQTT not connected'));
      }
    }, 100);
  }

  publish(topic: string, payload: object): Promise<void> {
    return new Promise((resolve, reject) => {
      if (!this.client || !this.connected) {
        reject(new Error('MQTT not connected'));
        return;
      }
      const buffer = Buffer.from(JSON.stringify(payload));
      this.client.publish(topic, buffer, { qos: CONFIG.mqtt.qos }, (err) => {
        if (err) reject(err);
        else resolve();
      });
    });
  }

  subscribe(topic: string): Promise<void> {
    return new Promise((resolve, reject) => {
      if (!this.client) {
        reject(new Error('MQTT client not initialized'));
        return;
      }
      this.client.subscribe(topic, { qos: CONFIG.mqtt.qos }, (err) => {
        if (err) reject(err);
        else resolve();
      });
    });
  }

  onMessage(handler: (topic: string, message: string) => void) {
    this.messageHandlers.push(handler);
  }

  disconnect() {
    if (this.client) {
      this.client.end(true);
      this.client = null;
    }
    this.connected = false;
    this.connecting = false;
    this.messageHandlers = [];
  }

  isConnected(): boolean {
    return this.connected;
  }
}

export const mqttService = new MqttService();
