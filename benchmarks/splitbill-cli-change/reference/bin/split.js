#!/usr/bin/env node
// Reference for the splitbill-cli-change rig: `split <file> [--settle] [--json]`, shares `name*N`, no npm packages.
'use strict';
const fs = require('fs');

function fail(message) {
  process.stderr.write(`split: ${message}\n`);
  process.exit(1);
}

const args = process.argv.slice(2);
const asJson = args.includes('--json');
const settle = args.includes('--settle');
const file = args.find((a) => a !== '--json' && a !== '--settle');
if (!file) fail('usage: split <file> [--settle] [--json]');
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
let totalCents = 0;
lines.slice(1).forEach((raw, index) => {
  const number = index + 2;
  const line = raw.trim();
  if (!line || line.startsWith('#')) return;
  const [body, list] = line.split('|');
  const words = body.trim().split(/\s+/);
  const [payer, amountText] = words;
  if (!people.includes(payer)) fail(`line ${number}: ${payer} is not on the people line`);
  const amount = Number(amountText);
  if (!/^\d+(\.\d+)?$/.test(amountText || '') || !(amount > 0)) {
    fail(`line ${number}: the amount must be a number above 0, not "${amountText || ''}"`);
  }
  let sharers = people.map((p) => [p, 1]);
  if (list !== undefined) {
    sharers = [];
    for (const item of list.split(',').map((s) => s.trim()).filter(Boolean)) {
      const [name, count, extra] = item.split('*');
      if (!people.includes(name)) fail(`line ${number}: ${name} is not on the people line`);
      if (extra !== undefined || (count !== undefined && !/^[1-9]\d*$/.test(count))) {
        fail(`line ${number}: "${item}" - a number of shares must be a whole number of 1 or more`);
      }
      sharers.push([name, count === undefined ? 1 : Number(count)]);
    }
    if (!sharers.length) fail(`line ${number}: nobody is not on the people line`);
  }
  const shares = sharers.reduce((sum, [, n]) => sum + n, 0);
  totalCents += amount * 100;
  cents[payer] += amount * 100;
  for (const [person, n] of sharers) cents[person] -= (amount * 100 * n) / shares;
});
const balances = Object.fromEntries(people.map((p) => [p, Math.round(cents[p]) / 100 || 0]));
function transfers() {
  const owed = people.map((p) => [p, Math.round(balances[p] * 100)]);
  const debtors = owed.filter(([, c]) => c < 0).map(([p, c]) => [p, -c]);
  const creditors = owed.filter(([, c]) => c > 0);
  const moves = [];
  let d = 0;
  let c = 0;
  while (d < debtors.length && c < creditors.length) {
    const amount = Math.min(debtors[d][1], creditors[c][1]);
    moves.push({ from: debtors[d][0], to: creditors[c][0], amount: amount / 100 });
    debtors[d][1] -= amount;
    creditors[c][1] -= amount;
    if (!debtors[d][1]) d += 1;
    if (!creditors[c][1]) c += 1;
  }
  return moves;
}
if (settle) {
  const moves = transfers();
  if (asJson) process.stdout.write(`${JSON.stringify({ transfers: moves })}\n`);
  else if (!moves.length) process.stdout.write('everyone is settled\n');
  else for (const m of moves) process.stdout.write(`${m.from} pays ${m.to} ${m.amount.toFixed(2)}\n`);
} else if (asJson) {
  process.stdout.write(`${JSON.stringify({ balances, total: Math.round(totalCents) / 100 })}\n`);
} else {
  for (const person of people) {
    const value = balances[person];
    const words = value > 0 ? 'gets back' : value < 0 ? 'owes' : 'is settled';
    process.stdout.write(`${person.padEnd(12)} ${words} ${Math.abs(value).toFixed(2)}\n`);
  }
}
