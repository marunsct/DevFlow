"""The interface contract names a page element by what a person reads, not by its HTML id (M2.56).

Measured on one page product, 9 of 9 hidden tests and "not deliverable": the contract said `list "entries-list"`, the
specification's own id for it; the list was always on the page, three fixes and a second plan could not close the
finding, and its text never said that a name was all that was missing.
"""
from __future__ import annotations

import re

import pytest

from app.acceptance.interface_contract import is_a_form_finding, parse
from app.agents.principal_architect import TechnicalSpecificationOutput
from app.analysis import page_regions
from app.graph import workflow
from workflow_nodes import a_specification

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
PAGE = ['AC-1 page / heading "Guestbook"', 'AC-1 page / list "entries-list"']
DESIGN = ["the list `#entries-list` stands under the form, newest first"]
SHOWN = '- heading "Guestbook" [level=1]\n- list:\n  - listitem: hello\n'


def _not_kept(lines, markup, shows=SHOWN):
    return page_regions.not_kept(parse(lines)[0], shows, [("index.html", markup)])


def _reviewed(monkeypatch, contract):
    monkeypatch.setenv("CONTRACT_UNREAD_LINES_AT_REVIEW", "on")
    return workflow._contract_lines_nothing_can_read(
        {"technical_specification": a_specification(interface_contract=contract, interface_design=DESIGN)})


def test_a_name_the_specification_uses_as_an_id_goes_back_for_the_name_a_person_reads(monkeypatch) -> None:
    finding = _reviewed(monkeypatch, PAGE)
    assert 'list "entries-list"' in finding.description and "HTML id" in finding.description
    assert "Guestbook" not in finding.description
    assert is_a_form_finding(finding.description)
    assert not BANNED.search(finding.description)


@pytest.mark.parametrize("name", ["Guest entries", "entries"], ids=["a-person-s-words", "a-word-that-is-no-id-there"])
def test_a_name_that_is_no_id_of_the_specification_is_kept(monkeypatch, name) -> None:
    assert _reviewed(monkeypatch, [PAGE[0], f'AC-1 page / list "{name}"']) is None


@pytest.mark.parametrize("markup", ['<ul id="entries-list"></ul>', '<div role="list" id="entries-list"></div>'])
def test_an_element_of_the_role_with_that_id_is_on_the_page(markup) -> None:
    assert _not_kept(PAGE, markup) == []


def test_an_element_of_another_role_with_that_id_is_not_it() -> None:
    assert len(_not_kept(PAGE, '<div id="entries-list"></div>')) == 1


def test_a_list_shown_without_a_name_is_said_to_lack_only_that() -> None:
    lines = [PAGE[0], 'AC-1 page / list "Guest entries"']
    [with_one] = _not_kept(lines, '<ul id="entries-list"></ul>')
    [with_none] = _not_kept(lines, "", shows='- heading "Guestbook" [level=1]\n')
    assert "no accessible name" in with_one["said"] and "no accessible name" not in with_none["said"]


def test_the_architect_is_told_to_name_it_as_a_person_does() -> None:
    told = TechnicalSpecificationOutput.model_json_schema()["properties"]["interface_contract"]["description"]
    assert "never its HTML id" in told
