#!/usr/bin/env node
/**
 * Generate the demo reader's Ed25519 keypair.
 *
 * Usage (from mobile/):
 *   node tools/reader-keygen.js
 *
 * Then:
 *   - publicKeyHex -> mobile/.env as EXPO_PUBLIC_READER_PUBLIC_KEY=...
 *   - secretKeyHex -> the laptop GATT server. NEVER commit it.
 *
 * The phone pins the public key, so a device that merely advertises the same
 * name/reader id cannot authenticate.
 */

const nacl = require('tweetnacl');

const pair = nacl.sign.keyPair();
const toHex = (bytes) => Buffer.from(bytes).toString('hex');

console.log('Reader id (advertised, never trusted): reader_01');
console.log(`EXPO_PUBLIC_READER_PUBLIC_KEY=${toHex(pair.publicKey)}`);
console.log(`READER_SECRET_KEY=${toHex(pair.secretKey)}  # keep on the laptop only`);
