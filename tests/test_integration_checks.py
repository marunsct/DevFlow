"""Files written separately have to refer to each other.

Each specialist writes its own files and each is defensible alone. Nothing
checked whether they connect, and that is where one run's milestone 1
broke: a stylesheet targeting an id no page declared, and a module no page
loaded, both passed four review stages.

Every case below is taken from a defect that actually shipped. Most are one row
of `CASES`: a workspace, the stack the run chose, what the report must say and
what it must not.
"""

from __future__ import annotations

import json

import pytest

from app.agents.tools_models import TechnologyStack
from app.analysis.integration_checks import summarise_integration


def _workspace(tmp_path, files: dict[str, str]) -> str:
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return str(tmp_path)


PY_STACK = TechnologyStack(
    language="Python", framework="FastAPI", frontend_framework="React",
    database="PostgreSQL", testing_framework="pytest",
)
JS_STACK = TechnologyStack(language="JavaScript", framework="Express", database="PostgreSQL", testing_framework="jest")

PAGE = '<!doctype html><script src="app.js"></script>'
MODULE_PAGE = '<!doctype html><script type="module" src="app.js"></script>'
APP = "export const a = 1;\n"
GO = "export function go() { return 1; }\n"
NODE_TEST = '{"name":"a","version":"1.0.0","scripts":{"test":"node --test"}}'
PW_TS_SUITE = "import { test } from '@playwright/test';\ntest('ui', async () => {});\n"
#: The unit command as it reads on Node 24, which refuses a directory argument.
UNIT_PATTERN = "node --test 'tests/**/*.test.mjs'"
ADD_ITEM = "export function addTask(title, description) {\n  return { title, description };\n}\n"
CLEAN = "No cross-file problems found"


def case(id: str, files: dict[str, str], said=(), not_said=(), stack=None):
    return pytest.param(files, stack, said, not_said, id=id)


CASES = [
    # --- references between page, stylesheet and script ---------------------
    # One run: `#app-placeholder` styled, `#app` written.
    case("a stylesheet targeting a missing id is reported",
         {"index.html": '<div id="app"></div>', "styles.css": "#app-placeholder { width: 100%; }"},
         said=("#app-placeholder", "never applies")),
    case("a hex colour is not an id selector",
         {"index.html": '<div id="app"></div>',
          "styles.css": "#app { background-color: #fafafa; color: #fff; }\n"
                        "@media (min-width: 768px) { #app { box-shadow: 0 2px 4px #0001; } }"},
         said=(CLEAN,)),
    case("a setup file a test command imports is not stranded",
         {"package.json": json.dumps({"scripts": {"test": "node --import ./test-setup.mjs --test 'tests/**/*.test.js'"}}),
          "test-setup.mjs": 'import { test } from "node:test";', "tests/app.test.js": "import '../test-setup.mjs';"},
         said=(CLEAN,)),
    # One run: `script.js` exported a function; no page had a script tag.
    case("a script nothing loads is reported",
         {"index.html": '<html><body><div id="app"></div></body></html>', "script.js": "export function initTodoApp() {}"},
         said=("script.js is never loaded",)),
    case("a script the page loads is not reported",
         {"index.html": '<div id="app"></div><script src="script.js"></script>', "script.js": "function init() {}"},
         not_said=("script.js is never loaded",)),
    # A command in `scripts` is as much a caller as an import is.
    case("a script named in package json is referenced",
         {"package.json": '{"scripts": {"lines": "node check_line_count.js"}}', "check_line_count.js": "console.log(1);"},
         not_said=("check_line_count.js is never loaded",)),
    case("a test file is not required to be imported", {"__tests__/sample.test.js": "test('x', () => {});"},
         not_said=("never loaded",)),
    case("a missing referenced file is reported", {"index.html": '<link rel="stylesheet" href="styles.css">'},
         said=("styles.css", "does not exist")),
    case("a remote reference is not checked", {"index.html": '<link href="https://fonts.googleapis.com/css2?family=X">'},
         not_said=("does not exist",)),
    # Measured on one run: index.html linked a zero-byte `style.css`, the reference check passed.
    case("a referenced file holding only whitespace is reported as empty",
         {"p/index.html": '<link href="a.css" rel="stylesheet">', "p/a.css": "\n\n   \n"},
         said=("exists but is empty",)),
    case("a missing file is reported as missing not as empty",
         {"p/index.html": '<link href="gone.css" rel="stylesheet">'},
         said=("does not exist",), not_said=("exists but is empty",)),
    case("node modules are not scanned",
         {"index.html": '<div id="a"></div>', "node_modules/pkg/index.js": "export const x = 1;",
          "node_modules/pkg/style.css": "#nothing-here { color: red; }"},
         not_said=("nothing-here", "node_modules")),
    # Vite's own convention for an entry point: `/src/main.jsx` is relative to the project, not the disk.
    # (`Path("proj") / "/src/main.jsx"` is `/src/main.jsx`, so every root-relative reference was reported missing.)
    case("a root relative script src is resolved against the project",
         {"dashboard/index.html": '<!DOCTYPE html><div id="root"></div><script type="module" src="/src/main.jsx"></script>',
          "dashboard/src/main.jsx": "import { createRoot } from 'react-dom/client';\n"
                                    "createRoot(document.getElementById('root')).render(null);\n"},
         not_said=("does not exist in the workspace",)),
    case("a root relative reference to nothing is still reported",
         {"dashboard/index.html": '<!DOCTYPE html><script type="module" src="/src/main.jsx"></script>'},
         said=("does not exist in the workspace",)),

    # --- module systems ------------------------------------------------------
    # One run: `export function` with `testEnvironment: 'node'`, no transform. Jest is the one runner here that
    # cannot read ESM unconfigured; `node --test` reparses the same sources and passes (Node 20.20.2).
    case("esm source under a commonjs jest config is reported",
         {"index.html": '<div id="a"></div><script src="script.js"></script>',
          "script.js": "export function initTodoApp() {}", "jest.config.js": "module.exports = { testEnvironment: 'node' };"},
         said=("ES module syntax", "Cannot use import statement outside a module", "transform")),
    case("a jest transform is a declared module system",
         {"index.html": '<div id="a"></div><script src="script.js"></script>', "script.js": "export function initTodoApp() {}",
          "jest.config.js": "module.exports = { transform: { '^.+\\\\.js$': 'babel-jest' } };"},
         not_said=("ES module syntax",)),
    case("a module type is a declared module system",
         {"index.html": '<div id="a"></div><script src="script.js"></script>', "script.js": "export function initTodoApp() {}",
          "package.json": '{"type": "module"}'},
         not_said=("ES module syntax",)),
    # Node reparses a typeless `.js` that uses module syntax (since 20.19): the "invisible exports" finding was an
    # agent's misdiagnosis enshrined as a blocking check. The real defect - `export` behind a classic tag - stays.
    case("an undeclared module type is not a finding on this runtime",
         {"index.html": PAGE, "app.js": "function createTask(t){ return t; }\nexport { createTask };\n"},
         said=("plain <script> tag",), not_said=("Cannot use import statement outside a module", "loads them as CommonJS")),
    case("a declared module type clears the export finding",
         {"index.html": PAGE, "app.js": "export function a(){}\n", "package.json": '{"type": "module"}\n'},
         not_said=("does not provide an export named",)),

    # --- the stack the run chose ---------------------------------------------
    # One run chose Python / FastAPI / PostgreSQL / pytest and held express, mongoose, jest and an index.ts.
    case("a second language in the project is reported", {"main.py": "x=1", "package.json": '{"name":"a"}'},
         said=("chosen language is Python", "package.json"), stack=PY_STACK),
    case("the wrong database driver is reported", {"package.json": '{"dependencies":{"mongoose":"^7.0.0"}}'},
         said=("chosen database is PostgreSQL", "mongoose"), stack=PY_STACK),
    # One finding, not two at two severities; and `"jest" in "pytest"` once let jest through.
    case("the wrong test runner is reported once", {"package.json": '{"devDependencies":{"jest":"^29"}}'},
         said=("installs 'jest'", "chose 'pytest'"), not_said=("chosen testing framework is pytest",), stack=PY_STACK),
    case("the wrong backend framework is reported", {"package.json": '{"dependencies":{"express":"^4"}}'},
         said=("chosen framework is FastAPI",), stack=PY_STACK),
    case("the chosen frontend is not a conflicting framework", {"package.json": '{"dependencies":{"react":"^18"}}'},
         not_said=("chosen framework is FastAPI",), stack=PY_STACK),
    case("a conforming project reports no stack conflict",
         {"main.py": "from fastapi import FastAPI", "requirements.txt": "fastapi\npsycopg2\npytest\n"},
         said=(CLEAN + ".",), stack=PY_STACK),
    case("typescript is not a second language in a javascript project", {"package.json": "{}", "tsconfig.json": "{}"},
         not_said=("chosen language",), stack=JS_STACK),
    case("no stack means no conformance checking", {"package.json": '{"dependencies":{"mongoose":"^7"}}'},
         said=(CLEAN + ".",)),
    # An unfinished sprint has not built everything yet; absence is normal.
    case("a missing stack component is not reported", {"main.py": "from fastapi import FastAPI"},
         not_said=("PostgreSQL", "pytest"), stack=PY_STACK),

    # --- size against the brief's cap ----------------------------------------
    # One run shipped 631 application lines against "Maximum 500 lines of code" and passed every review.
    case("the report counts the application", {"index.html": "<div id='a'></div>\n" * 10, "app.js": "// x\n" * 40},
         said=("application:", "app.js")),
    case("lockfiles and bundles are not the product",
         {"app.js": "// x\n" * 5, "package-lock.json": "{}\n" * 5000, "vendor.min.js": "a\n" * 5000},
         not_said=("package-lock.json", "vendor.min.js")),
    case("a project with no countable files reports no size", {"README.md": "# hi"}, not_said=("Size of the product",)),
    # Measured on one run: the report said 901 lines against a 500 cap, 447 of them probes nothing loads.
    case("a script nothing loads is not counted as the application",
         {"index.html": '<!doctype html><html><body><script src="app.js"></script></body></html>',
          "app.js": "\n".join(f"// line {i}" for i in range(40)),
          "verify-milestone.mjs": "\n".join(f"// probe {i}" for i in range(300))},
         said=("application: 41 lines across 2 file(s)", "not counted: 300 lines across 1 file(s) nothing loads",
               "verify-milestone.mjs")),
    # The orphan list and the size report read the same set, so they cannot disagree.
    case("a stray is both named as never loaded and left out of the size",
         {"index.html": PAGE, "app.js": "// app\n", "stray.mjs": "// stray\n"},
         said=("stray.mjs is never loaded", "not counted: 2 lines across 1 file(s)")),
    case("a product with no strays reports no extra bucket", {"index.html": PAGE, "app.js": "// app\n"},
         not_said=("not counted:",)),
    # On one run nothing could say whether 609 raw lines broke a 500-line cap; 315 were code.
    case("the report separates code from blank and comment",
         {"index.html": PAGE, "app.js": "// a comment\n\nfunction createTask(t){\n    return t;\n}\n"
                                        "/* a block\n   that runs on */\nconst x = 1;\n"},
         said=("of them code (neither blank nor comment)",)),
    # Measured on one run: the review was handed `550 of them code` and accepted the milestone.
    case("a product over its declared budget is reported",
         {"docs/product_intake.md": "- Maximum 500 lines of code\n- Total source code stays within the 500-line limit\n",
          "package.json": '{"type": "module"}', "app.js": "export function a(x){ return x; }\n" * 600,
          "index.html": MODULE_PAGE},
         said=("against the 500-line maximum", "101 over")),
    case("a product inside its budget says nothing",
         {"docs/product_intake.md": "Maximum 500 lines of code\n", "app.js": "export function a(x){ return x; }\n" * 10,
          "index.html": MODULE_PAGE},
         not_said=("maximum this project",)),
    # One run: 631 lines of application and 1,558 of tests the round had installed.
    case("tests do not count against the product budget",
         {"docs/intake.md": "Maximum 500 lines of code\n", "app.js": "export function a(x){ return x; }\n" * 50,
          "index.html": MODULE_PAGE, "app.test.mjs": "import {a} from './app.js';\n" + "// a test line\n" * 900},
         not_said=("maximum this project",)),
    # A probe nothing loads is counted by neither the budget nor the size report.
    case("the budget check and the size report count the same lines",
         {"docs/intake.md": "Maximum 100 lines of code\n", "app.js": "export function a(x){ return x; }\n" * 40,
          "index.html": MODULE_PAGE, "verify-milestone.mjs": "console.log(1);\n" * 500},
         not_said=("maximum this project",)),

    # --- manifest claims the project does not support ------------------------
    case("the npm placeholder test script is reported",
         {"package.json": '{"scripts": {"test": "echo \\"Error: no test specified\\" && exit 1"}}'},
         said=("placeholder test script", "fails by design")),
    case("a real test script is not reported", {"package.json": '{"scripts": {"test": "node test.js"}}'},
         not_said=("placeholder test script",)),
    case("a main pointing nowhere is reported", {"package.json": '{"main": "index.js"}'},
         said=('`"main": "index.js"`', "does not exist")),
    case("a main that exists is not reported", {"package.json": '{"main": "app.js"}', "app.js": "// x"},
         not_said=('"main"',)),
    # One run shipped jsdom under `dependencies` against a brief ruling out external dependencies.
    case("a test package declared as a runtime dependency is reported", {"package.json": '{"dependencies": {"jsdom": "^29.1.1"}}'},
         said=("jsdom", "belongs in `devDependencies`"), stack=PY_STACK),
    case("a test package the stack chose is not reported", {"package.json": '{"dependencies": {"jest": "^29"}}'},
         not_said=("belongs in `devDependencies`",), stack=JS_STACK),
    case("devdependencies are left alone", {"package.json": '{"devDependencies": {"jsdom": "^29"}}'},
         not_said=("belongs in `devDependencies`",), stack=PY_STACK),
    case("an unparseable manifest is reported not raised", {"package.json": "{not json"}, said=("not valid JSON",)),
    # 153 passing tests and `npm test` answering "missing script: test".
    case("tests with no way to run them are reported",
         {"index.html": PAGE, "app.js": APP, "app.test.mjs": "import {a} from './app.js';\n", "package.json": '{"type": "module"}\n'},
         said=("declares no `test` script",)),
    case("a manifest with a test script is not reported",
         {"index.html": PAGE, "app.js": APP, "app.test.mjs": "import {a} from './app.js';\n",
          "package.json": '{"type": "module", "scripts": {"test": "node --test"}}\n'},
         not_said=("declares no `test` script",)),
    # Absent tests are a different finding with a different remedy.
    case("a project with no tests is not asked for a test script",
         {"index.html": PAGE, "app.js": APP, "package.json": '{"type": "module"}\n'},
         not_said=("declares no `test` script",)),
    # Measured on one run: the locked suite's `package.json` had no `test` script and a blocking defect no fixer
    # could close asked for one. The suite runs through its `run.json`.
    case("the acceptance suite s own manifest is not asked for a test script",
         {".project-directory": "app\n", "app/acceptance/run.json": json.dumps({"command": ["run"], "report": "r.xml"}),
          "app/acceptance/package.json": '{"devDependencies": {"@playwright/test": "1"}}\n',
          "app/acceptance/ui.spec.js": "import { test } from '@playwright/test';\n", "app/index.html": PAGE, "app/app.js": APP},
         not_said=("acceptance/package.json declares no `test` script",)),

    # --- a test that copies the code instead of importing it -----------------
    # Measured on one run: "this test file defines the same pure logic functions inline" - six tests passed on a copy.
    case("a test that redefines the code is reported",
         {"index.html": PAGE, "app.js": "function createTask(t){ return {t}; }\nfunction init(){}\ninit();\n",
          "tests/logic.test.js": "import {it} from 'node:test';\nimport assert from 'node:assert/strict';\n"
                                 "function createTask(t){ return {t}; }\n"},
         said=("defines createTask itself", "tests a copy")),
    # `node:assert/strict` contains a slash and is not the product; reading it as one silenced the first version.
    case("a builtin import does not count as reaching the application",
         {"app.js": "function createTask(t){}\n",
          "tests/a.test.js": "import assert from 'node:assert/strict';\nfunction createTask(t){}\n"},
         said=("defines createTask itself",)),
    # Importing the application and also defining a helper is deliberate.
    case("a test that imports the real module is not reported",
         {"index.html": PAGE, "app.js": "export function createTask(t){ return {t}; }\n",
          "tests/logic.test.js": "import {createTask} from '../app.js';\nfunction createTask(t){}\n"},
         not_said=("tests a copy",)),
    # Measured on one run: every behavioural assertion ran on inline copies; the real module was imported only to
    # check `typeof mod.addTask === 'function'`.
    case("importing a module and shadowing its exports is still a copy",
         {"index.html": '<!doctype html><script type="module" src="script.js"></script>',
          "script.js": "export function addTask(t){ return {t}; }\n",
          "script.test.mjs": "import {it} from 'node:test';\nimport assert from 'node:assert/strict';\n"
                             "function addTask(t){ return {t}; }\nit('adds', () => { assert.ok(addTask('a')); });\n"
                             "it('exports addTask', async () => {\n  const mod = await import('./script.js');\n"
                             "  assert.strictEqual(typeof mod.addTask, 'function');\n});\n"},
         said=("defines addTask itself", "tests a copy", "not these names")),
    case("a name reached through the imported namespace is not a copy",
         {"script.js": "export function addTask(t){ return {t}; }\n",
          "script.test.mjs": "import {it} from 'node:test';\nconst mod = await import('./script.js');\n"
                             "it('adds', () => { mod.addTask('a'); });\n"},
         not_said=("tests a copy",)),
    # An end-to-end helper shares a name with the application and nothing else: two reviewers rebutted this finding,
    # and a specialist sent to "fix" working code cost one run its life.
    case("a playwright fixture is not a copy",
         {"app.js": ADD_ITEM, "fixtures.ts": "import { expect, type Page } from '@playwright/test';\n"
                                             "export async function addTask(page: Page, title: string): Promise<void> {\n"
                                             "  await page.fill('#task-title', title);\n  await page.click('#add');\n}\n"},
         not_said=("tests a copy",)),
    case("a helper taking the page first is not a copy",
         {"app.js": ADD_ITEM, "e2e.spec.js": "export async function addTask(page, title) {\n"
                                             "  await page.getByRole('textbox').fill(title);\n}\n"},
         not_said=("tests a copy",)),
    case("a unit test copying the application is still a copy",
         {"app.js": ADD_ITEM, "app.test.mjs": "import { test } from 'node:test';\n"
                                              "function addTask(title, description) { return { title, description }; }\n"
                                              "test('adds', () => { addTask('a', 'b'); });\n"},
         said=("addTask", "tests a copy")),
    # The exemption is for a driver, not for the word `page` appearing.
    case("a copy that merely mentions a page variable is still a copy",
         {"app.js": ADD_ITEM, "app.test.mjs": "import { test } from 'node:test';\n"
                                              "function addTask(title, description) { return { title, description }; }\n"
                                              "const page = 1;\ntest('adds', () => { addTask('a', 'b'); });\n"},
         said=("tests a copy",)),

    # --- an application no runner can open ----------------------------------
    # Measured on one run: pure functions, a storage adapter and an `init()`, all in a single `index.html`.
    case("an application embedded in html is reported",
         {"index.html": "<!doctype html><html><body><script>\n" + "\n".join(f"  const x{i} = {i};" for i in range(40))
                        + "\n</script></body></html>"},
         said=("No test runner can import it", "<script src>")),
    case("a page that loads a script file is left alone",
         {"index.html": '<!doctype html><script src="app.js"></script><script>init();</script>',
          "app.js": "export function init(){}\n"},
         not_said=("No test runner can import it",)),
    case("a small inline script is not an application", {"index.html": "<!doctype html><script>\nconsole.log('hi');\n</script>"},
         not_said=("No test runner can import it",)),

    # --- a stylesheet rule nothing ever applies ------------------------------
    # Unlike an id, a class is often applied by script, so any mention of the word anywhere in the code counts.
    case("a class added at runtime is not reported",
         {"index.html": PAGE, "app.js": "button.classList.add('selected');\nel.className = `row ${'striped'}`;\n",
          "style.css": ".selected { color: red; }\n.striped { background: grey; }\n"},
         not_said=("no page or script ever puts",)),
    # On one run `.active` was dead and left alone, because "active" is one of the product's filter names.
    case("the check is conservative about common words",
         {"index.html": PAGE, "app.js": "const filters = ['all', 'active', 'completed'];\n",
          "style.css": "button.active { color: blue; }\n"},
         not_said=("no page or script ever puts",)),

    # --- instructions that do not match the project --------------------------
    # Measured on one run: `docs/deployment.md` said "Run with `node server.js`" and four reviews read it.
    case("a document naming a file that does not exist is reported",
         {"index.html": PAGE, "app.js": APP, "docs/deployment.md": "Run with `node server.js`, then open http://localhost:3000.\n"},
         said=("tells a reader to run `server.js`",)),
    case("a document naming a file that exists is not reported",
         {"index.html": PAGE, "app.js": APP, "docs/readme.md": "Run `node app.js` to start.\n"},
         not_said=("tells a reader to run",)),
    # Only a bare filename inside a code span counts.
    case("prose about a command is not a command",
         {"index.html": PAGE, "app.js": APP, "docs/notes.md": "A future version might ship a server.js and be run with node.\n"},
         not_said=("tells a reader to run",)),

    # --- a test that only passes from one directory --------------------------
    # One run's suite read `'./todo-app/index.html'`: green from the workspace root eight times, ENOENT from inside
    # the project directory, which is where anyone handed the project runs it.
    case("a test that opens a cwd relative path is reported",
         {"app.js": "export function a(){}\n", "index.html": MODULE_PAGE,
          "app.test.mjs": "import {readFileSync} from 'node:fs';\nconst page = readFileSync('./todo-app/index.html', 'utf-8');\n"},
         said=("relative to whatever directory it is run from", "import.meta.url")),
    case("a path anchored to the test file is left alone",
         {"app.js": "export function a(){}\n", "index.html": MODULE_PAGE,
          "app.test.mjs": "import {readFileSync} from 'node:fs';\nimport {fileURLToPath} from 'node:url';\n"
                          "import {dirname, join} from 'node:path';\nconst here = dirname(fileURLToPath(import.meta.url));\n"
                          "const page = readFileSync(join(here, 'index.html'), 'utf-8');\n"},
         not_said=("relative to whatever directory",)),
    # Application code reading a relative path runs from wherever the page loads it.
    case("application code reading a relative path is not reported",
         {"app.js": "import {readFileSync} from 'node:fs';\nconst x = readFileSync('./data/seed.json');\n"},
         not_said=("relative to whatever directory",)),

    # --- the Playwright presence check, narrowed 2026-09-19 ------------------
    # It fired on one `<div>` and a stylesheet, naming a package.json that did not exist.
    case("a static page is not asked for a browser test",
         {"index.html": '<div id="app">hello</div>', "styles.css": "#app { color: #fff; }"},
         not_said=("Playwright is not installed",)),
    case("a project with no manifest is not told to edit one",
         {"index.html": '<div id="app"></div><script src="app.js"></script>',
          "app.js": "document.getElementById('app').textContent = 'hi';"},
         not_said=("Playwright is not installed",)),
    case("a ui with logic and a manifest is still asked for one",
         {"index.html": '<div id="app"></div><script type="module" src="app.js"></script>',
          "app.js": "export function go() { document.getElementById('app'); }",
          "package.json": '{"name": "a", "version": "1.0.0", "type": "module"}'},
         said=("Playwright is not installed",)),
    case("a ui that already has playwright is left alone",
         {"index.html": '<div id="app"></div><script type="module" src="app.js"></script>',
          "app.js": "export function go() { document.getElementById('app'); }",
          "package.json": '{"name": "a", "version": "1.0.0", "type": "module", "devDependencies": {"@playwright/test": "^1.0.0"}}'},
         not_said=("Playwright is not installed",)),

    # --- a suite the gating command cannot run at all ------------------------
    # Measured on one run, which COMPLETED: `scripts.test` collected 34 passing tests while five Playwright tests in
    # `tests/app.test.ts` ran only through `test:e2e`, which no gate runs. All five failed when run afterwards.
    case("a typescript suite the test command cannot run is reported and blocks",
         {"package.json": json.dumps({"name": "a", "version": "1.0.0", "scripts": {"test": UNIT_PATTERN, "test:e2e": "npx playwright test"}}),
          "app.js": GO, "tests/unit.test.mjs": "import {test} from 'node:test';\ntest('x',()=>{});\n", "tests/app.test.ts": PW_TS_SUITE},
         said=("which never runs", "app.test.ts", "test:e2e", "a feature DOES NOT WORK")),
    case("it says when nothing runs the suite at all",
         {"package.json": json.dumps({"name": "a", "version": "1.0.0", "scripts": {"test": UNIT_PATTERN}}),
          "app.js": GO, "tests/app.test.ts": PW_TS_SUITE},
         said=("Nothing in the project runs them at all",)),
    # Measured on Node 24.21: a bare `node --test` ran `tests/f.test.ts`.
    case("typescript the command collects is not reported",
         {"package.json": NODE_TEST, "app.js": GO,
          "tests/app.test.ts": "import { test } from 'node:test';\nimport assert from 'node:assert';\n"
                               "const n: number = 1;\ntest('x', () => assert.equal(n, 1));\n"},
         not_said=("which never runs", "Nothing in the project runs them at all")),
    # Node 24 stops at ERR_UNKNOWN_FILE_EXTENSION on `.tsx`, however it is named.
    case("jsx is never run by node",
         {"package.json": NODE_TEST, "app.js": GO, "tests/view.test.tsx": "import { test } from 'node:test';\ntest('x', () => {});\n"},
         said=("view.test.tsx", "cannot load JSX")),
    case("an all javascript project is not newly flagged",
         {"package.json": NODE_TEST, "app.js": GO, "tests/unit.test.mjs": "import {test} from 'node:test';\ntest('x',()=>{});\n"},
         not_said=("does not parse TypeScript",)),
    # Jest and Vitest read their own config; a claim here would be a guess.
    case("a jest project decides its own discovery",
         {"package.json": '{"name":"a","version":"1.0.0","scripts":{"test":"jest"}}', "app.js": GO,
          "tests/app.test.ts": "test('ui', () => {});\n"},
         not_said=("does not parse TypeScript",)),

    # --- a test runner's name that is never bound ----------------------------
    # Measured live: a Playwright spec passing 24 of 24 was blocked as "ReferenceError: test is not defined" and told
    # to import from `node:test`, which would have broken it. Which module binds the name does not matter.
    case("a playwright spec is not told its import is missing",
         {"package.json": '{"name":"a","version":"1.0.0","scripts":{"test":"npx playwright test"},'
                          '"devDependencies":{"@playwright/test":"^1.0.0"}}',
          "app.js": GO, "app.spec.js": "import { test, expect } from '@playwright/test';\n"
                                       "test('ui', async ({ page }) => { await page.goto('/'); });\n"},
         not_said=("app.spec.js calls",)),
    case("a file that really imports nothing is still reported and blocks",
         {"package.json": NODE_TEST, "app.js": GO, "app.test.js": "test('x', () => {});\n"},
         said=("and nothing imports", "a feature DOES NOT WORK")),
]


@pytest.mark.parametrize("files, stack, said, not_said", CASES)
def test_the_cross_file_report(tmp_path, files, stack, said, not_said):
    report = summarise_integration(_workspace(tmp_path, files), stack)

    assert [text for text in said if text not in report] == [], report
    assert [text for text in not_said if text in report] == [], report


@pytest.mark.parametrize(
    "header",
    [
        "import { test, expect } from '@playwright/test';",
        "import { test } from 'node:test';",
        "import test from 'ava';",
        "const { test } = require('node:test');",
        "import { test as check } from 'vitest';",
    ],
)
def test_the_runner_s_name_imported_from_anywhere_counts(tmp_path, header):
    root = _workspace(tmp_path, {"package.json": NODE_TEST, "app.js": GO, "app.test.js": f"{header}\ntest('x', () => {{}});\n"})

    assert "and nothing imports" not in summarise_integration(root)


@pytest.mark.parametrize("package", ["linkedom", "happy-dom", "supertest", "playwright", "c8", "msw"])
def test_more_test_packages_are_recognised_as_dev_only(tmp_path, package):
    """One run's reviewer found `linkedom` as a production dependency and this check did not: the name was not
    listed. The list grows when a run shows a gap."""
    root = _workspace(tmp_path, {"package.json": '{"dependencies": {"%s": "^1"}}' % package})

    report = summarise_integration(root, PY_STACK)

    assert package in report and "belongs in `devDependencies`" in report


def test_an_unreadable_workspace_reports_rather_than_raises():
    assert "no cross-file checks ran" in summarise_integration("/does/not/exist")


def test_an_empty_workspace_says_so(tmp_path):
    assert "No HTML, CSS or JavaScript files" in summarise_integration(str(tmp_path))


def test_tests_are_counted_apart_from_the_application(tmp_path):
    """A cap on "lines of code" almost never means the test suite."""
    root = _workspace(tmp_path, {"index.html": "<div id='a'></div>\n", "app.js": "// x\n" * 20,
                                 "__tests__/a.test.js": "// t\n" * 200})

    report = summarise_integration(root)

    assert "counted separately" in report
    assert "200" not in report.split("application:")[1].split("\n")[0], "test lines must not inflate the application"


def test_a_class_nothing_applies_is_reported(tmp_path):
    """Found on one run's second sprint by a reviewer reading three files against each other: `.task-text` and
    `.empty-message` were styled and used by nothing."""
    root = _workspace(tmp_path, {
        "index.html": '<!doctype html><div class="task-item"></div><script src="app.js"></script>',
        "app.js": "const item = 'task-item';\n",
        "style.css": ".task-item { color: red; }\n.empty-message { display: none; }\n",
    })

    summary = summarise_integration(root)

    assert ".empty-message" in summary
    assert ".task-item" not in summary.split("styles")[-1].split(",")[0]


def test_an_empty_referenced_file_is_named_and_a_full_one_beside_it_is_not(tmp_path):
    """Present but empty is not the same as present. Measured on one run: index.html linked a zero-byte
    `style.css`, the reference check passed, and the size report counted it as one line of the product."""
    from app.analysis.integration_checks import _broken_local_references, _source_files

    _workspace(tmp_path, {"p/index.html": '<link rel="stylesheet" href="style.css">\n<script src="app.js"></script>',
                          "p/style.css": "", "p/app.js": "const a = 1;\n"})

    problems = _broken_local_references(_source_files(tmp_path), tmp_path)

    assert any("exists but is empty" in p and "style.css" in p for p in problems)
    assert not any("app.js" in p for p in problems)


def test_the_reviewer_is_given_the_checks_the_stack_conflicts_and_the_size(tmp_path):
    from app.agents.milestone_reviewer import build_milestone_review_request

    root = _workspace(tmp_path, {"index.html": '<div id="app"></div>\n', "styles.css": "#gone { color: red; }",
                                 "app.js": "// x\n" * 30, "package.json": '{"dependencies":{"mongoose":"^7"}}'})

    brief = build_milestone_review_request("goal", [], "", "", root, PY_STACK)["messages"][0]["content"]

    assert "Cross-file checks" in brief and "#gone" in brief
    assert "mongoose" in brief
    assert "Size of the product as built" in brief


@pytest.mark.parametrize("name, application", [
    # `test-contract.js` was read as application code and reported as an orphan "nothing runs"; it runs under
    # `node --test`.
    ("proj/test-contract.js", False), ("proj/test_helpers.js", False),
    # `.mjs` is how a project declares ESM without a package.json; measured on one run, the two files that proved
    # the copy-test fix had worked were the two the report told the reviewer to delete.
    ("a.test.mjs", False), ("a.test.cjs", False), ("a.spec.mjs", False), ("test-contract.mjs", False),
    ("tests/x.test.mjs", False),
    ("proj/app.js", True), ("proj/latest-news.js", True), ("app.mjs", True),
])
def test_a_test_file_is_told_from_application_code_by_its_name(name, application):
    from app.analysis.file_kinds import is_application

    assert is_application(name) is application


@pytest.mark.parametrize("source, code", [
    ("// line comment\n\n   \nfunction a(){}\n/* block\n   continues\n   ends */\nconst b = 2;\n# python style\n", 2),
    ("<!doctype html>\n<!-- a note\n     over lines -->\n<div></div>\n", 2),
    # An unterminated-block bug here would report almost nothing as code.
    ("/* one line */\nconst a = 1;\nconst b = 2;\n", 2),
    ("", 0),
    ("\n\n   \n", 0),
])
def test_comment_and_blank_lines_are_not_code(source, code):
    from app.analysis.integration_checks import _code_lines

    assert _code_lines(source) == code


@pytest.mark.parametrize("intake, budget", [
    ("Build a to-do list.\n", None),
    ("Maximum 500 lines of code\n", 500),
    ("stays within the 400-line limit\n", 400),
    # The most frequently stated number wins, ties to the smallest: one passing mention cannot move it.
    ("Maximum 500 lines of code\nTotal source code stays within the 500-line limit\n"
     "A 5000-line limit would be typical of a larger product.\n", 500),
])
def test_the_line_budget_is_read_from_the_documents_the_workflow_writes(tmp_path, intake, budget):
    from app.analysis.integration_checks import _declared_line_budget

    _workspace(tmp_path, {"docs/intake.md": intake})

    assert _declared_line_budget(tmp_path) == budget


def test_a_renamed_import_binds_the_name_on_the_right():
    """`import {addTask as make}` binds `make`, and `make` is what the tests call. A local `addTask` alongside it is
    then genuinely unused by them."""
    from app.analysis.integration_checks import _names_bound_from_a_relative_module

    bound = _names_bound_from_a_relative_module(
        "import {addTask as make, deleteTask} from './script.js';\n"
        "import * as everything from './other.js';\n"
        "const {loadTasks} = await import('./store.js');\n"
        "import assert from 'node:assert/strict';\n"
    )

    assert bound == {"make", "deleteTask", "everything", "loadTasks"}


def test_a_setup_file_given_with_an_equals_sign_is_followed() -> None:
    from app.analysis.integration_checks import _explicitly_imported_in_command

    assert _explicitly_imported_in_command("node --test --import=./tests/setup.mjs tests/") == ["./tests/setup.mjs"]
    assert _explicitly_imported_in_command("node --test --require=./setup.cjs") == ["./setup.cjs"]


def test_every_blocking_marker_still_appears_in_a_real_message():
    """Blocking is decided by exact phrases, so a reworded message downgrades a check in silence.

    This is the stale-marker failure twice over in one session: the audit script matched one of two read-repeat
    wordings and reported zero, and the stranded-TypeScript finding was classified untidy because its phrase was not
    in the tuple. A phrase that no check can produce any more is the warning sign for both.
    """
    import pathlib
    import re

    from app.analysis.integration_checks import _BREAKS_BEHAVIOUR

    source = pathlib.Path("src/app/analysis/integration_checks.py").read_text(encoding="utf-8")
    # Adjacent string literals are one string at runtime.
    joined = re.sub(r"[\"']\s*\n\s*(?:f)?[\"']", "", source)

    orphans = [m for m in _BREAKS_BEHAVIOUR if m not in joined]
    assert not orphans, (
        "these phrases mark a finding as blocking and no check produces them "
        f"any more, so whatever replaced them is now merely untidy: {orphans}"
    )
