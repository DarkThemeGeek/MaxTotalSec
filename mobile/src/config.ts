/**
 * Configuration for the physical-layer mobile app.
 * Bluetooth challenge-response with a badge reader; every badge tap is then
 * published to the MaxTotalSec event bus (MQTT over WebSockets, port 9001).
 */

import type { SimulatedUser, Zone } from './types';

export const CONFIG = {
  ble: {
    /**
     * Custom GATT profile exposed by the demo reader (the laptop).
     * The phone is the central: it scans for this service and connects.
     */
    serviceUuid: 'b7c9a10e-4d21-4f6e-9a3b-2d5c8f7e1a00',
    challengeCharacteristicUuid: 'b7c9a10e-4d21-4f6e-9a3b-2d5c8f7e1a01',
    responseCharacteristicUuid: 'b7c9a10e-4d21-4f6e-9a3b-2d5c8f7e1a02',
    verifyCharacteristicUuid: 'b7c9a10e-4d21-4f6e-9a3b-2d5c8f7e1a03',

    /** Advertised reader id. Cosmetic only - never proof of identity. */
    demoReaderId: 'reader_01',

    /**
     * Trust anchor pinned at build time: the reader's Ed25519 public key.
     * Generate a keypair with tools/reader-keygen.js and set
     * EXPO_PUBLIC_READER_PUBLIC_KEY. Empty means real-BLE auth fails closed.
     */
    readerPublicKeyHex: process.env.EXPO_PUBLIC_READER_PUBLIC_KEY || '',

    nonceBytes: 16,
    connectTimeoutMs: 15000,
    responseTimeoutMs: 8000,
    mtu: 247,
    /** Refuse payloads larger than this to stay within the negotiated MTU. */
    maxPayloadBytes: 240,

    /** Signal-quality policy (RSSI in dBm, always negative). */
    rssiWeakDbm: -80,
    rssiBlockDbm: -90,

    /** Brute-force policy. */
    maxFailedAttempts: 3,
    lockoutMs: 30000,
  },
  simulation: {
    // Simulation stays available as a fallback and is forced in Expo Go/web.
    enabled: true,
    readerId: 'reader_01_sim',
    authDelayMs: 800,
    scanDelayMs: 1000,
    rssiDbm: -48,
    /**
     * Fixed seed for the in-app virtual reader. DEMO ONLY: anyone with this
     * repo can sign as the simulated reader, which is why it is only used
     * when simulation mode is on.
     */
    readerSeedHex: '355055bd96d96a58ceb38b2befca9ed01eb4888e6cb8c4ad0d1977200805ca95',
  },
};

/**
 * Event bus + API on the laptop. The phone can NOT use "localhost" (that is the
 * phone itself). Leave these empty to use the laptop's Wi-Fi IP that Expo already
 * knows (the address in the QR code), or set them in mobile/.env, e.g.
 *   EXPO_PUBLIC_MQTT_URL=ws://192.168.1.23:9001
 *   EXPO_PUBLIC_API_URL=http://192.168.1.23:8000/api/v1
 * The broker address can also be changed on the login screen.
 */
export const NETWORK = {
  mqttUrl: process.env.EXPO_PUBLIC_MQTT_URL || '',
  apiUrl: process.env.EXPO_PUBLIC_API_URL || '',
  mqttPort: 9001,
  apiPort: 8000,
  publishTimeoutMs: 5000,
};

/** Doors with a badge reader. Same ids as the backend (db/init.sql, table zones). */
export const ZONES: Zone[] = [
  { id: 'office_a', name: 'Office A', readerId: 'reader_01' },
  { id: 'server_room', name: 'Server Room', readerId: 'reader_02' },
  { id: 'office_b', name: 'Office B', readerId: 'reader_03' },
  { id: 'lab', name: 'Lab', readerId: 'reader_04' },
];

/**
 * Demo users: same ids and names as docs/users.json and the backend (u-<name>).
 * Buttons show `name`; events send `id`. `zone` is the door pre-selected for the user.
 */
export const SIMULATED_USERS: SimulatedUser[] = [
  { id: 'u-alice', name: 'Alice', role: 'employee', zone: 'office_a' },
  { id: 'u-andrei', name: 'Andrei', role: 'sysadmin', zone: 'server_room' },
  { id: 'u-bogdan', name: 'Bogdan', role: 'employee', zone: 'office_a' },
  { id: 'u-carmen', name: 'Carmen', role: 'executive', zone: 'office_b' },
  { id: 'u-dan', name: 'Dan', role: 'employee', zone: 'office_a' },
  { id: 'u-elena', name: 'Elena', role: 'finance', zone: 'office_b' },
  { id: 'u-florin', name: 'Florin', role: 'employee', zone: 'office_a' },
  { id: 'u-gabriela', name: 'Gabriela', role: 'employee', zone: 'office_b' },
  { id: 'u-horia', name: 'Horia', role: 'employee', zone: 'office_a' },
  { id: 'u-ioana', name: 'Ioana', role: 'employee', zone: 'office_b' },
  { id: 'u-kira', name: 'Kira', role: 'engineer', zone: 'lab' },
  { id: 'u-liviu', name: 'Liviu', role: 'employee', zone: 'office_a' },
  { id: 'u-mara', name: 'Mara', role: 'employee', zone: 'office_b' },
  { id: 'u-nicu', name: 'Nicu', role: 'employee', zone: 'office_a' },
  { id: 'u-oana', name: 'Oana', role: 'employee', zone: 'office_b' },
  { id: 'u-paul', name: 'Paul', role: 'employee', zone: 'office_a' },
  { id: 'u-raluca', name: 'Raluca', role: 'employee', zone: 'office_b' },
  { id: 'u-sorin', name: 'Sorin', role: 'employee', zone: 'office_a' },
  { id: 'u-tudor', name: 'Tudor', role: 'employee', zone: 'office_b' },
  { id: 'u-vlad', name: 'Vlad', role: 'engineer', zone: 'lab' },
];
