"""A control whose inner part does nothing when pressed is found by the page check and raised as a defect (LF.1690).

Measured on one run: each filter control showed a count in an element of its own (`All <span>(2)</span>`), and one
listener on their container acted only when the element pressed was the control itself. Where Playwright presses a
control - its centre - depends on the fonts: in the run's browser image it met the label, so the locked suite passed
27 of 27 at every measurement; in the scorer's image it met the count, the filter never changed, and a hidden test
failed with the run delivered. Nothing the run measured could show it. The page check now presses each control's
inner part itself, and activates the control only when that press changed nothing.
"""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance import suite
from app.graph import acceptance_nodes
from app.stacks.packs import _javascript

ROOT = Path(__file__).resolve().parents[1]
BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def _playwright_core() -> Path | None:
    for root in (ROOT, ROOT.parents[2] if ROOT.parent.name == "worktrees" else ROOT):
        found = root / "scripts" / "ui" / "node_modules" / "playwright-core" / "index.mjs"
        if found.is_file():
            return found
    return None


def _chrome() -> str | None:
    found = sorted(glob.glob(os.path.expanduser(
        "~/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell")))
    return found[-1] if found else None


FILTERS = """<!doctype html><html><body>
<div id="filters">
  <button class="filter" data-view="every">All <span class="count">(0)</span></button>
  <button class="filter" data-view="open">Open <span class="count">(0)</span></button>
</div>
<p id="view">every</p>
<button id="plain">Plain</button>
<script>%s</script>
</body></html>"""

#: The listener the run's product had: it compares the element pressed itself.
ON_THE_PRESSED_ELEMENT = """document.getElementById('filters').addEventListener('click', (event) => {
  if (event.target.classList.contains('filter')) document.getElementById('view').textContent = event.target.dataset.view;
});"""
#: The same listener finding the control around the element pressed.
ON_THE_ENCLOSING_CONTROL = """document.getElementById('filters').addEventListener('click', (event) => {
  const control = event.target.closest('.filter');
  if (control) document.getElementById('view').textContent = control.dataset.view;
});"""
#: A listener on each control.
ON_EACH_CONTROL = """for (const control of document.querySelectorAll('.filter')) {
  control.addEventListener('click', () => { document.getElementById('view').textContent = control.dataset.view; });
}"""


def _probed(tmp_path: Path, script: str) -> list[str]:
    page = tmp_path / "page.html"
    page.write_text(FILTERS % script)
    runner = tmp_path / "probe.mjs"
    runner.write_text(
        f"import {{ chromium }} from {json.dumps(str(_playwright_core()))};\n"
        f"const browser = await chromium.launch({{ executablePath: {json.dumps(_chrome())} }});\n"
        f"const found = await ({_javascript.INERT_PARTS})(browser, 'file://' + {json.dumps(str(page))});\n"
        "console.log(JSON.stringify(found));\nawait browser.close();\n"
    )
    done = subprocess.run(["node", str(runner)], capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout.strip().splitlines()[-1])


needs_a_browser = pytest.mark.skipif(
    not (shutil.which("node") and _playwright_core() and _chrome()),
    reason="needs node, playwright-core and a headless Chromium")


@needs_a_browser
def test_a_listener_that_reads_only_the_pressed_element_is_found(tmp_path):
    found = _probed(tmp_path, ON_THE_PRESSED_ELEMENT)

    assert len(found) == 2
    assert all('"(0)"' in item and "does nothing" in item for item in found)
    assert "All" in found[0] and "Open" in found[1]


@needs_a_browser
@pytest.mark.parametrize("script", [ON_THE_ENCLOSING_CONTROL, ON_EACH_CONTROL], ids=["enclosing", "each"])
def test_a_control_whose_parts_act_as_the_control_is_not_found(tmp_path, script):
    assert _probed(tmp_path, script) == []


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_page_check_runs_it_and_stays_valid_javascript(tmp_path):
    script = tmp_path / "page-check.mjs"
    script.write_text(_javascript.page_check("/"))

    done = subprocess.run(["node", "--check", str(script)], capture_output=True, text=True, timeout=60)

    assert done.returncode == 0, done.stderr[-600:]
    assert "layout.inertParts = await" in script.read_text()


def _measured(root: Path, inert: list[str]) -> dict:
    path = root / suite.RESULT_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"ran": True, "shows": '- button "All"', "inert_parts": inert}))
    return {"repository": SimpleNamespace(root_path=str(root)), "document": SimpleNamespace(text="")}


FOUND = '"All (2)": a press on its "(2)" does nothing, while a press on the control itself changes the page'


def test_the_finding_is_a_major_defect_naming_the_control_and_its_part(tmp_path):
    [defect] = acceptance_nodes.interface_defects(_measured(tmp_path, [FOUND]))

    assert defect.severity == "major"
    assert '"All (2)"' in defect.actual_behavior and '"(2)"' in defect.actual_behavior
    assert "enclosing control" in defect.expected_behavior


def test_no_finding_is_no_defect(tmp_path):
    assert acceptance_nodes.interface_defects(_measured(tmp_path, [])) == []


def test_its_words_avoid_the_product_words(tmp_path):
    [defect] = acceptance_nodes.interface_defects(_measured(tmp_path, ["x"]))

    said = " ".join([defect.description, defect.reproduction_steps, defect.expected_behavior])
    assert not BANNED.search(said), BANNED.search(said)
