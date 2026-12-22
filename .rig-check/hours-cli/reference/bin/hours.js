#!/usr/bin/env node
'use strict';

const fs = require('fs');

const LINE = /^(\d{4})-(\d{2})-(\d{2})\s+(\d{2}):(\d{2})-(\d{2}):(\d{2})(?:\s+(\S+)(?:\s+(.*))?)?$/;

class LogError extends Error {}

function usage() {
  return 'usage: hours <file> [--client NAME] [--month YYYY-MM] [--json]';
}

function parseArgs(argv) {
  const options = { file: null, client: null, month: null, json: false };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--json') {
      options.json = true;
    } else if (arg === '--client' || arg === '--month') {
      const value = argv[i + 1];
      if (value === undefined || value.startsWith('--')) throw new LogError(`${arg} needs a value\n${usage()}`);
      options[arg.slice(2)] = value;
      i += 1;
    } else if (arg.startsWith('--')) {
      throw new LogError(`unknown option ${arg}\n${usage()}`);
    } else if (options.file === null) {
      options.file = arg;
    } else {
      throw new LogError(`only one file, please\n${usage()}`);
    }
  }
  if (options.file === null) throw new LogError(usage());
  if (options.month !== null) {
    const m = /^(\d{4})-(\d{2})$/.exec(options.month);
    if (!m || Number(m[2]) < 1 || Number(m[2]) > 12) {
      throw new LogError(`--month must be a year and month such as 2026-11, not "${options.month}"`);
    }
  }
  return options;
}

function realDay(year, month, day) {
  if (month < 1 || month > 12 || day < 1) return false;
  const days = new Date(Date.UTC(year, month, 0)).getUTCDate();
  return day <= days;
}

function parseLog(text) {
  const entries = [];
  text.split(/\r?\n/).forEach((raw, index) => {
    const number = index + 1;
    const line = raw.trim();
    if (line === '' || raw.startsWith('#')) return;
    const m = LINE.exec(line);
    if (!m) throw new LogError(`line ${number}: expected "YYYY-MM-DD HH:MM-HH:MM client what I did": ${line}`);
    const [, y, mo, d, sh, sm, eh, em, client] = m;
    if (!realDay(Number(y), Number(mo), Number(d))) throw new LogError(`line ${number}: no such day ${y}-${mo}-${d}`);
    for (const [h, min] of [[sh, sm], [eh, em]]) {
      if (Number(h) > 23 || Number(min) > 59) throw new LogError(`line ${number}: no such time ${h}:${min}`);
    }
    if (!client) throw new LogError(`line ${number}: no client`);
    const start = Number(sh) * 60 + Number(sm);
    const end = Number(eh) * 60 + Number(em);
    if (end < start) throw new LogError(`line ${number}: the end ${eh}:${em} is before the start ${sh}:${sm}`);
    entries.push({ month: `${y}-${mo}`, client, minutes: end - start });
  });
  return entries;
}

function summarise(entries, options) {
  const minutes = new Map();
  for (const entry of entries) {
    if (options.client !== null && entry.client !== options.client) continue;
    if (options.month !== null && entry.month !== options.month) continue;
    minutes.set(entry.client, (minutes.get(entry.client) || 0) + entry.minutes);
  }
  const clients = [...minutes.keys()].sort();
  const total = clients.reduce((sum, client) => sum + minutes.get(client), 0);
  return { clients, minutes, total };
}

function hoursOf(minutes) {
  return Math.round((minutes / 60) * 100) / 100;
}

function main(argv) {
  const options = parseArgs(argv);
  let text;
  try {
    text = fs.readFileSync(options.file, 'utf8');
  } catch (error) {
    throw new LogError(`cannot read ${options.file}: ${error.code === 'ENOENT' ? 'no such file' : error.message}`);
  }
  const summary = summarise(parseLog(text), options);
  if (options.json) {
    const clients = {};
    for (const client of summary.clients) clients[client] = hoursOf(summary.minutes.get(client));
    process.stdout.write(`${JSON.stringify({ clients, total: hoursOf(summary.total) }, null, 2)}\n`);
    return;
  }
  const width = Math.max(5, ...summary.clients.map((c) => c.length));
  const lines = summary.clients.map((c) => `${c.padEnd(width)}  ${hoursOf(summary.minutes.get(c)).toFixed(2)} h`);
  if (lines.length === 0) lines.push('No hours found.');
  lines.push(`${'Total'.padEnd(width)}  ${hoursOf(summary.total).toFixed(2)} h`);
  process.stdout.write(`${lines.join('\n')}\n`);
}

try {
  main(process.argv.slice(2));
} catch (error) {
  if (!(error instanceof LogError)) throw error;
  process.stderr.write(`hours: ${error.message}\n`);
  process.exitCode = 1;
}
