"""The intake brief names no file and no host path the agent could try to read.

The agent's filesystem is rooted at "/"; a host path resolves nowhere. Quoting the workspace path and then telling the
agent not to use it did not work: agents retried `ls` against that exact string four times in a row on one run. The
upload's host path, and then its basename (`brief_low_aa06a786.md`), were shown next: measured on several runs,
`product_manager` spent its first calls on `read_file` and `glob` for that exact string. A filename in a prompt is an
affordance; the document's text is quoted in full, so no filename is shown at all.
"""

from __future__ import annotations

import re
from types import SimpleNamespace

from app.agents.product_manager import build_intake_request
from app.documents import DocumentContent, read_document


def test_the_brief_names_no_file_or_host_path_the_agent_could_try_to_read() -> None:
    document = DocumentContent(
        source_path="/app/data/uploads/brief_low_aa06a786.md",
        source_type="markdown",
        text="# Build a list app\nIt must store entries.",
        truncated=False,
    )
    repository = SimpleNamespace(root_path="/app/data/workspaces/low-run-abc123", branch="main",
                                 commit="deadbeef", status="clean", files=[])

    brief = str(build_intake_request(document, repository))

    assert "brief_low_aa06a786" not in brief
    assert "/app/data/uploads" not in brief and "/app/data/workspaces" not in brief
    assert not re.search(r"\b[\w-]+\.(md|markdown|txt|docx|pdf|csv)\b", brief)
    # What is useful survives: the document itself, the branch and the commit.
    assert "Build a list app" in brief and "main" in brief and "deadbeef" in brief


def test_the_document_text_carries_no_stored_filename(tmp_path) -> None:
    """The leak a previous fix missed: `read_document` prefixed each file with
    `--- Document: brief_low_236ab395.md ---`, the stored upload name, which exists nowhere an agent can read.
    Measured across five runs: `product_manager` opened by trying to read that exact string."""
    (tmp_path / "brief_low_236ab395.md").write_text("# Brief\nBuild it.\n", encoding="utf-8")

    document = read_document([str(tmp_path / "brief_low_236ab395.md")])

    assert not re.search(r"brief_low_[0-9a-f]+", document.text)
    assert "Build it." in document.text


def test_several_documents_are_still_separated(tmp_path) -> None:
    """The separator has a job when more than one file is uploaded; it does not need to name a file to do it."""
    (tmp_path / "a_1111.md").write_text("# One\nfirst\n", encoding="utf-8")
    (tmp_path / "b_2222.md").write_text("# Two\nsecond\n", encoding="utf-8")

    document = read_document([str(tmp_path / "a_1111.md"), str(tmp_path / "b_2222.md")])

    assert "--- Document 1 ---" in document.text and "--- Document 2 ---" in document.text
    assert "first" in document.text and "second" in document.text
    assert "a_1111" not in document.text and "b_2222" not in document.text
