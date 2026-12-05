/**
 * BLE transport + authentication orchestration for the physical layer.
 *
 * Role: the phone is the BLE central. It scans for the reader's GATT service
 * (the laptop is the peripheral), connects, and runs the Ed25519
 * challenge-response protocol implemented in bleAuth.ts.
 *
 * Simulation mode runs the same protocol against an in-app virtual reader,
 * so the demo exercises real signature verification without radio hardware.
 * It is forced in Expo Go and on web, where native BLE cannot load.
 */

import { Platform } from 'react-native';
import Constants, { ExecutionEnvironment } from 'expo-constants';
import type { BleManager, Device, Subscription } from 'react-native-ble-plx';
import { CONFIG } from '../config';
import { BleConnectionState, BleDevice, BleThreat } from '../types';
import { BleAuthGuard, ResponseVerdict } from './bleAuth';
import { BlePermissionResult, requestBlePermissions } from './blePermissions';
import {
  asciiToBase64,
  base64ToAscii,
  checkOrEnrollPin,
  keyPairFromSeedHex,
  signMessage,
  verifySignature,
} from './crypto';

export interface AuthResult {
  success: boolean;
  reason?: string;
  readerId?: string;
  counter?: number;
  phonePublicKeyHex?: string;
  threats: BleThreat[];
  pinEnrolled?: boolean;
}

type ScanCallback = (device: BleDevice) => void;
type StateChange = (state: BleConnectionState) => void;

let bleManager: BleManager | null = null;

/**
 * Lazy require: Expo Go does not contain the native BLE module, so a static
 * import of react-native-ble-plx would crash the app there at startup.
 */
function getBleManager(): BleManager {
  if (bleManager) return bleManager;
  const { BleManager: BleManagerClass } = require('react-native-ble-plx');
  const created = new BleManagerClass() as BleManager;
  bleManager = created;
  return created;
}

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

class BluetoothService {
  private simulationMode: boolean;
  private connectedDevice: BleDevice | null = null;
  private connectedHandle: Device | null = null;
  private disconnectedSubscription: Subscription | null = null;
  private scanCallback: ScanCallback | null = null;
  private scanTimer: ReturnType<typeof setTimeout> | null = null;
  private stateHandlers: StateChange[] = [];
  private state: BleConnectionState = 'idle';
  private guard: BleAuthGuard;
  private authInFlight = false;
  private simulatedCounter = 0;
  private negotiatedMtu: number | null = null;

  constructor() {
    this.simulationMode = CONFIG.simulation.enabled || !this.isRealBleAvailable();
    this.guard = new BleAuthGuard(this.trustedReaders());
  }

  /** True only where the react-native-ble-plx native module can load. */
  isRealBleAvailable(): boolean {
    return (
      Platform.OS !== 'web' &&
      Constants.executionEnvironment !== ExecutionEnvironment.StoreClient
    );
  }

  /** Label for the UI, e.g. "Expo Go" or "Development build". */
  getEnvironmentLabel(): string {
    if (Platform.OS === 'web') return 'Web';
    return this.isRealBleAvailable() ? 'Development build' : 'Expo Go';
  }

  isSimulationMode(): boolean {
    return this.simulationMode;
  }

  /**
   * Switch between simulation and real BLE.
   * Returns false (and stays in simulation) when real BLE is unavailable.
   */
  setSimulationMode(enabled: boolean): boolean {
    if (!enabled && !this.isRealBleAvailable()) {
      this.simulationMode = true;
      return false;
    }
    this.simulationMode = enabled;
    // Trust anchors differ between the virtual and the real reader.
    this.guard = new BleAuthGuard(this.trustedReaders());
    return true;
  }

  getState(): BleConnectionState {
    return this.state;
  }

  getConnectedDevice(): BleDevice | null {
    return this.connectedDevice;
  }

  /** Subscribe to BLE state changes. Returns an unsubscribe function. */
  onStateChange(handler: StateChange): () => void {
    this.stateHandlers.push(handler);
    return () => {
      this.stateHandlers = this.stateHandlers.filter((h) => h !== handler);
    };
  }

  private emitState(state: BleConnectionState): void {
    this.state = state;
    this.stateHandlers.forEach((handler) => handler(state));
  }

  private trustedReaders(): Map<string, string> {
    if (this.simulationMode || !this.isRealBleAvailable()) {
      const simulatedKey = keyPairFromSeedHex(CONFIG.simulation.readerSeedHex).publicKeyHex;
      return new Map([[CONFIG.simulation.readerId, simulatedKey]]);
    }
    const pinnedKey = CONFIG.ble.readerPublicKeyHex.trim().toLowerCase();
    return pinnedKey ? new Map([[CONFIG.ble.demoReaderId, pinnedKey]]) : new Map();
  }

  async requestPermissions(): Promise<BlePermissionResult> {
    if (this.simulationMode) return { granted: true, denied: [] };
    return requestBlePermissions();
  }

  async startScan(onDevice: ScanCallback): Promise<void> {
    this.clearScan();
    this.scanCallback = onDevice;
    this.emitState('scanning');

    if (this.simulationMode) {
      this.scanTimer = setTimeout(() => {
        this.scanCallback?.({
          id: CONFIG.simulation.readerId,
          name: 'MaxTotalSec Reader (simulated)',
          rssi: CONFIG.simulation.rssiDbm,
        });
      }, CONFIG.simulation.scanDelayMs);
      return;
    }

    const manager = getBleManager();
    const bluetoothState = await manager.state();
    if (bluetoothState !== 'PoweredOn') {
      this.emitState('failed');
      throw new Error('Bluetooth is off or unavailable on this phone');
    }

    manager.startDeviceScan(
      [CONFIG.ble.serviceUuid],
      { allowDuplicates: false },
      (error, device) => {
        if (error) {
          this.emitState('failed');
          return;
        }
        if (!device) return;

        // The advertised service UUID is the filter. The name is cosmetic and
        // is never used as identity.
        const advertised = device.serviceUUIDs ?? [];
        if (advertised.length > 0) {
          const matches = advertised.some(
            (uuid) => uuid.toLowerCase() === CONFIG.ble.serviceUuid.toLowerCase()
          );
          if (!matches) return;
        }

        this.scanCallback?.({
          id: device.id,
          name: device.localName || device.name || 'Unnamed BLE device',
          rssi: device.rssi ?? -127,
        });
      }
    );
  }

  stopScan(): void {
    this.clearScan();
    if (!this.connectedDevice && !this.authInFlight) {
      this.emitState('idle');
    }
  }

  private clearScan(): void {
    if (this.scanTimer) {
      clearTimeout(this.scanTimer);
      this.scanTimer = null;
    }
    if (!this.simulationMode && bleManager) {
      bleManager.stopDeviceScan();
    }
    this.scanCallback = null;
  }

  async connect(deviceId: string): Promise<boolean> {
    // Already connected (e.g. retrying after a failed authentication).
    if (this.connectedHandle && this.connectedDevice?.id === deviceId) {
      this.emitState('connected');
      return true;
    }

    this.clearScan();
    this.emitState('connecting');

    if (this.simulationMode) {
      await delay(400);
      this.connectedDevice = {
        id: CONFIG.simulation.readerId,
        name: 'MaxTotalSec Reader (simulated)',
        rssi: CONFIG.simulation.rssiDbm,
      };
      this.emitState('connected');
      return true;
    }

    try {
      const manager = getBleManager();
      const device = await manager.connectToDevice(deviceId, {
        timeout: CONFIG.ble.connectTimeoutMs,
      });
      await device.discoverAllServicesAndCharacteristics();

      if (Platform.OS === 'android') {
        try {
          const updated = await device.requestMTU(CONFIG.ble.mtu);
          this.negotiatedMtu = updated.mtu;
        } catch {
          // Best effort; payload size is checked against the current MTU.
          this.negotiatedMtu = device.mtu ?? null;
        }
      } else {
        this.negotiatedMtu = device.mtu ?? null;
      }

      this.connectedHandle = device;
      this.connectedDevice = {
        id: device.id,
        name: device.localName || device.name || 'BLE reader',
        rssi: device.rssi ?? -127,
      };
      this.disconnectedSubscription = device.onDisconnected(() => {
        this.connectedHandle = null;
        this.connectedDevice = null;
        this.emitState('disconnected');
      });
      this.emitState('connected');
      return true;
    } catch {
      this.emitState('failed');
      await this.cleanupConnection();
      return false;
    }
  }

  async disconnect(): Promise<void> {
    await this.cleanupConnection();
    this.emitState('idle');
  }

  private async cleanupConnection(): Promise<void> {
    this.clearScan();
    this.disconnectedSubscription?.remove();
    this.disconnectedSubscription = null;
    if (this.connectedHandle) {
      try {
        await this.connectedHandle.cancelConnection();
      } catch {
        // Already disconnected.
      }
    }
    this.connectedHandle = null;
    this.connectedDevice = null;
    this.negotiatedMtu = null;
  }

  /**
   * Full badge authentication: local PIN check, fresh challenge, reader
   * identity proof, anti-replay checks and phone proof back to the reader.
   */
  async authenticate(userId: string, pin: string): Promise<AuthResult> {
    return this.runAuthentication(userId, pin);
  }

  private async runAuthentication(userId: string, pin: string): Promise<AuthResult> {
    const threats: BleThreat[] = [];

    if (!this.connectedDevice) {
      return { success: false, reason: 'No BLE reader connected', threats };
    }
    if (this.authInFlight) {
      return { success: false, reason: 'Authentication already in progress', threats };
    }
    if (!this.simulationMode && !this.guard.hasTrustedReaders()) {
      return {
        success: false,
        reason: 'Pinned reader key missing. Set EXPO_PUBLIC_READER_PUBLIC_KEY.',
        threats,
      };
    }

    const readerHint = this.connectedDevice.id;
    const rssi = this.connectedDevice.rssi;
    this.authInFlight = true;
    this.emitState('authenticating');

    try {
      // 1. Signal quality (reported, and hard-blocks at the lower threshold).
      const signalThreat = this.guard.checkSignal(readerHint, rssi);
      if (signalThreat) threats.push(signalThreat);
      if (this.guard.isSignalBlocked(rssi)) {
        this.emitState('connected');
        return {
          success: false,
          reason: `BLE signal too weak (${rssi} dBm)`,
          threats,
        };
      }

      // 2. Lockout after repeated failures.
      const lockout = this.guard.getLockout(readerHint);
      if (lockout.locked) {
        this.emitState('connected');
        return {
          success: false,
          reason: `Too many failures. Try again in ${Math.ceil(lockout.remainingMs / 1000)}s`,
          threats,
        };
      }

      // 3. PIN is verified on the phone only; it never goes over BLE.
      const pinResult = await checkOrEnrollPin(userId, pin);
      if (!pinResult.ok) {
        threats.push(...this.guard.recordFailure(readerHint));
        this.emitState('failed');
        return { success: false, reason: pinResult.reason, threats };
      }

      // 4. Fresh one-time challenge.
      const attempt = await this.guard.beginAttempt(readerHint);
      const challenge = this.guard.buildChallenge(attempt);

      // 5. Exchange: real GATT round-trip, or the virtual reader in simulation.
      const response = this.simulationMode
        ? await this.simulatedReaderResponse(challenge)
        : await this.bleExchange(
            CONFIG.ble.challengeCharacteristicUuid,
            challenge,
            CONFIG.ble.responseCharacteristicUuid
          );

      // 6. Verify freshness, pinned identity, signature and counter.
      const verdict = await this.guard.evaluateResponse(attempt, response);
      threats.push(...verdict.threats);
      if (!verdict.ok) {
        threats.push(...this.guard.recordFailure(verdict.readerId ?? readerHint));
        this.emitState('failed');
        return {
          success: false,
          reason: verdict.reason,
          readerId: verdict.readerId,
          counter: verdict.counter,
          phonePublicKeyHex: attempt.phonePublicKeyHex,
          threats,
        };
      }

      // 7. Prove possession of the phone key back to the reader.
      const proof = this.guard.buildVerify(attempt, verdict);
      if (this.simulationMode) {
        await this.simulatedReaderVerify(proof, verdict);
      } else {
        await this.bleWrite(CONFIG.ble.verifyCharacteristicUuid, proof);
      }

      this.guard.recordSuccess(verdict.readerId!);
      if (this.connectedDevice) {
        this.connectedDevice = { ...this.connectedDevice, readerId: verdict.readerId };
      }
      this.emitState('connected');

      return {
        success: true,
        readerId: verdict.readerId,
        counter: verdict.counter,
        phonePublicKeyHex: attempt.phonePublicKeyHex,
        threats,
        pinEnrolled: pinResult.enrolled,
      };
    } catch (error) {
      threats.push(...this.guard.recordFailure(readerHint));
      this.emitState('failed');
      return {
        success: false,
        reason: error instanceof Error ? error.message : String(error),
        threats,
      };
    } finally {
      this.authInFlight = false;
    }
  }

  // -------------------------------------------------------------------------
  // Real BLE transport
  // -------------------------------------------------------------------------

  private assertPayloadFits(payload: string): void {
    // ATT notification payload = MTU - 3 bytes.
    const mtuLimit = this.negotiatedMtu
      ? Math.min(CONFIG.ble.maxPayloadBytes, this.negotiatedMtu - 3)
      : CONFIG.ble.maxPayloadBytes;
    if (payload.length > mtuLimit) {
      throw new Error(
        `Auth payload too large for the negotiated MTU (${payload.length} > ${mtuLimit} bytes)`
      );
    }
  }

  private async bleWrite(characteristicUuid: string, payload: string): Promise<void> {
    const device = this.connectedHandle;
    if (!device) throw new Error('No BLE reader connected');
    this.assertPayloadFits(payload);
    await device.writeCharacteristicWithResponseForService(
      CONFIG.ble.serviceUuid,
      characteristicUuid,
      asciiToBase64(payload)
    );
  }

  /** Write a challenge and wait for the matching notification response. */
  private bleExchange(
    writeCharacteristicUuid: string,
    payload: string,
    notifyCharacteristicUuid: string
  ): Promise<string> {
    const device = this.connectedHandle;
    if (!device) return Promise.reject(new Error('No BLE reader connected'));
    this.assertPayloadFits(payload);

    return new Promise<string>((resolve, reject) => {
      let settled = false;
      let subscription: Subscription | null = null;

      const finish = (error: Error | null, value?: string) => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        subscription?.remove();
        if (error) reject(error);
        else resolve(value ?? '');
      };

      const timer = setTimeout(
        () => finish(new Error('Timed out waiting for the reader response')),
        CONFIG.ble.responseTimeoutMs
      );

      subscription = device.monitorCharacteristicForService(
        CONFIG.ble.serviceUuid,
        notifyCharacteristicUuid,
        (error, characteristic) => {
          if (error) {
            finish(error);
            return;
          }
          if (!characteristic?.value) return;
          const text = base64ToAscii(characteristic.value);
          if (!text.startsWith('M1|R|')) return; // Ignore unrelated notifications.
          finish(null, text);
        }
      );

      device
        .writeCharacteristicWithResponseForService(
          CONFIG.ble.serviceUuid,
          writeCharacteristicUuid,
          asciiToBase64(payload)
        )
        .catch((error: Error) => finish(error));
    });
  }

  // -------------------------------------------------------------------------
  // Simulated reader (uses the same protocol and crypto as the real one)
  // -------------------------------------------------------------------------

  private nextSimulatedCounter(): number {
    this.simulatedCounter = Math.max(Date.now(), this.simulatedCounter + 1);
    return this.simulatedCounter;
  }

  private async simulatedReaderResponse(challenge: string): Promise<string> {
    await delay(CONFIG.simulation.authDelayMs);
    const parts = challenge.split('|');
    if (parts.length !== 5 || parts[0] !== 'M1' || parts[1] !== 'C') {
      throw new Error('Malformed simulated challenge');
    }
    const nonceHex = parts[3];
    const phonePublicKeyHex = parts[4];
    const counter = this.nextSimulatedCounter();
    const transcript = `M1|R|${CONFIG.simulation.readerId}|${nonceHex}|${counter}|${phonePublicKeyHex}`;
    const signature = signMessage(
      transcript,
      keyPairFromSeedHex(CONFIG.simulation.readerSeedHex).secretKeyHex
    );
    return `M1|R|${CONFIG.simulation.readerId}|${nonceHex}|${counter}|${signature}`;
  }

  private async simulatedReaderVerify(
    proof: string,
    verdict: ResponseVerdict
  ): Promise<void> {
    await delay(100);
    const parts = proof.split('|');
    if (parts.length !== 6 || parts[0] !== 'M1' || parts[1] !== 'V') {
      throw new Error('Malformed phone proof');
    }
    const [, , readerId, nonceHex, counter, signatureHex] = parts;
    const transcript = `M1|V|${readerId}|${nonceHex}|${counter}|${verdict.readerPublicKeyHex}`;
    if (!verifySignature(transcript, signatureHex, verdict.phonePublicKeyHex ?? '')) {
      throw new Error('Simulated reader rejected the phone proof');
    }
  }
}

export const bluetoothService = new BluetoothService();
