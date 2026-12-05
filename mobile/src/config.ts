/**
 * Configuration for the physical-layer mobile app.
 * Bluetooth-only: no event bus, no broker, no network topics.
 */

import type { SimulatedUser } from './types';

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
