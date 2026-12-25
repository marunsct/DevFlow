"""A page rig reads a list of entries that is itself a live region as the entries, never as an announcement.

Measured on a frozen-week guestbook run: the page kept its whole list of entries inside `<div aria-live="polite">` so a
newly signed entry was read out, and the hidden rig - which takes text in a live region holding no control for an
announcement ("Added ...", "Thanks, ...") - found none of its entries: 4 of 9 hidden tests on a product whose API and
rendering were right, scored a silent loss. The brief states no such rule. A live region holding list items is a list;
an announcement holds a sentence. So a right guestbook whose list is live scores full marks, and a page that only
announces the entry, listing nothing, still loses the test that the entry is shown.

The rig is run as the scorer runs it (`sh start.sh` with `PORT` and `DATA_DIR`, one worker), with Playwright found where
the scorer keeps its runner (`$BENCH_RUNNERS/node`, default `/tmp/bench-runners/node`); skipped where there is none.
"""
from __future__ import annotations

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
BENCH = ROOT / "benchmarks" / "guestbook-app"

SERVER = r'''import json, os, sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

STORE = Path(os.environ.get("DATA_DIR", ".")) / "entries.json"
PAGE = (Path(__file__).parent / "index.html").read_bytes()

def load():
    return json.loads(STORE.read_text()) if STORE.exists() else []

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def answer(self, status, body, kind="application/json"):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/":
            return self.answer(200, PAGE, "text/html; charset=utf-8")
        if self.path == "/api/entries":
            return self.answer(200, load())
        return self.answer(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/api/entries":
            return self.answer(404, {"error": "not found"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"null")
        except ValueError:
            return self.answer(400, {"error": "not JSON"})
        name, message = (body or {}).get("name"), (body or {}).get("message")
        if not isinstance(name, str) or not name.strip() or not isinstance(message, str) or not message.strip() \
                or len(message) > 280:
            return self.answer(400, {"error": "refused"})
        entry = {"name": name, "message": message, "created_at": datetime.now(timezone.utc).isoformat()}
        STORE.parent.mkdir(parents=True, exist_ok=True)
        STORE.write_text(json.dumps([entry, *load()]))
        return self.answer(201, entry)

ThreadingHTTPServer(("127.0.0.1", int(os.environ["PORT"])), Handler).serve_forever()
'''

FORM = '''<form id="sign">
  <label for="name">Name</label> <input id="name">
  <label for="message">Message</label> <textarea id="message"></textarea>
  <button type="submit">Sign the guestbook</button>
</form>'''

SCRIPT = '''<script>
const list = document.getElementById('entries');
async function show() {
  const entries = await (await fetch('/api/entries')).json();
  list.replaceChildren(...entries.map((entry) => {
    const item = document.createElement('li');
    const who = document.createElement('strong');
    who.textContent = entry.name;
    const said = document.createElement('p');
    said.textContent = entry.message;
    item.append(who, said);
    return item;
  }));
}
document.getElementById('sign').addEventListener('submit', async (event) => {
  event.preventDefault();
  const name = document.getElementById('name').value, message = document.getElementById('message').value;
  const answer = await fetch('/api/entries', { method: 'POST', headers: { 'content-type': 'application/json' },
                                               body: JSON.stringify({ name, message }) });
  ANNOUNCE
  await show();
});
show();
</script>'''

#: The entries in a list inside a live region, so a new one is read out: a right product.
LIVE_LIST = (f'<!DOCTYPE html><html><body><h1>Guestbook</h1>{FORM}'
             '<div aria-live="polite"><ul id="entries"></ul></div>'
             + SCRIPT.replace("ANNOUNCE", "") + '</body></html>')

#: The entry announced in a status and listed nowhere the rig may read: the entry is never shown.
ANNOUNCED_ONLY = (f'<!DOCTYPE html><html><body><h1>Guestbook</h1>{FORM}'
                  '<p id="said" role="status"></p><ul id="entries" hidden></ul>'
                  + SCRIPT.replace("ANNOUNCE", "if (answer.status === 201) document.getElementById('said')"
                                               ".textContent = `Thanks, ${name}: ${message}`;")
                  + '</body></html>')


def _product(root: Path, page: str) -> Path:
    root.mkdir(parents=True)
    (root / "server.py").write_text(SERVER)
    (root / "index.html").write_text(page)
    (root / "start.sh").write_text(f'exec "{sys.executable}" server.py\n')
    return root


def _runner() -> tuple[Path, dict]:
    home = Path(os.environ.get("BENCH_RUNNERS", "/tmp/bench-runners")) / "node"
    if not (home / "node_modules" / "@playwright" / "test").is_dir() or shutil.which("npx") is None:
        pytest.skip(f"no Playwright runner at {home} (the scorer makes one with `npm install @playwright/test`)")
    cache = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or Path.home() / ".cache" / "ms-playwright")
    try:
        wanted = json.loads((home / "node_modules" / "playwright-core" / "browsers.json").read_text())["browsers"]
        revision = next(b["revision"] for b in wanted if b["name"] == "chromium-headless-shell")
    except (OSError, ValueError, KeyError, StopIteration):
        revision = ""
    if revision and (cache / f"chromium_headless_shell-{revision}").is_dir():
        return home, {}
    shells = sorted(cache.glob("chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"))
    if not shells:
        pytest.skip(f"no Chromium for Playwright under {cache}")
    return home, {"executablePath": str(shells[-1])}


def _hidden(product: Path, tmp_path: Path) -> dict[str, str]:
    """The guestbook's hidden specs run on the product as the scorer runs them; each test's failure, "" for a pass."""
    home, launch = _runner()
    specs = tmp_path / "work" / "hidden"
    shutil.copytree(BENCH / "hidden", specs)
    (specs / "node_modules").symlink_to(home / "node_modules")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    data = tmp_path / "data"
    data.mkdir()
    report = tmp_path / "work" / "report.xml"
    config = tmp_path / "work" / "playwright.config.mjs"
    server = f"cd {product} && PORT={port} DATA_DIR={data} sh start.sh"
    config.write_text(
        "export default {\n"
        f"  testDir: {json.dumps(str(specs))},\n"
        "  timeout: 30000, workers: 1, retries: 0,\n"
        f"  reporter: [['junit', {{ outputFile: {json.dumps(str(report))} }}]],\n"
        f"  outputDir: {json.dumps(str(tmp_path / 'work' / 'results'))},\n"
        f"  use: {{ baseURL: 'http://127.0.0.1:{port}', launchOptions: {json.dumps(launch)} }},\n"
        f"  webServer: {{ command: {json.dumps(server)}, url: 'http://127.0.0.1:{port}/', "
        "reuseExistingServer: false, timeout: 60000 },\n"
        "};\n")
    done = subprocess.run(["npx", "playwright", "test", "-c", str(config)], cwd=home, capture_output=True, text=True,
                          timeout=900)
    assert report.is_file(), (done.stdout + done.stderr)[-3000:]
    found = {}
    for case in ET.parse(report).getroot().iter("testcase"):
        bad = next((c for c in case if c.tag in ("failure", "error", "skipped")), None)
        found[case.get("name")] = "" if bad is None else f"{bad.tag}: {bad.get('message', '')}"[:400]
    return found


def test_a_guestbook_whose_list_of_entries_is_live_scores_full_marks(tmp_path):
    found = _hidden(_product(tmp_path / "product", LIVE_LIST), tmp_path)

    assert len(found) == 9 and not {t: m for t, m in found.items() if m}, {t: m for t, m in found.items() if m}


def test_a_page_that_only_announces_the_entry_does_not_show_it(tmp_path):
    found = _hidden(_product(tmp_path / "product", ANNOUNCED_ONLY), tmp_path)

    assert found["signing on the page shows the entry with its name and message"]
    assert not found["signing through the API answers 201"]
