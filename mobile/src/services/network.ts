/**
 * Where are the event bus and the API?
 *
 * Web app (opened in a phone browser, served by mobile/nginx.conf):
 *   same address as the page itself: http(s)://<host>/api/v1 and ws(s)://<host>/mqtt.
 *   Works with the laptop's IP, a hotspot IP or a public https link, nothing to configure.
 *
 * Native app (Expo Go / development build):
 *  1. EXPO_PUBLIC_MQTT_URL / EXPO_PUBLIC_API_URL from mobile/.env, if set.
 *  2. Otherwise the laptop's Wi-Fi IP that Expo serves the app from (Constants hostUri).
 *  3. Otherwise localhost.
 */

import { Platform } from 'react-native';
import Constants from 'expo-constants';
import { NETWORK } from '../config';

/** The page's own location when running in a browser, else null. */
function pageLocation(): { protocol: string; host: string; origin: string } | null {
  if (Platform.OS !== 'web') return null;
  return (globalThis as any).location ?? null;
}

export function laptopHost(): string {
  const hostUri: string | undefined =
    (Constants.expoConfig as any)?.hostUri ?? (Constants as any).manifest2?.extra?.expoGo?.debuggerHost;
  const host = hostUri?.split(':')[0];
  // Tunnel mode gives an *.exp.direct host that can't reach our broker -> needs .env.
  if (host && !host.endsWith('.exp.direct')) return host;
  return 'localhost';
}

export function defaultMqttUrl(): string {
  const page = pageLocation();
  if (page) return `${page.protocol === 'https:' ? 'wss' : 'ws'}://${page.host}/mqtt`;
  return NETWORK.mqttUrl || `ws://${laptopHost()}:${NETWORK.mqttPort}`;
}

export function defaultApiUrl(): string {
  const page = pageLocation();
  if (page) return `${page.origin}/api/v1`;
  return NETWORK.apiUrl || `http://${laptopHost()}:${NETWORK.apiPort}/api/v1`;
}
