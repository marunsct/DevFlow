"""An example body the specification writes in a script's notation is an example the body probes send.

Measured on one full-stack run: every example request body was written with unquoted names and single-quoted strings
(`{ title: 'My Bookmark', url: 'https://example.com', tag: 'reading' }`). None was read, the contract was kept with no
example body, and the probe sending creates at once skipped the create line - a store that lost records written at the
same moment was delivered. The round-trip, emptied-field and kept-empty probes skipped for the same reason.
"""
from types import SimpleNamespace

import pytest

from app.acceptance import interface_contract as ic
from app.acceptance.object_literals import read_at

SPEC = SimpleNamespace(
    data_contracts=[
        "Bookmark object (stored in DATA_DIR/bookmarks.json): { id: string (required, UUID v4), title: string } - "
        "Example: { id: '550e8400-e29b-41d4-a716-446655440000', title: 'Example Bookmark', url: 'https://example.com' }",
        "POST /api/bookmarks request body: { title: string (required), url: string, tag?: string | undefined } - "
        "Example valid body: { title: 'My Bookmark', url: 'https://example.com', tag: 'reading' }. Example minimal "
        "valid body: { title: 'No Tag', url: 'https://example.com', }.",
    ],
    api_and_event_contracts=["AC-1 POST /api/bookmarks -> 201 with the created bookmark object"],
    test_cases=[], function_contracts=[],
)


def test_the_request_examples_are_the_first_bodies():
    bodies = ic.example_bodies(SPEC)
    assert bodies[:2] == [{"title": "My Bookmark", "url": "https://example.com", "tag": "reading"},
                          {"title": "No Tag", "url": "https://example.com"}]


def test_a_shape_naming_types_is_no_example():
    bodies = ic.example_bodies(SPEC)
    assert all("string" not in body.values() for body in bodies)


def test_with_them_the_create_line_is_sent_creates_at_once():
    from app.acceptance import concurrent_write_probe as cw

    checks, _ = ic.parse(["- AC-1 POST /api/bookmarks -> 201", "- AC-11 GET /api/bookmarks -> 200"])
    asked, _ = cw.concurrent_write_checks(checks)
    spec = cw.playwright_concurrent_write_checks(asked, checks, ic.example_bodies(SPEC))
    assert '"title": "My Bookmark"' in spec


@pytest.mark.parametrize("written, read", [
    ("{ a: 'it\\'s', b: [1, -2.5, true, null], c: { d: \"x\" } } and more", {"a": "it's", "b": [1, -2.5, True, None],
                                                                            "c": {"d": "x"}}),
    ('{"plain": "json"}', {"plain": "json"}),
])
def test_an_object_is_read_as_far_as_it_closes(written, read):
    value, length = read_at(written)
    assert value == read
    assert written[length:].strip() in ("and more", "")


@pytest.mark.parametrize("written", ["{ tag: string | null }", "{ when: new Date() }", "{ title: 'never closes"])
def test_what_is_no_example_is_not_read(written):
    with pytest.raises(ValueError):
        read_at(written)
