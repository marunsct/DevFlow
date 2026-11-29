"""The inner-part probe also presses controls a page shows after it loads (OR.7).

Measured on one browser run (LF.1690): a control's inner part ignored a press and a hidden test failed; the page check
then pressed each control's inner parts, but only the controls there when the page loaded. A control a page draws once
its data has come, once it holds a record, or once another control is pressed was never pressed. The probe now waits for
the page to settle, reads the controls again after each press, and adds a record the way a person does - a word in each
empty text field and Enter - before it reads them once more.
"""
from __future__ import annotations

import glob
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from app.stacks.packs import _javascript

ROOT = Path(__file__).resolve().parents[1]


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


needs_a_browser = pytest.mark.skipif(
    not (shutil.which("node") and _playwright_core() and _chrome()),
    reason="needs node, playwright-core and a headless Chromium")

#: A listener on the list that acts only when the element pressed is the control itself.
ON_THE_PRESSED_ELEMENT = """document.getElementById('items').addEventListener('click', (event) => {
  if (event.target.classList.contains('done')) event.target.closest('li').classList.toggle('finished');
});"""
ON_THE_ENCLOSING_CONTROL = """document.getElementById('items').addEventListener('click', (event) => {
  const control = event.target.closest('.done');
  if (control) control.closest('li').classList.toggle('finished');
});"""

#: Each record shows its own control, with a mark in an element of its own; no record is there when the page loads.
SHOWN_ONCE_A_RECORD_IS_ADDED = """<!doctype html><html><body>
<form id="add"><input id="title" aria-label="Title"></form>
<ul id="items"></ul>
<script>
document.getElementById('add').addEventListener('submit', (event) => {
  event.preventDefault();
  const title = document.getElementById('title');
  if (!title.value.trim()) return;
  const item = document.createElement('li');
  item.innerHTML = '<span></span> <button class="done">Done <span class="mark">(x)</span></button>';
  item.firstChild.textContent = title.value;
  document.getElementById('items').append(item);
  title.value = '';
});
%s
</script>
</body></html>"""

#: The same control, drawn half a second after the page loads, as a page does once its data has come.
DRAWN_AFTER_THE_LOAD = """<!doctype html><html><body>
<ul id="items"></ul>
<script>
setTimeout(() => {
  document.getElementById('items').innerHTML =
    '<li>One <button class="done">Done <span class="mark">(x)</span></button></li>';
}, 500);
%s
</script>
</body></html>"""

#: Shown only once another control is pressed, one whose parts act as it does.
SHOWN_AFTER_ANOTHER_PRESS = """<!doctype html><html><body>
<button id="open">Show <span>(1)</span></button>
<ul id="items"></ul>
<script>
document.getElementById('open').addEventListener('click', () => {
  document.getElementById('items').innerHTML =
    '<li>One <button class="done">Done <span class="mark">(x)</span></button></li>';
});
%s
</script>
</body></html>"""


def _probed(tmp_path: Path, page_text: str) -> list[str]:
    page = tmp_path / "page.html"
    page.write_text(page_text)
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


@needs_a_browser
@pytest.mark.parametrize("page", [SHOWN_ONCE_A_RECORD_IS_ADDED, DRAWN_AFTER_THE_LOAD, SHOWN_AFTER_ANOTHER_PRESS],
                         ids=["once-a-record-is-added", "drawn-after-the-load", "after-another-press"])
def test_a_control_shown_after_the_page_loads_is_pressed_too(tmp_path, page):
    found = _probed(tmp_path, page % ON_THE_PRESSED_ELEMENT)

    assert len(found) == 1, found
    assert '"Done (x)"' in found[0] and '"(x)"' in found[0] and "does nothing" in found[0]


@needs_a_browser
@pytest.mark.parametrize("page", [SHOWN_ONCE_A_RECORD_IS_ADDED, DRAWN_AFTER_THE_LOAD, SHOWN_AFTER_ANOTHER_PRESS],
                         ids=["once-a-record-is-added", "drawn-after-the-load", "after-another-press"])
def test_such_a_control_whose_parts_act_as_it_does_is_not_found(tmp_path, page):
    assert _probed(tmp_path, page % ON_THE_ENCLOSING_CONTROL) == []


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_page_check_with_it_stays_valid_javascript(tmp_path):
    script = tmp_path / "page-check.mjs"
    script.write_text(_javascript.page_check("/"))

    done = subprocess.run(["node", "--check", str(script)], capture_output=True, text=True, timeout=60)

    assert done.returncode == 0, done.stderr[-600:]
