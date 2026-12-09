"""An HTTP service in JavaScript, on Express."""

from __future__ import annotations

from app.stacks import StackPack
from app.stacks.packs import _javascript as js
from app.stacks.packs._service import DATA_FOLDER, FACTORY_GUIDE, RESTART_GUIDE, SERVICE_HELPER
from app.stacks.packs import _sandbox as sandbox

PACKAGE_JSON = """{
  "name": "{{project}}",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "scripts": {
    "start": "node src/index.js",
    "test": "%(unit)s",
    "test:acceptance": "playwright test"
  },
  "dependencies": {
    "express": "^5.1.0"
  },
  "devDependencies": {
    "@playwright/test": "%(playwright)s"
  }
}
""" % {"unit": js.UNIT_SCRIPT, "playwright": js.PLAYWRIGHT}

APP = """import express from 'express';

// Builds the service. `src/index.js` starts it; unit tests call it through `tests/http.js`.
export function createApp() {
  const app = express();
  app.use(express.json());

  app.get('/health', (request, response) => {
    response.json({ status: 'ok' });
  });

  return app;
}
"""

INDEX = """import { createApp } from './app.js';

const port = Number(process.env.PORT || 3000);

const host = process.env.HOST || '127.0.0.1';

createApp().listen(port, host, () => {
  console.log(`Listening on http://${host}:${port}`);
});
"""

#: How the service is started, by its `start` script and by its container.
SERVE_COMMAND = "node src/index.js"

#: How a person (or anything that deploys it) starts the service: the port in
#: PORT, the interface in HOST (default 127.0.0.1), its data under DATA_DIR.
START = f"""#!/bin/sh
cd "$(dirname "$0")" || exit 1
{DATA_FOLDER}exec {SERVE_COMMAND}
"""

#: Where the kept request helper lives, beside the unit tests that import it (its name is no unit test file's name).
HTTP_HELPER_PATH = "tests/http.js"

#: The harness's own way for a unit test to call an Express service (LF.1693). Express, unlike Hono (`app.request`) or
#: Nest (`supertest` in its template), ships no in-process request, so each unit test wrote its own HTTP plumbing.
#: Measured over 23 Express runs: 6 runs' unit tests failed on that plumbing alone - `http.request({ port: 0 })`
#: (port 80, ECONNREFUSED), `app.handle({ method, url })` with plain objects ("reading 'setHeader'"), `app.request(...)`
#: ("is not a function"), an `options.body` `http.request` never sends, an uninstalled `supertest` - against 1 of 58
#: Hono runs; two of the six shipped with every unit test set aside. It answers in supertest's shape.
HTTP_HELPER = """// Kept by the harness: how a unit test calls the service. `call` starts the app on a free port, sends one request with
// `fetch` and stops the app again, so the test meets the service through real HTTP:
//   const response = await call(createApp(), 'POST', '/items', { body: { title: 'A' } });
// It answers `{ status, headers, body, text }`: `body` is the answer read as JSON (undefined when it is not JSON),
// `text` the answer as written, `headers` its headers by lower-case name. A body is sent as JSON; a string is sent
// exactly as written, so `{ body: '{"title": ' }` sends JSON that does not parse. Headers go in `headers`.
import http from 'node:http';
import { once } from 'node:events';

export async function call(app, method, path, { body, headers = {} } = {}) {
  const handler = await app;
  const server = typeof handler.listen === 'function'
    ? handler.listen(0, '127.0.0.1')
    : http.createServer(handler).listen(0, '127.0.0.1');
  if (!server.listening) await once(server, 'listening');
  try {
    const { port } = server.address();
    const sent = { ...headers };
    let payload;
    if (body !== undefined) {
      payload = typeof body === 'string' ? body : JSON.stringify(body);
      if (!Object.keys(sent).some((name) => name.toLowerCase() === 'content-type')) {
        sent['Content-Type'] = 'application/json';
      }
    }
    const response = await fetch(`http://127.0.0.1:${port}${path}`, { method, headers: sent, body: payload });
    const text = await response.text();
    let parsed;
    try {
      parsed = text ? JSON.parse(text) : undefined;
    } catch {
      parsed = undefined;
    }
    return { status: response.status, headers: Object.fromEntries(response.headers), body: parsed, text };
  } finally {
    server.closeAllConnections?.();
    await new Promise((resolve) => server.close(resolve));
  }
}
"""


def calls_the_service(example_path: str) -> str:
    """How a unit test of an Express service reaches it: through the kept helper, with `example_path` as the route."""
    return (
        f"A unit test calls the service through `{HTTP_HELPER_PATH}`, which the harness keeps: "
        "`import { call } from './http.js'`, then "
        f"`const response = await call(createApp(), 'POST', '{example_path}', {{ body: {{ title: 'A' }} }})` starts "
        "the app on a free port, sends the request and stops the app, and answers `{ status, headers, body, text }` - "
        "`body` is the answer read as JSON, `text` as written, `headers` by lower-case name. A body is sent as JSON; "
        "a string body is sent exactly as written, so `{ body: '{\"title\": ' }` sends JSON that does not parse. "
        "Calls on one app share its state. Express has no in-process request of its own: `app.handle(...)` or "
        "`app(req, res)` with plain objects, `app.request(...)` and `http.request({ port: 0 })` all fail before the "
        "product answers, so never write a request helper of your own, and do not change this one."
    )


#: The errors an Express unit test's own HTTP plumbing raises, each with its cause (LF.1694), by a phrase of the
#: runner's message. Each was reproduced on Express 5.3; the fixers shown only the message rewrote the plumbing into
#: another broken form (measured: port 0, then plain objects) and the unit tests were set aside at release.
_THE_HELPER = (f"Call the service through the kept `{HTTP_HELPER_PATH}` instead: "
               "`const response = await call(createApp(), 'GET', '/path')`, which starts it on a free port and answers "
               "`{ status, headers, body, text }`.")
EXPRESS_KNOWN_ERRORS = {
    "(reading 'setheader')": (
        "when a unit test fails with this, it handed the Express app objects of its own in place of a real request "
        "and response (`app.handle({ method, url })`, `app(req, res)` with plain objects); Express writes its answer "
        "through Node's own response, so the test fails before the product answers and the product's code is not "
        "what to change. " + _THE_HELPER
    ),
    **{
        phrase: (
            "Express has no in-process request call: `app.request` is its request prototype, not a function, and "
            "`app.inject` belongs to another framework. " + _THE_HELPER
        )
        for phrase in ("app.request is not a function", "app.inject is not a function")
    },
    **{
        phrase: (
            "the request went to a port nothing listens on: `http.request({ port: 0 })`, or a URL with no port, goes "
            "to port 80 - port 0 means a free port only to `listen`. " + _THE_HELPER
        )
        for phrase in ("econnrefused 127.0.0.1:80", "econnrefused ::1:80")
    },
}

SMOKE_UNIT = """import { test } from 'node:test';
import assert from 'node:assert/strict';
import express from 'express';
import { createApp } from '../src/app.js';
import { call } from './http.js';

test('the service reports its health', async () => {
  const response = await call(createApp(), 'GET', '/health');
  assert.equal(response.status, 200);
  assert.deepEqual(response.body, { status: 'ok' });
});

test('the helper sends a body and reads the answer', async () => {
  const echo = express();
  echo.use(express.json());
  echo.post('/echo', (request, response) => response.status(201).json(request.body));
  const response = await call(echo, 'POST', '/echo', { body: { title: 'A' } });
  assert.equal(response.status, 201);
  assert.deepEqual(response.body, { title: 'A' });
  assert.equal((await call(echo, 'POST', '/echo', { body: '{"title": ' })).status, 400);
});
"""

SMOKE_ACCEPTANCE = """import { test, expect } from '@playwright/test';

test('the running service answers', async ({ request }) => {
  const response = await request.get('/health');
  expect(response.ok()).toBeTruthy();
  expect(await response.json()).toEqual({ status: 'ok' });
});
"""

#: Where an Express service reads its data folder (LF.1728). Measured: a store read `DATA_DIR` in a statement at its
#: module's top level and loaded its records there; the unit tests set a fresh folder for each test, none reached the
#: store, and 28 of them shipped failing. Two of three other runs' stores on this stack read it the same way.
READS_ITS_DATA_FOLDER_WHEN_OPENED = (
    "Read `DATA_DIR` where the store opens its file - in `createApp()`, or at each read and write - and keep no "
    "records only in a module's variables. A statement at a module's top level runs once, when a test file first "
    "imports it and before any test sets `DATA_DIR`; read where the store opens, a unit test that sets a fresh "
    "`DATA_DIR` before `createApp()` meets an empty store of its own."
)

#: What `express.json()` hands a route (LF.1729), each reproduced on Express 5.3. Measured: a route read `title` of an
#: undefined body and a request with no body was answered 500, and another product's catch-all error handler answered
#: 500 for a body that does not parse; the release probe and the unit tests both found it.
A_BODY_EXPRESS_REFUSES = (
    "With `express.json()`, `request.body` is `undefined` when a request carries no JSON (no body, or another "
    "`Content-Type`), and a body that does not parse, or is not an object or an array, reaches the error handlers "
    "as an error whose `status` is 400: check that `request.body` is an object before reading a field of it, and "
    "let an error handler answer an error's own `status` where it has one, so such a request is refused and never "
    "answered with 500."
)

GUIDE = js.UNIT_GUIDE + """
The service is built by `createApp()` in `src/app.js` and started by
`src/index.js` on the port in `PORT`. A service that stores data keeps it under
the directory in the `DATA_DIR` environment variable (default `data/`), never in
memory only. """ + READS_ITS_DATA_FOLDER_WHEN_OPENED + " " + A_BODY_EXPRESS_REFUSES + " " + calls_the_service("/items")

ACCEPTANCE_GUIDE = """Acceptance tests go in `acceptance/`, named `<feature>.spec.js`, using
`@playwright/test` (`import { test, expect } from '@playwright/test'`) and its
`request` fixture, which calls the running service the way a client does:
`const response = await request.post('/items', { data: { ... } })`, then check
`response.status()` and `await response.json()`. The configuration starts the
service with an empty `DATA_DIR`; tests run one after another against the same
service, so a test must create what it reads and look for its own records
rather than counting all of them.
""" + js.NAMING

PACK = StackPack(
    name="node-http-api",
    sandbox_image=sandbox.NODE,
    entrypoint="src/app.js",
    wired_by_imports=True,
    title="HTTP service in JavaScript on Express",
    kind="http_api",
    language="javascript",
    frameworks=("express", "node", "node.js", "http"),
    files={
        "package.json": PACKAGE_JSON,
        "playwright.config.js": js.playwright_config(js.the_brief_s_start_or("node src/index.js"), "/health",
                                                  fresh_store_per_file=True),
        js.SUITE_SERVER_PATH: js.SUITE_SERVER,
        "src/app.js": APP,
        "src/index.js": INDEX,
        "start.sh": START,
        "acceptance/service.cjs": SERVICE_HELPER,
        HTTP_HELPER_PATH: HTTP_HELPER,
        ".gitignore": js.GITIGNORE,
    },
    install=js.INSTALL,
    unit_test=js.UNIT_TEST,
    acceptance_test=js.ACCEPTANCE_TEST,
    acceptance_selection=js.playwright_selection,
    acceptance_exclusion=js.playwright_exclusion,
    unit_report="test-results/unit.xml",
    acceptance_report="test-results/acceptance.xml",
    unit_dir="tests",
    acceptance_dir="acceptance",
    acceptance_pattern="*.spec.js",
    unit_pattern="*.test.js",
    # The start script is the harness's (the suite runs it when the project has one) and so is the restart helper QA tests
    # persistence with (see `_service`), and the request helper unit tests call the service through (LF.1693).
    kept_files=("playwright.config.js", "start.sh", "acceptance/service.cjs", HTTP_HELPER_PATH, js.SUITE_SERVER_PATH),
    kept_scripts={"start": SERVE_COMMAND, "test": js.UNIT_SCRIPT, "test:acceptance": "playwright test"},
    smoke_files={
        "tests/scaffold-smoke.test.js": SMOKE_UNIT,
        "acceptance/scaffold-smoke.spec.js": SMOKE_ACCEPTANCE,
    },
    guide=f"{GUIDE}\n{FACTORY_GUIDE}",
    acceptance_guide=f"{ACCEPTANCE_GUIDE}\n{js.FRESH_STORE_PER_FILE_GUIDE}\n{RESTART_GUIDE}",
    data_dir_env="DATA_DIR",
    known_errors=EXPRESS_KNOWN_ERRORS,
    stack={
        "language": "JavaScript",
        "framework": "Express",
        "frontend_framework": "",
        "testing_framework": "node:test for unit tests, Playwright (request fixture) for acceptance tests",
    },
    check_families=frozenset({"javascript"}),
    evidence_dir="test-results/evidence",
    test_bugs=js.TEST_BUGS,
    assertion_names=js.playwright_assertions,
    module_system_mismatch=js.module_system_mismatch,
    unawaited_helpers=js.unawaited_helpers,
    locators_with_an_ignored_option=js.locators_with_a_name_option,
    locators_matching_a_pattern_as_text=js.locators_matching_a_pattern_as_text,
    whole_page_lookups=js.whole_page_lookups,
    code_runs_in="node",
    ci_setup=js.CI_SETUP,
    # The `request` fixture needs no browser.
    release_files={"Dockerfile": js.service_dockerfile(SERVE_COMMAND), ".dockerignore": js.DOCKERIGNORE},
)
