/**
 * Control room on the phone: log in as a responder, see the actions waiting for
 * approval, open the incident (risk score, AI summary, timeline with reasons) and
 * approve or reject. Nothing happens automatically: a person decides here.
 */

import { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { api, IncidentDetail, PendingAction } from '../services/api';
import { defaultApiUrl } from '../services/network';

const REFRESH_MS = 10000;

function riskColor(score: number | null | undefined): string {
  if (score == null) return '#64748b';
  if (score >= 70) return '#dc2626'; // alert
  if (score >= 50) return '#d97706'; // amber
  return '#059669';
}

function localTime(iso: string): string {
  const d = new Date(iso);
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

export default function ControlRoomScreen() {
  const navigation = useNavigation<any>();
  const [loggedIn, setLoggedIn] = useState(api.isLoggedIn());
  const [apiUrl, setApiUrl] = useState(defaultApiUrl());
  const [username, setUsername] = useState('responder');
  const [password, setPassword] = useState('responder123');
  const [busy, setBusy] = useState<string | null>(null);
  const [pending, setPending] = useState<PendingAction[]>([]);
  const [open, setOpen] = useState<IncidentDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setPending(await api.pendingActions());
      if (open) setOpen(await api.incident(open.id));
      setError(null);
    } catch (e: any) {
      setError(e.message);
    }
  }, [open]);

  // Auto-refresh while logged in, so new incidents appear without tapping.
  useEffect(() => {
    if (!loggedIn) return;
    refresh();
    const timer = setInterval(refresh, REFRESH_MS);
    return () => clearInterval(timer);
  }, [loggedIn, refresh]);

  const login = async () => {
    setBusy('login');
    try {
      await api.login(apiUrl.trim(), username.trim(), password);
      setLoggedIn(true);
      setError(null);
    } catch (e: any) {
      Alert.alert('Login failed', `${e.message}\n\nIs the API address the laptop's Wi-Fi IP?`);
    } finally {
      setBusy(null);
    }
  };

  const openIncident = async (id: string | null) => {
    if (!id) return;
    setBusy(id);
    try {
      setOpen(await api.incident(id));
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(null);
    }
  };

  const decide = (action: PendingAction, approve: boolean) => {
    if (approve) {
      send(action, true);
      return;
    }
    // Rejecting needs a confirmation: after each decision the list refreshes and the next
    // action moves under your finger, so quick taps could reject several by accident.
    Alert.alert('Reject this action?', `${action.type.replace(/_/g, ' ')} → ${action.target}`, [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Reject', style: 'destructive', onPress: () => send(action, false) },
    ]);
  };

  const send = async (action: PendingAction, approve: boolean) => {
    setBusy(action.id);
    try {
      await (approve ? api.approve(action.id) : api.reject(action.id));
      await refresh();
    } catch (e: any) {
      Alert.alert(approve ? 'Approve failed' : 'Reject failed', e.message);
    } finally {
      setBusy(null);
    }
  };

  const summarize = async () => {
    if (!open) return;
    setBusy('summary');
    try {
      const result = await api.summarize(open.id);
      setOpen({ ...open, summary: result.summary ?? open.summary });
    } catch (e: any) {
      Alert.alert('AI summary failed', e.message);
    } finally {
      setBusy(null);
    }
  };

  // --- Login form ------------------------------------------------------------
  if (!loggedIn) {
    return (
      <ScrollView style={styles.container} contentContainerStyle={styles.content}>
        <Text style={styles.title}>Control room</Text>
        <View style={styles.card}>
          <Text style={styles.label}>API (laptop Wi-Fi IP, not localhost)</Text>
          <TextInput style={styles.input} value={apiUrl} onChangeText={setApiUrl}
                     autoCapitalize="none" autoCorrect={false} />
          <Text style={styles.label}>Username</Text>
          <TextInput style={styles.input} value={username} onChangeText={setUsername}
                     autoCapitalize="none" autoCorrect={false} />
          <Text style={styles.label}>Password</Text>
          <TextInput style={styles.input} value={password} onChangeText={setPassword} secureTextEntry />
          <TouchableOpacity style={styles.button} onPress={login} disabled={busy === 'login'}>
            {busy === 'login' ? <ActivityIndicator color="#fff" /> : <Text style={styles.buttonText}>Log in</Text>}
          </TouchableOpacity>
          <TouchableOpacity onPress={() => navigation.goBack()}>
            <Text style={styles.link}>Back</Text>
          </TouchableOpacity>
        </View>
      </ScrollView>
    );
  }

  // --- Incident detail ------------------------------------------------------
  if (open) {
    return (
      <ScrollView style={styles.container} contentContainerStyle={styles.content}>
        <TouchableOpacity onPress={() => setOpen(null)}>
          <Text style={styles.link}>{'←'} Pending approvals</Text>
        </TouchableOpacity>
        <View style={styles.card}>
          <Text style={[styles.score, { color: riskColor(open.severity) }]}>Risk {open.severity}/100</Text>
          <Text style={styles.cardTitle}>{open.title}</Text>
          <Text style={styles.meta}>
            {open.entity_type} {open.entity_id} · {open.layers.join(' + ')} · {open.status}
          </Text>
        </View>

        <View style={styles.card}>
          <Text style={styles.section}>AI summary (advisory)</Text>
          {open.summary ? <Text style={styles.body}>{open.summary}</Text> : null}
          <TouchableOpacity style={styles.buttonGhost} onPress={summarize} disabled={busy === 'summary'}>
            <Text style={styles.buttonGhostText}>
              {busy === 'summary' ? 'Thinking…' : open.summary ? 'Regenerate' : 'Get AI summary'}
            </Text>
          </TouchableOpacity>
        </View>

        <View style={styles.card}>
          <Text style={styles.section}>Actions</Text>
          {open.actions.map((a) => (
            <ActionRow key={a.id} action={a} busy={busy === a.id} onDecide={decide} />
          ))}
        </View>

        <View style={styles.card}>
          <Text style={styles.section}>Timeline</Text>
          {open.timeline.map((e, i) => (
            <View key={i} style={styles.event}>
              <Text style={styles.eventHead}>
                {localTime(e.timestamp)} · {e.event_type} ·{' '}
                <Text style={{ color: riskColor(e.risk_score), fontWeight: '800' }}>{e.risk_score ?? '-'}</Text>
              </Text>
              {(e.reasons || []).slice(0, 3).map((r, j) => (
                <Text key={j} style={styles.reason}>• {r}</Text>
              ))}
            </View>
          ))}
        </View>
      </ScrollView>
    );
  }

  // --- Pending approvals list ---------------------------------------------
  const incidents = Array.from(new Set(pending.map((a) => a.incident_id ?? 'none')));
  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <View style={styles.row}>
        <Text style={styles.title}>Pending approvals</Text>
        <TouchableOpacity onPress={refresh}><Text style={styles.link}>Refresh</Text></TouchableOpacity>
      </View>
      <Text style={styles.meta}>Logged in as {api.role()} · auto-refresh every 10 s</Text>
      {error && <Text style={styles.error}>{error}</Text>}
      {pending.length === 0 && <Text style={styles.empty}>Nothing waiting for approval.</Text>}
      {incidents.map((incidentId) => (
        <View key={incidentId} style={styles.card}>
          {pending.filter((a) => (a.incident_id ?? 'none') === incidentId).map((a) => (
            <ActionRow key={a.id} action={a} busy={busy === a.id} onDecide={decide} />
          ))}
          {incidentId !== 'none' && (
            <TouchableOpacity onPress={() => openIncident(incidentId)}>
              <Text style={styles.link}>{busy === incidentId ? 'Opening…' : 'Open incident →'}</Text>
            </TouchableOpacity>
          )}
        </View>
      ))}
      <TouchableOpacity onPress={() => { api.logout(); setLoggedIn(false); }}>
        <Text style={styles.link}>Log out</Text>
      </TouchableOpacity>
      <TouchableOpacity onPress={() => navigation.goBack()}>
        <Text style={styles.link}>Back to badge</Text>
      </TouchableOpacity>
    </ScrollView>
  );
}

function ActionRow({ action: a, busy, onDecide }: {
  action: PendingAction; busy: boolean; onDecide: (a: PendingAction, approve: boolean) => void;
}) {
  const pending = a.status === 'pending_approval';
  return (
    <View style={styles.action}>
      <Text style={styles.actionTitle}>{a.type.replace(/_/g, ' ')} → {a.target}</Text>
      {a.reason ? <Text style={styles.reason}>{a.reason}</Text> : null}
      {pending ? (
        <View style={styles.row}>
          <TouchableOpacity style={styles.approve} disabled={busy} onPress={() => onDecide(a, true)}>
            <Text style={styles.buttonText}>{busy ? '…' : 'Approve'}</Text>
          </TouchableOpacity>
          <TouchableOpacity style={styles.reject} disabled={busy} onPress={() => onDecide(a, false)}>
            <Text style={styles.rejectText}>Reject</Text>
          </TouchableOpacity>
        </View>
      ) : (
        <Text style={styles.meta}>{a.status}</Text>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f8fafc' },
  content: { padding: 16, paddingTop: 48, gap: 12 },
  title: { fontSize: 20, fontWeight: '800', color: '#0f172a' },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 8 },
  card: { backgroundColor: '#fff', borderRadius: 14, padding: 14, gap: 6, borderWidth: 1, borderColor: '#e2e8f0' },
  cardTitle: { fontSize: 15, fontWeight: '700', color: '#0f172a' },
  section: { fontSize: 13, fontWeight: '800', color: '#334155' },
  score: { fontSize: 22, fontWeight: '900' },
  meta: { fontSize: 12, color: '#64748b' },
  body: { fontSize: 13, color: '#1e293b', lineHeight: 19 },
  label: { fontSize: 12, fontWeight: '600', color: '#334155', marginTop: 6 },
  input: { height: 44, borderWidth: 1, borderColor: '#cbd5e1', borderRadius: 10, paddingHorizontal: 12,
           fontSize: 14, color: '#0f172a', backgroundColor: '#f8fafc' },
  button: { height: 46, backgroundColor: '#2563eb', borderRadius: 10, alignItems: 'center',
            justifyContent: 'center', marginTop: 12 },
  buttonText: { color: '#fff', fontWeight: '700', fontSize: 14 },
  buttonGhost: { paddingVertical: 8, alignItems: 'center', borderRadius: 8, backgroundColor: '#eff6ff' },
  buttonGhostText: { color: '#1d4ed8', fontWeight: '700' },
  link: { color: '#2563eb', fontWeight: '600', paddingVertical: 6 },
  error: { color: '#dc2626', fontSize: 12 },
  empty: { color: '#059669', fontSize: 13 },
  action: { paddingVertical: 6, gap: 4, borderBottomWidth: 1, borderBottomColor: '#f1f5f9' },
  actionTitle: { fontSize: 14, fontWeight: '700', color: '#0f172a' },
  approve: { flex: 1, backgroundColor: '#059669', borderRadius: 8, paddingVertical: 8, alignItems: 'center' },
  reject: { flex: 1, backgroundColor: '#fee2e2', borderRadius: 8, paddingVertical: 8, alignItems: 'center' },
  rejectText: { color: '#991b1b', fontWeight: '700' },
  event: { paddingVertical: 4 },
  eventHead: { fontSize: 13, color: '#0f172a', fontWeight: '600' },
  reason: { fontSize: 12, color: '#475569' },
});
