"""A framework field that opens by choosing no framework gets the pack a plain "None" gets, whatever it says next.

Measured over a frozen week of small runs: 37 of 300 took the slow custom setup in families that have a pack, because
the stack decision wrote its "no framework" answer as a sentence - "None - pure standard-library Python module (the
brief mandates ...)". Every word of the field was read for a framework's name, and words such as "helpers",
"mandates" and "router" fitted no pack. The same families scored 86% of their hidden tests on the custom setup against
99% on their pack, and one service family's median active time was 286 minutes against 118. What follows the opening
is explanation: only a framework some pack knows by name, and not ruled out ("no React"), still counts.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.stacks import choose_pack


def _stack(language, framework, kind):
    return SimpleNamespace(
        language=language, framework=framework, frontend_framework="",
        database="", testing_framework="", product_kind=kind,
    )


# The stack decisions those runs recorded, word for word.
@pytest.mark.parametrize("language, framework, kind", [
    ("Python", "None — pure standard-library Python module (the brief mandates standard library only, so no framework "
               "is chosen or possible)", "library"),
    ("Python 3", "None - Python 3 standard library only; the four helpers are built from str methods and re",
     "library"),
    ("JavaScript (ES2020, no build step)", "None — a single self-contained HTML file with an inline <script>; no "
                                           "framework, no bundler, no manifest", "browser_app"),
    ("Python 3", "Python standard library http.server (ThreadingHTTPServer) with a small hand-rolled JSON router - no "
                 "third-party web framework", "http_api"),
    ("JavaScript", "Node.js built-in node:http (no HTTP framework; thin hand-rolled router, ESM modules)", "http_api"),
])
def test_a_recorded_no_framework_sentence_gets_the_pack_a_plain_none_gets(language, framework, kind):
    plain = choose_pack(_stack(language, "None", kind), "")
    assert plain is not None
    assert choose_pack(_stack(language, framework, kind), "") == plain


@pytest.mark.parametrize("language, framework, kind", [
    ("TypeScript", "None beyond Hono 4", "http_api"),
    ("JavaScript", "None beyond Hono 4", "http_api"),
    ("Python", "None - a thin layer served by Flask", "library"),
    ("Python", "Standard library only, plus Django for the admin pages", "library"),
])
def test_a_framework_a_pack_knows_named_in_the_explanation_is_still_the_choice(language, framework, kind):
    """The explanation is read for a framework some pack knows: the field never gets the no-framework pack."""
    plain = choose_pack(_stack(language, "None", kind), "")
    chosen = choose_pack(_stack(language, framework, kind), "")
    assert chosen != plain


def test_a_framework_named_after_a_no_framework_opening_gets_its_own_pack():
    chosen = choose_pack(_stack("TypeScript", "None beyond Hono 4", "http_api"), "")
    assert chosen is not None and "hono" in chosen.frameworks


def test_a_framework_the_explanation_rules_out_is_not_the_choice():
    chosen = choose_pack(_stack("Python", "None — no Flask or Django, the standard library only", "library"), "")
    assert chosen == choose_pack(_stack("Python", "None", "library"), "")


@pytest.mark.parametrize("framework", ["Nonesuch", "Standardised Falcon setup", "Hono (no framework beyond it)"])
def test_a_field_that_does_not_open_with_a_no_framework_word_is_read_as_before(framework):
    """"Nonesuch" is no "None", and a field naming a framework first names it whatever follows."""
    plain = choose_pack(_stack("TypeScript", "None", "http_api"), "")
    assert choose_pack(_stack("TypeScript", framework, "http_api"), "") != plain


@pytest.mark.parametrize("framework", [
    "None beyond Falcon", "None besides Falcon 3", "None other than Falcon", "None apart from Falcon",
    "None except Falcon", "None, plus falcon-api", "None - with Falcon", "None, using Falcon", "None; served on Falcon",
])
def test_a_framework_no_pack_knows_chosen_after_a_no_framework_opening_gets_no_pack(framework):
    """The field chose that framework: built on another framework's pack, the product would not be the one asked for."""
    assert choose_pack(_stack("Python", framework, "http_api"), "") is None


@pytest.mark.parametrize("language, framework, kind", [
    ("Python", "None - runs on Python 3 with the standard library", "http_api"),
    ("JavaScript", "None, on Node.js using node:http", "http_api"),
    ("Python", "None, using Click", "cli"),
])
def test_a_language_runtime_or_no_framework_pack_s_tool_after_a_connector_is_no_choice(language, framework, kind):
    plain = choose_pack(_stack(language, "None", kind), "")
    assert plain is not None
    assert choose_pack(_stack(language, framework, kind), "") == plain
