"""Three harness files were being committed into the product's git history.

The workspace root carries the harness's own bookkeeping beside the work:
`.project-directory` pins which folder the project lives in, `.project-stack`
records the toolchain the run chose, and `.project-memory.json` holds which
stage last wrote each file.

`git ls-files` on one run's workspace listed all three, so every sprint
commit carried them and a delivered repository would hand whoever receives it
three files that mean nothing to them.

Nothing reads them through git - they are read from disk - so ignoring them
costs nothing. `repository.HARNESS_FILES` already hides the same three from
every listing, every digest and every cross-file check; the generated
`.gitignore` is the fourth place they should never appear, and the test below
writes every name on those lists into a workspace, so a file added to one
reaches the other.

A test runner's output is not the work either: one run's first sprint committed
`todo-app/test-results/.last-run.json` beside the product. And
`docs/stage_summaries/`, written for the dashboard, one file per gated stage,
reached the sprint history a reviewer reads as the work.
"""

from __future__ import annotations

import subprocess

from app.tools import version_control
from app.tools.repository import HARNESS_DIRECTORIES, HARNESS_FILES
from app.tools.sandbox import _RUNNER_OUTPUT_DIRECTORIES

#: What the run delivers: none of it may be ignored with the bookkeeping.
PRODUCT = ("app/index.html", "app/app.js", "app/package.json", "app/styles.css", "app/app.test.mjs",
           "app/tests/a.test.js", "app/e2e/a.spec.ts", "app/src/main.ts", "app/spec/a_spec.rb")
#: The dependency directories, the reason the ignore file existed before the harness files joined it.
DEPENDENCIES = ("app/node_modules/x/index.js", ".agent-home/x", "app/__pycache__/x.pyc", ".venv/x")


def test_a_workspace_s_first_commit_holds_the_product_and_none_of_the_harness_s_files(tmp_path):
    """A list nothing writes out is a list that ignores nothing."""
    bookkeeping = [*HARNESS_FILES, *(f"{d}/x" for d in HARNESS_DIRECTORIES),
                   *(f"app/{d}/x" for d in _RUNNER_OUTPUT_DIRECTORIES), *DEPENDENCIES]
    for name in (*PRODUCT, *bookkeeping):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("x")

    assert version_control.initialise_repository(tmp_path)

    tracked = subprocess.run(["git", "-C", str(tmp_path), "ls-files"], capture_output=True, text=True).stdout.split()
    assert sorted(name for name in tracked if name != ".gitignore") == sorted(PRODUCT)


def test_a_harness_directory_is_pruned_from_every_listing(tmp_path):
    """Hidden from the agents, not only from git.

    The digest is the expensive one: it is rebuilt and prepended on every model
    call, so bookkeeping there is paid for once per call for the rest of the run.
    """
    from app.agents.workspace_digest import render_workspace_digest
    from app.tools.repository import list_repository_files

    (tmp_path / "docs" / "stage_summaries").mkdir(parents=True)
    (tmp_path / "docs" / "stage_summaries" / "product_manager.md").write_text("# s\n")
    (tmp_path / "docs" / "technical_specification.md").write_text("# spec\n")
    (tmp_path / "app.js").write_text("console.log(1)\n")

    listed = list_repository_files(str(tmp_path))
    digest = render_workspace_digest(str(tmp_path))

    assert not [name for name in listed if "stage_summaries" in name]
    assert "stage_summaries" not in digest
    assert any("app.js" in name for name in listed), "the product is still listed"
    assert any("technical_specification" in name for name in listed), (
        "the workflow's own documents are not bookkeeping - agents read them"
    )
