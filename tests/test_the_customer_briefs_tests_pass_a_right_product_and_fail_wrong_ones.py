"""The held-out customer briefs' tests pass their reference and fail each wrong reference (launch plan L2).

Their tests find the routes, keys and controls the brief leaves open by the most tolerant means, so a test could be
so tolerant that it passes a wrong product, or so strict that it fails a right one. The reference proves the second
does not happen; the mutants (`mutants.json`: a refused write saved all the same, totals that keep a deleted record,
a missing file that is no error, ...) prove the first. The browser family needs Playwright: its mutants are proven to
build from the reference as it is (scored with `scripts/bench/score.py`), and where the scorer's Playwright runner is
installed, a right page that says each change aloud in a live region is scored as the scorer scores it.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BENCHMARKS = ROOT / "benchmarks"
PYTEST_FAMILIES = ("expenses-api", "csvsum-cli")

pytest.importorskip("httpx")

_spec = importlib.util.spec_from_file_location("bench_mutants", ROOT / "scripts" / "bench" / "mutants.py")
mutants = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mutants)


def _outcomes(product: Path, bench: Path, work: Path) -> dict[str, str]:
    """Test name -> passed/failed, for the hidden and the quality set run against `product` as the scorer runs them."""
    spec = json.loads((bench / "bench.json").read_text())
    found: dict[str, str] = {}
    for part in ("hidden", "quality"):
        tests = work / part
        shutil.copytree(bench / part, tests)
        data = work / f"{part}-data"
        data.mkdir()
        report = work / f"{part}.xml"
        subprocess.run(
            [sys.executable, "-m", "pytest", str(tests), "-q", "-p", "no:cacheprovider", f"--junitxml={report}",
             "--rootdir", str(tests), "-c", os.devnull, "-o", "addopts="],
            env={**os.environ, "PRODUCT_DIR": str(product), "DATA_DIR": str(data),
                 "BENCH_MODULE": str(spec.get("module", ""))},
            capture_output=True, text=True, timeout=300, cwd=work,
        )
        for case in ET.parse(report).getroot().iter("testcase"):
            failed = any(child.tag in {"failure", "error"} for child in case)
            found[case.get("name")] = "failed" if failed else "passed"
    return found


@pytest.mark.parametrize("name", PYTEST_FAMILIES)
def test_the_reference_passes_every_hidden_and_quality_test(name, tmp_path):
    bench = BENCHMARKS / name

    outcomes = _outcomes(bench / "reference", bench, tmp_path)

    assert len(outcomes) == json.loads((bench / "bench.json").read_text())["tests"] + 6
    assert {test for test, outcome in outcomes.items() if outcome != "passed"} == set()


_EXPENSES_IN_CENTS = {
    "name": "answers-in-cents-under-cents-keys",
    "edits": [
        {"file": "server.py",
         "old": 'out["amount"] = float(Decimal(expense["cents"]) / 100)',
         "new": 'out["amount_cents"] = expense["cents"]'},
        {"file": "server.py",
         "old": 'if path == "/totals":',
         "new": 'if path == "/expenses/totals":'},
        {"file": "server.py",
         "old": "return self._send(200, {c: float(Decimal(t) / 100) for c, t in totals.items()})",
         "new": 'rows = [{"category": c, "total_cents": t} for c, t in totals.items()]\n'
                '                return self._send(200, sorted(rows, key=lambda r: -r["total_cents"]))'},
    ],
}


def test_an_expenses_product_answering_cents_under_cents_keys_passes_every_test(tmp_path):
    """A product that took `amount` in euros but answered its records and totals in integer cents under `*_cents`
    keys scored 0/10 and 0/6: the rig read no total of the probe expense, so it found no totals at all."""
    bench = BENCHMARKS / "expenses-api"
    product = mutants.build(bench, _EXPENSES_IN_CENTS, tmp_path / "product")

    outcomes = _outcomes(product, bench, tmp_path)

    assert len(outcomes) == 16
    assert {test for test, outcome in outcomes.items() if outcome != "passed"} == set()


#: The reading-list reference saying each change aloud for a screen reader, in a live region above the list.
_READING_LIST_ANNOUNCED = {
    "name": "announces-each-change-in-a-live-region",
    "edits": [
        {"file": "public/index.html", "old": '  <p id="error" role="alert"></p>\n',
         "new": '  <p id="said" role="status" aria-live="polite"></p>\n  <p id="error" role="alert"></p>\n'},
        {"file": "public/app.js", "old": "const error = document.getElementById('error');\n",
         "new": "const error = document.getElementById('error');\nconst said = document.getElementById('said');\n"},
        {"file": "public/app.js",
         "old": "change(() => call('PATCH', `/api/books/${book.id}`, { status: status.value })));",
         "new": "change(() => call('PATCH', `/api/books/${book.id}`, { status: status.value })\n"
                "    .then(() => { said.textContent = `Moved ${book.title} to ${status.selectedOptions[0].text}`; })));"},
        {"file": "public/app.js", "old": "change(() => call('DELETE', `/api/books/${book.id}`)));",
         "new": "change(() => call('DELETE', `/api/books/${book.id}`)\n"
                "    .then(() => { said.textContent = `Removed ${book.title}`; })));"},
        {"file": "public/app.js",
         "old": "    await call('POST', '/api/books', { title: title.value, author: author.value });\n",
         "new": "    await call('POST', '/api/books', { title: title.value, author: author.value });\n"
                "    said.textContent = `Added ${title.value}`;\n"},
    ],
}


#: The reading-list reference filtering with a row of buttons instead of a select, each book keeping its status select:
#: the rig took an earlier test's book's select (it says "Finished") for the filter, and set that book finished.
_READING_LIST_FILTER_BUTTONS = {
    "name": "filters-with-buttons-beside-each-book-s-status-select",
    "edits": [
        {"file": "public/index.html",
         "old": '  <label>Show\n    <select id="filter" aria-label="Show">\n'
                '      <option value="all">All books</option>\n      <option value="want">Want to read</option>\n'
                '      <option value="reading">Reading</option>\n      <option value="finished">Finished</option>\n'
                '    </select>\n  </label>\n',
         "new": '  <div id="filter" role="group" aria-label="Show">\n'
                '    <button type="button" data-status="all">All books</button>\n'
                '    <button type="button" data-status="want">Want to read</button>\n'
                '    <button type="button" data-status="reading">Reading</button>\n'
                '    <button type="button" data-status="finished">Finished</button>\n  </div>\n'},
        {"file": "public/app.js", "old": "let books = [];\n", "new": "let books = [];\nlet showing = 'all';\n"},
        {"file": "public/app.js", "old": "filter.value === 'all' || book.status === filter.value",
         "new": "showing === 'all' || book.status === showing"},
        {"file": "public/app.js", "old": "filter.addEventListener('change', render);\n",
         "new": "filter.addEventListener('click', (event) => {\n"
                "  const button = event.target.closest('button');\n"
                "  if (button) { showing = button.dataset.status; render(); }\n"
                "});\n"},
    ],
}


def _playwright_outcomes(product: Path, bench: Path, work: Path) -> dict[str, str]:
    """Test name -> passed/failed for the hidden and quality specs run on a page with its own service, as the scorer
    runs them (`start.sh` with `PORT` and `DATA_DIR`, one worker); skipped where no Playwright runner is installed."""
    home = Path(os.environ.get("BENCH_RUNNERS", "/tmp/bench-runners")) / "node"
    if not (home / "node_modules" / "@playwright" / "test").is_dir() or shutil.which("npx") is None:
        pytest.skip(f"no Playwright runner at {home}")
    cache = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or Path.home() / ".cache" / "ms-playwright")
    wanted = json.loads((home / "node_modules" / "playwright-core" / "browsers.json").read_text())["browsers"]
    revision = next(b["revision"] for b in wanted if b["name"] == "chromium-headless-shell")
    shells = sorted(cache.glob("chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"))
    if not (cache / f"chromium_headless_shell-{revision}").is_dir() and not shells:
        pytest.skip(f"no Chromium for Playwright under {cache}")
    launch = {} if (cache / f"chromium_headless_shell-{revision}").is_dir() else {"executablePath": str(shells[-1])}
    found: dict[str, str] = {}
    for part in ("hidden", "quality"):
        specs = work / part
        shutil.copytree(bench / part, specs)
        (specs / "node_modules").symlink_to(home / "node_modules")
        data = work / f"{part}-data"
        data.mkdir()
        port = _free_port()
        report = work / f"{part}.xml"
        config = work / f"{part}.config.mjs"
        config.write_text(
            "export default {\n"
            f"  testDir: {json.dumps(str(specs))}, timeout: 30000, workers: 1, retries: 0,\n"
            f"  reporter: [['junit', {{ outputFile: {json.dumps(str(report))} }}]],\n"
            f"  outputDir: {json.dumps(str(work / ('results-' + part)))},\n"
            f"  use: {{ baseURL: 'http://127.0.0.1:{port}', launchOptions: {json.dumps(launch)} }},\n"
            f"  webServer: {{ command: {json.dumps(f'cd {product} && PORT={port} DATA_DIR={data} sh start.sh')}, "
            f"url: 'http://127.0.0.1:{port}/', reuseExistingServer: false, timeout: 60000 }},\n"
            "};\n")
        subprocess.run(["npx", "playwright", "test", "-c", str(config)], cwd=home, capture_output=True, text=True,
                       timeout=900)
        for case in ET.parse(report).getroot().iter("testcase"):
            failed = any(child.tag in {"failure", "error", "skipped"} for child in case)
            found[case.get("name")] = "failed" if failed else "passed"
    return found


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.mark.parametrize("right", [_READING_LIST_ANNOUNCED, _READING_LIST_FILTER_BUTTONS], ids=lambda m: m["name"])
def test_a_right_reading_list_page_shaped_another_way_passes_every_test(right, tmp_path):
    """Two correct delivered pages of another family said "Removed X" in a live region for a screen reader, and their
    rig read it as the removed entry still shown; this rig searched the page's text for a book's title the same way.
    A stored page filtering with buttons lost the filter tests: the rig took another book's status select for the
    filter."""
    bench = BENCHMARKS / "fullstack-reading-list"
    product = mutants.build(bench, right, tmp_path / "product")

    outcomes = _playwright_outcomes(product, bench, tmp_path)

    assert len(outcomes) == json.loads((bench / "bench.json").read_text())["tests"] + 5
    assert {test for test, outcome in outcomes.items() if outcome != "passed"} == set()


@pytest.mark.parametrize(
    "name, mutant",
    [(name, m) for name in PYTEST_FAMILIES for m in mutants.mutants_of(BENCHMARKS / name)],
    ids=lambda value: value["name"] if isinstance(value, dict) else value,
)
def test_a_wrong_reference_fails_the_tests_that_hold_the_brief_to_it(name, mutant, tmp_path):
    bench = BENCHMARKS / name
    product = mutants.build(bench, mutant, tmp_path / "product")

    outcomes = _outcomes(product, bench, tmp_path)

    assert {test: outcomes.get(test) for test in mutant["caught_by"]} == {test: "failed" for test in mutant["caught_by"]}


@pytest.mark.parametrize("name", [p.name for p in BENCHMARKS.iterdir() if (p / "mutants.json").is_file()])
def test_every_wrong_reference_builds_from_the_reference_and_names_tests_that_exist(name, tmp_path):
    bench = BENCHMARKS / name
    names = set()
    for part in ("hidden", "quality"):
        for path in [*(bench / part).glob("test_*.py"), *(bench / part).glob("*.spec.mjs")]:
            text = path.read_text()
            names |= {line.split("(")[0][4:] for line in text.splitlines() if line.startswith("def test_")}
            names |= {line.split("'")[1] for line in text.splitlines() if line.startswith("test('")}

    built = [mutants.build(bench, m, tmp_path / m["name"]) for m in mutants.mutants_of(bench)]

    assert len(built) >= 3
    assert all(set(m["caught_by"]) <= names for m in mutants.mutants_of(bench))
