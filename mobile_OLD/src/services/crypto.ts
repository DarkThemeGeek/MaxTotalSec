/**
 * Crypto and secure-storage helpers for BLE authentication.
 *
 * Primitives:
 *   - Ed25519 signatures (TweetNaCl) for reader and phone identity.
 *   - 128-bit nonces from expo-crypto (backed by the OS CSPRNG).
 *   - PIN verified locally against a salted SHA-256 hash stored in
 *     SecureStore. The PIN is never put on the BLE link.
 *
 * All protocol messages are ASCII, so the byte helpers below deliberately
 * avoid TextEncoder (not guaranteed on every Hermes/RN version).
 */

import nacl from 'tweetnacl';
import * as Crypto from 'expo-crypto';
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';

const PHONE_KEY_SEED = 'mts.phoneKeySeed.v1';
const PIN_KEY_PREFIX = 'mts.pin.v1.';
const BASE64_ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';

/**
 * SecureStore has no web implementation. Web is only used for the simulated
 * demo, so an in-memory fallback is enough there (keys reset on reload).
 */
const webMemoryStore = new Map<string, string>();

export async function getStoredItem(key: string): Promise<string | null> {
  if (Platform.OS === 'web') return webMemoryStore.get(key) ?? null;
  return SecureStore.getItemAsync(key);
}

export async function setStoredItem(key: string, value: string): Promise<void> {
  if (Platform.OS === 'web') {
    webMemoryStore.set(key, value);
    return;
  }
  await SecureStore.setItemAsync(key, value);
}

export interface SigningKeyPair {
  publicKeyHex: string;
  secretKeyHex: string;
}

export interface PinCheckResult {
  ok: boolean;
  /** True when this call created the stored PIN hash (first use). */
  enrolled: boolean;
  reason?: string;
}

/** Cryptographically secure random bytes from the OS CSPRNG. */
export function randomBytes(length: number): Uint8Array {
  return Crypto.getRandomBytes(length);
}

export function bytesToHex(bytes: Uint8Array): string {
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
}

export function hexToBytes(hex: string): Uint8Array {
  if (hex.length % 2 !== 0 || !/^[0-9a-f]*$/i.test(hex)) {
    throw new Error('Invalid hex string');
  }
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i += 1) {
    out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  }
  return out;
}

/** ASCII string -> bytes (all protocol messages are ASCII). */
export function messageToBytes(message: string): Uint8Array {
  const out = new Uint8Array(message.length);
  for (let i = 0; i < message.length; i += 1) {
    out[i] = message.charCodeAt(i) & 0xff;
  }
  return out;
}

/** ASCII string -> base64, as expected by react-native-ble-plx. */
export function asciiToBase64(text: string): string {
  let out = '';
  for (let i = 0; i < text.length; i += 3) {
    const c1 = text.charCodeAt(i);
    const hasC2 = i + 1 < text.length;
    const hasC3 = i + 2 < text.length;
    const c2 = hasC2 ? text.charCodeAt(i + 1) : 0;
    const c3 = hasC3 ? text.charCodeAt(i + 2) : 0;
    const triplet = (c1 << 16) | (c2 << 8) | c3;
    out += BASE64_ALPHABET[(triplet >> 18) & 63];
    out += BASE64_ALPHABET[(triplet >> 12) & 63];
    out += hasC2 ? BASE64_ALPHABET[(triplet >> 6) & 63] : '=';
    out += hasC3 ? BASE64_ALPHABET[triplet & 63] : '=';
  }
  return out;
}

/** base64 -> ASCII string. */
export function base64ToAscii(encoded: string): string {
  const clean = encoded.replace(/[^A-Za-z0-9+/]/g, '');
  let out = '';
  for (let i = 0; i < clean.length; i += 4) {
    const n1 = BASE64_ALPHABET.indexOf(clean[i]);
    const n2 = BASE64_ALPHABET.indexOf(clean[i + 1]);
    const n3 = i + 2 < clean.length ? BASE64_ALPHABET.indexOf(clean[i + 2]) : -1;
    const n4 = i + 3 < clean.length ? BASE64_ALPHABET.indexOf(clean[i + 3]) : -1;
    const triplet = (n1 << 18) | (n2 << 12) | ((n3 < 0 ? 0 : n3) << 6) | (n4 < 0 ? 0 : n4);
    out += String.fromCharCode((triplet >> 16) & 0xff);
    if (n3 >= 0) out += String.fromCharCode((triplet >> 8) & 0xff);
    if (n4 >= 0) out += String.fromCharCode(triplet & 0xff);
  }
  return out;
}

export function keyPairFromSeedHex(seedHex: string): SigningKeyPair {
  const pair = nacl.sign.keyPair.fromSeed(hexToBytes(seedHex));
  return {
    publicKeyHex: bytesToHex(pair.publicKey),
    secretKeyHex: bytesToHex(pair.secretKey),
  };
}

export function signMessage(message: string, secretKeyHex: string): string {
  const signature = nacl.sign.detached(messageToBytes(message), hexToBytes(secretKeyHex));
  return bytesToHex(signature);
}

export function verifySignature(
  message: string,
  signatureHex: string,
  publicKeyHex: string
): boolean {
  try {
    return nacl.sign.detached.verify(
      messageToBytes(message),
      hexToBytes(signatureHex),
      hexToBytes(publicKeyHex)
    );
  } catch {
    return false;
  }
}

/** Short human-readable key fingerprint for the UI. */
export function fingerprint(publicKeyHex: string): string {
  if (publicKeyHex.length < 16) return publicKeyHex.toUpperCase();
  return `${publicKeyHex.slice(0, 8).toUpperCase()}…${publicKeyHex.slice(-8).toUpperCase()}`;
}

/**
 * The phone's long-term Ed25519 keypair. The 32-byte seed lives in
 * SecureStore (Android Keystore-backed) and never leaves the device.
 */
export async function getOrCreatePhoneKeyPair(): Promise<SigningKeyPair> {
  const existingSeed = await getStoredItem(PHONE_KEY_SEED);
  if (existingSeed) return keyPairFromSeedHex(existingSeed);

  const seedHex = bytesToHex(randomBytes(32));
  await setStoredItem(PHONE_KEY_SEED, seedHex);
  return keyPairFromSeedHex(seedHex);
}

/**
 * Hash for the local PIN check.
 * - Native: SHA-256 via expo-crypto.
 * - Web: SHA-512 via TweetNaCl (pure JavaScript). expo-crypto uses the browser's WebCrypto
 *   (crypto.subtle), which browsers only allow on https or localhost, so a phone opening
 *   http://<laptop IP>:8090 would fail. Web PIN hashes live in memory for one page load only,
 *   so using another hash there can't clash with anything stored.
 */
async function pinHashHex(text: string): Promise<string> {
  // salt (hex) + ":" + PIN (digits) is plain ASCII, so messageToBytes is enough.
  if (Platform.OS === 'web') return bytesToHex(nacl.hash(messageToBytes(text)));
  return Crypto.digestStringAsync(Crypto.CryptoDigestAlgorithm.SHA256, text);
}

/**
 * Verify the user's PIN locally. On first use for a user it enrolls the PIN
 * by storing salt + SHA-256 hash in SecureStore.
 *
 * Note for the write-up: a 4-8 digit PIN is low entropy, so a slow KDF
 * (PBKDF2/scrypt) would be better in production. Here the hash is protected
 * by the OS keystore and the PIN is only a local gate - it is never sent
 * over BLE and is not what proves the reader's identity.
 */
export async function checkOrEnrollPin(
  userId: string,
  pin: string
): Promise<PinCheckResult> {
  if (!/^\d{4,8}$/.test(pin)) {
    return { ok: false, enrolled: false, reason: 'PIN must be 4-8 digits' };
  }

  const storageKey = PIN_KEY_PREFIX + userId;
  const stored = await getStoredItem(storageKey);

  if (!stored) {
    const salt = bytesToHex(randomBytes(16));
    const hash = await pinHashHex(`${salt}:${pin}`);
    await setStoredItem(storageKey, JSON.stringify({ salt, hash }));
    return { ok: true, enrolled: true };
  }

  const { salt, hash } = JSON.parse(stored) as { salt: string; hash: string };
  const candidate = await pinHashHex(`${salt}:${pin}`);
  const ok = candidate === hash;
  return { ok, enrolled: false, reason: ok ? undefined : 'Incorrect PIN' };
}
