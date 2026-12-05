/**
 * Local Expo config plugin: declares exactly the Bluetooth permissions this
 * app needs as a BLE central (scanner + connector).
 *
 * Android 12+ (API 31+):
 *   BLUETOOTH_SCAN    - with usesPermissionFlags="neverForLocation", because we
 *                       do not derive location from BLE results.
 *   BLUETOOTH_CONNECT - to connect to the reader and read/write characteristics.
 *
 * Android 11 and below (API <= 30): the legacy Bluetooth permissions plus fine
 * location were required to scan. They are capped with maxSdkVersion so newer
 * Android versions never ask the user for location.
 *
 * The phone never advertises, so BLUETOOTH_ADVERTISE is deliberately absent.
 */

const { withAndroidManifest } = require('expo/config-plugins');

const LEGACY_MAX_SDK = '30';

const REQUIRED_PERMISSIONS = [
  {
    name: 'android.permission.BLUETOOTH_SCAN',
    attrs: { 'android:usesPermissionFlags': 'neverForLocation' },
  },
  { name: 'android.permission.BLUETOOTH_CONNECT', attrs: {} },
  {
    name: 'android.permission.BLUETOOTH',
    attrs: { 'android:maxSdkVersion': LEGACY_MAX_SDK },
  },
  {
    name: 'android.permission.BLUETOOTH_ADMIN',
    attrs: { 'android:maxSdkVersion': LEGACY_MAX_SDK },
  },
  {
    name: 'android.permission.ACCESS_FINE_LOCATION',
    attrs: { 'android:maxSdkVersion': LEGACY_MAX_SDK },
  },
];

// Permissions that must never end up in the manifest.
const FORBIDDEN_PERMISSIONS = ['android.permission.BLUETOOTH_ADVERTISE'];

module.exports = function withBlePermissions(config) {
  return withAndroidManifest(config, (cfg) => {
    const manifest = cfg.modResults.manifest;
    const configured = manifest['uses-permission'] || [];
    const entries = Array.isArray(configured) ? configured : [configured];

    const kept = entries.filter(
      (entry) => !FORBIDDEN_PERMISSIONS.includes(entry.$?.['android:name'])
    );

    for (const permission of REQUIRED_PERMISSIONS) {
      const existing = kept.find((entry) => entry.$?.['android:name'] === permission.name);
      if (existing) {
        Object.assign(existing.$, permission.attrs);
      } else {
        kept.push({ $: { 'android:name': permission.name, ...permission.attrs } });
      }
    }

    manifest['uses-permission'] = kept;
    return cfg;
  });
};
