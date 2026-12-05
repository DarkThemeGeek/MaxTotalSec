/**
 * Auth screen: pick a demo user, enter a PIN, then authenticate over
 * Bluetooth (BLE challenge-response). Threat signals are shown locally and
 * passed to the physical layer screen; nothing is published to a bus.
 */

import { useState, useCallback, useEffect } from 'react';
import {
  StyleSheet,
  View,
  Text,
  TextInput,
  TouchableOpacity,
  ActivityIndicator,
  Alert,
  ScrollView,
  Platform,
} from 'react-native';
import { SIMULATED_USERS } from '../config';
import { bluetoothService } from '../services/bluetoothService';
import { fingerprint } from '../services/crypto';
import { StatusBadge } from '../components/StatusBadge';
import { UserPicker } from '../components/UserPicker';
import { BleConnectionState, BleDevice, BleThreat, SimulatedUser } from '../types';

const SCAN_TIMEOUT_MS = 8000;

/** Scan until our reader is found (the service filters by GATT service UUID). */
function findDemoDevice(): Promise<BleDevice | null> {
  return new Promise((resolve, reject) => {
    let settled = false;
    let timer: ReturnType<typeof setTimeout> | null = null;

    const finish = (device: BleDevice | null, error?: Error) => {
      if (settled) return;
      settled = true;
      if (timer) clearTimeout(timer);
      bluetoothService.stopScan();
      if (error) reject(error);
      else resolve(device);
    };

    timer = setTimeout(() => finish(null), SCAN_TIMEOUT_MS);
    bluetoothService
      .startScan((device) => finish(device))
      .catch((error: Error) => finish(null, error));
  });
}

export default function AuthScreen({ navigation }: any) {
  const [selectedUser, setSelectedUser] = useState<SimulatedUser | null>(SIMULATED_USERS[0]);
  const [pin, setPin] = useState('');
  const [loading, setLoading] = useState(false);
  const [simulationOn, setSimulationOn] = useState(bluetoothService.isSimulationMode());
  const [bleState, setBleState] = useState<BleConnectionState>(bluetoothService.getState());
  const [foundDevice, setFoundDevice] = useState<BleDevice | null>(null);
  const [connectedReader, setConnectedReader] = useState<string | null>(null);
  const [threats, setThreats] = useState<BleThreat[]>([]);
  const [badgeKey, setBadgeKey] = useState<string | null>(null);
  const [lastMessage, setLastMessage] = useState<string | null>(null);

  useEffect(() => {
    const unsubscribe = bluetoothService.onStateChange(setBleState);
    return unsubscribe;
  }, []);

  const handleAuth = useCallback(async () => {
    if (!selectedUser) {
      Alert.alert('Select a user', 'Please choose a user before authenticating.');
      return;
    }
    if (!/^\d{4,8}$/.test(pin)) {
      Alert.alert('PIN too short', 'Enter a 4-8 digit PIN.');
      return;
    }

    setLoading(true);
    setThreats([]);
    setLastMessage(null);

    try {
      // 1. Bluetooth permissions (no-op in simulation).
      const permission = await bluetoothService.requestPermissions();
      if (!permission.granted) {
        Alert.alert(
          'Bluetooth permission denied',
          `Missing: ${permission.denied.join(', ')}`
        );
        return;
      }

      // 2. Scan for our reader. Its advertised name is never trusted.
      const device = foundDevice ?? (await findDemoDevice());
      if (!device) throw new Error('No MaxTotalSec BLE reader found');
      setFoundDevice(device);

      // 3. Connect.
      const connected = await bluetoothService.connect(device.id);
      if (!connected) throw new Error('Could not connect to the BLE reader');

      // 4. Challenge-response authentication + threat detection.
      const result = await bluetoothService.authenticate(selectedUser.id, pin);
      setThreats(result.threats);
      setBadgeKey(result.phonePublicKeyHex ?? null);

      if (!result.success) {
        setLastMessage(result.reason ?? 'Authentication rejected');
        Alert.alert(
          'Bluetooth auth failed',
          result.reason || 'Authentication rejected by reader.'
        );
        return;
      }

      setConnectedReader(result.readerId ?? null);
      if (result.pinEnrolled) {
        Alert.alert('PIN enrolled', 'This PIN is now bound to your badge on this phone.');
      }
      navigation.replace('PhysicalLayer', {
        user: selectedUser,
        threats: result.threats,
        readerId: result.readerId,
        rssiDbm: foundDevice?.rssi ?? bluetoothService.getConnectedDevice()?.rssi,
      });
    } catch (error: any) {
      setLastMessage(error.message);
      Alert.alert('Bluetooth error', error.message || 'Unknown Bluetooth error');
    } finally {
      setLoading(false);
    }
  }, [selectedUser, pin, foundDevice, navigation]);

  const toggleSimulation = () => {
    const next = !simulationOn;
    const applied = bluetoothService.setSimulationMode(next);
    if (!applied) {
      Alert.alert(
        'Real BLE unavailable',
        `${bluetoothService.getEnvironmentLabel()} cannot access Bluetooth hardware. Build a development client to test the radio.`
      );
      return;
    }
    setSimulationOn(next);
    setFoundDevice(null);
    Alert.alert(
      next ? 'Simulation mode ON' : 'Real BLE mode',
      next
        ? 'Using the in-app virtual reader. No hardware required.'
        : 'Scanning for a real BLE reader. Make sure the reader is advertising.'
    );
  };

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <View style={styles.card}>
        <Text style={styles.title}>MaxTotalSec</Text>
        <Text style={styles.subtitle}>Physical Layer &mdash; Bluetooth Auth</Text>

        <View style={styles.section}>
          <Text style={styles.label}>User badge</Text>
          <UserPicker
            value={selectedUser?.id ?? ''}
            users={SIMULATED_USERS}
            onChange={(id) => setSelectedUser(SIMULATED_USERS.find((u) => u.id === id) ?? null)}
          />
        </View>

        <View style={styles.section}>
          <Text style={styles.label}>PIN</Text>
          <TextInput
            style={styles.input}
            value={pin}
            onChangeText={setPin}
            keyboardType="numeric"
            secureTextEntry
            maxLength={8}
            placeholder="1234"
            placeholderTextColor="#9ca3af"
          />
        </View>

        <View style={styles.bleRow}>
          <StatusBadge label="BLE" state={bleState} />
          <TouchableOpacity style={styles.toggleButton} onPress={toggleSimulation}>
            <Text style={styles.toggleText}>
              {simulationOn ? 'Simulation ON' : 'Real BLE'}
            </Text>
          </TouchableOpacity>
        </View>

        <Text style={styles.environment}>
          Environment: {bluetoothService.getEnvironmentLabel()} ·{' '}
          {simulationOn ? 'virtual reader' : 'radio'}
        </Text>

        {foundDevice && (
          <View style={styles.deviceBox}>
            <Text style={styles.deviceTitle}>{foundDevice.name}</Text>
            <Text style={styles.deviceMeta}>
              {foundDevice.rssi} dBm · identity is only trusted after challenge-response
            </Text>
          </View>
        )}

        {connectedReader && (
          <Text style={styles.successLine}>Authenticated reader: {connectedReader}</Text>
        )}

        {badgeKey && <Text style={styles.deviceMeta}>Badge key: {fingerprint(badgeKey)}</Text>}

        {lastMessage && <Text style={styles.failureLine}>{lastMessage}</Text>}

        {threats.length > 0 && (
          <View style={styles.threatBox}>
            <Text style={styles.threatTitle}>Security signals</Text>
            {threats.map((threat, index) => (
              <Text key={`${threat.type}-${index}`} style={styles.threatLine}>
                [{threat.severity.toUpperCase()}] {threat.type.replace(/_/g, ' ')}
                {threat.details?.reason ? ` - ${threat.details.reason}` : ''}
              </Text>
            ))}
          </View>
        )}

        <TouchableOpacity
          style={[styles.button, loading && styles.buttonDisabled]}
          onPress={handleAuth}
          disabled={loading}
        >
          {loading ? (
            <ActivityIndicator size="small" color="#fff" />
          ) : (
            <Text style={styles.buttonText}>Authenticate via Bluetooth</Text>
          )}
        </TouchableOpacity>

        <Text style={styles.hint}>
          {Platform.OS === 'web'
            ? 'Web preview: Bluetooth is simulated.'
            : simulationOn
              ? 'Simulation: the virtual reader runs the same Ed25519 challenge-response as the real one.'
              : 'Tap to scan for the MaxTotalSec reader, verify its pinned key, and prove your badge key.'}
        </Text>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f8fafc' },
  content: { padding: 20, alignItems: 'center', minHeight: '100%' },
  card: {
    width: '100%',
    maxWidth: 420,
    backgroundColor: '#ffffff',
    borderRadius: 16,
    padding: 24,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.08,
    shadowRadius: 12,
    elevation: 4,
  },
  title: { fontSize: 26, fontWeight: '800', color: '#0f172a', textAlign: 'center', marginBottom: 4 },
  subtitle: { fontSize: 14, color: '#64748b', textAlign: 'center', marginBottom: 24 },
  section: { width: '100%', marginBottom: 16 },
  label: { fontSize: 13, fontWeight: '600', color: '#334155', marginBottom: 6, marginLeft: 2 },
  input: {
    width: '100%',
    height: 52,
    borderWidth: 1,
    borderColor: '#cbd5e1',
    borderRadius: 10,
    paddingHorizontal: 14,
    fontSize: 16,
    color: '#0f172a',
    backgroundColor: '#f8fafc',
  },
  bleRow: { width: '100%', flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 },
  toggleButton: {
    backgroundColor: '#e2e8f0',
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 8,
  },
  toggleText: { fontSize: 12, fontWeight: '700', color: '#475569' },
  button: {
    width: '100%',
    height: 52,
    backgroundColor: '#2563eb',
    borderRadius: 10,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 14,
  },
  buttonDisabled: { opacity: 0.55 },
  buttonText: { fontSize: 16, fontWeight: '700', color: '#ffffff' },
  hint: { fontSize: 12, color: '#94a3b8', textAlign: 'center' },
  environment: { fontSize: 11, color: '#64748b', marginBottom: 12, textAlign: 'center' },
  deviceBox: {
    backgroundColor: '#f1f5f9',
    borderRadius: 8,
    padding: 10,
    marginBottom: 10,
  },
  deviceTitle: { fontSize: 13, fontWeight: '700', color: '#0f172a' },
  deviceMeta: { fontSize: 11, color: '#64748b', marginTop: 2 },
  successLine: { fontSize: 12, fontWeight: '700', color: '#059669', marginBottom: 6 },
  failureLine: { fontSize: 12, fontWeight: '600', color: '#dc2626', marginBottom: 8 },
  threatBox: {
    backgroundColor: '#fef2f2',
    borderRadius: 8,
    padding: 10,
    marginBottom: 12,
    borderLeftWidth: 3,
    borderLeftColor: '#dc2626',
  },
  threatTitle: { fontSize: 12, fontWeight: '800', color: '#991b1b', marginBottom: 4 },
  threatLine: { fontSize: 11, color: '#7f1d1d', marginTop: 2 },
});
