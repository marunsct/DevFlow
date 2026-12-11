"""A browser interface served by its own HTTP service, both in JavaScript on Express."""

from __future__ import annotations

from app.stacks.packs._design import DESIGN_TOKENS

from app.stacks import StackPack
from app.stacks.packs import _javascript as js
from app.stacks.packs import node_http_api as api
from app.stacks.packs import _sandbox as sandbox

APP = """import express from 'express';
import { fileURLToPath } from 'node:url';

const publicDir = fileURLToPath(new URL('../public', import.meta.url));

// Builds the service: the JSON interface under /api, and the page from public/.
// `src/index.js` starts it; unit tests call it through `tests/http.js`.
export function createApp() {
  const app = express();
  app.use(express.json());

  app.get('/api/health', (request, response) => {
    response.json({ status: 'ok' });
  });

  app.use(express.static(publicDir));
  return app;
}
"""

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{{title}}</title>
  <link rel="stylesheet" href="styles.css">
</head>
<body>
  <main id="app">
    <h1>{{title}}</h1>
  </main>
  <script type="module" src="main.js"></script>
</body>
</html>
"""

PAGE_MAIN = """// The page's entry point: index.html loads this file as a module. Import the
// page's modules here and connect them to the page; reach the service with
// fetch('/api/...').

document.documentElement.dataset.ready = 'true';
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

SMOKE_UNIT = api.SMOKE_UNIT.replace("/health", "/api/health")

SMOKE_ACCEPTANCE = """import { test, expect } from '@playwright/test';

test('the page opens and the service answers', async ({ page, request }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('/');
  await expect(page.locator('html')).toHaveAttribute('data-ready', 'true');
  expect(errors).toEqual([]);
  expect((await request.get('/api/health')).ok()).toBeTruthy();
});
"""

GUIDE = js.UNIT_GUIDE + """
The service is built by `createApp()` in `src/app.js`: the JSON interface under
`/api/`, and the page from `public/` (`public/index.html` loads `public/main.js`
as a module). The page reaches the service with `fetch('/api/...')`. Data the
service stores lives under the directory in `DATA_DIR` (default `data/`). Unit
tests cover the service's modules and the page's modules that do not touch the
page; the page itself is covered by the acceptance suite.
""" + api.READS_ITS_DATA_FOLDER_WHEN_OPENED + " " + api.A_BODY_EXPRESS_REFUSES + " " + api.calls_the_service(
    "/api/items") + """
Show text a person typed with `textContent` (or a text node), never `innerHTML`, and do not escape it first:
`textContent` already shows markup as plain text, and a string escaped before it reads `&lt;b&gt;` on the page."""

ACCEPTANCE_GUIDE = """Acceptance tests go in `acceptance/`, named `<feature>.spec.js`, using
`@playwright/test`. The configuration starts the product's own service with an
empty `DATA_DIR`. Test what a user does through the page with the `page` fixture,
from `await page.goto('/')`. """ + js.FIND_CONTROLS + """ Act with `fill`,
`click` and `press('Enter')`. Test the service's interface with the `request`
fixture (`await request.post('/api/...', { data })`). To prove something
persists, change it, `await page.reload()`, and check it is still there. Tests run
one after another against the same service, so a test must create what it reads.
""" + js.NAMING

PACK = StackPack(
    name="fullstack-node",
    sandbox_image=sandbox.NODE,
    entrypoint="src/app.js",
    wired_by_imports=True,
    title="Browser app with its own HTTP service, in JavaScript on Express",
    kind="fullstack",
    language="javascript",
    frameworks=("express", "node", "node.js", "html", "vanilla", "javascript"),
    files={
        # The service's manifest, with the page probe's accessibility engine:
        # this product has a page, the service alone does not.
        "package.json": api.PACKAGE_JSON.replace(
            '"@playwright/test": "%s"' % js.PLAYWRIGHT,
            '"@playwright/test": "%s",\n    "axe-core": "%s"' % (js.PLAYWRIGHT, js.AXE_CORE),
        ),
        "playwright.config.js": js.playwright_config(
            "node src/index.js", "/api/health", screenshot="on", checks_the_page=True, fresh_store_per_file=True,
        ),
        js.SUITE_SERVER_PATH: js.SUITE_SERVER,
        "playwright.setup.mjs": js.page_check("/"),
        "src/app.js": APP,
        "src/index.js": api.INDEX,
        "public/index.html": PAGE,
        "public/main.js": PAGE_MAIN,
        "public/styles.css": STYLES,
        "start.sh": api.START,
        api.HTTP_HELPER_PATH: api.HTTP_HELPER,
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
    # And the request helper unit tests call the service through (LF.1693): the guide gave no way to reach the
    # service at all, and 5 of 11 runs' unit tests failed on plumbing of their own.
    kept_files=("playwright.config.js", "playwright.setup.mjs", api.HTTP_HELPER_PATH, js.SUITE_SERVER_PATH),
    kept_scripts=api.PACK.kept_scripts,
    smoke_files={
        "tests/scaffold-smoke.test.js": SMOKE_UNIT,
        "acceptance/scaffold-smoke.spec.js": SMOKE_ACCEPTANCE,
    },
    guide=GUIDE,
    acceptance_guide=f"{ACCEPTANCE_GUIDE}\n{js.FRESH_STORE_PER_FILE_GUIDE}",
    known_errors=api.EXPRESS_KNOWN_ERRORS,
    stack={
        "language": "JavaScript",
        "framework": "Express",
        "frontend_framework": "None (plain HTML, CSS and JavaScript modules)",
        "testing_framework": "node:test for unit tests, Playwright for acceptance tests",
    },
    check_families=frozenset({"javascript", "browser"}),
    evidence_dir="test-results/evidence",
    test_bugs=js.TEST_BUGS,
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
    ci_setup=js.CI_SETUP,
    ci_prepare=js.CI_BROWSERS,
    release_files=api.PACK.release_files,
)
