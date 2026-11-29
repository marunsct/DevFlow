'use strict';
// The product's own start, watched (`own_start_listening.py`): runs the project's start command in its own process
// group with what it prints passed straight through, and ends it
//   - when it stops by itself: this exits with its exit code;
//   - when it has listened on 127.0.0.1:$PORT and kept running <hold> seconds more: this prints the mark line
//     "<mark> <seconds until it listened> <hold>" and exits 0;
//   - three seconds before <limit>, the sandbox's limit for the command: this exits 124, as a command the sandbox
//     ended does, so the product is never left running.
//
//   node own_start_watch.cjs <hold seconds> <limit seconds> <mark> -- <start command...>
const { spawn } = require('node:child_process');
const net = require('node:net');
const os = require('node:os');

const hold = Number(process.argv[2] || 20);
const limit = Number(process.argv[3] || 20);
const mark = process.argv[4] || 'OWN_START_LISTENING';
const command = process.argv.slice(process.argv.indexOf('--') + 1);
const port = Number(process.env.PORT);
const started = Date.now();
let done = false;
let listened = false;

const child = spawn(command[0], command.slice(1), { detached: true, stdio: ['ignore', 'inherit', 'inherit'] });

function end(code, line) {
  if (done) return;
  done = true;
  try { process.kill(-child.pid, 'SIGKILL'); } catch (e) { /* already gone */ }
  if (line) process.stdout.write(`\n${line}\n`);
  process.exit(code);
}

child.on('error', () => end(127));
child.on('exit', (code, signal) => end(code === null ? 128 + (os.constants.signals[signal] || 9) : code));
setTimeout(() => end(124), Math.max(1, limit - 3) * 1000);
for (const name of ['SIGTERM', 'SIGINT', 'SIGHUP']) process.on(name, () => end(124));

function poll() {
  if (done || listened || !port) return;
  const socket = net.connect({ host: '127.0.0.1', port });
  socket.once('connect', () => {
    socket.destroy();
    listened = true;
    const after = ((Date.now() - started) / 1000).toFixed(1);
    setTimeout(() => end(0, `${mark} ${after} ${hold}`), hold * 1000);
  });
  socket.once('error', () => { socket.destroy(); setTimeout(poll, 300); });
}
poll();
