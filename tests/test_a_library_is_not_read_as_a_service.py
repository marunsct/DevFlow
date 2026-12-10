"""A library is not read as a service, so a service's proven setup is never replayed into it.

Measured on one library run: the stack selector wrote its kind as a sentence ("library (code other programs import:
...; no CLI, no HTTP service ...)"), which matched no kind; the brief's words were read instead, and "lower-cases the
rest" read as REST. The run was taken for a service, a service's proven setup was replayed into the library, and it
shipped a stub web server, a start script that ran it and a dependency the library never imports.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.stacks import product_kind

_LIBRARY_BRIEF = (
    "# Product Brief: Text Toolkit Library\n\n"
    "A small Python library of text helpers for other programs to import.\n"
    "- `title_case` capitalises the first letter of every word and lower-cases the rest.\n"
    "- Python 3, standard library only\n"
)


def _stack(kind: str = "", framework: str = "None") -> SimpleNamespace:
    return SimpleNamespace(language="Python 3", framework=framework, frontend_framework="",
                           testing_framework="pytest", product_kind=kind)


@pytest.mark.parametrize("stated, kind", [
    ("library (code other programs import: `import textkit`; no CLI, no HTTP service, no UI)", "library"),
    ("http_api - a service called over HTTP", "http_api"),
    ("HTTP API", "http_api"),
    ("browser app (a page in a web browser)", "browser_app"),
    ("CLI: a program run from a terminal", "cli"),
])
def test_a_kind_field_that_explains_itself_is_read_by_its_opening_words(stated, kind):
    framework = ("None - standard library only; the helpers are pure functions, so no web/CLI/application "
                 "framework applies")

    assert product_kind(_stack(stated, framework), _LIBRARY_BRIEF) == kind


def test_a_library_brief_that_says_the_rest_is_a_library():
    assert product_kind(_stack(), _LIBRARY_BRIEF) == "library"


def test_a_brief_that_names_a_rest_service_is_a_service():
    assert product_kind(_stack(), "A REST service that keeps notes.") == "http_api"
