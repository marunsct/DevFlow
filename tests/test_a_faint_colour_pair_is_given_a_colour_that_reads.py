"""The page check's faint text is reported with the nearest colour that passes, so one rewrite can close it (LF.1746).

Measured on a page product: the computed-style check reported "#888888 on #ffffff in the dark scheme is 3.54:1, needs
4.5:1" with no colour, while the accessibility check's finding beside it named one for its own pairs; the fixer
reasoned "It doesn't explicitly give a new color for `#888`" and left it as it was.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

from test_a_page_s_styling_is_checked_at_each_sprint import _a_page, _pair

from app.analysis import interface_style_checks
from app.graph import acceptance_nodes

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def _found(root, opening):
    raised = acceptance_nodes.interface_defects({"repository": SimpleNamespace(root_path=str(root))})
    return next(d for d in raised if d.description.startswith(opening))


def test_faint_body_text_is_given_the_colour_it_reads_with(tmp_path):
    _a_page(tmp_path, dark=[_pair("#888888", "#ffffff", 3.54, 4.5, 'p "No tasks"'),
                            _pair("#ffffff", "#3182ce", 4.03, 4.5, 'button#add "Add"')])

    found = _found(tmp_path, interface_style_checks.TEXT_UNREADABLE)

    assert "#888888 on #ffffff in the dark scheme is 3.54:1, needs 4.5:1; with the text at #757575" in found.actual_behavior
    assert "#ffffff on #3182ce in the dark scheme is 4.03:1, needs 4.5:1; with the background at #2e79c0" in found.actual_behavior
    assert "change the failing colour where it is defined" in found.expected_behavior


def test_faint_large_text_is_given_one_too(tmp_path):
    _a_page(tmp_path, dark=[_pair("#555555", "#0d1117", 2.4, 3, 'h1 "Notes"')])

    found = _found(tmp_path, interface_style_checks.STYLING_FAULTS)

    assert "needs 3:1; with the text at #616161" in found.actual_behavior


def test_a_colour_that_is_not_hex_is_reported_as_before(tmp_path):
    _a_page(tmp_path, dark=[_pair("rgba(0, 0, 0, 0.5)", "#ffffff", 2.1, 4.5)])

    found = _found(tmp_path, interface_style_checks.TEXT_UNREADABLE)

    assert "is 2.1:1, needs 4.5:1 (1 element(s)" in found.actual_behavior


def test_what_the_fixer_is_told_names_no_product_word():
    assert not BANNED.search(interface_style_checks.SHADE_NAMED)
