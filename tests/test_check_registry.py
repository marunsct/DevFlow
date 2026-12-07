"""The sentence naming what was checked, against the checks that ran.

It was hand-written and hand-maintained, and by the time four more checks had
been added it described none of them: a reviewer reading "here is what was
checked" got a list four items short, in the one block of the brief that is
labelled "deterministic, not a model's opinion".

One list now produces both, so they cannot drift.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.analysis.integration_checks import _CHECKS, summarise_integration


def test_no_two_checks_share_a_description() -> None:
    """A duplicate means one of them was added by copying and left unrenamed."""
    descriptions = [describe for describe, _ in _CHECKS]

    assert len(set(descriptions)) == len(descriptions)


def test_the_sentence_names_every_check(tmp_path: Path) -> None:
    project = tmp_path / "app"
    project.mkdir()
    (project / "package.json").write_text(json.dumps({"name": "app"}), encoding="utf-8")
    (project / "app.js").write_text("export const a = 1;\n", encoding="utf-8")

    summary = summarise_integration(str(tmp_path))

    for describe, _ in _CHECKS:
        assert describe in summary, f"the summary does not mention {describe!r}"


def test_the_named_checks_are_the_ones_that_run(tmp_path: Path, monkeypatch) -> None:
    """A check in the list that is never called, or called and not listed, is
    the drift this registry exists to stop."""
    import app.analysis.integration_checks as module

    called = set()

    def spy(check, describe):
        def wrapper(files, root, stack, brief):
            called.add(describe)
            return check(files, root, stack, brief)
        return wrapper

    monkeypatch.setattr(module, "_CHECKS", tuple((describe, spy(check, describe)) for describe, check in _CHECKS))
    project = tmp_path / "app"
    project.mkdir()
    (project / "app.js").write_text("export const a = 1;\n", encoding="utf-8")
    summarise_integration(str(tmp_path))

    assert called == {describe for describe, _ in _CHECKS}


def test_a_workspace_that_cannot_be_read_says_so(tmp_path: Path) -> None:
    assert "could not" in summarise_integration(str(tmp_path / "nowhere"))


def test_every_check_takes_the_brief(tmp_path: Path) -> None:
    """Two of them compare the product against the operator's own brief
    rather than the run's restatement of it, and the registry calls them all
    the same way - so a check added with the old three-argument signature
    raises, `summarise_integration` swallows it, and every finding in the
    workspace disappears at once. That is what this catches."""
    for _describe, check in _CHECKS:
        check([], tmp_path, None, "")  # a three-argument check raises here
