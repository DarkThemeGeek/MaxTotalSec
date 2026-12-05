/**
 * Small colored status pill used for MQTT / BLE connection state.
 */

import { StyleSheet, View, Text } from 'react-native';

type State =
  | 'connected'
  | 'scanning'
  | 'connecting'
  | 'authenticating'
  | 'idle'
  | 'disconnected'
  | 'failed'
  | 'error';

const STATE_STYLES: Record<State, { bg: string; text: string; dot: string }> = {
  connected: { bg: '#dcfce7', text: '#166534', dot: '#16a34a' },
  scanning: { bg: '#fef3c7', text: '#92400e', dot: '#d97706' },
  connecting: { bg: '#fef3c7', text: '#92400e', dot: '#d97706' },
  authenticating: { bg: '#fef3c7', text: '#92400e', dot: '#d97706' },
  idle: { bg: '#f1f5f9', text: '#475569', dot: '#94a3b8' },
  disconnected: { bg: '#f1f5f9', text: '#475569', dot: '#94a3b8' },
  failed: { bg: '#fee2e2', text: '#991b1b', dot: '#dc2626' },
  error: { bg: '#fee2e2', text: '#991b1b', dot: '#dc2626' },
};

interface Props {
  label: string;
  state: State;
}

export function StatusBadge({ label, state }: Props) {
  const s = STATE_STYLES[state];
  return (
    <View style={styles.container}>
      <View style={[styles.dot, { backgroundColor: s.dot }]} />
      <Text style={[styles.label, { color: s.text }]}>{label}</Text>
      <Text style={[styles.value, { color: s.text }]}>{state}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flexDirection: 'row', alignItems: 'center', gap: 4 },
  dot: { width: 6, height: 6, borderRadius: 3 },
  label: { fontSize: 10, fontWeight: '700' },
  value: { fontSize: 10, fontWeight: '700' },
});
