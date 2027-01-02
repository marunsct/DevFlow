"""Browser interfaces built with a component framework, served by the product's own HTTP service.

One shape for every pair: the interface is built with Vite into `dist/`, and
the service serves it beside its JSON interface under `/api/` - so the product
runs as one process on one port, the way it is deployed, and the acceptance
suite drives it there with Playwright, through the page and through `/api/`.
`scripts/serve-acceptance.mjs` builds the interface and starts the service for
the suite; unit tests cover the interface's code in a simulated DOM and the
service's code on its own runtime, and report together.

A pair is a frontend (React or Vue, in TypeScript) and a service (Express in
JavaScript, or FastAPI in Python); `fullstack_pack` composes one.
"""

from __future__ import annotations

from app.stacks.packs._design import DESIGN_TOKENS

from dataclasses import dataclass, field

from app.stacks import StackPack
from app.stacks.packs import _javascript as js
from app.stacks.packs import _typescript as ts
from app.stacks.packs import _python
from app.stacks.packs._service import ON_THE_FILE_DATABASE
from app.stacks.packs import _sandbox as sandbox


@dataclass(frozen=True)
class Frontend:
    """What one component framework adds to a project, in TypeScript on Vite."""

    name: str
    #: Words in a stack's frontend framework that name this one.
    words: tuple[str, ...]
    label: str
    dependencies: dict[str, str]
    dev_dependencies: dict[str, str]
    vite_plugin_import: str
    vite_plugin_call: str
    files: dict[str, str]
    #: Unit test file pattern under `tests/client/`.
    unit_glob: str
    smoke_unit: tuple[str, str]
    guide: str
    #: The page's root component the scaffold writes as a stub (`StackPack.entrypoints`).
    entry: str = ""
    #: The command that checks its types (`StackPack.typecheck`); () for a page with none.
    typecheck: tuple[str, ...] = ()


@dataclass(frozen=True)
class Service:
    """What one HTTP framework adds: where the service lives and how it starts."""

    name: str
    words: tuple[str, ...]
    label: str
    language: str
    files: dict[str, str]
    #: The command `serve-acceptance.mjs` starts once the interface is built:
    #: argv as a JavaScript array literal, `PORT` and `DATA_DIR` set.
    start_argv: str
    install: tuple[tuple[str, ...], ...]
    unit_script: str
    kept: tuple[str, ...]
    smoke_unit: tuple[str, str]
    guide: str
    testing: str
    ci_setup: tuple[str, ...] = ()
    release_files: dict[str, str] = field(default_factory=dict)
    #: The names its unit test files take, and the files its tests reach the code through.
    unit_names: tuple[str, ...] = ()
    test_helpers: tuple[str, ...] = ()
    dependencies: dict[str, str] = field(default_factory=dict)
    dev_dependencies: dict[str, str] = field(default_factory=dict)
    check_families: frozenset[str] = frozenset()
    #: The service's app module the scaffold writes as a stub (`StackPack.entrypoints`).
    entry: str = ""
    #: The service language's known errors and their causes (`app.stacks.known_errors`): a full-stack pack is its
    #: service's language too. Measured on one run: the composed pack carried none, so no Python cause reached a fixer.
    known_errors: dict[str, str] = field(default_factory=dict)
    #: The paths the framework serves by itself for the service's documentation and schema (`StackPack.generated_docs`).
    generated_docs: tuple[str, ...] = ()


# --- the page -------------------------------------------------------------------

INDEX = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{{title}}</title>
</head>
<body>
  <div id="%(root)s"></div>
  <script type="module" src="/src/%(main)s"></script>
</body>
</html>
"""

STYLES = DESIGN_TOKENS + """*, *::before, *::after { box-sizing: border-box; }

body {
  margin: 0;
  font-family: system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif;
  line-height: 1.5;
}

main {
  max-width: 48rem;
  margin: 0 auto;
  padding: 1rem;
}
"""

TSCONFIG = """{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "moduleResolution": "Bundler",%(jsx)s
    "strict": true,
    "skipLibCheck": true,
    "noEmit": true,
    "isolatedModules": true,
    "allowJs": true,
    "types": ["vite/client"]
  },
  "include": ["src", "tests/client"]
}
"""

REACT = Frontend(
    entry="src/App.tsx",
    name="react",
    words=("react",),
    label="React",
    dependencies={"react": "^19.0.0", "react-dom": "^19.0.0"},
    dev_dependencies={
        "@testing-library/dom": "^10.4.0",
        "@testing-library/react": "^16.1.0",
        "@types/react": "^19.0.0",
        "@types/react-dom": "^19.0.0",
        "@vitejs/plugin-react": "^5.0.0",
    },
    vite_plugin_import="import react from '@vitejs/plugin-react';",
    vite_plugin_call="react()",
    files={
        "index.html": INDEX % {"root": "root", "main": "main.tsx"},
        "tsconfig.json": TSCONFIG % {"jsx": '\n    "jsx": "react-jsx",'},
        "src/main.tsx": """import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import './styles.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
""",
        "src/App.tsx": """export function App() {
  return (
    <main>
      <h1>{{title}}</h1>
    </main>
  );
}
""",
        "src/styles.css": STYLES,
    },
    unit_glob="*.test.tsx",
    typecheck=ts.TSC,
    smoke_unit=("tests/client/scaffold-smoke.test.tsx", """import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { App } from '../../src/App';

describe('App', () => {
  it('renders its heading', () => {
    render(<App />);
    expect(screen.getByRole('heading', { level: 1 })).toBeTruthy();
  });
});
"""),
    guide="""The interface is React in TypeScript: components in `src/` (`src/App.tsx` is the root,
`src/main.tsx` mounts it). Its unit tests go in `tests/client/`, named
`<Name>.test.tsx`, using Vitest (`import { describe, it, expect } from 'vitest'`) and
Testing Library (`render`, `screen`) in a simulated DOM.""",
)

VUE = Frontend(
    entry="src/App.vue",
    name="vue",
    words=("vue", "vue.js", "vuejs"),
    label="Vue",
    dependencies={"vue": "^3.5.0"},
    dev_dependencies={
        "@vitejs/plugin-vue": "^6.0.0",
        "@vue/test-utils": "^2.4.6",
        "vue-tsc": "^3.0.0",
    },
    vite_plugin_import="import vue from '@vitejs/plugin-vue';",
    vite_plugin_call="vue()",
    files={
        "index.html": INDEX % {"root": "app", "main": "main.ts"},
        "tsconfig.json": TSCONFIG % {"jsx": '\n    "jsx": "preserve",'},
        "src/env.d.ts": """/// <reference types="vite/client" />

declare module '*.vue' {
  import type { DefineComponent } from 'vue';
  const component: DefineComponent<object, object, unknown>;
  export default component;
}
""",
        "src/main.ts": """import { createApp } from 'vue';
import App from './App.vue';
import './styles.css';

createApp(App).mount('#app');
""",
        "src/App.vue": """<script setup lang="ts">
</script>

<template>
  <main>
    <h1>{{title}}</h1>
  </main>
</template>
""",
        "src/styles.css": STYLES,
    },
    unit_glob="*.test.ts",
    typecheck=ts.VUE_TSC,
    smoke_unit=("tests/client/scaffold-smoke.test.ts", """import { describe, expect, it } from 'vitest';
import { mount } from '@vue/test-utils';
import App from '../../src/App.vue';

describe('App', () => {
  it('renders its heading', () => {
    const wrapper = mount(App);
    expect(wrapper.find('h1').exists()).toBe(true);
  });
});
"""),
    guide="""The interface is Vue 3 in TypeScript: single-file components in `src/` (`src/App.vue` is
the root, `src/main.ts` mounts it), written with `<script setup lang="ts">`. Its unit
tests go in `tests/client/`, named `<Name>.test.ts`, using Vitest (`import { describe,
it, expect } from 'vitest'`) and Vue Test Utils (`mount`) in a simulated DOM.""",
)


PLAIN = Frontend(
    entry="src/main.js",
    name="page",
    # No component framework: the pack a stack fits when it names none (`_frontend_fits`).
    words=(),
    label="HTML and JavaScript",
    dependencies={},
    dev_dependencies={},
    vite_plugin_import="",
    vite_plugin_call="",
    files={
        "index.html": INDEX % {"root": "app", "main": "main.js"},
        "src/main.js": """import './styles.css';

// Draws the page into `root`; the unit tests call it on a node of their own.
export function render(root) {
  root.innerHTML = '<main><h1>{{title}}</h1></main>';
}

const root = document.getElementById('app');
if (root) render(root);
""",
        "src/styles.css": STYLES,
    },
    unit_glob="*.test.js",
    smoke_unit=("tests/client/scaffold-smoke.test.js", """import { describe, expect, it } from 'vitest';
import { render } from '../../src/main.js';

describe('the page', () => {
  it('renders its heading', () => {
    const root = document.createElement('div');
    render(root);
    expect(root.querySelector('h1')).not.toBeNull();
  });
});
"""),
    guide="""The interface is a page in plain HTML and JavaScript, with no component framework:
`index.html` loads `src/main.js`, which draws the page and calls the service's `/api/`
routes with `fetch`. Keep it in JavaScript modules under `src/`. Its unit tests go in
`tests/client/`, named `<name>.test.js`, using Vitest (`import { describe, it, expect }
from 'vitest'`) in a simulated DOM.""",
)


# --- the services ---------------------------------------------------------------

EXPRESS_APP = """import express from 'express';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const page = fileURLToPath(new URL('../dist', import.meta.url));

// Builds the service: the JSON interface under /api, and the built page from
// dist/ (`npm run build`). `server/index.js` starts it; unit tests call it directly.
export function createApp() {
  const app = express();
  app.use(express.json());

  app.get('/api/health', (request, response) => {
    response.json({ status: 'ok' });
  });

  if (existsSync(page)) {
    app.use(express.static(page));
    // Any other address that is not the API is the page: it routes on the client.
    app.use((request, response, next) => {
      if (request.method !== 'GET' || request.path.startsWith('/api/')) return next();
      response.sendFile('index.html', { root: page });
    });
  }
  return app;
}
"""

EXPRESS_INDEX = """import { createApp } from './app.js';

const port = Number(process.env.PORT || 3000);
const host = process.env.HOST || '127.0.0.1';

createApp().listen(port, host, () => {
  console.log(`Listening on http://${host}:${port}`);
});
"""

EXPRESS = Service(
    unit_names=("*.test.js",),
    entry="server/app.js",
    name="express",
    words=("express",),
    label="Express",
    language="javascript",
    files={"server/app.js": EXPRESS_APP, "server/index.js": EXPRESS_INDEX},
    start_argv="['node', 'server/index.js']",
    install=js.INSTALL,
    unit_script=(
        "vitest run --reporter=default --reporter=junit --outputFile.junit=test-results/unit.xml"
    ),
    kept=(),
    smoke_unit=("tests/server/scaffold-smoke.test.js", """import { describe, expect, it } from 'vitest';
import { createApp } from '../../server/app.js';

describe('the service', () => {
  it('reports its health', async () => {
    const server = createApp().listen(0, '127.0.0.1');
    await new Promise((resolve) => server.once('listening', resolve));
    try {
      const { port } = server.address();
      const response = await fetch(`http://127.0.0.1:${port}/api/health`);
      expect(await response.json()).toEqual({ status: 'ok' });
    } finally {
      server.close();
    }
  });
});
"""),
    guide="""The service is Express in JavaScript: `createApp()` in `server/app.js` builds it - the
JSON interface under `/api/`, and the built page from `dist/` - and `server/index.js`
starts it on the port in `PORT`. Its unit tests go in `tests/server/`, named
`<module>.test.js`, using Vitest: start `createApp()` on port 0 and call it with `fetch`.""",
    testing="Vitest for unit tests of the page and the service",
    dependencies={"express": "^5.1.0"},
    check_families=frozenset({"javascript"}),
    release_files={
        "Dockerfile": """# {{title}}: build with `docker build -t {{project}} .`, run with
# `docker run -p 3000:3000 -v {{project}}-data:/app/data {{project}}`.
FROM node:%(node)s-slim AS page
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npx vite build

FROM node:%(node)s-slim
ENV NODE_ENV=production HOST=0.0.0.0 PORT=3000 DATA_DIR=/app/data
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY server ./server
COPY --from=page /app/dist ./dist
RUN mkdir -p /app/data && chown -R node:node /app/data
USER node
EXPOSE 3000
CMD ["node", "server/index.js"]
""" % {"node": js.NODE_MAJOR},
        ".dockerignore": js.DOCKERIGNORE + "dist/\n",
    },
)

FASTAPI_MAIN = '''"""The service: the JSON interface under /api, and the built page from dist/."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

PAGE = Path(__file__).resolve().parent.parent / "dist"

app = FastAPI(title="{{title}}")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


if (PAGE / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=PAGE / "assets"), name="assets")


@app.middleware("http")
async def the_page(request: Request, call_next):
    """Any address no route answers that is not the API is the page: it routes on the client."""
    response = await call_next(request)
    if (
        response.status_code == 404
        and request.method == "GET"
        and not request.url.path.startswith("/api/")
        and (PAGE / "index.html").is_file()
    ):
        wanted = (PAGE / request.url.path.lstrip("/")).resolve()
        if wanted.is_file() and PAGE in wanted.parents:
            return FileResponse(wanted)
        return FileResponse(PAGE / "index.html")
    return response
'''

UNIT_TESTS = """// Kept by the harness: `npm test` runs the page's unit tests and the service's,
// and writes one report. Run it as it is.
//
// A runner that has written its final report is done, even when something it
// started keeps the process alive - an open database thread, a timer. Each one
// is ended once its report is complete and has stopped changing, and its
// result is read from the report.
//
// "No tests yet" is a pass only while no test file of that runner exists: a
// runner that collects none of the test files on disk fails, and says which.
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

mkdirSync('test-results', { recursive: true });
const parts = [
  // [report, command, arguments, the exit code that means "no tests yet", its test files, where it collects them]
  ['test-results/unit-page.xml', 'node_modules/.bin/vitest',
    ['run', '--passWithNoTests', '--reporter=default', '--reporter=junit',
     '--outputFile.junit=test-results/unit-page.xml'], 0,
    /\\.test\\.[cm]?[jt]sx?$/, 'tests/client/ (the `include` of vite.config.ts)'],
  ['test-results/unit-service.xml', %(python)s,
    ['-m', 'pytest', 'tests', '-q', '--junitxml=test-results/unit-service.xml'], 5,
    /^test_.*\\.py$|_test\\.py$/, 'tests/'],
];

const testFiles = (folder, pattern) => {
  if (!existsSync(folder)) return [];
  return readdirSync(folder, { withFileTypes: true }).flatMap((entry) => {
    const path = join(folder, entry.name);
    if (entry.isDirectory()) return entry.name === 'node_modules' || entry.name.startsWith('.') ? [] : testFiles(path, pattern);
    return pattern.test(entry.name) ? [path] : [];
  });
};
// How long a complete report must stay unchanged before its runner is ended.
const SETTLED_MS = 3000;

const complete = (report) => {
  if (!existsSync(report)) return false;
  const text = readFileSync(report, 'utf8').trimEnd();
  return text.endsWith('</testsuites>') || text.endsWith('</testsuite>');
};

const failedIn = (text) =>
  [...text.matchAll(/<testsuite\\b[^>]*>/g)].some((tag) =>
    /\\b(?:failures|errors)="([1-9]\\d*)"/.test(tag[0]));

// The runner in progress, ended with this script if the harness stops it.
let active = null;
const endActive = () => { if (active) { try { process.kill(-active.pid, 'SIGKILL'); } catch {} } };
for (const signal of ['SIGTERM', 'SIGINT', 'SIGHUP']) {
  process.on(signal, () => { endActive(); process.exit(1); });
}
process.on('exit', endActive);

const runOne = (command, args, report) => new Promise((resolve) => {
  // Its own process group, so ending it ends whatever it started too.
  const child = spawn(command, args, { stdio: 'inherit', detached: true });
  active = child;
  let lastChange = 0;
  let lastSize = -1;
  let ended = false;
  const watch = setInterval(() => {
    if (!complete(report)) return;
    const size = statSync(report).size;
    if (size !== lastSize) { lastSize = size; lastChange = Date.now(); return; }
    if (Date.now() - lastChange >= SETTLED_MS) {
      ended = true;
      try { process.kill(-child.pid, 'SIGKILL'); } catch { child.kill('SIGKILL'); }
    }
  }, 250);
  child.on('error', () => { clearInterval(watch); resolve({ status: 127, ended: false }); });
  child.on('exit', (status) => { clearInterval(watch); active = null; resolve({ status, ended }); });
});

let failed = false;
const suites = [];
for (const [report, command, args, none, pattern, collects] of parts) {
  rmSync(report, { force: true });
  const run = await runOne(command, args, report);
  if (!existsSync(report)) { failed = true; continue; }
  const text = readFileSync(report, 'utf8');
  if (run.ended) {
    if (failedIn(text)) failed = true;
  } else if (run.status !== 0 && run.status !== none) {
    failed = true;
  }
  const files = testFiles('tests', pattern);
  if (!/<testcase\\b/.test(text) && files.length) {
    failed = true;
    console.error(`${command} collected no test, but these test files exist: ${files.join(', ')}. `
      + `It collects tests in ${collects}: move them there.`);
  }
  suites.push(...(text.match(/<testsuite[\\s>][\\s\\S]*?<\\/testsuite>/g) || []));
}
writeFileSync('test-results/unit.xml', `<?xml version="1.0" encoding="UTF-8"?>\\n<testsuites>\\n${suites.join('\\n')}\\n</testsuites>\\n`);
process.exit(failed ? 1 : 0);
"""

#: What FastAPI serves by itself, by its default: the interactive documentation pages and the schema they read.
FASTAPI_GENERATED_DOCS = ("/docs", "/redoc", "/openapi.json")

#: Where the page's catch-all must stay (LF.2143). Measured on one medium run: the service's page middleware was
#: rewritten to answer every address outside `/api` before any route ran, and FastAPI's own `/docs` and
#: `/openapi.json` - which the brief and the README promised - answered with the page.
FASTAPI_PAGE_LAST = (
    "The page's middleware answers only a GET that no route answered (a 404 outside `/api/`): keep it so, as the "
    "scaffold wrote it. A page served ahead of the routes takes FastAPI's own `/docs` and `/openapi.json`, and every "
    "address the service documents answers with the page."
)

FASTAPI = Service(
    unit_names=_python.UNIT_TEST_NAMES,
    test_helpers=_python.TEST_HELPERS,
    entry="{{package}}/main.py",
    name="fastapi",
    words=("fastapi", "starlette", "uvicorn"),
    label="FastAPI",
    language="python",
    files={
        "requirements.txt": "fastapi>=0.115\nuvicorn>=0.30\n",
        "requirements-dev.txt": "pytest>=8\nhttpx>=0.27\npytest-timeout>=2\n",
        "pytest.ini": _python.PYTEST_INI.replace("[pytest]\n", "[pytest]\ntestpaths = tests\n"),
        "{{package}}/__init__.py": '"""{{title}}."""\n',
        "{{package}}/main.py": FASTAPI_MAIN,
        "scripts/unit-tests.mjs": UNIT_TESTS % {"python": "'.venv/bin/python'"},
    },
    start_argv="['.venv/bin/python', '-m', 'uvicorn', '{{package}}.main:app', '--host', process.env.HOST || '127.0.0.1', '--port', process.env.PORT]",
    install=(
        *js.INSTALL,
        *_python.INSTALL,
    ),
    unit_script="node scripts/unit-tests.mjs",
    kept=("pytest.ini", "scripts/unit-tests.mjs"),
    smoke_unit=("tests/test_scaffold_smoke.py", '''from fastapi.testclient import TestClient

from {{package}}.main import app


def test_the_service_reports_its_health():
    assert TestClient(app).get("/api/health").json() == {"status": "ok"}
'''),
    guide="""The service is FastAPI in Python: the application object is `app` in
`{{package}}/main.py` - the JSON interface under `/api/` (keep every route there), and
the built page from `dist/`. """ + FASTAPI_PAGE_LAST + """ Its unit tests go in `tests/`, named `test_<module>.py`, as
pytest functions calling routes through `fastapi.testclient.TestClient(app)`. Install a
Python dependency by adding it to `requirements.txt` (`requirements-dev.txt` for one
only tests use) and running `.venv/bin/python -m pip install -r requirements.txt`. Anything a
test opens is closed when the tests end: an async database engine is made inside a fixture that
yields it and then awaits `engine.dispose()` (use `NullPool` for a test database), never at
import time - a thread left open keeps pytest alive after it has printed its results.""",
    testing="Vitest for unit tests of the page, pytest for unit tests of the service",
    ci_setup=_python.CI_SETUP,
    check_families=frozenset({"python"}),
    release_files={
        "Dockerfile": """# {{title}}: build with `docker build -t {{project}} .`, run with
# `docker run -p 8000:8000 -v {{project}}-data:/app/data {{project}}`.
FROM node:%(node)s-slim AS page
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npx vite build

FROM python:%(python)s-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOST=0.0.0.0 PORT=8000 DATA_DIR=/app/data
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY {{package}} ./{{package}}
COPY --from=page /app/dist ./dist
RUN useradd --create-home --uid 10001 app && mkdir -p /app/data && chown -R app:app /app/data
USER app
EXPOSE 8000
CMD ["sh", "-c", "exec python -m uvicorn {{package}}.main:app --host \\"$HOST\\" --port \\"$PORT\\""]
""" % {"node": js.NODE_MAJOR, "python": _python.PYTHON_VERSION},
        ".dockerignore": _python.DOCKERIGNORE + "node_modules/\ndist/\n",
    },
    known_errors=_python.PYTHON_KNOWN_ERRORS,
    generated_docs=FASTAPI_GENERATED_DOCS,
)


# --- what every pair shares -------------------------------------------------------

SERVE_ACCEPTANCE = """// Kept by the harness: the acceptance suite's server. Builds the page into dist/,
// then starts the service, which serves it beside /api/ on the port in PORT.
// Playwright starts this for every run of the suite; never start it yourself. A second copy the suite starts for
// another suite file (SUITE_PAGE_BUILT) serves the page the first one built.
import { spawn } from 'node:child_process';
import { build } from 'vite';

if (!process.env.SUITE_PAGE_BUILT) await build({ logLevel: 'warn' });
const service = spawn(%(argv)s[0], %(argv)s.slice(1), { stdio: 'inherit', env: process.env });
service.on('exit', (code) => process.exit(code ?? 1));
for (const signal of ['SIGINT', 'SIGTERM']) process.on(signal, () => service.kill(signal));
"""

VITE_CONFIG = """import { defineConfig } from 'vitest/config';
%(plugin_import)s

// The harness builds the page and runs the unit tests through this file; keep
// the `test` block. `npm run dev` serves the page with the service's /api/
// passed through to it on the port in API_PORT.
export default defineConfig({
  plugins: [%(plugin_call)s],
  server: {
    proxy: { '/api': `http://127.0.0.1:${process.env.API_PORT || %(api_port)s}` },
  },
  test: {
    projects: [
      { extends: true, test: { name: 'page', environment: 'jsdom', globals: true, include: ['tests/client/**/*.test.{ts,tsx,js}'] } },%(service_project)s
    ],
  },
});
"""

SERVICE_PROJECT = """
      { extends: true, test: { name: 'service', environment: 'node', include: ['tests/server/**/*.test.{js,ts}'] } },"""

PACKAGE_JSON = """{
  "name": "{{project}}",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite --host 127.0.0.1",
    "build": "vite build",
    "start": "%(start)s",
    "test": "%(unit)s",
    "test:acceptance": "playwright test"
  },
  "dependencies": %(dependencies)s,
  "devDependencies": %(dev_dependencies)s
}
"""

SMOKE_ACCEPTANCE = """import { test, expect } from '@playwright/test';

test('the page opens and the service answers', async ({ page, request }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('/');
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  expect(errors).toEqual([]);
  expect((await request.get('/api/health')).ok()).toBeTruthy();
});
"""

ACCEPTANCE_GUIDE = """Acceptance tests go in `acceptance/`, named `<feature>.spec.js`, using
`@playwright/test` (`import { test, expect } from '@playwright/test'`). The
configuration builds the page and starts the product's own service with an empty
`DATA_DIR`; open the page with `await page.goto('/')` - never a `file://` address, a
host or a port. """ + js.FIND_CONTROLS + """ Act the way a user does: `fill`,
`click`, `press('Enter')`, `check`, `selectOption`. Test the service's interface with
the `request` fixture (`await request.post('/api/...', { data })`), checking
`response.status()` and `await response.json()`. To prove something persists, change
it, `await page.reload()`, and check it is still there. Tests run one after another
against the same service, so a test must create what it reads and look for its own
records rather than counting all of them.
""" + js.NAMING

DATA_GUIDE = """Data the service keeps lives under the directory in `DATA_DIR` (default `data/`). A
product meant for a database server reads its address from `DATABASE_URL`; when that is
unset it keeps a file database under `DATA_DIR`, which is what every test runs on. """ + ON_THE_FILE_DATABASE + """ The
page reaches the service with `fetch('/api/...')`. Never start a server yourself: the
acceptance suite's configuration builds the page and starts the service."""


def _json(entries: dict[str, str]) -> str:
    import json

    return json.dumps(dict(sorted(entries.items())), indent=2).replace("\n", "\n  ")


#: A full-stack product's start script: the suite's server, so the two cannot drift.
START_SH = """#!/bin/sh
# Kept by the harness: starts the product - builds the page, then the service on HOST (127.0.0.1 unless set) at PORT, data under DATA_DIR.
cd "$(dirname "$0")" || exit 1
export PORT="${PORT:-8000}" DATA_DIR="${DATA_DIR:-data}"
mkdir -p "$DATA_DIR"
exec node scripts/serve-acceptance.mjs
"""


def fullstack_pack(frontend: Frontend, service: Service) -> StackPack:
    """The pack for `frontend` served by `service`."""
    api_port = "8000" if service.language == "python" else "3000"
    start = "node scripts/serve-acceptance.mjs"
    unit_glob = frontend.unit_glob
    files = {
        "package.json": PACKAGE_JSON % {
            "start": start,
            "unit": service.unit_script,
            "dependencies": _json({**frontend.dependencies, **service.dependencies}),
            "dev_dependencies": _json({
                "@playwright/test": js.PLAYWRIGHT,
                "axe-core": js.AXE_CORE,
                "jsdom": "^26.0.0",
                "typescript": "^5.6.0",
                "vite": "^7.0.0",
                "vitest": "^3.2.0",
                **frontend.dev_dependencies,
                **service.dev_dependencies,
            }),
        },
        "vite.config.ts": VITE_CONFIG % {
            "plugin_import": frontend.vite_plugin_import,
            "plugin_call": frontend.vite_plugin_call,
            "api_port": api_port,
            "service_project": SERVICE_PROJECT if service.language != "python" else "",
        },
        "playwright.config.js": js.playwright_config(
            start, "/api/health", screenshot="on", checks_the_page=True, fresh_store_per_file=True,
        ),
        js.SUITE_SERVER_PATH: js.SUITE_SERVER,
        "playwright.setup.mjs": js.page_check("/"),
        "scripts/serve-acceptance.mjs": SERVE_ACCEPTANCE % {"argv": service.start_argv},
        ".gitignore": js.GITIGNORE + "dist/\n" + (_python.GITIGNORE if service.language == "python" else ""),
        **frontend.files,
        **service.files,
        # How a person starts the product, as briefs ask: the suite's own server - the page built, the service on
        # PORT, its data under DATA_DIR. Measured on one run: with no start script in the pack, a builder wrote one
        # calling a bare `uvicorn` outside the project's environment.
        "start.sh": START_SH,
    }
    title = f"Browser app in {frontend.label} with its own HTTP service in {service.label}"
    return StackPack(
        # The per-test time limit a Python service's `pytest.ini` sets is this plugin's (`_python.PYTEST_INI`).
        setup_packages=("pytest-timeout",),
        held_back=_python.HELD_BACK if service.language == "python" else (),
        name=f"fullstack-{frontend.name}-{service.name}",
        # Node and the browsers for the page, and the service's own runtime beside them.
        sandbox_image=sandbox.PYTHON if service.language == "python" else sandbox.NODE,
        title=title,
        kind="fullstack",
        language=service.language if service.language == "python" else "typescript",
        frameworks=service.words,
        frontend_frameworks=frontend.words,
        files=files,
        install=service.install,
        unit_test=js.UNIT_TEST,
        **(ts.checked_by(frontend.typecheck) if frontend.typecheck else {}),
        acceptance_test=js.ACCEPTANCE_TEST,
        acceptance_selection=js.playwright_selection,
        acceptance_exclusion=js.playwright_exclusion,
        unit_report="test-results/unit.xml",
        acceptance_report="test-results/acceptance.xml",
        unit_dir="tests",
        acceptance_dir="acceptance",
        acceptance_pattern="*.spec.js",
        unit_pattern=unit_glob,
        unit_test_names=(unit_glob, *service.unit_names),
        test_helpers=service.test_helpers,
        kept_files=(
            "playwright.config.js", "playwright.setup.mjs", "vite.config.ts", "scripts/serve-acceptance.mjs",
            "start.sh", js.SUITE_SERVER_PATH, *service.kept,
        ),
        kept_scripts={"test": service.unit_script, "test:acceptance": "playwright test", "start": start},
        smoke_files={
            frontend.smoke_unit[0]: frontend.smoke_unit[1],
            service.smoke_unit[0]: service.smoke_unit[1],
            "acceptance/scaffold-smoke.spec.js": SMOKE_ACCEPTANCE,
        },
        guide=f"{frontend.guide}\n{service.guide}\nRun every unit test with `npm test`. {DATA_GUIDE}",
        data_store=DATA_GUIDE,
        entrypoints=tuple(e for e in (frontend.entry, service.entry) if e),
        known_errors=dict(service.known_errors),
        generated_docs=service.generated_docs,
        wired_by_imports=True,
        acceptance_guide=f"{ACCEPTANCE_GUIDE}\n{js.FRESH_STORE_PER_FILE_GUIDE}",
        stack={
            "language": "Python and TypeScript" if service.language == "python" else "TypeScript and JavaScript",
            "framework": service.label,
            "frontend_framework": f"{frontend.label} on Vite",
            "testing_framework": f"{service.testing}, Playwright for acceptance tests",
        },
        check_families=frozenset({"javascript", "browser", "typescript"}) | service.check_families,
        evidence_dir="test-results/evidence",
        test_bugs=js.TEST_BUGS + (_python.TEST_BUGS if service.language == "python" else ()),
        runtime_report=js.PAGE_LOAD_REPORT,
        locators_nobody_sees=js.LOCATORS_NOBODY_SEES,
        locators_that_do_not_exist=js.LOCATORS_THAT_DO_NOT_EXIST,
        locators_that_pick_one=js.LOCATORS_THAT_PICK_ONE,
        locators_by_a_missing_name=js.LOCATORS_BY_A_NAME_THE_ROLE_NEVER_HAS,
        finds_by_name=js.FINDS_BY_NAME,
        page_steps=js.page_steps,
        contradicting_locators=js.asserted_without_the_text_it_is_found_by,
        lists_on_one_element=js.lists_of_texts_on_one_element,
        absences_a_longer_text_meets=js.absences_a_longer_text_also_meets,
        own_records_a_pick_misses=js.own_records_a_pick_misses,
        own_records_a_text_filter_matches=js.own_records_a_text_filter_also_matches,
        several_of_its_own_records_matched=js.several_of_its_own_records_matched,
        counts_of_every_listed_record=js.counts_of_every_listed_record,
        waits_for_an_empty_store=js.waits_for_an_empty_store,
        found_again_after_an_action=js.items_found_again_by_a_text_after_an_action,
        locator_left_behind=js.a_locator_left_behind,
        opens_no_page=js.tests_that_never_open_the_page,
        storage_before_page_open=js.storage_before_page_open,
        module_system_mismatch=js.module_system_mismatch,
        unawaited_helpers=js.unawaited_helpers,
        locators_with_an_ignored_option=js.locators_with_a_name_option,
        locators_matching_a_pattern_as_text=js.locators_matching_a_pattern_as_text,
        whole_page_lookups=js.whole_page_lookups,
        expects_what_it_never_gave=js.expects_what_it_never_gave,
        positions_it_asserts=js.positions_it_asserts,
        filtered_by_a_field_value=js.a_locator_filtered_by_a_field_value,
        failure_pages=js.failure_pages,
        near_misses=js.near_misses,
        needs_what_it_never_made=js.needs_what_it_never_made,
        assertion_names=js.playwright_assertions,
        code_runs_in="both",
        ci_setup=js.CI_SETUP + service.ci_setup,
        ci_prepare=js.CI_BROWSERS,
        release_files=service.release_files,
    )
