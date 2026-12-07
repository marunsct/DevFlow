"""Application modules that nothing but a test ever loads.

A test importing a module counts as a reference - right for "is this dead code", wrong for "does the product run".
One run's milestone review found it by reading, which is luck rather than design: `index.html` carried no `<script>`
tag, `app.js` was imported only by `app.test.mjs`, and the suite was 5 of 5 green over a product that never loaded.
Across the 55 stored workspaces this holds for 8 of them, one of which loaded `app.js` from the page and pointed both
test files at a parallel `app.mjs`.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.analysis.integration_checks import (
    _reached_only_by_its_tests as only_tests_reach,
    _severity_of,
)

APP = "export function addTask(t) { return t; }\n"
SUITE = (
    "import { test } from 'node:test';\n"
    "import { addTask } from './app.js';\n"
    "test('x', () => { addTask(1); });\n"
)
PAGE_WITHOUT = "<!DOCTYPE html><button id='a'>A</button><button id='b'>B</button>"
PAGE_WITH = PAGE_WITHOUT + "<script type='module' src='app.js'></script>"


def _problems(tmp_path: Path, files: dict[str, str]) -> list[str]:
    project = tmp_path / "app"
    project.mkdir()
    for name, content in files.items():
        (project / name).write_text(content, encoding="utf-8")
    return only_tests_reach([p for p in project.rglob("*") if p.is_file()], tmp_path)


def test_a_module_the_page_never_loads_is_reported_as_breaking(tmp_path):
    problems = _problems(tmp_path, {"index.html": PAGE_WITHOUT, "app.js": APP, "app.test.mjs": SUITE})

    assert len(problems) == 1
    assert "app.js" in problems[0] and "the page never runs it" in problems[0]
    assert _severity_of(problems[0]) == "BREAKS"


@pytest.mark.parametrize("page", [
    PAGE_WITHOUT,
    # An inline script that imports nothing does not load it.
    PAGE_WITHOUT + "\n<script>console.log('hello')</script>",
], ids=["no-script", "inline-script-importing-nothing"])
def test_a_page_that_does_not_load_the_module_leaves_it_reported(tmp_path, page):
    assert len(_problems(tmp_path, {"index.html": page, "app.js": APP, "app.test.mjs": SUITE})) == 1


def test_the_parallel_implementation_case(tmp_path):
    """The page loads `app.js`, both suites import `app.mjs`."""
    problems = _problems(tmp_path, {
        "index.html": PAGE_WITHOUT + "<script src='app.js'></script>",
        "app.js": APP,
        "app.mjs": APP,
        "app.test.mjs": "import { addTask } from './app.mjs';\n",
    })

    assert len(problems) == 1 and "app.mjs" in problems[0]


@pytest.mark.parametrize("files", [
    {"index.html": PAGE_WITH, "app.js": APP, "app.test.mjs": SUITE},
    # Another application file imports it.
    {"index.html": PAGE_WITH, "app.js": "import { helper } from './helper.js';\n" + APP,
     "helper.js": "export function helper() {}\n", "app.test.mjs": "import { helper } from './helper.js';\n"},
    # A server-side module: "load it from the page" is wrong for a server.
    {"index.html": PAGE_WITH, "app.js": APP,
     "server.js": "import { createServer } from 'http';\nexport function start() {}\n",
     "server.test.mjs": "import { start } from './server.js';\n"},
    # A library or a CLI is not expected to be loaded by a page.
    {"app.js": APP, "app.test.mjs": SUITE},
    # Dead code no test touches is a different finding.
    {"index.html": PAGE_WITHOUT, "app.js": APP},
    # A `<script type="module">` that imports the file loads it, a normal way to write an entry point.
    {"index.html": PAGE_WITHOUT + "\n<script type=\"module\">\n  import { addTask } from './app.js';\n"
                                  "  addTask('x');\n</script>", "app.js": APP, "app.test.mjs": SUITE},
], ids=["loaded-by-the-page", "imported-by-another-file", "server-side", "no-page", "dead-code", "inline-module"])
def test_a_module_the_product_reaches_or_that_no_page_owes_is_left_alone(tmp_path, files):
    assert _problems(tmp_path, files) == []
