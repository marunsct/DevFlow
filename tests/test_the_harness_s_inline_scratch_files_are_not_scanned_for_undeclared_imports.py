"""The harness's inline scratch files are not scanned for packages no manifest declares.

Measured on two lessons proposed from the finding: the check reported `textkit` (the product's own package) and `glob`
as imports no manifest declares, from `tmp-inline-<hash>.py` and `.cjs` files a command's inline code was written to.
"""
from __future__ import annotations

import pytest

from app.analysis import dependency_drift


@pytest.mark.parametrize("manifest, declared, scratch, code", [
    ("requirements.txt", "flask\n", "tmp-inline-95ae7701.py", "import notadeclaredpackage\n"),
    ("package.json", '{"dependencies": {"express": "^5"}}', "tmp-inline-7b0f9185.cjs",
     "const g = require('notdeclared');\n"),
], ids=["python", "javascript"])
def test_a_scratch_file_is_not_the_products_import(tmp_path, manifest, declared, scratch, code):
    (tmp_path / manifest).write_text(declared)
    (tmp_path / scratch).write_text(code)

    assert dependency_drift.undeclared(tmp_path) == []


def test_a_real_undeclared_import_is_still_found(tmp_path):
    (tmp_path / "requirements.txt").write_text("flask\n")
    (tmp_path / "app.py").write_text("import notadeclaredpackage\n")

    assert [name for name, _, _ in dependency_drift.undeclared(tmp_path)] == ["notadeclaredpackage"]
