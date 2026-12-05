/**
 * Configuration for the physical-layer mobile app.
 *
 * Point BROKER_URL at the same Mosquitto broker used by the rest of the
 * two-day-plan system (default MQTT over WebSocket port 9001, or raw MQTT
 * on 1883 if your broker exposes it directly).
 */

export const CONFIG = {
  mqtt: {
    // Change this to your broker. Mosquitto with the websockets plugin:
    //   ws://<broker-host>:9001
    // Raw MQTT (if your network allows it):
    //   mqtt://<broker-host>:1883
    brokerUrl: process.env.EXPO_PUBLIC_MQTT_BROKER || 'ws://localhost:9001',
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
