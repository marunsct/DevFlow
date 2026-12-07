"""The layout every stage reads says the harness's kept files hold nothing the product plans.

Measured on three runs: the specification put creating the data directory and checking the port in the pack's
`start.sh`, and signal handling in its kept start file; the reviews then sent the sprint back for it.
"""
from __future__ import annotations

import re

import pytest

from app.agents.shared_facts import layout_facts
from app.stacks import pack_named

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def test_a_pack_with_kept_files_says_they_hold_no_planned_behaviour():
    lines = layout_facts(pack_named("node-hono-native-api"), "notes-api", None)
    rule = [line for line in lines if "do what they do now and nothing more" in line]
    assert rule and "the product's own files" in rule[0] and "shutdown" in rule[0]
    assert not BANNED.search(rule[0])
    assert lines.index(rule[0]) > next(i for i, line in enumerate(lines) if "Kept by the harness" in line)


def test_the_kept_manifest_scripts_are_named_too():
    """Measured on two runs: both fixers of a failing unit run rewrote the kept `test` script, which was put back."""
    lines = layout_facts(pack_named("node-hono-native-api"), "notes-api", None)
    said = [line for line in lines if "script" in line and "put back" in line]
    assert said and "`test`" in said[0] and "`start`" in said[0] and "never there" in said[0]
    assert not BANNED.search(said[0])


def test_a_short_kept_start_file_is_shown_as_it_is():
    """Measured on a fourth run: told only that `src/main.ts` was kept, the specification had it create the data
    directory - it hands `DATA_DIR` to the product's factory and creates nothing - and the review blocked on it."""
    lines = layout_facts(pack_named("node-hono-native-api"), "notes-api", None)
    shown = [line for line in lines if "`notes-api/src/main.ts` does now" in line]
    assert shown and "factory(process.env.DATA_DIR)" in shown[0] and "Listening on" in shown[0]
    assert "// The named" not in shown[0]  # comments left out
    assert not BANNED.search(shown[0].split("```")[0])


def test_configuration_and_test_runners_are_not_shown():
    lines = layout_facts(pack_named("fullstack-page-fastapi"), "bookmarks", "bookmarks")
    shown = " ".join(line for line in lines if " does now" in line)
    assert "serve-acceptance.mjs" in shown
    assert "playwright.config.js" not in shown and "unit-tests.mjs" not in shown and "vite.config.ts" not in shown


def test_the_route_the_suite_waits_on_is_named():
    """Measured on two full-stack runs: the builders rewrote the service without the setup's `/api/health`, the suite
    waited on it, and the first test round found "the product does not start" - a fixer put the route back."""
    lines = layout_facts(pack_named("fullstack-page-fastapi"), "bookmarks", "bookmarks")
    said = [line for line in lines if "waits until" in line]
    assert said and "`GET /api/health`" in said[0] and "keep" in said[0]
    assert not BANNED.search(said[0])


def test_a_suite_that_waits_on_the_page_itself_names_no_route():
    lines = layout_facts(pack_named("browser-javascript"), "todo", None)
    assert not [line for line in lines if "waits until" in line]


def test_a_python_service_s_import_name_is_given():
    """Measured on two full-stack runs whose project directory and package share a name: one wrote a second `main.py`
    at the project's root, the other's tests imported `bookmarks.bookmarks.main`, which nothing resolves."""
    lines = layout_facts(pack_named("fullstack-page-fastapi"), "bookmarks", "bookmarks")
    said = [line for line in lines if "import" in line and "`bookmarks.main`" in line]
    assert said and "`bookmarks.bookmarks.main`" in said[0]
    assert not BANNED.search(said[0])


def test_a_javascript_service_gets_no_import_name():
    lines = layout_facts(pack_named("node-hono-native-api"), "notes-api", None)
    assert not [line for line in lines if "is imported as" in line]


@pytest.mark.parametrize("name", ["python-flask-api", "python-http-api", "node-http-api"])
def test_a_pack_with_a_start_script_says_it_is_set_up_and_how_it_runs(name):
    """Both Measure gate runs' specifications designed a start.sh of their own; one, `exec python tasks_api/app.py`,
    was drafted over the setup's working script and the product would not start for anyone outside the run."""
    facts = "\n".join(layout_facts(pack_named(name), "tasks-api", "tasks_api"))
    line = next(l for l in facts.splitlines() if "start.sh" in l)

    assert "`tasks-api/start.sh` is already set up" in line and "keeps it as it is" in line
    assert "{{" not in line and "exec" in line, line
    assert not BANNED.search(line.replace("tasks-api", "").replace("tasks_api", "")), line


def test_a_pack_without_a_start_script_says_nothing_of_it():
    assert "start.sh" not in "\n".join(layout_facts(pack_named("browser-javascript"), "notes", None))
