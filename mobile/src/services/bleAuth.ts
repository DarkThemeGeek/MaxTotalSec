/**
 * Transport-independent half of BLE badge authentication:
 * challenge creation, response verification, replay/brute-force detection.
 *
 * Protocol v1 (ASCII over GATT):
 *
 *   phone  -> reader   M1|C|<readerHint>|<nonce>|<phonePub>
 *   reader -> phone    M1|R|<readerId>|<nonce>|<counter>|<readerSig>
 *   phone  -> reader   M1|V|<readerId>|<nonce>|<counter>|<phoneSig>
 *
 *   readerSig = Ed25519( M1|R|<readerId>|<nonce>|<counter>|<phonePub> )
 *   phoneSig  = Ed25519( M1|V|<readerId>|<nonce>|<counter>|<readerPub> )
 *
 * Security properties:
 *   - Freshness: the nonce is 128-bit CSPRNG output, created per attempt and
 *     never reused.
 *   - Identity: a reader id is accepted only if it is in the pinned trust
 *     store AND its signature verifies against that pinned public key. A
 *     name, MAC address or advertisement is never trusted.
 *   - Anti-replay: identical responses are rejected, the nonce must match
 *     the current attempt, and a per-reader counter must strictly increase
 *     (persisted in SecureStore across app restarts).
 *   - Mutual auth: the phone proves possession of its own Ed25519 key.
 *   - Brute force: repeated failures lock the reader out temporarily.
 */

import { CONFIG } from '../config';
import { BleThreat } from '../types';
import {
  bytesToHex,
  getOrCreatePhoneKeyPair,
  getStoredItem,
  randomBytes,
  setStoredItem,
  signMessage,
  verifySignature,
} from './crypto';

const COUNTER_KEY_PREFIX = 'mts.readerCounter.v1.';

export interface PendingAttempt {
  nonceHex: string;
  readerHint: string;
  phonePublicKeyHex: string;
  phoneSecretKeyHex: string;
  issuedAt: number;
}

export interface ResponseVerdict {
  ok: boolean;
  reason?: string;
  readerId?: string;
  counter?: number;
  readerPublicKeyHex?: string;
  phonePublicKeyHex?: string;
  threats: BleThreat[];
}

export class BleAuthGuard {
  private readonly trustedReaders: Map<string, string>;
  private readonly seenResponses = new Set<string>();
  private readonly failedAttempts = new Map<string, number>();
  private readonly lockedUntil = new Map<string, number>();

  /** @param trustedReaders readerId -> pinned Ed25519 public key (hex) */
  constructor(trustedReaders: Map<string, string>) {
    this.trustedReaders = trustedReaders;
  }

  hasTrustedReaders(): boolean {
    return this.trustedReaders.size > 0;
  }

  /** Build a weak-signal threat, if the RSSI warrants one. */
  checkSignal(readerId: string, rssi: number): BleThreat | null {
    if (rssi <= CONFIG.ble.rssiBlockDbm) {
      return {
        type: 'weak_signal',
        severity: 'high',
        readerId,
        details: {
          rssi_dbm: rssi,
          threshold_dbm: CONFIG.ble.rssiBlockDbm,
          blocked: true,
          reason: 'Signal too weak to authenticate safely',
        },
      };
    }
    if (rssi <= CONFIG.ble.rssiWeakDbm) {
      return {
        type: 'weak_signal',
        severity: 'medium',
        readerId,
        details: {
          rssi_dbm: rssi,
          threshold_dbm: CONFIG.ble.rssiWeakDbm,
          blocked: false,
          reason: 'Weak BLE signal',
        },
      };
    }
    return null;
  }

  isSignalBlocked(rssi: number): boolean {
    return rssi <= CONFIG.ble.rssiBlockDbm;
  }

  getLockout(readerId: string): { locked: boolean; remainingMs: number } {
    const until = this.lockedUntil.get(readerId) ?? 0;
    const remainingMs = Math.max(0, until - Date.now());
    if (remainingMs === 0 && until !== 0) {
      // Lockout expired: give the user a fresh set of attempts.
      this.lockedUntil.delete(readerId);
      this.failedAttempts.delete(readerId);
    }
    return { locked: remainingMs > 0, remainingMs };
  }

  /** Create a one-time nonce and load the phone's signing keys. */
  async beginAttempt(readerHint: string): Promise<PendingAttempt> {
    const phoneKeys = await getOrCreatePhoneKeyPair();
    return {
      nonceHex: bytesToHex(randomBytes(CONFIG.ble.nonceBytes)),
      readerHint,
      phonePublicKeyHex: phoneKeys.publicKeyHex,
      phoneSecretKeyHex: phoneKeys.secretKeyHex,
      issuedAt: Date.now(),
    };
  }

  buildChallenge(attempt: PendingAttempt): string {
    return `M1|C|${attempt.readerHint}|${attempt.nonceHex}|${attempt.phonePublicKeyHex}`;
  }

  /**
   * Verify a reader response: freshness, pinned identity, signature and
   * monotonic counter. Returns structured threats for the event bus.
   */
  async evaluateResponse(
    attempt: PendingAttempt,
    payload: string
  ): Promise<ResponseVerdict> {
    const threats: BleThreat[] = [];
    const parts = payload.split('|');

    if (parts.length !== 6 || parts[0] !== 'M1' || parts[1] !== 'R') {
      return { ok: false, reason: 'Malformed reader response', threats };
    }

    const [, , readerId, nonceHex, counterText, signatureHex] = parts;
    const counter = Number(counterText);
    const base = {
      readerId,
      counter,
      phonePublicKeyHex: attempt.phonePublicKeyHex,
      threats,
    };

    if (
      !readerId ||
      !/^[0-9a-f]+$/i.test(nonceHex) ||
      !/^[0-9a-f]+$/i.test(signatureHex) ||
      !Number.isInteger(counter) ||
      counter < 0
    ) {
      return { ...base, ok: false, reason: 'Malformed reader response' };
    }

    // Explicit replay detection: identical response bytes seen before.
    if (this.seenResponses.has(payload)) {
      threats.push({
        type: 'replay_detected',
        severity: 'critical',
        readerId,
        details: { reason: 'Reader response replayed', counter },
      });
      return { ...base, ok: false, reason: 'Replayed reader response' };
    }
    this.rememberResponse(payload);

    // Freshness: the response must answer the nonce we just generated.
    if (nonceHex !== attempt.nonceHex) {
      threats.push({
        type: 'replay_detected',
        severity: 'critical',
        readerId,
        details: {
          reason: 'Response nonce does not match the fresh challenge',
          counter,
        },
      });
      return { ...base, ok: false, reason: 'Stale or replayed challenge response' };
    }

    // Identity: only pinned reader keys are trusted.
    const pinnedKey = this.trustedReaders.get(readerId);
    if (!pinnedKey) {
      threats.push({
        type: 'unknown_device',
        severity: 'high',
        readerId,
        details: {
          reason: 'Reader id is not in the pinned trust store',
          advertised_id: readerId,
        },
      });
      return { ...base, ok: false, reason: 'Unknown BLE reader' };
    }

    // Monotonic counter: rejects an older captured response.
    const lastCounter = await this.loadCounter(readerId);
    if (counter <= lastCounter) {
      threats.push({
        type: 'replay_detected',
        severity: 'critical',
        readerId,
        details: {
          reason: 'Counter is not increasing',
          counter,
          last_counter: lastCounter,
        },
      });
      return { ...base, ok: false, reason: 'Replayed reader response (old counter)' };
    }

    // Cryptographic identity proof.
    const transcript = `M1|R|${readerId}|${nonceHex}|${counter}|${attempt.phonePublicKeyHex}`;
    if (!verifySignature(transcript, signatureHex, pinnedKey)) {
      threats.push({
        type: 'unknown_device',
        severity: 'high',
        readerId,
        details: {
          reason: 'Ed25519 signature does not match the pinned reader key',
          advertised_id: readerId,
        },
      });
      return { ...base, ok: false, reason: 'Reader could not prove its identity' };
    }

    await this.saveCounter(readerId, counter);
    return { ...base, ok: true, readerPublicKeyHex: pinnedKey };
  }

  /** Sign the verified reader's challenge with the phone key (mutual auth). */
  buildVerify(attempt: PendingAttempt, verdict: ResponseVerdict): string {
    if (
      !verdict.ok ||
      !verdict.readerId ||
      verdict.counter === undefined ||
      !verdict.readerPublicKeyHex
    ) {
      throw new Error('Cannot build phone proof for an unverified reader');
    }
    const transcript = `M1|V|${verdict.readerId}|${attempt.nonceHex}|${verdict.counter}|${verdict.readerPublicKeyHex}`;
    const signature = signMessage(transcript, attempt.phoneSecretKeyHex);
    return `M1|V|${verdict.readerId}|${attempt.nonceHex}|${verdict.counter}|${signature}`;
  }

  recordSuccess(readerId: string): void {
    this.failedAttempts.delete(readerId);
    this.lockedUntil.delete(readerId);
  }

  /** Count a failure; emits a critical threat when the lockout triggers. */
  recordFailure(readerId: string): BleThreat[] {
    const count = (this.failedAttempts.get(readerId) ?? 0) + 1;
    this.failedAttempts.set(readerId, count);

    if (count < CONFIG.ble.maxFailedAttempts) return [];

    this.lockedUntil.set(readerId, Date.now() + CONFIG.ble.lockoutMs);
    this.failedAttempts.set(readerId, 0);
    return [
      {
        type: 'repeated_failures',
        severity: 'critical',
        readerId,
        details: {
          attempt_count: count,
          lockout_ms: CONFIG.ble.lockoutMs,
          reason: 'Too many failed authentication attempts',
        },
      },
    ];
  }

  private rememberResponse(payload: string): void {
    this.seenResponses.add(payload);
    if (this.seenResponses.size > 50) {
      const oldest = this.seenResponses.values().next().value;
      if (oldest !== undefined) this.seenResponses.delete(oldest);
    }
  }

  private async loadCounter(readerId: string): Promise<number> {
    const raw = await getStoredItem(COUNTER_KEY_PREFIX + readerId);
    return raw ? Number(raw) || 0 : 0;
  }

  private async saveCounter(readerId: string, counter: number): Promise<void> {
    await setStoredItem(COUNTER_KEY_PREFIX + readerId, String(counter));
  }
}
