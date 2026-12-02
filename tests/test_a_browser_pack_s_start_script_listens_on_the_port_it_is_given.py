"""The start script a browser pack ships listens on `PORT`, so a stranger who sets it reaches the page.

Measured on one React release: the README's `npm start` ran `vite --host 127.0.0.1`, which ignores `PORT`; with only
`PORT` set (the way a stranger starts it) nothing answered on that port and the stranger replay refused the release.
"""
from app.stacks.packs import browser_react, browser_svelte, browser_vue


def test_each_browser_pack_s_start_script_reads_port():
    for pack in (browser_react, browser_svelte, browser_vue):
        start = pack.KEPT_START if hasattr(pack, "KEPT_START") else None
        text = open(pack.__file__, encoding="utf-8").read()
        assert '"start": "vite --host 127.0.0.1 --port ${PORT:-5173}"' in text, pack.__name__
        assert start is None or "PORT" in start
