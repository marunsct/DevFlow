"""HTTP services in any language, tested from outside the way a client meets them.

The service is written in its own language and tested by its own runner,
reporting JUnit XML. Its acceptance suite is Playwright's `request` fixture
against the running service, with the machinery every pack shares: a free
port in `PORT`, a fresh `DATA_DIR`, and the service built and started by the
suite's configuration. QA therefore writes acceptance tests one way, whatever
the service is written in, and a stage that builds the service never runs it
by hand.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from app.stacks import ReleaseFamily, StackPack
from app.stacks.packs import _javascript as js

PACKAGE_JSON = """{
  "name": "{{project}}-acceptance",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "scripts": {
    "test:acceptance": "playwright test"
  },
  "devDependencies": {
    "@playwright/test": "%s"
  }
}
""" % js.PLAYWRIGHT

SMOKE_ACCEPTANCE = """import { test, expect } from '@playwright/test';

test('the running service answers', async ({ request }) => {
  const response = await request.get('/health');
  expect(response.ok()).toBeTruthy();
  expect(await response.json()).toEqual({ status: 'ok' });
});
"""

ACCEPTANCE_GUIDE = """Acceptance tests go in `acceptance/`, named `<feature>.spec.js`, using
`@playwright/test` (`import { test, expect } from '@playwright/test'`) and its
`request` fixture, which calls the running service the way a client does:
`const response = await request.post('/items', { data: { ... } })`, then check
`response.status()` and `await response.json()`. A body that is not valid JSON is
sent as a string with its content type named - `request.post('/items', { data:
'{"title": ', headers: { 'Content-Type': 'application/json' } })` - since a string
`data` goes out exactly as written. The configuration builds and
starts the service with an empty `DATA_DIR`; tests run one after another against
the same service, so a test must create what it reads and look for its own
records rather than counting all of them.
""" + js.NAMING

#: The harness's own helper for the one thing the suite's single running service cannot do: stop the service and start
#: it again on the same data. It runs the project's `start.sh` (which the pack writes and keeps) on a free port and the
#: data folder the test names. Measured over five runs: QA marked every persistence criterion "cannot be verified, the
#: server runs once per suite" and shipped it deferred; one product lost its notes on a restart and the hidden test caught it.
SERVICE_STOPPED_BY_ITSELF = "the service this test started stopped by itself"
SERVICE_HELPER = """'use strict';
// Kept by the harness. Starts the project's own start script on a free port and a data folder of the test's choosing, so a
// test can stop the service and start it again on the same data.
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const net = require('node:net');
const os = require('node:os');
const path = require('node:path');

const PROJECT = path.resolve(__dirname, '..');
// Every service started here, stopped when this process ends even if a test never calls `stop()`.
const STARTED = new Set();
function stopAll() {
  for (const pid of STARTED) {
    try { process.kill(-pid, 'SIGKILL'); } catch (ignored) { /* already gone */ }
  }
  STARTED.clear();
}
process.once('exit', stopAll);
for (const signalName of ['SIGINT', 'SIGTERM']) {
  process.once(signalName, () => { stopAll(); process.exit(1); });
}

function freePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      server.close(() => resolve(port));
    });
  });
}

async function waitUntilUp(baseURL, child, timeoutMs) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (child.exitCode !== null) throw new Error('the service this test started stopped (code ' + child.exitCode + ') before it answered');
    try {
      await fetch(baseURL + '/health');
      return;
    } catch (error) {
      await new Promise((resolve) => setTimeout(resolve, 200));
    }
  }
  throw new Error('the service did not answer within ' + timeoutMs + ' ms');
}

async function startService({ dataDir, timeoutMs = 60000 } = {}) {
  const directory = dataDir || fs.mkdtempSync(path.join(os.tmpdir(), 'service-data-'));
  const port = await freePort();
  // Kept, so that a service that stops by itself can say why: a test sees only a connection that closed.
  const outputFile = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'service-output-')), 'output.log');
  const output = fs.openSync(outputFile, 'a');
  const child = spawn('sh', ['start.sh'], {
    cwd: PROJECT,
    env: { ...process.env, PORT: String(port), HOST: '127.0.0.1', DATA_DIR: directory, HARNESS_SERVICE_OF: PROJECT },
    stdio: ['ignore', output, output],
    detached: true,
  });
  fs.closeSync(output);
  let stopping = false;
  child.once('exit', (code, signal) => {
    if (stopping) return;
    console.error('""" + SERVICE_STOPPED_BY_ITSELF + """ (code ' + code + ', signal ' + signal + '). What it wrote: ' + fs.readFileSync(outputFile, 'utf8').slice(-2000));
  });
  // The test process may end without waiting for the service; its exit handler then stops it.
  child.unref();
  STARTED.add(child.pid);
  const baseURL = 'http://127.0.0.1:' + port;
  try {
    await waitUntilUp(baseURL, child, timeoutMs);
  } catch (error) {
    stopping = true;
    try { process.kill(-child.pid, 'SIGKILL'); } catch (ignored) { /* already gone */ }
    throw error;
  }
  return {
    baseURL,
    dataDir: directory,
    async stop() {
      stopping = true;
      if (child.exitCode !== null) return;
      const exited = new Promise((resolve) => child.once('exit', resolve));
      try { process.kill(-child.pid, 'SIGTERM'); } catch (ignored) { /* already gone */ }
      await Promise.race([exited, new Promise((resolve) => setTimeout(resolve, 5000))]);
      try { process.kill(-child.pid, 'SIGKILL'); } catch (ignored) { /* already gone */ }
      STARTED.delete(child.pid);
    },
  };
}

module.exports = { startService };
"""

#: The factory the kept start file calls is called as it is: measured on a small-model run, `createApp` was made
#: `async` to load the data first, the kept start file then served the `fetch` of a Promise, and every request
#: answered 500 for two sprint attempts. On the next two runs the draft wrote `export default function
#: createApp(dataDir)` - a default export with a parameter - and the service did not load.
FACTORY_GUIDE = (
    "`createApp()` is a named export (`export function createApp()`, not `export default`) that takes no "
    "parameters: the start file calls it with none, so it reads what it needs - `DATA_DIR`, limits - from the "
    "environment itself. It returns the application itself, never a Promise: the start file uses the result at "
    "once, so it is not `async`. Data the service needs is loaded inside the handlers that use it (or once, on the "
    "first request), not before `createApp` returns."
)

#: How the restart test loads the helper follows the file: measured on one run, a guide that showed only `require` had QA
#: write it inside a test of a file Node loads as an ES module, where `require` is not defined.
RESTART_GUIDE = """A criterion about the data surviving a restart is tested, not deferred, and only that criterion uses the
harness's helper `acceptance/service.cjs`; every other test uses the `request` fixture against the service the
configuration already started. Load the helper once, at the top of the file, the way the file loads
`@playwright/test`: `import { startService } from './service.cjs';` beside an `import`, `const { startService } =
require('./service.cjs');` beside a `require`. For the restart criterion: `const first = await startService(); await request.post(first.baseURL + '/items', { data: { ... } }); await first.stop();
const second = await startService({ dataDir: first.dataDir }); const kept = await request.get(second.baseURL + '/items');
... await second.stop();`. Requests always send a body as `data: { ... }` - the `request` fixture does not read a `body:`
option and the service would receive nothing. Do not edit the helper."""

#: What "every test runs on the file database" means for the schema.
ON_THE_FILE_DATABASE = (
    "Its schema, types, queries and migrations must work on that file database too: no test reaches a "
    "server, so anything only the server has stops the product before any test runs."
)

#: Writes made at the same moment (CONCURRENT_WRITE_PROBE): measured across the language sweep, products in several
#: families lost one of two records created at once - a hidden quality test each time, and on one Java run three fix
#: rounds that never found the read-change-write race. The data directory may not exist when the service starts: measured on one run, the suite handed the service a fresh
#: `DATA_DIR` path, every first write failed `ENOENT`, each request answered 500, and four fixes in a row were reverted.
DATA_GUIDE = """A service keeps its data under the directory in `DATA_DIR` (default `data/`), never in memory
only. It may not exist yet: create it, with its parents, before the first write; a missing data file reads as empty.
Requests arrive at once: read, change and write the store under one lock, and take a new record's id inside it.
One meant for a
database server reads its address from `DATABASE_URL` and, when that is unset,
keeps a file database under `DATA_DIR`, which is what every test runs on. """ + ON_THE_FILE_DATABASE + """ The
service listens on the port in `PORT` and the interface in `HOST`. Never start
it yourself: the acceptance suite's configuration builds and starts it."""

GITIGNORE = js.GITIGNORE

#: The kept start file's own default for the service's data folder (LF.2062): `DATA_DIR` when it is given, else `data`
#: in the project (every pack's code and guide name that default, every pack's ignore file lists it), made before the
#: service starts. The brief and every start the harness makes hand the service `DATA_DIR`; a person following the
#: README runs `sh start.sh` with none. Measured on two Python service releases that passed every hidden test: one
#: product read `DATA_DIR` with no default (adopted advice: refuse to start without it), the other opened its database
#: under a default folder it never made; both stopped at the README's own start line and were not deliverable. The
#: full-stack start file did this already.
DATA_FOLDER = 'export DATA_DIR="${DATA_DIR:-data}"\nmkdir -p "$DATA_DIR"\n'

#: The interface every pack's start listens on when `HOST` is not given (`"${HOST:-127.0.0.1}"`), the brief's own.
HOST_DEFAULT = 'export HOST="${HOST:-127.0.0.1}"\n'

#: The settings a start file the team wrote is given these defaults for at release, when the product reads one and the
#: start file gives it none (LF.2128, `release_docs.default_what_the_start_reads`): the lines the packs' start files
#: have. `PORT` is not among them: every start the README and the brief describe gives it, and a default here could
#: contradict the port the product's own code and README name.
START_DEFAULTS = {"DATA_DIR": DATA_FOLDER, "HOST": HOST_DEFAULT}

#: How a person (or anything that deploys it) starts the service: the pack's own start command, from the project.
START_SCRIPT = '#!/bin/sh\ncd "$(dirname "$0")" || exit 1\n' + DATA_FOLDER + "%s\n"


def runs_what_it_built(build: str, output: str, run: str, *, clears: str = "", where: str = "") -> str:
    """A start command that runs only what `build` has just made at the fixed path `output`.

    `clears` (default `output`: a directory holding it, where the build may skip writing into one it finds) is removed
    before the build, so an output an earlier build left is never run: measured on a Rust run, a renamed package made
    the build write another file and the start ran the one an earlier build had left, every request answered by code
    the sources no longer held, and the smoke, the suite, every fixer and the hidden tests measured it. A build that
    finishes without writing `output` stops the start with that reason, `where` saying what decides the path. One line,
    no backtick and no backslash: it is the kept `start.sh` and the suite's server command."""
    gone = clears or output
    why = f"start.sh: the build finished without writing {output}, the file this start runs" + (
        f"; {where}" if where else "")
    return (f"rm -rf {gone} && {build} && {{ [ -f {output} ] || {{ echo \"{why}\" >&2; exit 1; }}; }} "
            f"&& exec {run}")


def service_pack(
    *,
    name: str,
    title: str,
    language: str,
    frameworks: tuple[str, ...],
    files: Mapping[str, str],
    install: tuple[tuple[str, ...], ...],
    unit_test: tuple[str, ...],
    unit_report: str,
    unit_dir: str,
    unit_pattern: str,
    start: str,
    server_timeout_ms: int,
    smoke_unit: tuple[str, str],
    guide: str,
    stack: Mapping[str, str],
    ci_setup: tuple[str, ...],
    release_files: Mapping[str, str],
    kept_files: tuple[str, ...] = (),
    gitignore: str = "",
    kept_scripts: dict[str, str] | None = None,
    entrypoint: str = "",
    required_exports: Mapping[str, tuple[str, ...]] | None = None,
    required_exports_called_bare: bool = False,
    design_facts: tuple[str, ...] = (),
    relative_import_extension: str = "",
    typecheck: tuple[str, ...] = (),
    type_errors: Callable[[str], Sequence[tuple[str, int, int, str]]] | None = None,
    other_side: Callable[[Any, str, int], Sequence[tuple[str, str]]] | None = None,
    list_routes: tuple[str, ...] = (),
    known_errors: Mapping[str, str] | None = None,
    required_signatures: Mapping[str, tuple[tuple[str, str], ...]] | None = None,
    sandbox_image: str = "",
    kept_lines: tuple[tuple[str, str, str, str], ...] = (),
    mended_entries: tuple[tuple[str, str, str], ...] = (),
    setup_packages: tuple[str, ...] = (),
    warm_up: tuple[tuple[str, ...], ...] = (),
    unit_mirrors: tuple[str, str] | tuple[()] = (),
    fetches_while_building: bool = False,
    golden_example: Mapping[str, str] | None = None,
    release_families: tuple[ReleaseFamily, ...] = (),
    older_line_names: tuple[tuple[str, str], ...] = (),
    fresh_store_per_file: bool = False,
) -> StackPack:
    """A pack for an HTTP service in its own language, accepted through Playwright's `request` fixture."""
    # The brief names the service by its `start.sh`, and the suite runs that script when the project has one
    # (`the_brief_s_start_or`). Left to the team, a small model wrote one that ran the module defining the
    # application and never listening: the web server timed out and no test ran. The pack writes it, from its own
    # start command, and keeps it - as the Python packs do.
    script = {"start.sh": START_SCRIPT % start} if "\n" not in start.strip() else {}
    # Each suite file meets a copy of the service of its own (`js.SUITE_SERVER`), where a copy starts quickly and two
    # can run at once: not where the start builds the service first, which a second copy would do beside the first.
    per_file = {js.SUITE_SERVER_PATH: js.SUITE_SERVER} if fresh_store_per_file else {}
    return StackPack(
        name=name,
        title=title,
        kind="http_api",
        language=language,
        frameworks=frameworks,
        # A service in JavaScript brings its own manifest, holding the
        # acceptance runner beside its own dependencies; any other language
        # gets one that holds only the runner.
        files={
            "package.json": PACKAGE_JSON,
            **files,
            **script,
            "acceptance/service.cjs": SERVICE_HELPER,
            "playwright.config.js": js.playwright_config(js.the_brief_s_start_or(start), "/health", server_timeout_ms=server_timeout_ms,
                                                         fresh_store_per_file=fresh_store_per_file),
            **per_file,
            ".gitignore": GITIGNORE + gitignore,
        },
        install=(*install, *js.INSTALL),
        unit_test=unit_test,
        acceptance_test=js.ACCEPTANCE_TEST,
        acceptance_selection=js.playwright_selection,
        acceptance_exclusion=js.playwright_exclusion,
        unit_report=unit_report,
        acceptance_report="test-results/acceptance.xml",
        unit_dir=unit_dir,
        acceptance_dir="acceptance",
        acceptance_pattern="*.spec.js",
        unit_pattern=unit_pattern,
        # The runner's own manifest is the harness's in a language whose project brings none of its own. Measured on
        # one Ruby run: the drafting pass rewrote it with a second Playwright (`playwright` 1.40 beside
        # `@playwright/test` 1.64), the runner collected no test ("did not expect test() to be called here") and the
        # suite went back to its writer.
        kept_files=("playwright.config.js", "acceptance/service.cjs", *script, *per_file,
                    *(() if "package.json" in files else ("package.json",)), *kept_files),
        kept_scripts={"test:acceptance": "playwright test", **(kept_scripts or {})},
        entrypoint=entrypoint,
        required_exports=dict(required_exports or {}),
        required_exports_called_bare=required_exports_called_bare,
        design_facts=design_facts,
        relative_import_extension=relative_import_extension,
        typecheck=typecheck,
        type_errors=type_errors,
        other_side=other_side,
        smoke_files={smoke_unit[0]: smoke_unit[1], "acceptance/scaffold-smoke.spec.js": SMOKE_ACCEPTANCE},
        guide=f"{guide}\n{DATA_GUIDE}",
        data_store=DATA_GUIDE,
        acceptance_guide=(f"{ACCEPTANCE_GUIDE}\n{js.FRESH_STORE_PER_FILE_GUIDE}\n{RESTART_GUIDE}" if fresh_store_per_file
                          else f"{ACCEPTANCE_GUIDE}\n{RESTART_GUIDE}"),
        data_dir_env="DATA_DIR",
        stack=stack,
        evidence_dir="test-results/evidence",
        test_bugs=js.TEST_BUGS,
        module_system_mismatch=js.module_system_mismatch,
        unawaited_helpers=js.unawaited_helpers,
        assertion_names=js.playwright_assertions,
        code_runs_in="node",
        ci_setup=(*ci_setup, *js.CI_SETUP),
        release_files=release_files,
        server_wait_ms=server_timeout_ms,
        list_routes=list_routes,
        known_errors=dict(known_errors or {}),
        required_signatures=dict(required_signatures or {}),
        sandbox_image=sandbox_image,
        kept_lines=kept_lines,
        mended_entries=mended_entries,
        setup_packages=setup_packages,
        warm_up=warm_up,
        unit_mirrors=unit_mirrors,
        fetches_while_building=fetches_while_building,
        golden_example=dict(golden_example or {}),
        release_families=release_families,
        older_line_names=tuple(older_line_names),
    )
