"""A page pack on a development server keeps the start script its scaffold writes (LF.2025).

Measured on one run: the work orders rewrote the page's `package.json` with the framework's own scripts (`dev`, `build`,
`preview`) and no `start`; the harness kept only the test scripts, so nothing put the start back, the README the harness
writes named no line that starts the product, and the stranger replay refused a release whose hidden tests all passed.
"""
from __future__ import annotations

import json

import pytest

from app.stacks import contract, pack_named
from app.stacks.release_docs import _the_pack_s_start

#: The framework's own scripts, as its project generator writes them: no `start`.
FRAMEWORK_SCRIPTS = {"dev": "vite", "build": "vite build", "preview": "vite preview", "test": "vitest run"}


@pytest.mark.parametrize("name", ["browser-react", "browser-vue", "browser-svelte"])
def test_a_start_script_a_stage_dropped_is_put_back_as_the_scaffold_wrote_it(tmp_path, name):
    contract.write(tmp_path, pack_named(name), "notes", "Notes")
    project = tmp_path / "notes"
    project.mkdir()
    (project / "package.json").write_text(json.dumps({"name": "notes", "scripts": FRAMEWORK_SCRIPTS}))

    contract.enforce(tmp_path)

    scripts = json.loads((project / "package.json").read_text())["scripts"]
    assert scripts["start"] == "vite --host 127.0.0.1 --port ${PORT:-5173}"
    assert scripts["dev"] == "vite"


@pytest.mark.parametrize("name", ["browser-react", "browser-vue", "browser-svelte"])
def test_the_readme_is_told_to_start_the_page_with_it(tmp_path, name):
    (tmp_path / "package.json").write_text(json.dumps({"scripts": FRAMEWORK_SCRIPTS}))

    assert _the_pack_s_start(pack_named(name), tmp_path) == ["npm start"]
