"""The harness's own record is written even when it quotes a unit test's output that names the sandbox's paths.

Measured on a command-line run: the sprint summary quoted a failing pytest test, whose output printed its `tmp_path`
under the sandbox's home (`/workspace/.agent-home/tmp/pytest-of-unknown/...`). The guard that keeps product files
from naming the harness's home refused the summary three times, and the delivered docs held none - an owner feature.
Now the workflow's records name such paths from the project (`~/` for the sandbox's home, which is the command's
`HOME`); a product file naming the home is still refused.
"""
from __future__ import annotations

import pytest

from app.tools.repository import RepositoryToolError, write_approved_artifact

_QUOTED = (
    "## Sprint 1\n\nStill failing: `tests/test_parser.py::test_parse_csv_utf8_bom`\n\n"
    "```\ntmp_path = PosixPath('/workspace/.agent-home/tmp/pytest-of-unknown/pytest-27/test_parse_csv_utf8_bom0')\n"
    "    def test_parse_csv_utf8_bom(self, tmp_path):\n"
    "/workspace/csvsum/tests/test_parser.py:41: AssertionError\n"
    "  at file:///workspace/csvsum/src/main.js:9:3\n```\n"
)


def test_a_sprint_summary_quoting_a_sandbox_traceback_is_written_with_project_paths(tmp_path):
    write_approved_artifact(tmp_path, "docs/sprint_1_summary.md", _QUOTED, by_the_workflow=True)

    written = (tmp_path / "docs" / "sprint_1_summary.md").read_text()
    assert ".agent-home" not in written and "/workspace/" not in written
    assert "PosixPath('~/tmp/pytest-of-unknown/pytest-27/test_parse_csv_utf8_bom0')" in written
    assert "\ncsvsum/tests/test_parser.py:41: AssertionError" in written
    assert "at csvsum/src/main.js:9:3" in written
    assert "`tests/test_parser.py::test_parse_csv_utf8_bom`" in written


def test_a_record_naming_the_host_workspace_names_it_from_the_project(tmp_path):
    quoted = f"Ran `pytest` in {tmp_path.resolve()}/csvsum: 3 failed\n"

    write_approved_artifact(tmp_path, "docs/sprint_1_summary.md", quoted, by_the_workflow=True)

    assert (tmp_path / "docs" / "sprint_1_summary.md").read_text() == "Ran `pytest` in csvsum: 3 failed\n"


def test_a_product_file_quoting_the_same_traceback_is_still_refused(tmp_path):
    (tmp_path / "csvsum").mkdir()

    with pytest.raises(RepositoryToolError, match=r"\.agent-home"):
        write_approved_artifact(tmp_path, "csvsum/NOTES.md", _QUOTED)

    assert not (tmp_path / "csvsum" / "NOTES.md").exists()
