/**
 * Renders a single physical-layer security event in the live feed.
 * Colored by severity so high-severity events (failed auth, anomalous access)
 * stand out during the demo.
 */

import React from 'react';
import { StyleSheet, View, Text, TouchableOpacity } from 'react-native';
import { SecurityEvent } from '../types';

type SeverityColor = Record<'low' | 'medium' | 'high' | 'critical', string>;

const SEVERITY_COLORS: SeverityColor = {
  low: '#059669',
  medium: '#d97706',
  high: '#dc2626',
  critical: '#7f1d1d',
};

const EVENT_ICONS: Record<string, string> = {
  ble_auth: '\u{1F511}',
  badge_swipe: '\u{1F4BB}',
  door_open: '\u{1F6AA}',
  camera_motion: '\u{1F4F7}',
};

export function EventCard({ event }: { event: SecurityEvent }) {
  const severity = event.severity || 'low';
  const color = SEVERITY_COLORS[severity as keyof SeverityColor] ?? SEVERITY_COLORS.low;
  const icon = EVENT_ICONS[event.event_type] || '\u{1F4C4}';
  const time = new Date(event.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

  return (
    <TouchableOpacity style={styles.card}>
      <View style={styles.row}>
        <View style={styles.icon}>{icon}</View>
        <View style={styles.body}>
          <View style={styles.headerRow}>
            <Text style={styles.type}>{event.event_type}</Text>
            <Text style={[styles.badge, { backgroundColor: color }]}>{severity.toUpperCase()}</Text>
          </View>
          <Text style={styles.meta}>
            {event.entity.type === 'user' ? event.entity.id : event.entity.id}&nbsp;•&nbsp;{time}
          </Text>
          <Text style={styles.details}>
            {event.details.zone_id ? `Zone ${event.details.zone_id}` : ''}
            {event.details.reader_id ? ` &bull; ${event.details.reader_id}` : ''}
            {event.details.reason ? ` &bull; ${event.details.reason}` : ''}
            {event.details.success === false ? ` &bull; success: false` : ''}
          </Text>
        </View>
        <View style={styles.dot} />
      </View>
    </TouchableOpacity>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: '#ffffff',
    borderRadius: 10,
    padding: 12,
    marginBottom: 8,
    borderLeftWidth: 4,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.05,
    shadowRadius: 4,
    elevation: 2,
  },
  row: { flexDirection: 'row', alignItems: 'center' },
  icon: { fontSize: 20, marginRight: 10 },
  body: { flex: 1 },
  headerRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 },
  type: { fontSize: 13, fontWeight: '700', color: '#0f172a' },
  badge: {
    fontSize: 9,
    fontWeight: '800',
    color: '#ffffff',
    paddingHorizontal: 5,
    paddingVertical: 1,
    borderRadius: 3,
  },
  meta: { fontSize: 11, color: '#64748b', marginBottom: 4 },
  details: { fontSize: 11, color: '#475569' },
  dot: { width: 6, height: 6, borderRadius: 3, backgroundColor: '#cbd5e1', marginLeft: 8 },
});
