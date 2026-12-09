"""Source files that hold no code and that nothing names are named in the release's notes, and deleted with
`DELETION_PASS_AT_RELEASE` on (Fable review 2026-12-09, S12).

Read in five delivered products: a page shipped `src/App.css`, `src/styles.css` and `src/types.ts` as one-line stubs
reading "scaffold leftover; left as is"; the release removed only templates still byte-equal to the pack's.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app import completion_verdict
from app.graph import deletion_pass, delivery

SWITCH = "DELETION_PASS_AT_RELEASE"
LEFTOVER = "/* scaffold leftover; left as is */\n"


@pytest.mark.parametrize("path, text, verdict", [
    ("src/App.css", LEFTOVER, True),
    ("src/App.css", "#app { color: red }\n", False),
    ("src/types.ts", "// scaffold leftover\n/* nothing here */\n", True),
    ("src/types.ts", "export type Note = { id: number };\n", False),
    ("pkg/notes.py", '"""Notes."""\n# nothing yet\n', True),
    ("pkg/notes.py", "VALUE = 1\n", False),
    # A Go file's package clause is code: its folder's package may be imported.
    ("cmd/x.go", "package main\n// nothing yet\n", False),
    ("src/app.php", "<?php\n// nothing yet\n", True),
    # No grammar reads it, or it does not parse: never judged.
    ("notes.txt", "# nothing\n", None),
    ("src/broken.ts", "export const = ;\n", None),
])
def test_a_file_s_own_grammar_says_whether_it_holds_code(path, text, verdict) -> None:
    assert deletion_pass.holds_no_code(path, text) is verdict


def _a_page(root) -> None:
    files = {
        "web/src/App.css": LEFTOVER,
        "web/src/styles.css": LEFTOVER,
        "web/src/types.ts": "// scaffold leftover; left as is\n",
        "web/src/main.ts": "import './styles.css';\nimport type {} from '@/types';\nimport { start } from './app';\n"
                           "start();\n",
        "web/src/app.ts": "export function start() { return 1; }\n",
        "web/src/unused.ts": "export const unused = 1;\n",
        "web/pkg/__init__.py": "",
        "web/tests/app.test.ts": "// nothing yet\n",
        "web/index.html": '<script type="module" src="/src/main.ts"></script>\n',
        # The workflow's own documents name every planned file; they are no part of the product.
        "docs/technical_specification.md": "- web/src/App.css: the page's styles\n",
    }
    for relative, text in files.items():
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / relative).write_text(text)
    (root / ".project-directory").write_text("web\n")


def test_only_a_file_that_holds_no_code_and_that_nothing_names_is_found(tmp_path) -> None:
    _a_page(tmp_path)

    assert deletion_pass.files_nothing_runs(tmp_path) == ["web/src/App.css"]


def test_the_release_names_them_as_a_note_not_a_hold(tmp_path) -> None:
    _a_page(tmp_path)

    gaps = delivery._code_the_product_does_not_run(str(tmp_path))

    [named] = [gap for gap in gaps if "hold no code" in gap]
    assert named.startswith("Code the product does not run: 1 source file(s) hold no code")
    assert "`web/src/App.css`" in named and "They can be deleted." in named
    assert not completion_verdict.is_blocking(named)


def _measured(monkeypatch) -> None:
    monkeypatch.setattr("app.acceptance.suite.is_locked", lambda root: True)
    monkeypatch.setattr("app.acceptance.suite.last_result", lambda root: {"fingerprint": "abc", "criteria": {
        "AC-1": {"tests": [{"name": "[AC-1] shows the page", "outcome": "passed"}]}}})


def test_with_it_off_nothing_is_deleted(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(SWITCH, "off")
    _measured(monkeypatch)
    _a_page(tmp_path)

    assert deletion_pass.remove(tmp_path) == {}
    assert (tmp_path / "web/src/App.css").is_file()


def test_with_it_on_they_are_deleted_only_where_the_suite_measured_the_product(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(SWITCH, "on")
    _a_page(tmp_path)
    monkeypatch.setattr("app.acceptance.suite.is_locked", lambda root: False)
    assert deletion_pass.remove(tmp_path) == {}

    _measured(monkeypatch)
    removed = deletion_pass.remove(tmp_path)

    assert removed == {"web/src/App.css": LEFTOVER}
    assert not (tmp_path / "web/src/App.css").exists() and (tmp_path / "web/src/styles.css").is_file()
    assert not any("hold no code" in gap for gap in delivery._code_the_product_does_not_run(str(tmp_path)))


def test_a_deletion_the_suite_then_fails_without_is_put_back_and_said(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(SWITCH, "on")
    _a_page(tmp_path)
    _measured(monkeypatch)
    removed = deletion_pass.remove(tmp_path)
    monkeypatch.setattr("app.acceptance.unstable.unchanged_since_the_suite_measured", lambda root: False)
    runs = []

    def run(root):
        runs.append(root)
        missing = not (tmp_path / "web/src/App.css").exists()
        return SimpleNamespace(ran=True, report=SimpleNamespace(tests=[SimpleNamespace(
            name="[AC-1] shows the page", outcome="failed" if missing else "passed")]))

    monkeypatch.setattr("app.acceptance.suite.run", run)

    gaps = delivery._measured_again_if_it_changed(tmp_path, [], removed)

    assert (tmp_path / "web/src/App.css").read_text() == LEFTOVER
    assert len(runs) == 2
    [said] = gaps
    assert "were deleted at release and put back" in said and not completion_verdict.is_blocking(said)
