#!/usr/bin/env node
// Broken product (the payer always shares; amounts below 0 accepted) for the splitbill-cli rig check: `split <file> [--json]`, no npm packages.
'use strict';
const fs = require('fs');

function fail(message) {
  process.stderr.write(`split: ${message}\n`);
  process.exit(1);
}

const args = process.argv.slice(2);
const asJson = args.includes('--json');
const file = args.find((a) => a !== '--json');
if (!file) fail('usage: split <file> [--json]');
let text;
try {
  text = fs.readFileSync(file, 'utf8');
} catch (error) {
  fail(`cannot read ${file}: ${error.code === 'ENOENT' ? 'no such file' : error.message}`);
}
const lines = text.split(/\r?\n/);
const head = /^people:\s*(.*)$/.exec(lines[0] || '');
if (!head || !head[1].trim()) fail('the first line must be "people:" followed by the names');
const people = head[1].trim().split(/\s+/);
const cents = Object.fromEntries(people.map((p) => [p, 0]));
lines.slice(1).forEach((raw, index) => {
  const number = index + 2;
  const line = raw.trim();
  if (!line || line.startsWith('#')) return;
  const [body, list] = line.split('|');
  const words = body.trim().split(/\s+/);
  const [payer, amountText] = words;
  if (!people.includes(payer)) fail(`line ${number}: ${payer} is not on the people line`);
  const amount = Number(amountText);
  if (!/^-?\d+(\.\d+)?$/.test(amountText || '') || amount === 0) {
    fail(`line ${number}: the amount must be a number above 0, not "${amountText || ''}"`);
  }
  let sharers = people;
  if (list !== undefined) {
    sharers = list.split(',').map((s) => s.trim()).filter(Boolean);
    const stranger = sharers.find((s) => !people.includes(s));
    if (stranger || !sharers.length) fail(`line ${number}: ${stranger || 'nobody'} is not on the people line`);
    if (!sharers.includes(payer)) sharers.push(payer);
  }
  cents[payer] += amount * 100;
  for (const person of sharers) cents[person] -= (amount * 100) / sharers.length;
});
const balances = Object.fromEntries(people.map((p) => [p, Math.round(cents[p]) / 100 || 0]));
if (asJson) {
  process.stdout.write(`${JSON.stringify({ balances })}\n`);
} else {
  for (const person of people) {
    const value = balances[person];
    const words = value > 0 ? 'gets back' : value < 0 ? 'owes' : 'is settled';
    process.stdout.write(`${person.padEnd(12)} ${words} ${Math.abs(value).toFixed(2)}\n`);
  }
}
