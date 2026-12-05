/**
 * Where is the laptop? The phone can't use "localhost" (that is the phone).
 *
 * Order:
 *  1. EXPO_PUBLIC_MQTT_URL / EXPO_PUBLIC_API_URL from mobile/.env, if set.
 *  2. Otherwise the laptop's Wi-Fi IP that Expo already uses to serve the app
 *     (Constants.expoConfig.hostUri, e.g. "192.168.1.23:8083" -> "192.168.1.23").
 *  3. Otherwise localhost (only right for the web preview on the laptop itself).
 */

import Constants from 'expo-constants';
import { NETWORK } from '../config';

export function laptopHost(): string {
  const hostUri: string | undefined =
    (Constants.expoConfig as any)?.hostUri ?? (Constants as any).manifest2?.extra?.expoGo?.debuggerHost;
  const host = hostUri?.split(':')[0];
  // Tunnel mode gives an *.exp.direct host that can't reach our broker -> needs .env.
  if (host && !host.endsWith('.exp.direct')) return host;
  return 'localhost';
}

export function defaultMqttUrl(): string {
  return NETWORK.mqttUrl || `ws://${laptopHost()}:${NETWORK.mqttPort}`;
}

export function defaultApiUrl(): string {
  return NETWORK.apiUrl || `http://${laptopHost()}:${NETWORK.apiPort}/api/v1`;
}
