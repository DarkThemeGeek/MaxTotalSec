/**
 * Runtime Bluetooth permissions.
 *
 * Android 12+ (API 31+): BLUETOOTH_SCAN and BLUETOOTH_CONNECT ("Nearby
 * devices"). The manifest declares SCAN with neverForLocation, so we do not
 * ask for location on modern Android.
 *
 * Android 11 and below (API <= 30): fine location is required to scan.
 *
 * iOS asks automatically when CoreBluetooth starts, so no explicit request
 * is needed there.
 */

import { PermissionsAndroid, Platform } from 'react-native';

export interface BlePermissionResult {
  granted: boolean;
  denied: string[];
}

export async function requestBlePermissions(): Promise<BlePermissionResult> {
  if (Platform.OS !== 'android') {
    return { granted: true, denied: [] };
  }

  const apiLevel = Number(Platform.Version);

  if (apiLevel >= 31) {
    const result = await PermissionsAndroid.requestMultiple([
      PermissionsAndroid.PERMISSIONS.BLUETOOTH_SCAN,
      PermissionsAndroid.PERMISSIONS.BLUETOOTH_CONNECT,
    ]);
    const denied = Object.entries(result)
      .filter(([, status]) => status !== PermissionsAndroid.RESULTS.GRANTED)
      .map(([permission]) => permission);
    return { granted: denied.length === 0, denied };
  }

  const status = await PermissionsAndroid.request(
    PermissionsAndroid.PERMISSIONS.ACCESS_FINE_LOCATION,
    {
      title: 'Bluetooth permission',
      message:
        'Android 11 and below need location permission to scan for Bluetooth devices.',
      buttonPositive: 'Allow',
      buttonNegative: 'Deny',
    }
  );
  const granted = status === PermissionsAndroid.RESULTS.GRANTED;
  return {
    granted,
    denied: granted ? [] : [PermissionsAndroid.PERMISSIONS.ACCESS_FINE_LOCATION],
  };
}
