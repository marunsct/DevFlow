"""The check for a document's bad instruction reads the product's own documents.

`_documented_commands_that_cannot_run` reports documentation telling a reader to run a file the project does not have.
It scanned `root/docs` only - the workflow's own directory, which every agent is refused a write to - while the
writing rules put product documentation beside the code it describes. So a product README, the very place one run
"shipped ... a README citing `npm run build-static`", was the one place it could never look. Found by sweeping all
37 checks over the 77 stored workspaces: the only untested check that also fired on nothing.
"""

from __future__ import annotations

import pytest

from app.analysis.integration_checks import (
    _documented_commands_that_cannot_run,
    _source_files,
)

#: One run's `docs/deployment.md`, which four milestone reviews read.
A_DOCUMENT_NAMING_A_MISSING_FILE = (
    "## Running\n\nRun with `node server.js`, then open http://localhost:3000\n"
)


@pytest.fixture
def a_project(tmp_path):
    """A project whose files are the ones one run actually had."""

    def _build(document_at: str):
        project = tmp_path / "todo-app"
        project.mkdir(parents=True, exist_ok=True)
        (project / "app.js").write_text("export const add = (t) => t;\n")
        (project / "app.test.mjs").write_text("test('x', () => {});\n")
        (project / "index.html").write_text("<html></html>")
        (project / "package.json").write_text('{"type": "module"}')
        (project / "style.css").write_text("body { margin: 0; }\n")
        target = (tmp_path / document_at).resolve()
        target.mkdir(parents=True, exist_ok=True)
        (target / "README.md").write_text(A_DOCUMENT_NAMING_A_MISSING_FILE)
        return tmp_path

    return _build


def _findings(root):
    return _documented_commands_that_cannot_run(
        _source_files(root), root, root / "docs"
    )


class TestWhereProductDocumentationActuallyLands:
    @pytest.mark.parametrize(
        "where",
        [
            "todo-app",          # beside the code, which the writing rules require
            ".",                 # the workspace root
            "todo-app/docs",     # the project's own docs folder
            "docs",              # the workflow's, which was the only one read
        ],
    )
    def test_the_bad_instruction_is_found(self, a_project, where):
        root = a_project(where)

        problems = _findings(root)

        assert len(problems) == 1, problems
        assert "server.js" in problems[0]

    def test_the_finding_names_the_document(self, a_project):
        """"docs/README.md" for a file in the project folder named the wrong one."""
        root = a_project("todo-app")

        assert "todo-app/README.md" in _findings(root)[0]


class TestNotReportingWhatIsFine:
    @pytest.mark.parametrize("readme", [
        "Run with `node app.js` to start.\n",  # names a file that exists
        # what the 77 stored workspaces document
        "Run the suite with `node --test`. Serve it with `npx serve .`.\n",
        # only a bare filename in a code span counts
        "In production you would put this behind a server.js of some kind.\n",
    ], ids=["existing file", "stored readmes", "prose"])
    def test_a_document_that_names_nothing_missing_is_silent(self, a_project, tmp_path, readme):
        root = a_project("todo-app")
        (tmp_path / "todo-app" / "README.md").write_text(readme)

        assert _findings(root) == []

    @pytest.mark.parametrize("where", [
        "todo-app/test-results/some-case",  # Playwright's error-context.md records a run, it tells nobody anything
        "todo-app/playwright-report",
        "todo-app/coverage",
        "todo-app/htmlcov",
        "todo-app/node_modules/thing",
    ])
    def test_runner_output_and_dependencies_are_skipped(self, a_project, where):
        assert _findings(a_project(where)) == []

    def test_a_workspace_with_no_documents_is_silent(self, tmp_path):
        (tmp_path / "app.js").write_text("export const a = 1;\n")

        assert _findings(tmp_path) == []

    def test_an_unreadable_workspace_does_not_raise(self, tmp_path):
        assert _documented_commands_that_cannot_run([], tmp_path / "gone", tmp_path) == []


def test_a_wrong_instruction_still_grades_as_untidy(a_project):
    """A product with a wrong README works; it is the instruction that is broken, not a code path (the BREAKS
    bucket). Pinned so that a change of tier is a decision, not a side effect of what the check reads."""
    from app.analysis.integration_checks import _severity_of

    assert _severity_of(_findings(a_project("todo-app"))[0]) == "untidy"
