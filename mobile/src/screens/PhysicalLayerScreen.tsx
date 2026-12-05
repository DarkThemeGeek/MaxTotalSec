/**
 * Physical layer screen after Bluetooth authentication.
 * Only local information: authenticated user, BLE status and the security
 * signals detected during the challenge-response. No event bus / MQTT.
 */

import { useEffect, useState } from 'react';
import { StyleSheet, View, Text, TouchableOpacity, ScrollView } from 'react-native';
import { useNavigation, useRoute } from '@react-navigation/native';
import { bluetoothService } from '../services/bluetoothService';
import { BleConnectionState, BleThreat, SimulatedUser } from '../types';
import { StatusBadge } from '../components/StatusBadge';

export default function PhysicalLayerScreen() {
  const navigation = useNavigation<any>();
  const route = useRoute<any>();

  const user: SimulatedUser = route.params?.user;
  const threats: BleThreat[] = route.params?.threats ?? [];
  const readerId: string | undefined = route.params?.readerId;
  const rssiDbm: number | undefined = route.params?.rssiDbm;

  const [bleState, setBleState] = useState<BleConnectionState>(bluetoothService.getState());
  const bleDevice = bluetoothService.getConnectedDevice();

  useEffect(() => bluetoothService.onStateChange(setBleState), []);

  const handleLogout = async () => {
    await bluetoothService.disconnect();
    navigation.replace('Auth');
  };

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <View style={styles.header}>
        <Text style={styles.appName}>MaxTotalSec</Text>
        <Text style={styles.appSub}>Physical Layer</Text>
      </View>

      <View style={styles.statusBar}>
        <StatusBadge label={readerId ? `BLE ${readerId}` : 'BLE Reader'} state={bleState} />
        <TouchableOpacity style={styles.logout} onPress={handleLogout}>
          <Text style={styles.logoutText}>Logout</Text>
        </TouchableOpacity>
      </View>

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>Authenticated as {user?.name}</Text>
        <Text style={styles.userMeta}>
          {user?.role} · {user?.zone}
        </Text>

        <View style={styles.facts}>
          <Text style={styles.factLabel}>Authentication method</Text>
          <Text style={styles.factValue}>
            BLE Ed25519 challenge-response · simulation:{' '}
            {bluetoothService.isSimulationMode() ? 'ON' : 'OFF'}
          </Text>

          <Text style={styles.factLabel}>Verified reader</Text>
          <Text style={styles.factValue}>{readerId ?? bleDevice?.readerId ?? 'Not verified'}</Text>

          <Text style={styles.factLabel}>Signal at authentication</Text>
          <Text style={styles.factValue}>
            {rssiDbm !== undefined ? `${rssiDbm} dBm` : 'Unknown'}
          </Text>

          <Text style={styles.factLabel}>Environment</Text>
          <Text style={styles.factValue}>{bluetoothService.getEnvironmentLabel()}</Text>
        </View>
      </View>

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>BLE Security Signals</Text>
        {threats.length === 0 ? (
          <Text style={styles.empty}>No threats detected during authentication.</Text>
        ) : (
          threats.map((threat, index) => (
            <View key={`${threat.type}-${index}`} style={styles.threatRow}>
              <Text style={styles.threatType}>
                {threat.type.replace(/_/g, ' ')} · {threat.severity.toUpperCase()}
              </Text>
              <Text style={styles.threatDetail}>
                {threat.details?.reason || 'Detected during BLE authentication'}
              </Text>
            </View>
          ))
        )}
        <Text style={styles.hint}>
          These detections are shown locally only. No events are sent to any bus.
        </Text>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f8fafc' },
  content: { paddingBottom: 24 },
  header: { paddingHorizontal: 20, paddingTop: 10, paddingBottom: 8, alignItems: 'center' },
  appName: { fontSize: 20, fontWeight: '800', color: '#0f172a' },
  appSub: { fontSize: 12, color: '#64748b' },
  statusBar: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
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
  facts: { gap: 4 },
  factLabel: { fontSize: 11, fontWeight: '700', color: '#94a3b8', marginTop: 8 },
  factValue: { fontSize: 13, color: '#334155' },
  threatRow: {
    backgroundColor: '#fef2f2',
    borderRadius: 8,
    padding: 10,
    marginBottom: 8,
    borderLeftWidth: 3,
    borderLeftColor: '#dc2626',
  },
  threatType: { fontSize: 12, fontWeight: '800', color: '#991b1b' },
  threatDetail: { fontSize: 11, color: '#7f1d1d', marginTop: 3 },
  empty: { fontSize: 13, color: '#059669' },
  hint: { fontSize: 11, color: '#94a3b8', marginTop: 12 },
});
