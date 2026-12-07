"""The start script a browser pack ships listens on `PORT`, so a stranger who sets it reaches the page.

Measured on one React release: the README's `npm start` ran `vite --host 127.0.0.1`, which ignores `PORT`; with only
`PORT` set (the way a stranger starts it) nothing answered on that port and the stranger replay refused the release.
"""
import json

import pytest

from app.stacks.packs import browser_react, browser_svelte, browser_vue


@pytest.mark.parametrize("module", [browser_react, browser_svelte, browser_vue], ids=lambda m: m.__name__)
def test_each_browser_pack_s_start_script_reads_port(module):
    pack = next(value for value in vars(module).values()
                if getattr(value, "files", None) and "package.json" in value.files)
    manifest = json.loads(pack.files["package.json"].replace("{{project}}", "app"))

    assert "--port ${PORT:-5173}" in manifest["scripts"]["start"]
