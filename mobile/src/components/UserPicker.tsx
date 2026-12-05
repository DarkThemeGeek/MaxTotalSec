/**
 * Simple segmented-style user picker for the demo auth screen.
 * Keeps the UI dependency-free (no third-party pickers).
 */

import { StyleSheet, View, Text, TouchableOpacity } from 'react-native';
import { SimulatedUser } from '../types';

interface Props {
  value: string;
  users: SimulatedUser[];
  onChange: (id: string) => void;
}

export function UserPicker({ value, users, onChange }: Props) {
  return (
    <View style={styles.row}>
      {users.map((u) => {
        const active = value === u.id;
        return (
          <TouchableOpacity
            key={u.id}
            style={[styles.chip, active && styles.chipActive]}
            onPress={() => onChange(u.id)}
          >
            {/* Show the readable name; the id (u-...) is what gets sent. */}
            <Text style={[styles.text, active && styles.textActive]}>{u.name}</Text>
          </TouchableOpacity>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  chip: {
    paddingHorizontal: 8,
    paddingVertical: 6,
    backgroundColor: '#f1f5f9',
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#cbd5e1',
  },
  chipActive: { backgroundColor: '#dbeafe', borderColor: '#2563eb' },
  text: { fontSize: 11, fontWeight: '600', color: '#475569' },
  textActive: { color: '#1d4ed8' },
});
