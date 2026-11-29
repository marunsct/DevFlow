"""Every switch is declared once, in the module that reads it, and the registries are built from those declarations
(deep review 2026-11-29 item 11).

Before, each switch was a line in three registry files (`switches.py`, `observability/provenance.py`,
`observability/switch_firing.py`): 59, 55 and 47 commits in two weeks, where parallel builders collided, and a switch
could join with no firing signal unnoticed.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from app import switches
from app.observability import provenance, switch_firing

ROOT = Path(__file__).resolve().parents[1]

#: The operated switches that had no firing signal when declarations began (2026-11-29). The list may only shrink: a
#: switch given a signal leaves it, and a new switch is not let in without one.
WITHOUT_A_SIGNAL_BEFORE_DECLARATIONS = frozenset("""
ASK_SPECIFICATION BATCH_ACCEPTANCE_AUTHOR BUILDER_FACTS CANONICAL_MEMORY CHANGE_REQUEST_RUNS DECISION_LEDGER
EQUIVALENT_MUTANTS_REMEMBERED FIX_STAGE_REPLY_CAP GUIDE_ANSWER_IN_SCHEMA GUIDE_EXACT_ARGUMENTS GUIDE_HEED_REFUSALS
GUIDE_KEEP_TO_ROLE GUIDE_NO_REPETITION GUIDE_ONE_PROGRAM_A_COMMAND GUIDE_PATHS_AS_GIVEN GUIDE_STOP_WHEN_DONE
HARNESS_FINDINGS_RECHECKED LEAN_PROMPTS_FOR_STRONG_MODELS MILESTONE_EVIDENCE_GATE MODEL_GUIDANCE MUTATION_GUIDED_TESTS
NAMING_STANDARD OBSERVATION_FOLDING PLAN_REVIEW_REPLY_CAP PRODUCT_PREVIEW REASONING_KEPT_AFTER_AN_ANSWER RELEASE_AUDITS
RELEASE_DOCS_REQUIRED REVIEWS_WITHOUT_REASONING SALVAGED_PLANNING_THINKING_OFF SALVAGED_REPLIES_TURN_THINKING_OFF
SCREENSHOT_RUBRIC SETUP_SCOPE_GUARD STABLE_STAGE_PREFIX STATE_AT_DISPATCH STEERING_AT_THE_TAIL STRUCTURED_EXTRACTION
THINKING_OFF_REPLY_CAP UNIT_TEST_QUARANTINE WEB_LOOKUP_WHEN_STUCK WEB_TOOLS_OFFERED
""".split())


def _package(tmp_path: Path, files: dict[str, str]) -> Path:
    package = tmp_path / "app"
    for name, text in files.items():
        path = package / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return package


def test_a_declaration_is_read_from_its_module_without_importing_it(tmp_path):
    package = _package(tmp_path, {
        "graph/held.py": (
            "raise RuntimeError('never imported')\n"
            'SAID = ("Held: nothing is new "\n        "since the last attempt")\n'
            'RECORD_KIND = "held"\n\n\n'
            'declare_switch(\n    "HELD_FIXES", "Recurring causes",\n    on=BUILT_SWITCHES_GO_ON,\n'
            '    signal=SAID, record=RECORD_KIND,\n)\n'),
        "agents/__init__.py": 'declare_switch("PACKAGE_SWITCH", BUILT, reader="package_switch")\n',
    })

    found = switches.declarations(package)

    assert found == {
        "HELD_FIXES": switches.Declaration(
            "HELD_FIXES", "Recurring causes", "app.graph.held", on=switches.BUILT_SWITCHES_GO_ON,
            signal="Held: nothing is new since the last attempt", record="held"),
        "PACKAGE_SWITCH": switches.Declaration("PACKAGE_SWITCH", "built in", "app.agents:package_switch"),
    }


@pytest.mark.parametrize("statement,problem", [
    ('declare_switch("A_SWITCH", "No such group")\n', "is not 'built in', a bundle or a group"),
    ('declare_switch("A_SWITCH", BUILT, on="measured")\n', "only a grouped switch has one"),
    ('declare_switch("A_SWITCH", BUILT, signal=f"{1}")\n', "malformed"),
    ('declare_switch("A_SWITCH", BUILT, signal=UNDEFINED)\n', "UNDEFINED is not a string"),
    ('declare_switch("A_SWITCH", BUILT)\ndeclare_switch("A_SWITCH", "Efficiency")\n', "declared twice"),
])
def test_a_declaration_that_cannot_be_read_stops_the_registries(tmp_path, statement, problem):
    """A declaration read wrongly would move a switch with no trace (a built-in fix off); raising stops every test."""
    package = _package(tmp_path, {"module.py": statement})

    with pytest.raises(ValueError, match=re.escape(problem)):
        switches.declarations(package)


def test_the_registries_are_the_declarations():
    declared = switches.DECLARED

    assert provenance.SWITCHES == {name: d.spec for name, d in declared.items()}
    assert switch_firing.SIGNALS == {name: d.signal for name, d in declared.items() if d.signal}
    assert set(switches.BUILT_IN) | set(switches.EXPERIMENTS) | {
        m for members in switches.BUNDLES.values() for m in members} == set(declared)
    assert set(switches.EXPERIMENTS_ON) == {name for name, d in declared.items() if d.on}


def test_every_declaration_in_the_source_is_read():
    """A declaration indented into a function, or written so the reader misses it, would drop its switch."""
    written = sum(len(re.findall(r"^\s*(?:[A-Za-z_]\w*\s*=\s*)?declare_switch\(", path.read_text(encoding="utf-8"),
                                 re.M))
                  for path in (ROOT / "src" / "app").rglob("*.py") if path.name != "switches.py")

    assert written == len(switches.DECLARED)


def test_every_switch_in_the_register_has_a_declaration():
    """The register in docs/measuring.md names each switch a measurement is kept for."""
    register = (ROOT / "docs" / "measuring.md").read_text(encoding="utf-8")
    named = set(re.findall(r"^\| `([A-Z][A-Z0-9_]+)` \|", register, re.M))

    assert named
    assert named <= set(switches.DECLARED) | set(switches.BUNDLES)


def test_a_switch_an_operator_sets_has_a_firing_signal():
    """Only a switch with text of its own can be told "never acted" from "acted and changed nothing"."""
    operated = {name for name in switches.DECLARED if name not in switches.BUILT_IN}
    silent = {name for name in operated if not switches.DECLARED[name].signal}

    assert silent - WITHOUT_A_SIGNAL_BEFORE_DECLARATIONS == set()
    assert WITHOUT_A_SIGNAL_BEFORE_DECLARATIONS <= silent
