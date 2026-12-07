"""CommonJS left in `.js` files after the manifest declared ESM.

`"type": "module"` reaches every `.js` file in the package at once, and
`require` and `module` stop existing in all of them. Verified in the worker
image on Node 20.20.2:

    ReferenceError: require is not defined in ES module scope, you can use
    import instead
    ReferenceError: module is not defined in ES module scope

One run is what this is for. `specialist_testing_1` added
`"type":"module"` to the manifest while four of its five test files still used
`require('../app.js')`, then converted them one at a time, each discovered by
a separate failing `npm test`.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.analysis.integration_checks import summarise_integration

ESM_MANIFEST = '{"name":"p","type":"module","scripts":{"test":"node --test"}}'
PLAIN_MANIFEST = '{"name":"p","scripts":{"test":"node --test"}}'
REQUIRES = "const { addTask } = require('../app.js');\n"
EXPORTS = "function addTask() {}\nmodule.exports = { addTask };\n"
IMPORTS = "import { addTask } from '../app.js';\n"
FINDING = "require is not defined in ES module scope"


def _summary(tmp_path: Path, files: dict[str, str]) -> str:
    for name, content in files.items():
        path = tmp_path / "app" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return summarise_integration(str(tmp_path))


def test_every_contradicting_file_is_named_in_one_finding_that_says_why(tmp_path):
    summary = _summary(tmp_path, {
        "package.json": ESM_MANIFEST,
        "test/addTask.test.js": REQUIRES,
        "test/editTask.test.js": REQUIRES,
        "app.js": IMPORTS,
    })

    assert summary.count(FINDING) == 1
    assert "test/addTask.test.js" in summary and "test/editTask.test.js" in summary
    assert "a failing test run per file" in summary, "one at a time is the expensive way"


@pytest.mark.parametrize("source", [
    EXPORTS,  # `module.exports` counts as well as `require`
    "const fs = require('fs');\n",  # the feature-detection exemption is per file
    # Blanking string literals removes the quote `require('y')` was matched by; the first version of the stripper
    # insisted on that quote and so hid every real require it was meant to preserve.
    "const x = require('y');\n",
])
def test_commonjs_in_a_js_file_under_a_module_manifest_is_reported(tmp_path, source):
    assert FINDING in _summary(tmp_path, {"package.json": ESM_MANIFEST, "app.js": source})


@pytest.mark.parametrize("files", [
    pytest.param({"package.json": ESM_MANIFEST, "test/a.test.js": IMPORTS, "app.js": IMPORTS}, id="all-agree"),
    # Verified in the worker image: `.cjs` keeps `require` under type: module.
    pytest.param({"package.json": ESM_MANIFEST, "test/a.test.cjs": REQUIRES}, id="cjs-file"),
    # Node reparses a typeless `.js` that uses module syntax - measured.
    pytest.param({"package.json": PLAIN_MANIFEST, "test/a.test.js": REQUIRES}, id="no-declared-type"),
    pytest.param({"package.json": ESM_MANIFEST, "node_modules/left-pad/index.js": REQUIRES}, id="installed-package"),
    # An agent converting a file comments the old call out; a check reading raw text went on reporting it.
    pytest.param({"package.json": ESM_MANIFEST, "app.js": "// const x = require('y');\nexport const z = 1;\n"},
                 id="line-comment"),
    pytest.param({"package.json": ESM_MANIFEST, "app.js": "/* module.exports = {}; */\nexport const z = 1;\n"},
                 id="block-comment"),
    pytest.param({"package.json": ESM_MANIFEST, "app.js": "export const s = \"require('x')\";\n"}, id="in-a-string"),
    # `typeof module !== 'undefined'` does not throw on an undeclared identifier, so the file loads and runs
    # (verified on Node 20.20.2). The guard is recognised by `'undefined'`, which stripping removes: matching it
    # against stripped code made every guarded file among the stored workspaces report as broken again.
    pytest.param({"package.json": ESM_MANIFEST, "app.js": (
        "export const Task = 1;\n"
        "if (typeof module !== 'undefined' && module.exports) {\n"
        "  module.exports = { Task };\n"
        "}\n")}, id="feature-detected"),
])
def test_a_package_that_node_loads_is_left_alone(tmp_path, files):
    assert FINDING not in _summary(tmp_path, files)
