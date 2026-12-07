"""A framework the selected stack turns down gets none of its instructions.

One run's selected stack read "vanilla JavaScript (ES2020, browser-native; no
TypeScript ...)" and "The brief's 'no external dependencies beyond basic
HTML/CSS/JS' rules out Vue/Svelte/React/Alpine outright". The selected section
was matched word by word, so every agent of that run was given the React, Vue
and TypeScript instructions - and, from `python3 -m http.server` under
"Additional tools", the Python ones, which open "You are working in a Python
environment".
"""

from __future__ import annotations

import pytest

from app.plugins import middleware as plugin_middleware
from app.plugins.middleware import (
    _extract_stack_keywords,
    _named_in_the_selected_stack,
    _turned_down_by_the_selected_stack,
)

#: That run's selected section, shortened, in `artifact_document`'s layout.
STACK = """# Technology Stack

## Selected Technology Stack
- **Language:** HTML + CSS + vanilla JavaScript (ES2020, browser-native; no TypeScript, no transpile, no build step)
- **Framework:** None — static single-page app driven by vanilla DOM APIs; no framework of any kind
- **Frontend framework:** None — hand-written index.html + styles.css. The brief's 'no external dependencies beyond basic HTML/CSS/JS' rules out Vue/Svelte/React/Alpine outright, so the UI is the plain HTML/CSS the platform already provides
- **Database:** None — no database. Persistence is browser localStorage
- **Testing framework:** node:test (Node's built-in runner) for the logic. PLUS Playwright (Node, installed test-only) for the page itself
- **Additional tools:** wc -l over the shipped source, python3 -m http.server — already in the runtime, no package to add

## Rationale
Vue 3 / Svelte / React (the standard choice for a reactive list UI) need a compiler.
"""

KNOWN = {
    "css", "html", "javascript", "node", "playwright", "python", "react",
    "typescript", "vanilla javascript", "vue", "postgres",
}


def test_that_run_s_stack_selects_only_what_it_chose() -> None:
    assert _named_in_the_selected_stack(STACK, KNOWN) == [
        "css", "html", "javascript", "node", "playwright", "vanilla javascript",
    ]


@pytest.mark.parametrize("name, turned_down", [
    ("react", True), ("vue", True), ("typescript", True),
    # A command under the tools is not the stack's language.
    ("python", True),
    ("playwright", False), ("javascript", False),
    # A name the section never mentions is left to the model.
    ("postgres", False),
])
def test_a_name_is_turned_down_only_where_the_stack_rejects_it(name: str, turned_down: bool) -> None:
    assert _turned_down_by_the_selected_stack(STACK, name) is turned_down


@pytest.mark.parametrize(
    ("line", "chosen", "refused"),
    [
        ("**Framework:** Vue instead of React", "vue", "react"),
        ("**Framework:** Not React but Vue", "vue", "react"),
        ("**Framework:** React (no Redux)", "react", "redux"),
        ("**Language:** JavaScript. TypeScript is not used", "javascript", "typescript"),
        ("**Framework:** Django rather than Flask", "django", "flask"),
    ],
)
def test_the_rejection_follows_the_clause(line: str, chosen: str, refused: str) -> None:
    doc = f"## Selected Technology Stack\n{line}\n## Rationale\n"
    found = _named_in_the_selected_stack(doc, {chosen, refused})

    assert found == [chosen]


class _Reply:
    def __init__(self, content: str) -> None:
        self.content = content


class _Model:
    """The extraction model read the rationale too, and named what it rejected."""

    def invoke(self, messages):
        return _Reply("javascript, react, vue, typescript, python")


class _Store:
    def get_all_framework_names(self):
        return sorted(KNOWN)

    def update_instructions(self, name, text):  # pragma: no cover - all are known
        raise AssertionError("nothing here needs generating")


def _the_store_holds(monkeypatch, store) -> None:
    class Shared:
        @staticmethod
        def shared():
            return store

    monkeypatch.setattr("app.server.plugin_store.PluginStore", Shared)


@pytest.fixture(autouse=True)
def a_clean_cache():
    plugin_middleware._CACHE.clear()
    plugin_middleware._FAILURES.clear()
    yield
    plugin_middleware._CACHE.clear()
    plugin_middleware._FAILURES.clear()


def test_what_the_model_reads_out_of_a_rejection_is_dropped(tmp_path, monkeypatch) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technology_stack.md").write_text(STACK, encoding="utf-8")
    monkeypatch.setattr(plugin_middleware, "_extraction_model", lambda: _Model())
    _the_store_holds(monkeypatch, _Store())

    keywords = _extract_stack_keywords(str(tmp_path))

    assert not {"react", "vue", "typescript", "python"} & set(keywords)
    assert {"javascript", "html", "playwright", "node"} <= set(keywords)


# --- a version written onto a name ------------------------------------------


@pytest.mark.parametrize("name, known_as", [
    ("html5", "html"), ("css3", "css"), ("python3", "python"), ("vue 3", "vue"),
    # Unknown, or already the known name: kept.
    ("es2020", "es2020"), ("html", "html"),
])
def test_a_versioned_name_is_read_as_the_known_one(name: str, known_as: str) -> None:
    """One run's extraction returned `html5` and `css3`, and generated notes
    for both - `<canvas>`, `<video>`, animations - beside the seeded ones."""
    from app.plugins.middleware import _the_known_name_for

    assert _the_known_name_for(name, {"html", "css", "python", "vue"}) == known_as


class _VersionedModel:
    def invoke(self, messages):
        return _Reply("html5, css3, javascript")


class _StoreWithAStaleNote(_Store):
    """`html5` was generated and stored by the run before this fix."""

    def get_all_framework_names(self):
        return sorted(KNOWN | {"html5"})


def test_nothing_is_generated_for_a_versioned_name(tmp_path, monkeypatch) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technology_stack.md").write_text(
        "## Selected Technology Stack\n- **Language:** HTML5, CSS3, JavaScript\n## Rationale\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(plugin_middleware, "_extraction_model", lambda: _VersionedModel())
    _the_store_holds(monkeypatch, _StoreWithAStaleNote())

    keywords = _extract_stack_keywords(str(tmp_path))

    assert "html5" not in keywords and "css3" not in keywords
    assert {"html", "css", "javascript"} <= set(keywords)
