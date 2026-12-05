/**
 * Auth screen: pick a demo user and the door (zone), enter a PIN, then
 * authenticate over Bluetooth (BLE challenge-response). Every badge tap, OK or
 * not, is published to the event bus on secsys/physical/{zone}/{reader}, where
 * the backend stores it and the AI scores it.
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
import { NETWORK, SIMULATED_USERS, ZONES } from '../config';
import { bluetoothService, AuthResult } from '../services/bluetoothService';
import { fingerprint } from '../services/crypto';
import { publishBadgeTap } from '../services/badgeEvents';
import { defaultMqttUrl } from '../services/network';
import { StatusBadge } from '../components/StatusBadge';
import { UserPicker } from '../components/UserPicker';
import { BleConnectionState, BleDevice, BleThreat, SimulatedUser, Zone } from '../types';

const SCAN_TIMEOUT_MS = 8000;

/** Threats that mean "the reader/badge could not prove its identity" -> signature_valid: false. */
const SIGNATURE_THREATS = ['unknown_device', 'replay_detected'];

function zoneOf(user: SimulatedUser | null): Zone {
  return ZONES.find((z) => z.id === user?.zone) ?? ZONES[0];
}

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
  const [zone, setZone] = useState<Zone>(zoneOf(SIMULATED_USERS[0]));
  const [brokerUrl, setBrokerUrl] = useState(defaultMqttUrl());
  const [publishStatus, setPublishStatus] = useState<string | null>(null);

  /** Send the badge tap to the event bus. Never blocks login if the broker is down. */
  const sendBadgeTap = useCallback(
    async (user: SimulatedUser, result: AuthResult): Promise<string> => {
      const signatureValid =
        result.success || !result.threats.some((t) => SIGNATURE_THREATS.includes(t.type));
      try {
        const topic = await publishBadgeTap(
          brokerUrl.trim(),
          { user, zone, success: result.success, signatureValid,
            bleReaderId: result.readerId, reason: result.success ? undefined : result.reason },
          NETWORK.publishTimeoutMs
        );
        const text = `Badge tap sent to ${topic}`;
        setPublishStatus(text);
        return text;
      } catch (error: any) {
        const text = `Badge tap NOT sent: ${error.message}`;
        setPublishStatus(text);
        return text;
      }
    },
    [brokerUrl, zone]
  );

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
    setPublishStatus(null);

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

      // 5. Report the tap (success or failure) to the control room.
      const published = await sendBadgeTap(selectedUser, result);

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
        zone,
        published,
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
  }, [selectedUser, pin, foundDevice, navigation, zone, sendBadgeTap]);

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
        <Text style={styles.subtitle}>{'Physical Layer — Bluetooth Auth'}</Text>

        <View style={styles.section}>
          <Text style={styles.label}>User badge</Text>
          <UserPicker
            value={selectedUser?.id ?? ''}
            users={SIMULATED_USERS}
            onChange={(id) => {
              const user = SIMULATED_USERS.find((u) => u.id === id) ?? null;
              setSelectedUser(user);
              setZone(zoneOf(user)); // pre-select the user's usual door
            }}
          />
        </View>

        <View style={styles.section}>
          <Text style={styles.label}>Door (zone · reader)</Text>
          <View style={styles.chipRow}>
            {ZONES.map((z) => {
              const active = z.id === zone.id;
              return (
                <TouchableOpacity
                  key={z.id}
                  style={[styles.chip, active && styles.chipActive]}
                  onPress={() => setZone(z)}
                >
                  <Text style={[styles.chipText, active && styles.chipTextActive]}>
                    {z.name} · {z.readerId}
                  </Text>
                </TouchableOpacity>
              );
            })}
          </View>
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

        <View style={styles.section}>
          <Text style={styles.label}>Event bus (laptop Wi-Fi IP, not localhost)</Text>
          <TextInput
            style={styles.inputSmall}
            value={brokerUrl}
            onChangeText={setBrokerUrl}
            autoCapitalize="none"
            autoCorrect={false}
            placeholder="ws://192.168.1.23:9001"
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

        {publishStatus && (
          <Text style={publishStatus.includes('NOT') ? styles.failureLine : styles.successLine}>
            {publishStatus}
          </Text>
        )}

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

        <TouchableOpacity onPress={() => navigation.navigate('ControlRoom')}>
          <Text style={styles.link}>Control room: approvals {'→'}</Text>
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
  inputSmall: {
    width: '100%',
    height: 40,
    borderWidth: 1,
    borderColor: '#cbd5e1',
    borderRadius: 10,
    paddingHorizontal: 12,
    fontSize: 13,
    color: '#0f172a',
    backgroundColor: '#f8fafc',
  },
  chipRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  chip: {
    paddingHorizontal: 8,
    paddingVertical: 6,
    backgroundColor: '#f1f5f9',
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#cbd5e1',
  },
  chipActive: { backgroundColor: '#dbeafe', borderColor: '#2563eb' },
  chipText: { fontSize: 11, fontWeight: '600', color: '#475569' },
  chipTextActive: { color: '#1d4ed8' },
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
  link: { fontSize: 13, fontWeight: '700', color: '#2563eb', textAlign: 'center', marginBottom: 12 },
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
