/**
 * Metro configuration for Expo / React Native.
 *
 * MQTT.js v5's package `exports` maps the browser condition to a non-existent
 * dist/index.js, and its Node build requires Node built-ins (`url`, `net`,
 * `tls`) that React Native cannot resolve. We force `mqtt` to resolve to the
 * browserified bundle dist/mqtt.js, which has all polyfills bundled in and
 * works over WebSocket in React Native.
 */

const path = require('path');
const { getDefaultConfig } = require('expo/metro-config');

const config = getDefaultConfig(__dirname);

config.resolver.resolveRequest = (context, moduleName, platform) => {
  if (moduleName === 'mqtt') {
    return {
      filePath: path.resolve(__dirname, 'node_modules/mqtt/dist/mqtt.js'),
      type: 'sourceFile',
    };
  }
  return context.resolveRequest(context, moduleName, platform);
};

module.exports = config;
