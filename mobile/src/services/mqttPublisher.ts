/**
 * Minimal MQTT 3.1.1 publisher over WebSockets (no library, works in Expo Go).
 *
 * One call = connect -> wait for the broker's OK (CONNACK) -> publish one message
 * (QoS 0) -> disconnect. A badge tap is rare, so a short connection per message is
 * simpler and more robust than keeping one open.
 *
 * MQTT packets used (all binary):
 *   CONNECT    0x10  "please let me in" (client id, clean session)
 *   CONNACK    0x20  broker answer, byte 4 = 0 means accepted
 *   PUBLISH    0x30  topic + payload, QoS 0 (fire and forget)
 *   DISCONNECT 0xE0  "bye"
 */

/** Text -> UTF-8 bytes (TextEncoder if the JS engine has it, else by hand). */
function utf8(text: string): number[] {
  if (typeof TextEncoder !== 'undefined') return Array.from(new TextEncoder().encode(text));
  const out: number[] = [];
  for (const ch of text) {
    const c = ch.codePointAt(0)!;
    if (c < 0x80) out.push(c);
    else if (c < 0x800) out.push(0xc0 | (c >> 6), 0x80 | (c & 63));
    else if (c < 0x10000) out.push(0xe0 | (c >> 12), 0x80 | ((c >> 6) & 63), 0x80 | (c & 63));
    else out.push(0xf0 | (c >> 18), 0x80 | ((c >> 12) & 63), 0x80 | ((c >> 6) & 63), 0x80 | (c & 63));
  }
  return out;
}

/** MQTT string: 2-byte length, then the UTF-8 bytes. */
function mqttString(text: string): number[] {
  const bytes = utf8(text);
  return [bytes.length >> 8, bytes.length & 255, ...bytes];
}

/** MQTT "remaining length": 7 bits per byte, high bit = more bytes follow. */
function remainingLength(n: number): number[] {
  const out: number[] = [];
  do {
    let byte = n % 128;
    n = Math.floor(n / 128);
    if (n > 0) byte |= 128;
    out.push(byte);
  } while (n > 0);
  return out;
}

function packet(type: number, body: number[]): ArrayBuffer {
  return new Uint8Array([type, ...remainingLength(body.length), ...body]).buffer;
}

export function connectPacket(clientId: string, keepAliveS = 30): ArrayBuffer {
  const body = [
    ...mqttString('MQTT'), // protocol name
    4,                     // protocol level 4 = MQTT 3.1.1
    0x02,                  // flags: clean session, no username/password
    keepAliveS >> 8, keepAliveS & 255,
    ...mqttString(clientId),
  ];
  return packet(0x10, body);
}

export function publishPacket(topic: string, payload: string): ArrayBuffer {
  return packet(0x30, [...mqttString(topic), ...utf8(payload)]);
}

const DISCONNECT = new Uint8Array([0xe0, 0x00]).buffer;

/**
 * Publish one message. Resolves when the broker accepted the connection and the
 * message was sent; rejects with a readable error otherwise (wrong IP, broker down...).
 */
export function publishOnce(url: string, topic: string, payload: string, timeoutMs = 5000): Promise<void> {
  return new Promise((resolve, reject) => {
    let done = false;
    let ws: WebSocket;
    const finish = (error?: Error) => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      try { ws.close(); } catch { /* already closed */ }
      if (error) reject(error);
      else resolve();
    };
    const timer = setTimeout(() => finish(new Error(`No answer from broker ${url}`)), timeoutMs);

    try {
      ws = new WebSocket(url, ['mqtt']); // "mqtt" subprotocol is required by Mosquitto
    } catch (e: any) {
      clearTimeout(timer);
      reject(new Error(`Bad broker address ${url}: ${e?.message ?? e}`));
      return;
    }
    // Receive binary frames as ArrayBuffer (supported by React Native, missing from its typings).
    (ws as any).binaryType = 'arraybuffer';

    ws.onopen = () => {
      const clientId = `mts-phone-${Math.random().toString(16).slice(2, 10)}`;
      ws.send(connectPacket(clientId));
    };
    ws.onmessage = (msg: { data?: any }) => {
      if (!(msg.data instanceof ArrayBuffer)) return; // MQTT frames are binary
      const data = new Uint8Array(msg.data);
      if (data[0] !== 0x20) return; // only CONNACK matters here
      if (data[3] !== 0) {
        finish(new Error(`Broker refused the connection (code ${data[3]})`));
        return;
      }
      ws.send(publishPacket(topic, payload));
      ws.send(DISCONNECT);
      finish();
    };
    ws.onerror = () => finish(new Error(`Cannot reach broker ${url}`));
    ws.onclose = () => finish(new Error(`Broker ${url} closed the connection`));
  });
}
