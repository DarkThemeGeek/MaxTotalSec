/**
 * Simulation screen: lets the demo operator flip between simulated and real
 * BLE mode, force physical events onto the bus, and watch MQTT status.
 * Useful when no BLE hardware is available during the day-2 demo.
 */

import React, { useState, useCallback } from 'react';
import {
  StyleSheet,
  View,
  Text,
  TouchableOpacity,
  Switch,
  Alert,
} from 'react-native';
import { bluetoothService } from '../services/bluetoothService';
import { mqttService } from '../services/mqttService';
import { EventService } from '../services/eventService';
import { SIMULATED_USERS } from '../config';
import { StatusBadge } from '../components/StatusBadge';

export default function SimulationScreen({ navigation }: any) {
  const [simEnabled, setSimEnabled] = useState(bluetoothService.isSimulationMode());
  const [mqttConnected, setMqttConnected] = useState(mqttService.isConnected());

  const toggleSim = () => {
    const next = !simEnabled;
    bluetoothService.setSimulationMode(next);
    setSimEnabled(next);
    Alert.alert(
      next ? 'Simulation mode ON' : 'Simulation mode OFF',
      next
        ? 'BLE events are simulated. No hardware required.'
        : 'Real BLE mode active. Ensure expo-bluetooth is wired into bluetoothService.ts.'
    );
  };

  const connectMqtt = useCallback(async () => {
    try {
      await mqttService.connect();
      setMqttConnected(true);
      Alert.alert('MQTT', 'Connected to event bus.');
    } catch (err: any) {
      Alert.alert('MQTT connect failed', err.message || 'Check broker URL in src/config.ts');
    }
  }, []);

  const forceBadgeSwipe = async () => {
    const user = SIMULATED_USERS[Math.floor(Math.random() * SIMULATED_USERS.length)];
    await EventService.publishBadgeSwipe(user.id, 'zone_01', 'reader_01');
    Alert.alert('Event sent', `badge_swipe for ${user.name}`);
  };

  const forceAnomalous = async () => {
    const user = SIMULATED_USERS[Math.floor(Math.random() * SIMULATED_USERS.length)];
    await EventService.publishAnomalousAccess(
      user.id,
      'zone_02',
      'Off-hours access to server room (simulation)'
    );
    Alert.alert('Event sent', `High-severity anomalous access for ${user.name}`);
  };

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>Simulation Controls</Text>
        <Text style={styles.subtitle}>Physical layer test panel</Text>
      </View>

      <View style={styles.card}>
        <View style={styles.toggleRow}>
          <Text style={styles.toggleLabel}>Simulated Bluetooth</Text>
          <Switch
            value={simEnabled}
            onValueChange={toggleSim}
            trackColor={{ false: '#cccccc', true: '#2563eb' }}
            thumbColor={simEnabled ? '#2563eb' : '#f4f4f4'}
          />
        </View>
        <Text style={styles.hint}>
          On = demo runs without BLE hardware. Off = real BLE (must be wired).
        </Text>
      </View>

      <View style={styles.card}>
        <View style={styles.sectionRow}>
          <Text style={styles.sectionTitle}>MQTT Event Bus</Text>
          <StatusBadge label="Bus" state={mqttConnected ? 'connected' : 'idle'} />
        </View>
        <TouchableOpacity style={styles.btn} onPress={connectMqtt}>
          <Text style={styles.btnText}>
            {mqttConnected ? 'Already connected' : 'Connect to MQTT broker'}
          </Text>
        </TouchableOpacity>
      </View>

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>Force Physical Events</Text>
        <View style={styles.actions}>
          <TouchableOpacity style={styles.btn} onPress={forceBadgeSwipe}>
            <Text style={styles.btnText}>Send badge_swipe</Text>
          </TouchableOpacity>
          <TouchableOpacity style={[styles.btn, styles.btnWarn]} onPress={forceAnomalous}>
            <Text style={[styles.btnText, { color: '#dc2626' }]}>Send anomalous access (high)</Text>
          </TouchableOpacity>
        </View>
      </View>

      <TouchableOpacity style={styles.backBtn} onPress={() => navigation.goBack()}>
        <Text style={styles.backText}>&larr; Back to Auth</Text>
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f8fafc', padding: 18 },
  header: { marginBottom: 20, alignItems: 'center' },
  title: { fontSize: 22, fontWeight: '800', color: '#0f172a' },
  subtitle: { fontSize: 13, color: '#64748b', marginTop: 4 },
  card: {
    backgroundColor: '#ffffff',
    borderRadius: 12,
    padding: 16,
    marginBottom: 16,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.06,
    shadowRadius: 6,
    elevation: 3,
  },
  toggleRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  toggleLabel: { fontSize: 15, fontWeight: '600', color: '#0f172a' },
  hint: { fontSize: 12, color: '#94a3b8', marginTop: 6 },
  sectionRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 },
  sectionTitle: { fontSize: 14, fontWeight: '700', color: '#0f172a' },
  actions: { flexDirection: 'row', gap: 8, flexWrap: 'wrap' },
  btn: {
    flex: 1,
    minWidth: 130,
    height: 44,
    backgroundColor: '#2563eb',
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
  },
  btnWarn: { backgroundColor: '#fecaca' },
  btnText: { fontSize: 13, fontWeight: '700', color: '#ffffff' },
  backBtn: { alignItems: 'center', marginTop: 10 },
  backText: { fontSize: 13, color: '#64748b' },
});
