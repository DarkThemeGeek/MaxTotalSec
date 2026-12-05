/**
 * Auth screen: pick a simulated user, enter a PIN, then authenticate over
 * Bluetooth (BLE challenge-response). On success, publish a ble_auth event
 * and navigate to the physical layer dashboard.
 */

import React, { useState, useCallback } from 'react';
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
import { EventService } from '../services/eventService';
import { StatusBadge } from '../components/StatusBadge';
import { UserPicker } from '../components/UserPicker';

export default function AuthScreen({ navigation }: any) {
  const [selectedUser, setSelectedUser] = useState<SIMULATED_USERS[0] | null>(SIMULATED_USERS[0]);
  const [pin, setPin] = useState('');
  const [loading, setLoading] = useState(false);
  const [bleEnabled, setBleEnabled] = useState(true);
  const [bleStatus, setBleStatus] = useState<string>('idle');

  const handleAuth = useCallback(async () => {
    if (!selectedUser) {
      Alert.alert('Select a user', 'Please choose a user before authenticating.');
      return;
    }
    if (pin.length < 4) {
      Alert.alert('PIN too short', 'Enter a 4+ digit PIN (demo gate).');
      return;
    }

    setLoading(true);
    setBleStatus('scanning');

    try {
      // 1. Request Bluetooth permissions
      await bluetoothService.requestPermissions();

      // 2. Scan for a badge reader and connect to the strongest one
      await new Promise<void>((resolve) => {
        bluetoothService.startScan((device) => {
          // Auto-connect to first discovered reader in simulation mode
          if (bluetoothService.isSimulationMode()) {
            resolve();
          }
        });
        setTimeout(resolve, 1200);
      });

      const connected = await bluetoothService.connect('reader_01');
      if (!connected) throw new Error('Could not connect to BLE reader');

      setBleStatus('connected');

      // 3. Perform BLE challenge-response auth
      const result = await bluetoothService.authenticate(selectedUser.id, pin);

      if (!result.success) {
        // Still publish the failed-auth event so the AI sees a high-severity physical signal
        await EventService.publishAuth(selectedUser.id, false, 'reader_01');
        Alert.alert('Bluetooth auth failed', result.reason || 'Authentication rejected by reader.');
        setBleStatus('idle');
        return;
      }
      // 4. Success: publish event and enter physical layer
      await EventService.publishAuth(selectedUser.id, true, 'reader_01');

      navigation.replace('PhysicalLayer', { user: selectedUser });
    } catch (err: any) {
      Alert.alert('Bluetooth error', err.message || 'Unknown Bluetooth error');
      setBleStatus('idle');
    } finally {
      setLoading(false);
    }
  }, [selectedUser, pin, navigation]);

  const toggleBle = () => {
    bluetoothService.setSimulationMode(!bleEnabled);
    setBleEnabled(!bleEnabled);
    Alert.alert(
      bleEnabled ? 'Real BLE mode' : 'Simulation mode',
      bleEnabled
        ? 'Real BLE hardware is now expected. Wire expo-bluetooth into bluetoothService.ts.'
        : 'Simulation mode is on. No hardware required.'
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
          <StatusBadge label="BLE" state={bleStatus} />
          <TouchableOpacity style={styles.toggleButton} onPress={toggleBle}>
            <Text style={styles.toggleText}>
              {bleEnabled ? 'Simulation ON' : 'Simulation OFF'}
            </Text>
          </TouchableOpacity>
        </View>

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
            ? 'Running in web preview. Use a real device (Expo Go) for Bluetooth.'
            : 'Tap &ldquo;Authenticate via Bluetooth&rdquo; to complete BLE challenge-response and enter the physical layer.'}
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
});
