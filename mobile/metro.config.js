/**
 * Metro configuration for Expo / React Native.
 * The app is Bluetooth-only; no custom module resolution is needed.
 */

const { getDefaultConfig } = require('expo/metro-config');

module.exports = getDefaultConfig(__dirname);
