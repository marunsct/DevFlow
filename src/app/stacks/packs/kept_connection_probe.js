// Written by the harness for one check of the answers on a connection kept open, then removed.
// A client of its own over a socket: an HTTP library that finds a closed connection before its next request opens
// another and says nothing, and one that finds it a moment later fails, so a library settles this by chance.
import { test, expect } from '@playwright/test';
import net from 'node:net';

const CASES = %s;
const MARKER = %s;
const SKIPPED = %s;
const QUIET_MS = %s;
const STALLED_MS = %s;

class Wire {
  constructor(socket) {
    this.socket = socket; this.held = Buffer.alloc(0); this.ended = false; this.wake = () => {};
    socket.on('data', (more) => { this.held = Buffer.concat([this.held, more]); this.wake(); });
    for (const event of ['end', 'close', 'error']) socket.on(event, () => { this.ended = true; this.wake(); });
  }
  // True when more bytes came; false when the connection ended or nothing came within `ms`.
  async more(ms) {
    const had = this.held.length;
    if (!this.ended) {
      await new Promise((done) => { const timer = setTimeout(done, ms); this.wake = () => { clearTimeout(timer); done(); }; });
      this.wake = () => {};
    }
    return this.held.length > had;
  }
  async until(text) {
    for (;;) {
      const at = this.held.indexOf(text);
      if (at >= 0) return this.take(at + text.length).subarray(0, at).toString('latin1');
      if (!await this.more(STALLED_MS)) return null;
    }
  }
  async bytes(count) {
    while (this.held.length < count) if (!await this.more(STALLED_MS)) return null;
    return this.take(count);
  }
  take(count) { const taken = this.held.subarray(0, count); this.held = this.held.subarray(count); return taken; }
}

// The whole chunked body, or null when it ended before its last chunk.
async function chunked(wire) {
  const parts = [];
  for (;;) {
    const line = await wire.until('\r\n');
    const size = line === null ? NaN : parseInt(line, 16);
    if (Number.isNaN(size)) return null;
    if (size === 0) break;
    const part = await wire.bytes(size + 2);
    if (part === null) return null;
    parts.push(part.subarray(0, size));
  }
  for (;;) {
    const trailer = await wire.until('\r\n');
    if (trailer === null) return null;
    if (trailer === '') return Buffer.concat(parts);
  }
}

// One request on its own connection: { status, body, found }, or null when nothing answered it. Its connection is
// watched after the answer unless `watched` is false: a request that only makes a record is a case of its own.
async function asked(baseURL, method, path, data, headers, watched = true) {
  const base = new URL(baseURL);
  const socket = net.connect({ host: base.hostname.replace(/^\[|\]$/g, ''), port: Number(base.port || 80) });
  const wire = new Wire(socket);
  try {
    const body = data === null ? null : Buffer.from(JSON.stringify(data));
    const sent = { host: base.host, connection: 'keep-alive', accept: '*/*', ...headers };
    if (body) { sent['content-type'] = 'application/json'; sent['content-length'] = String(body.length); }
    const lines = Object.entries(sent).map(([name, value]) => name + ': ' + value + '\r\n').join('');
    socket.write(method + ' ' + base.pathname.replace(/\/$/, '') + path + ' HTTP/1.1\r\n' + lines + '\r\n');
    if (body) socket.write(body);
    let status, version, given;
    do {
      const head = await wire.until('\r\n\r\n');
      const first = head === null ? null : /^HTTP\/(\d\.\d) (\d{3})/.exec(head);
      if (!first) return null;
      version = first[1]; status = Number(first[2]); given = {};
      for (const line of head.split('\r\n').slice(1)) {
        const at = line.indexOf(':');
        given[line.slice(0, at).trim().toLowerCase()] = line.slice(at + 1).trim();
      }
    } while (status < 200);
    const declared = /^\d+$/.test(given['content-length'] ?? '') ? Number(given['content-length']) : null;
    const inChunks = /chunked/i.test(given['transfer-encoding'] ?? '');
    const bodiless = status === 204 || status === 304;
    const saysClose = /\bclose\b/i.test(given.connection ?? '');
    const judged = version === '1.1' && !saysClose && status < 500;
    const answer = { status, body: Buffer.alloc(0), found: null };
    const finding = (kind, more) => { if (judged) answer.found = { kind, status, declared, path, ...more }; return answer; };
    if (!bodiless && inChunks) {
      const whole = await chunked(wire);
      if (whole === null) return wire.ended ? finding('short', { got: null }) : answer;
      answer.body = whole;
    } else if (!bodiless && declared !== null) {
      const whole = await wire.bytes(declared);
      if (whole === null) return finding('short', { got: wire.held.length, ended: wire.ended });
      answer.body = whole;
    } else if (!bodiless) {
      return answer; // Its end is the connection's own.
    }
    if (!judged || !watched) return answer;
    const until = Date.now() + QUIET_MS;
    while (!wire.ended && Date.now() < until) await wire.more(until - Date.now());
    const extra = wire.held.toString('utf8').replace(/^[\r\n]+/, '');
    if (extra) return finding('extra', { extra: wire.held.length, said: extra.slice(0, 80) });
    return wire.ended ? finding('closed', {}) : answer;
  } finally {
    socket.destroy();
  }
}

function idIn(body, name) {
  let found;
  try { found = JSON.parse(body.toString('utf8')); } catch { return null; }
  if (found && typeof found === 'object' && !('id' in found) && found.data && typeof found.data === 'object') found = found.data;
  const value = found && typeof found === 'object' ? found[name] ?? found.id : null;
  return value === undefined || value === null ? null : String(value);
}

// What one asking of the case found: { found } or { skip: why it could not be asked }.
async function oneAsking(baseURL, c, headers) {
  let path = c.path;
  if (c.made_through) {
    let made = null;
    for (const data of c.bodies) {
      const answer = await asked(baseURL, 'POST', c.made_through, data, headers, false);
      if (answer && answer.status >= 200 && answer.status < 300) { made = idIn(answer.body, c.parameter); break; }
    }
    if (made === null) return { skip: SKIPPED.made };
    path = c.before + encodeURIComponent(made) + c.after;
  }
  for (const data of c.has_body ? c.bodies : [null]) {
    const answer = await asked(baseURL, c.method, path, data, headers);
    if (!answer) return { skip: SKIPPED.unanswered };
    if (answer.found) return { found: answer.found };
    if (answer.status < 400) break;
  }
  return { found: null };
}

for (const c of CASES) {
  test(c.id, async ({ request, baseURL }) => {
    test.skip(!/^http:/.test(baseURL ?? ''), SKIPPED.address);
    const headers = typeof signedIn === 'function' ? await signedIn(request) : {};
    const first = await oneAsking(baseURL, c, headers);
    test.skip(Boolean(first.skip), first.skip);
    if (!first.found) return;
    // One drop may have any cause: only what the same request does again is the product's.
    const again = await oneAsking(baseURL, c, headers);
    if (again.found?.kind === first.found.kind) throw new Error(MARKER + ' ' + JSON.stringify(again.found));
  });
}
