"""The line the harness puts before each uploaded document is not a statement of the brief.

Measured on a capability run with the chained-parts switch on: the cut was refused because "1 statement(s) of the brief
are in no part, the first: --- Document 1 ---" - the harness's own separator, which no part could ever carry, so every
chained run was built whole.
"""
from __future__ import annotations

from app.documents import read_document
from app.graph import chained_parts, run_fit


def test_a_combined_brief_s_statements_leave_out_the_document_separator(tmp_path):
    brief = tmp_path / "brief.md"
    brief.write_text("# Notes service\n\nUsers sign up with an email. Each user keeps notes.\n", encoding="utf-8")
    text = read_document([brief]).text

    assert run_fit.statements_in(text) == ["Users sign up with an email.", "Each user keeps notes."]


def test_parts_that_carry_every_statement_leave_nothing_uncovered_by_the_separator():
    brief = "--- Document 1 ---\n# Notes service\n\nUsers sign up with an email. Each user keeps notes.\n"
    parts = (chained_parts.Part(title="Accounts", text="Users sign up with an email.", freezes="POST /signup"),
             chained_parts.Part(title="Notes", text="Each user keeps notes."))

    assert chained_parts.uncovered(brief, parts) == []
