"""A manifest whose `"type"` contradicts the `.js` files beside it.

One line of one file decides how Node parses every `.js` in the directory, and
the stage that writes it is rarely the stage that wrote them. One run's
`specialist_testing_3`, reaching for jest to escape a failing assertion,
rewrote `"type": "module"` to `"type": "commonjs"` while every export in
`app.js` was still ES syntax. The write went through in silence; `node --check
app.js` then gave `SyntaxError: Unexpected token 'export'` and nothing in the
product loaded under Node again.

Seven of the fifty-one stored workspaces end the other way round - `"type":
"module"` over a file still calling `require` - which is 8 of 56 manifests
once one run is counted.

A note and not a refusal: flipping the type is the legitimate first step of a
conversion, and refusing it would leave no order in which the work could be
done.
"""

from __future__ import annotations

import json

import pytest

from app.tools.repository import write_approved_artifact


def _note(tmp_path, manifest: dict, **files: str) -> str:
    project = tmp_path / "proj"
    project.mkdir(exist_ok=True)
    for name, body in files.items():
        (project / name.replace("__", ".")).write_text(body)
    written = write_approved_artifact(tmp_path, "proj/package.json", json.dumps(manifest))
    return written.get("note", "")


@pytest.mark.parametrize("manifest, files, named", [
    ({"type": "commonjs"}, {"app__js": "export function addTask(t) {}\n"},
     ["app.js", '"type": "commonjs"', "ES module syntax"]),
    ({"type": "module"}, {"app__js": "const fs = require('fs');\nmodule.exports = {};\n"}, ["app.js", "CommonJS syntax"]),
    # One run left `jest.config.js` on `module.exports` under `"type": "module"`, where it throws
    # `ReferenceError: module is not defined in ES module scope`: a tool config is the common case.
    ({"type": "module"}, {"jest__config__js": "module.exports = { testMatch: ['**/*.mjs'] };\n"}, ["jest.config.js"]),
], ids=["commonjs-over-es-modules", "module-over-a-require", "a-tool-config"])
def test_a_type_the_files_beside_it_contradict_is_named(tmp_path, manifest, files, named):
    note = _note(tmp_path, manifest, **files)

    assert all(fact in note for fact in named), note


@pytest.mark.parametrize("manifest, files", [
    ({"type": "module"}, {"app__js": "export function a() {}\n"}),
    ({"type": "commonjs"}, {"app__js": "module.exports = {};\n"}),
    ({"name": "p"}, {"app__js": "export function a() {}\n"}),
    # Mixed syntax is another check's problem; this one speaks only when a file is wholly on the other side.
    ({"type": "commonjs"}, {"app__js": "import x from 'y';\nmodule.exports = {};\n"}),
    ({"type": "module"}, {"app__js": "// const x = require('y');\nexport function a() {}\n"}),
    # `.mjs` is always a module and `.cjs` always CommonJS: only `.js` is decided by the `type` field.
    ({"type": "commonjs"}, {"a__mjs": "export function a() {}\n", "b__cjs": "module.exports = {};\n"}),
], ids=["consistent-module", "consistent-commonjs", "no-type", "both-syntaxes", "require-in-a-comment",
        "explicit-extensions"])
def test_a_manifest_the_files_agree_with_says_nothing(tmp_path, manifest, files):
    assert _note(tmp_path, manifest, **files) == ""


def test_it_says_what_to_do_about_it(tmp_path):
    note = _note(tmp_path, {"type": "commonjs"}, app__js="export function a() {}\n")
    assert "Convert it in this sprint or leave the `type` as it was" in note
    assert "one choice for the whole directory" in note


def test_some_other_json_file_is_not_a_manifest(tmp_path):
    project = tmp_path / "proj"
    project.mkdir()
    (project / "app.js").write_text("export function a() {}\n")
    written = write_approved_artifact(
        tmp_path, "proj/tsconfig.json", json.dumps({"type": "commonjs"})
    )
    assert "type" not in written.get("note", "")


def test_the_note_agrees_with_itself_on_number(tmp_path):
    """One file reads as one file, several as several.

    It said "that file ... no longer load" until a probe of both numbers
    caught it, which is the sort of thing a reader stops trusting a note over.
    """
    one = _note(tmp_path, {"type": "commonjs"}, app__js="export function a() {}\n")
    assert "that file no longer loads" in one and "Convert it" in one

    two = _note(
        tmp_path,
        {"type": "commonjs"},
        app__js="export function a() {}\n",
        b__js="export function b() {}\n",
    )
    assert "those files no longer load" in two and "Convert them" in two
