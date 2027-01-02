"""A file finding that is not so, or is no longer so, is closed, and a real one is still reported.

Measured on one run: a stylesheet comparing widths the way current build tools write it was reported as not parsing and
stayed open to the end; and three fixes in a row were sent for files no page named any more.
"""
from __future__ import annotations

import pytest

from app.analysis.grammar_parse import stylesheet_problem
from app.graph.engineering import no_longer_underlined

@pytest.mark.parametrize("sheet", [
    "@media (width>=768px){.a{color:red}}",
    "@media screen and (400px <= width <= 700px) { .a { color: red } }",
    "@container card (inline-size > 30em) { .a { color: red } }",
    ".a { width: calc(1px * var(--b,)) }",
])
def test_a_form_every_current_browser_reads_is_no_problem(sheet):
    assert not stylesheet_problem("site.css", sheet)


@pytest.mark.parametrize("sheet", ["@media (width>=768px{.a{color:red}}", "@media (width>=768px){.a{color:red}"])
def test_a_bracket_missing_beside_such_a_form_is_still_reported(sheet):
    assert "does not parse as CSS" in stylesheet_problem("site.css", sheet)


def test_a_fault_after_such_a_form_is_reported_on_its_own_line():
    sheet = "@media (width\n  >= 768px) {\n  .a { color: red }\n}\n.b { color: red \n.c { } } }\n"

    assert "on line 6" in stylesheet_problem("site.css", sheet)


def _finding_for(root) -> str:
    from app.analysis.integration_checks import _broken_local_references, _source_files

    (finding,) = _broken_local_references(_source_files(root), root)
    return finding


def _a_page_that_names_a_missing_file(root):
    (root / "index.html").write_text('<script src="assets/main.js"></script>')
    return root


def test_a_missing_file_the_page_still_names_stays_open(tmp_path):
    finding = _finding_for(_a_page_that_names_a_missing_file(tmp_path))

    assert no_longer_underlined(str(tmp_path), finding) == ""


def test_a_missing_file_no_page_names_any_more_is_closed(tmp_path):
    finding = _finding_for(_a_page_that_names_a_missing_file(tmp_path))
    (tmp_path / "other.js").write_text("const a = 1;\n")
    (tmp_path / "index.html").write_text('<script src="other.js"></script>')

    assert no_longer_underlined(str(tmp_path), finding)


def test_a_missing_file_written_since_is_closed(tmp_path):
    finding = _finding_for(_a_page_that_names_a_missing_file(tmp_path))
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "main.js").write_text("const a = 1;\n")

    assert no_longer_underlined(str(tmp_path), finding)
