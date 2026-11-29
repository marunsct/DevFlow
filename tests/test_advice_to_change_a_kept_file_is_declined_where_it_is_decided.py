"""Advice asking only for a change to a file the harness keeps is declined where it is decided, with the reason.

Measured on one Ruby run: the backend adviser asked for a default port in the pack's `start.sh` (a default from the
specification, not the brief). The architect adopted it; no work order could be given it, because the harness keeps the
file and puts it back; two reviews raised it as not built, the sprint went back for it, a unit test was written for it
and failed, and the release shipped it as a gap. The architect had been told the file plan "changes it only for
something the brief asks", which a kept file never allows.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

from app.agents.shared_facts import layout_facts
from app.agents.specialist_advice import adopted
from app.stacks import pack_named
from workflow_nodes import a_specification, an_architect, an_architect_state

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

ADVICE = {"backend": [
    "Return error responses for 400 and 422 as JSON objects with an \"error\" key.",
    "In start.sh, bind the service to 127.0.0.1 using the PORT environment variable (defaulting to 4567 if unset) and "
    "use DATA_DIR (required, no default) as the path to the SQLite database file notes.db.",
    "In start.sh and app.rb, read PORT and fall back to 4567 in app.rb when it is unset.",
]}


def _decided(tmp_path, decisions, **more):
    state = an_architect_state(tmp_path, **{"document": SimpleNamespace(text="Notes over HTTP, started by start.sh."),
                                            "specialist_advice": ADVICE, "stack_pack": "ruby-sinatra-api", **more})
    update, _, _ = an_architect(state, a_specification(specialist_advice_decisions=decisions))
    return update["technical_specification"]


def test_an_adopted_item_that_asks_only_for_a_change_to_a_kept_file_is_declined_with_the_reason(tmp_path):
    specification = _decided(tmp_path, ["BE-1: adopted - api_and_event_contracts", "BE-2: adopted - deployment",
                                        "BE-3: adopted - configuration"])

    decisions = specification.specialist_advice_decisions
    assert decisions[0] == "BE-1: adopted - api_and_event_contracts"
    assert decisions[1].startswith("BE-2: declined") and "`start.sh`" in decisions[1] and "keeps" in decisions[1]
    assert decisions[2] == "BE-3: adopted - configuration", "it names the product's own file too"
    assert [line.split(":")[0] for line in adopted(ADVICE, specification, "backend")] == ["BE-1", "BE-3"]


def test_a_stack_no_pack_fits_keeps_the_decisions_as_written(tmp_path):
    specification = _decided(tmp_path, ["BE-1: adopted - api_and_event_contracts", "BE-2: adopted - deployment",
                                        "BE-3: adopted - configuration"], stack_pack="no-such-pack",
                             stack_selection=None)

    assert specification.specialist_advice_decisions[1] == "BE-2: adopted - deployment"


def test_the_architect_is_told_a_kept_start_script_is_put_back_and_advice_to_change_it_declined():
    facts = "\n".join(layout_facts(pack_named("ruby-sinatra-api"), "notes-api", None))
    line = next(l for l in facts.splitlines() if "start.sh` is already set up" in l)

    assert "puts it back after any change" in line and "advice asking for a change to it is declined" in line
    assert "changes it only for something the brief asks" not in line
    assert not BANNED.search(line)


def test_a_start_script_the_harness_does_not_keep_may_still_be_changed_for_the_brief():
    facts = "\n".join(layout_facts(pack_named("fullstack-node"), "notes", None))
    line = next(l for l in facts.splitlines() if "start.sh` is already set up" in l)

    assert "changes it only for something the brief asks" in line
