/**
 * Physical layer dashboard. After Bluetooth auth the user can:
 *   - Swipe badge at a zone reader
 *   - Open a door
 *   - Trigger camera motion
 *   - View a live feed of physical events published to MQTT
 *   - See MQTT connection status
 */

import React, { useState, useEffect, useCallback } from 'react';
import {
  StyleSheet,
  View,
  Text,
  TouchableOpacity,
  FlatList,
  ActivityIndicator,
  Alert,
  Platform,
} from 'react-native';
import { useNavigation, useRoute } from '@react-navigation/native';
import { ZONES, SIMULATED_USERS } from '../config';
import { bluetoothService } from '../services/bluetoothService';
import { mqttService } from '../services/mqttService';
import { EventService } from '../services/eventService';
import { SecurityEvent } from '../types';
import { EventCard } from '../components/EventCard';
import { StatusBadge } from '../components/StatusBadge';

export default function PhysicalLayerScreen() {
  const navigation = useNavigation();
  const route = useRoute();
  const user = route.params?.user || SIMULATED_USERS[0];

  const [events, setEvents] = useState<SecurityEvent[]>([]);
  const [mqttConnected, setMqttConnected] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [selectedZone, setSelectedZone] = useState(ZONES[0]);
  const [bleDevice, setBleDevice] = useState<any>(null);

  useEffect(() => {
    // Connect to the same MQTT broker as the rest of the system.
    setConnecting(true);
    mqttService
      .connect()
      .then(() => {
        setMqttConnected(true);
        setConnecting(false);
        return mqttService.subscribe(CONFIG_MQTT.topicCommands);
      })
      .catch((err) => {
        console.warn('MQTT connect failed (demo will still work locally):', err.message);
        setConnecting(false);
      });

    // Listen for incoming command topics (lock door, disable badge, etc.)
    mqttService.onMessage((topic, message) => {
      if (topic === CONFIG_MQTT.topicCommands) {
        try {
          const cmd = JSON.parse(message);
          Alert.alert('Physical command received', JSON.stringify(cmd));
        } catch {
          /* ignore */
        }
      }
    });

    return () => {
      // keep connection open for the session
    };
  }, []);

  const publishEvent = useCallback(async (fn: () => Promise<void>) => {
    try {
      await fn();
    } catch (err: any) {
      Alert.alert('Publish failed', err.message || 'MQTT not connected');
    }
  }, []);

  const handleBadgeSwipe = () =>
    publishEvent(() => EventService.publishBadgeSwipe(user.id, selectedZone.id, 'reader_01'));

  const handleDoorOpen = () =>
    publishEvent(() => EventService.publishDoorOpen(user.id, selectedZone.id));

  const handleCameraMotion = () =>
    publishEvent(() => EventService.publishCameraMotion(selectedZone.id));

  const handleAnomalous = () =>
    publishEvent(() =>
      EventService.publishAnomalousAccess(user.id, selectedZone.id, 'Out-of-hours badge swipe (demo)')
    );

  const handleDisconnect = () => {
    bluetoothService.disconnect();
    mqttService.disconnect();
    setMqttConnected(false);
    navigation.replace('Auth');
  };

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.appName}>MaxTotalSec</Text>
        <Text style={styles.appSub}>Physical Layer</Text>
      </View>

      <View style={styles.statusBar}>
        <StatusBadge label="MQTT" state={mqttConnected ? 'connected' : connecting ? 'scanning' : 'idle'} />
        <StatusBadge label="BLE Reader" state={bleDevice ? 'connected' : 'idle'} />
        <TouchableOpacity style={styles.logout} onPress={handleDisconnect}>
          <Text style={styles.logoutText}>Logout</Text>
        </TouchableOpacity>
      </View>

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>Authenticated as {user.name}</Text>
        <Text style={styles.userMeta}>
          {user.role} &bull; {SIMULATED_USERS.find((u) => u.id === user.id)?.zone || user.zone}
        </Text>

        <View style={styles.actions}>
          <TouchableOpacity style={styles.actionBtn} onPress={handleBadgeSwipe}>
            <Text style={styles.actionText}>Badge Swipe</Text>
          </TouchableOpacity>
          <TouchableOpacity style={styles.actionBtn} onPress={handleDoorOpen}>
            <Text style={styles.actionText}>Open Door</Text>
          </TouchableOpacity>
          <TouchableOpacity style={styles.actionBtn} onPress={handleCameraMotion}>
            <Text style={styles.actionText}>Camera Motion</Text>
          </TouchableOpacity>
          <TouchableOpacity style={[styles.actionBtn, styles.actionWarn]} onPress={handleAnomalous}>
            <Text style={[styles.actionText, { color: '#dc2626' }]}>Anomalous Access (demo)</Text>
          </TouchableOpacity>
        </View>

        <View style={styles.zonePicker}>
          <Text style={styles.label}>Zone</Text>
          <View style={styles.zoneRow}>
            {ZONES.map((z) => (
              <TouchableOpacity
                key={z.id}
                style={[styles.zoneChip, selectedZone.id === z.id && styles.zoneChipActive]}
                onPress={() => setSelectedZone(z)}
              >
                <Text style={[styles.zoneChipText, selectedZone.id === z.id && styles.zoneChipTextActive]}>
                  {z.name}
                </Text>
              </TouchableOpacity>
            ))}
          </View>
        </View>
      </View>

      <View style={styles.card}>
        <View style={styles.sectionRow}>
          <Text style={styles.sectionTitle}>Live Physical Event Feed</Text>
          <TouchableOpacity style={styles.clearBtn} onPress={() => setEvents([])}>
            <Text style={styles.clearText}>Clear</Text>
          </TouchableOpacity>
        </View>
        {events.length === 0 ? (
          <View style={styles.empty}>
            <Text style={styles.emptyText}>No physical events yet.</Text>
            <Text style={styles.emptyHint}>Authenticate via Bluetooth, then swipe a badge or open a door.</Text>
          </View>
        ) : (
          <FlatList
            data={events}
            keyExtractor={(item) => item.timestamp}
            renderItem={({ item }) => <EventCard event={item} />}
            style={styles.feed}
            contentContainerStyle={styles.feedContent}
          />
        )}
      </View>
    </View>
  );
}

// Small local config reference so the screen isn't coupled to import order.
const CONFIG_MQTT = {
  brokerUrl: 'ws://localhost:9001',
  topicEvents: 'sec/events/physical',
  topicCommands: 'sec/commands/physical',
};

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f8fafc' },
  header: { paddingHorizontal: 20, paddingTop: 10, paddingBottom: 8, alignItems: 'center' },
  appName: { fontSize: 20, fontWeight: '800', color: '#0f172a' },
  appSub: { fontSize: 12, color: '#64748b' },
  statusBar: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingHorizontal: 20,
    paddingVertical: 8,
    backgroundColor: '#ffffff',
    borderBottomWidth: 1,
    borderBottomColor: '#e2e8f0',
  },
  logout: { paddingHorizontal: 10, paddingVertical: 6 },
  logoutText: { fontSize: 12, fontWeight: '600', color: '#2563eb' },
  card: {
    margin: 16,
    backgroundColor: '#ffffff',
    borderRadius: 14,
    padding: 18,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.06,
    shadowRadius: 8,
    elevation: 3,
  },
  sectionTitle: { fontSize: 15, fontWeight: '700', color: '#0f172a', marginBottom: 6 },
  userMeta: { fontSize: 13, color: '#64748b', marginBottom: 16 },
  actions: { flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: 16 },
  actionBtn: {
    flex: 1,
    minWidth: 90,
    height: 40,
    backgroundColor: '#e2e8f0',
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
  },
  actionWarn: { backgroundColor: '#fee2e2' },
  actionText: { fontSize: 12, fontWeight: '700', color: '#334155' },
  zonePicker: { marginBottom: 16 },
  label: { fontSize: 12, fontWeight: '600', color: '#334155', marginBottom: 6 },
  zoneRow: { flexDirection: 'row', gap: 8, flexWrap: 'wrap' },
  zoneChip: {
    paddingHorizontal: 12,
    paddingVertical: 7,
    backgroundColor: '#f1f5f9',
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#cbd5e1',
  },
  zoneChipActive: { backgroundColor: '#dbeafe', borderColor: '#2563eb' },
  zoneChipText: { fontSize: 12, fontWeight: '600', color: '#475569' },
  zoneChipTextActive: { color: '#1d4ed8' },
  sectionRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 },
  clearBtn: { paddingHorizontal: 8, paddingVertical: 4 },
  clearText: { fontSize: 12, fontWeight: '600', color: '#2563eb' },
  feed: { flex: 1 },
  feedContent: { paddingBottom: 16 },
  empty: { alignItems: 'center', paddingVertical: 30 },
  emptyText: { fontSize: 14, color: '#64748b', fontWeight: '600' },
  emptyHint: { fontSize: 12, color: '#94a3b8', textAlign: 'center', marginTop: 4 },
});
