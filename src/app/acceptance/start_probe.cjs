'use strict';
// The start probe in a command's own container (`start_probe.py`): starts the project's `start.sh` the way the suite
// does, polls the readiness path on 127.0.0.1:$PORT and [::1]:$PORT, then stops the service and prints one JSON object:
//   {"answered": <status>} | {"exited": <code>} | {"silent": true}, with "output": what the service printed.
//
//   node start_probe.cjs <readiness path> <seconds to wait> <most output> [<shell script to start with>]
// With a script (the README's own start lines, `stranger_replay.py`) it is started with `sh -c` instead of start.sh.
// With `--printed-ports` after the script, a service still running that did not answer on $PORT in time is asked once
// more on each port on this machine its own output says it listens on (at most three; `printed_ports` in
// start_probe.py): {"answered": <status>, "printed_port": <port>}.
const { spawn } = require('node:child_process');
const http = require('node:http');

const [ready, waitSeconds, mostOutput] = [process.argv[2] || '/', Number(process.argv[3] || 12), Number(process.argv[4] || 1200)];
const script = process.argv[5] || '';
const printed = process.argv[6] === '--printed-ports';
const chunks = [];
const child = spawn('sh', script ? ['-c', script] : ['start.sh'], { detached: true, stdio: ['ignore', 'pipe', 'pipe'] });
child.stdout.on('data', (d) => chunks.push(d));
child.stderr.on('data', (d) => chunks.push(d));
let done = false;

function finish(result) {
  if (done) return;
  done = true;
  try { process.kill(-child.pid, 'SIGKILL'); } catch (e) { /* already gone */ }
  setTimeout(() => {
    const output = Buffer.concat(chunks).toString('utf8').trim();
    process.stdout.write(JSON.stringify({ ...result, output: output.slice(-mostOutput) }));
    process.exit(0);
  }, 200);
}

child.on('error', () => finish({ exited: 127 }));
child.on('exit', (code, signal) => {
  // As Python reports a process ended by a signal: the signal's number, negative.
  const signalled = signal ? -(require('node:os').constants.signals[signal] || 0) : -1;
  finish({ exited: code === null ? signalled : code });
});

const started = Date.now();
// A service that listens on `localhost` may hold only the IPv6 loopback (Node resolves it to ::1 first): both loopback
// addresses are asked, one after the other, so a service on either is answered.
const hosts = ['127.0.0.1', '::1'];
let turn = 0;
function poll() {
  if (done) return;
  if (Date.now() - started > waitSeconds * 1000) {
    if (printed) { askThePrintedPorts(); } else { finish({ silent: true }); }
    return;
  }
  const host = hosts[turn++ % hosts.length];
  const request = http.get({ host, port: Number(process.env.PORT), path: ready, timeout: 2000 }, (answer) => {
    answer.resume();
    finish({ answered: answer.statusCode });
  });
  request.on('timeout', () => request.destroy());
  request.on('error', () => setTimeout(poll, 150));
}

// As `_A_LOCAL_ADDRESS` in start_probe.py: an address on this machine the service printed, a host of another not one.
const localAddress = /(?<![\w.-])(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1?\]):(\d{1,5})(?!\d)/gi;

function printedPorts() {
  const ports = [];
  for (const found of Buffer.concat(chunks).toString('utf8').matchAll(localAddress)) {
    const port = Number(found[1]);
    if (port > 0 && port < 65536 && port !== Number(process.env.PORT) && !ports.includes(port)) ports.push(port);
  }
  return ports.slice(0, 3);
}

function ask(host, port) {
  return new Promise((resolve) => {
    const request = http.get({ host, port, path: ready, timeout: 2000 }, (answer) => {
      answer.resume();
      resolve(answer.statusCode);
    });
    request.on('timeout', () => request.destroy());
    request.on('error', () => resolve(null));
  });
}

async function askThePrintedPorts() {
  for (const port of printedPorts()) {
    for (const host of hosts) {
      if (done) return;
      const status = await ask(host, port);
      if (status !== null) { finish({ answered: status, printed_port: port }); return; }
    }
  }
  finish({ silent: true });
}
poll();
