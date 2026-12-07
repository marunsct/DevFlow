"""A `replace_lines` without `expect_start` quotes the line it deleted.

`expect_start` is optional. The one time it was omitted in one completed run it cost the product a requirement:
`specialist_ui_ux_1` sent `replace_lines(index.html, 5, 5, '<meta http-equiv="Content-Security-Policy" ...>')`
meaning to add the tag; line 5 was the viewport tag, the stylesheet's width media queries became unreachable on every
phone, and 47 end-to-end tests, a security review and five milestone reviews passed afterwards. The result said
"Replaced lines 5-5 of 39" - true, and silent about the line that was now gone.
"""

from __future__ import annotations

import pytest

from app.tools.repository import replace_approved_lines

VIEWPORT = '  <meta name="viewport" content="width=device-width, initial-scale=1.0">'


@pytest.fixture
def page(tmp_path):
    (tmp_path / "index.html").write_text(
        f'<!DOCTYPE html>\n<html>\n<head>\n  <meta charset="UTF-8">\n{VIEWPORT}\n  <title>T</title>\n</head>\n</html>\n')
    return tmp_path


def test_the_measured_call_names_the_line_it_removed_and_how_to_add_instead(page):
    result = replace_approved_lines(str(page), "index.html", start_line=5, end_line=5,
                                    content='  <meta http-equiv="Content-Security-Policy" content="default-src self">\n')

    detail = " ".join(result["detail"].split())
    assert "No `expect_start` was sent" in detail and "viewport" in detail
    assert "add lines rather than replace them, put what was removed back" in detail
    assert "no insert mode" in detail and "as an insertion" not in detail


def test_a_multi_line_removal_gives_the_count_of_further_lines(page):
    result = replace_approved_lines(str(page), "index.html", start_line=4, end_line=6, content="  <title>Replaced</title>\n")

    assert "No `expect_start` was sent" in result["detail"] and "more line(s)" in result["detail"]


@pytest.mark.parametrize("start, content, expect_start", [
    pytest.param(5, '  <meta name="viewport" content="width=device-width">\n', VIEWPORT, id="a guarded replacement"),
    pytest.param(5, '  <meta name="viewport" content="width=device-width, initial-scale=2.0">\n', "",
                 id="an edit of the same line"),
    pytest.param(9, "<!-- end -->\n", "", id="replacing a blank line"),
])
def test_a_replacement_that_surprises_no_one_says_nothing_extra(page, start, content, expect_start):
    (page / "index.html").write_text((page / "index.html").read_text() + "\n")

    result = replace_approved_lines(str(page), "index.html", start_line=start, end_line=start, content=content,
                                    expect_start=expect_start)

    assert "No `expect_start` was sent" not in result["detail"]
