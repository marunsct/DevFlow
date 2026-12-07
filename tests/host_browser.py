"""Whether this host's headless Chromium can draw to a canvas and read it back, asked once per test session.

The page facts the pack's checks read colours through a one-pixel canvas. On a host whose browser hangs on a canvas
(measured: the GPU process stalls while the owner's model servers hold the card) the browser tests would wait out their
90 second limits and fail for a reason that is the host's, not the code's; they skip, with the reason, instead.
"""
from __future__ import annotations

import functools
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAYWRIGHT = ROOT / "scripts" / "ui" / "node_modules" / "playwright-core"
CHROMES = sorted(Path(os.path.expanduser("~/.cache/ms-playwright")).glob(
    "chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"))

_SCRIPT = """import { chromium } from %(lib)s;
const browser = await chromium.launch({ executablePath: %(exe)s });
const page = await browser.newPage();
await page.setContent('<p>x</p>');
const seen = await Promise.race([
  page.evaluate(() => { const c = document.createElement('canvas'); c.width = 1; c.height = 1;
    const x = c.getContext('2d', { willReadFrequently: true }); x.fillStyle = 'red'; x.fillRect(0, 0, 1, 1);
    return x.getImageData(0, 0, 1, 1).data[0]; }),
  new Promise((resolve) => setTimeout(() => resolve(-1), 8000)),
]);
console.log(seen);
process.exit(0);
"""


@functools.lru_cache(maxsize=1)
def can_draw() -> bool:
    """True when node, playwright-core and a headless Chromium are here and the browser answers a canvas read-back."""
    if not (PLAYWRIGHT.is_dir() and CHROMES and shutil.which("node")):
        return False
    import json

    with tempfile.TemporaryDirectory() as folder:
        script = Path(folder) / "probe.mjs"
        script.write_text(_SCRIPT % {"lib": json.dumps(str(PLAYWRIGHT / "index.mjs")), "exe": json.dumps(str(CHROMES[-1]))})
        try:
            done = subprocess.run(["node", str(script)], capture_output=True, text=True, timeout=30)
        except (subprocess.TimeoutExpired, OSError):
            return False
    return done.stdout.strip().splitlines()[-1:] == ["255"]
