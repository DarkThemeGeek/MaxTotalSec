/**
 * Configuration for the physical-layer mobile app.
 *
 * The MQTT broker URL is resolved dynamically by getBrokerUrl() so nothing
 * is hardcoded. Resolution order:
 *   1. EXPO_PUBLIC_MQTT_BROKER env var (set when starting Expo)
 *   2. Auto-derived from Expo's hostUri (LAN mode) -> ws://<host>:9001
 *   3. Fallback ws://localhost:9001
 */

import Constants from 'expo-constants';

/** Resolve the MQTT broker URL at runtime without hardcoding an IP. */
export function getBrokerUrl(): string {
  // 1. Explicit env var (set at start time, inlined by Expo at build time)
  const envBroker = process.env.EXPO_PUBLIC_MQTT_BROKER;
  if (envBroker) return envBroker;

  // 2. Derive host from Expo dev server hostUri (works with --lan)
  //    hostUri looks like "192.168.1.100:8083" or "abc.ngrok.app:80"
  const hostUri = Constants.expoConfig?.hostUri || (Constants as any).manifest?.hostUri;
  if (hostUri) {
    const host = hostUri.split(':')[0];
    // Only use auto-detection for numeric LAN IPs; tunnel hostnames can't
    // reach a local Mosquitto instance directly.
    if (/^\d{1,3}(\.\d{1,3}){3}$/.test(host)) {
      return `ws://${host}:9001`;
    }
  }

  // 3. Fallback (works only if broker runs on the same device)
  return 'ws://localhost:9001';
}

export const CONFIG = {
  mqtt: {
    topicEvents: 'sec/events/physical',
    topicCommands: 'sec/commands/physical',
    clientId: `mobile_${Math.random().toString(16).slice(2, 8)}`,
    keepalive: 60,
    clean: true,
    qos: 1,
  },
  ble: {
    // Nordic / Google-style GATT service for testing. Replace with your
    // physical reader's actual service/characteristic UUIDs in production.
    serviceUuid: '0000fee9-0000-1000-8000-00805f9b34fb',
    characteristicUuid: '00002a37-0000-1000-8000-00805f9b34fb',
    authChallengeLength: 16,
  },
  simulation: {
    // Set to false when you have real BLE hardware and have wired up
    // expo-bluetooth / react-native-ble-plx in bluetoothService.ts.
    enabled: true,
    authDelayMs: 800,
    scanDelayMs: 1000,
  },
} as const;

export const ZONES = [
  { id: 'zone_01', name: 'Main Entrance', floor: 1 },
  { id: 'zone_02', name: 'Server Room', floor: 1 },
  { id: 'zone_03', name: 'Executive Wing', floor: 2 },
  { id: 'zone_04', name: 'R&D Lab', floor: 2 },
  { id: 'zone_05', name: 'Data Center', floor: 1 },
];

export const SIMULATED_USERS: SimulatedUser[] = [
  { id: 'user_01', name: 'Alice Chen', role: 'employee', zone: 'zone_01' },
  { id: 'user_02', name: 'Bob Rivera', role: 'employee', zone: 'zone_01' },
  { id: 'user_03', name: 'Carol Kim', role: 'employee', zone: 'zone_02' },
  { id: 'user_04', name: 'David Okafor', role: 'contractor', zone: 'zone_03' },
  { id: 'user_05', name: 'Eva Schmidt', role: 'employee', zone: 'zone_01' },
  { id: 'user_06', name: 'Frank Wu', role: 'employee', zone: 'zone_04' },
  { id: 'user_07', name: 'Grace Mbogo', role: 'manager', zone: 'zone_03' },
  { id: 'user_08', name: 'Hana Tanaka', role: 'employee', zone: 'zone_02' },
  { id: 'user_09', name: 'Ivan Petrov', role: 'contractor', zone: 'zone_05' },
  { id: 'user_10', name: 'Julia Mendez', role: 'employee', zone: 'zone_01' },
  { id: 'user_11', name: 'Kwame Asare', role: 'employee', zone: 'zone_04' },
  { id: 'user_12', name: 'Lina Zhou', role: 'senior', zone: 'zone_03' },
  { id: 'user_13', name: 'Marek Nowak', role: 'employee', zone: 'zone_02' },
  { id: 'user_14', name: 'Nina Petrova', role: 'contractor', zone: 'zone_01' },
  { id: 'user_15', name: 'Omar Khalid', role: 'employee', zone: 'zone_05' },
  { id: 'user_16', name: 'Priya Nair', role: 'manager', zone: 'zone_04' },
  { id: 'user_17', name: 'Quinn Olsen', role: 'employee', zone: 'zone_01' },
  { id: 'user_18', name: 'Ravi Singh', role: 'senior', zone: 'zone_02' },
  { id: 'user_19', name: 'Sofia Iglesias', role: 'employee', zone: 'zone_03' },
  { id: 'user_20', name: 'Tommy Le', role: 'contractor', zone: 'zone_05' },
];
