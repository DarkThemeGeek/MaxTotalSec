/**
 * Bluetooth service for the physical layer.
 *
 * Two modes:
 *   * Simulation mode (default): works without any BLE hardware so the demo
 *     runs end-to-end on day 2. Emits realistic BLE reader discovery and a
 *     challenge-response auth handshake.
 *   * Real BLE mode: set simulation.enabled = false in src/config.ts and wire
 *     expo-bluetooth (or react-native-ble-plx via a dev client) into the
 *     methods below.
 */

import { BleDevice, SimulatedUser } from '../types';
import { CONFIG } from '../config';

type ScanCallback = (device: BleDevice) => void;
type StateChange = (state: 'scanning' | 'connected' | 'idle' | 'error') => void;

class BluetoothService {
  private simulationMode = CONFIG.simulation.enabled;
  private connectedDevice: BleDevice | null = null;
  private scanCallback: ScanCallback | null = null;
  private stateHandlers: StateChange[] = [];
  private scanInterval: NodeJS.Timeout | null = null;

  setSimulationMode(enabled: boolean) {
    this.simulationMode = enabled;
  }

  isSimulationMode(): boolean {
    return this.simulationMode;
  }

  onStateChange(handler: StateChange) {
    this.stateHandlers.push(handler);
  }

  private emitState(state: StateChange extends (s: infer S) => void ? S : never) {
    this.stateHandlers.forEach((h) => h(state as StateChange));
  }

  async requestPermissions(): Promise<boolean> {
    if (this.simulationMode) return true;
    // Real: await expoBluetooth.requestPermissionsAsync() etc.
    return true;
  }

  async startScan(onDevice: ScanCallback): Promise<void> {
    this.scanCallback = onDevice;
    this.emitState('scanning');

    if (this.simulationMode) {
      // Simulate discovering badge readers around the building.
      const readers: BleDevice[] = [
        { id: 'reader_01', name: 'Main Entrance Reader', rssi: -45 },
        { id: 'reader_02', name: 'Server Room Reader', rssi: -72 },
        { id: 'reader_03', name: 'Executive Wing Reader', rssi: -55 },
      ];
      let i = 0;
      this.scanInterval = setInterval(() => {
        const dev = readers[i % readers.length];
        i += 1;
        this.scanCallback?.(dev);
      }, CONFIG.simulation.scanDelayMs);
      // Stop after one full cycle.
      setTimeout(() => this.stopScan(), CONFIG.simulation.scanDelayMs * readers.length + 500);
      return;
    }

    // Real BLE scan hook:
    // const subscription = expoBluetooth.scan(...);
  }

  stopScan() {
    if (this.scanInterval) {
      clearInterval(this.scanInterval);
      this.scanInterval = null;
    }
    this.scanCallback = null;
    this.emitState('idle');
  }

  async connect(deviceId: string): Promise<boolean> {
    if (this.simulationMode) {
      await new Promise((r) => setTimeout(r, 400));
      this.connectedDevice = { id: deviceId, name: 'Simulated Reader', rssi: -40 };
      this.emitState('connected');
      return true;
    }
    // Real BLE connect hook here.
    return false;
  }

  /**
   * Perform Bluetooth authentication: BLE challenge-response handshake with
   * the badge reader, gated by a user PIN.
   */
  async authenticate(userId: string, pin: string): Promise<{
    success: boolean;
    reason?: string;
  }> {
    if (!this.connectedDevice && !this.simulationMode) {
      return { success: false, reason: 'No BLE reader connected' };
    }

    if (this.simulationMode) {
      // Simulate: send challenge over BLE, reader signs it, phone verifies.
      await new Promise((r) => setTimeout(r, CONFIG.simulation.authDelayMs));
      const success = pin.length >= 4; // simple demo gate
      return {
        success,
        reason: success ? undefined : 'PIN too short (demo requires 4+ digits)',
      };
    }

    // Real BLE handshake:
    // 1. Generate random challenge
    // 2. write challenge to CONFIG.ble.characteristicUuid
    // 3. read signed response
    // 4. verify signature against reader's public key
    return { success: false, reason: 'Real BLE not wired yet' };
  }

  disconnect() {
    this.stopScan();
    this.connectedDevice = null;
    this.emitState('idle');
  }

  getConnectedDevice(): BleDevice | null {
    return this.connectedDevice;
  }
}

export const bluetoothService = new BluetoothService();
