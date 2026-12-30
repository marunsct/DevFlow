"""The modules a stack lists as its standard library are not frameworks.

Measured on one run: the stack's framework field read "None (pure Python
standard library only: datetime, re)". Each unlisted word was taken for a
framework, so `datetime` and `re` fitted no pack, and the run took the slow
custom setup instead of the language's no-framework pack (which a plain "None"
gets). Only a list the field itself calls the standard library is left out: a
framework named anywhere else in the field still counts.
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


@pytest.mark.parametrize("language, framework, kind", [
    ("Python", "None (pure Python standard library only: datetime, re)", "library"),
    ("Python", "Standard library (os, sys, json.decoder)", "library"),
    ("Python", "none - stdlib only: argparse and pathlib", "library"),
    ("Go", "None (standard library: net/http, encoding/json)", "http_api"),
    ("JavaScript", "None; built-in modules: node:http, node:fs", "http_api"),
    # Measured on one library run: "third-party dependency" was read as a framework's name.
    ("Python", "None - Python standard library only (datetime, re, dataclasses, enum); no runtime framework and no "
               "third-party dependency", "library"),
    ("Python", "Standard library only, no external dependencies", "library"),
    # A field that opens with "None" chose no framework: what follows counts only where it names a framework some pack
    # is built on (frozen-week review 12-30, item 2). These are packages the product depends on, not its framework.
    ("Python", "None (pydantic, attrs)", "library"),
])
def test_a_listed_standard_library_gets_the_same_pack_as_none(language, framework, kind):
    plain = choose_pack(_stack(language, "None", kind), "")
    assert plain is not None
    assert choose_pack(_stack(language, framework, kind), "") == plain


@pytest.mark.parametrize("language, framework, kind", [
    ("TypeScript", "None beyond Hono 4", "http_api"),
    ("Python", "None (standard library: datetime, served by Flask)", "library"),
    ("Python", "None (stdlib: datetime) with Flask", "library"),
])
def test_a_framework_named_beside_a_declared_none_is_not_read_as_none(language, framework, kind):
    """A framework named inside the explanation never gets the no-framework pack."""
    plain = choose_pack(_stack(language, "None", kind), "")
    chosen = choose_pack(_stack(language, framework, kind), "")
    assert chosen is None or chosen != plain


def test_a_named_framework_still_gets_its_own_pack():
    chosen = choose_pack(_stack("JavaScript", "None (served by Express)", "http_api"), "")
    assert chosen is not None and "express" in chosen.frameworks
