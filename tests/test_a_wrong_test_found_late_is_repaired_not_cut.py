"""A locked test judged wrong after the run's room for judgement-only rulings is spent still gets its one repair.

Measured on five small runs: two causes ruled wrong at earlier disputes spent the reclassification room, a further
wrong locked test was judged at a later dispute, and it was deferred "never sent for repair" - the criterion shipped as
a cut on a product every hidden test passed. Past the cap the test was left out of the proof anyway, so the cap kept
nothing checked; it cost a criterion. Room is now per distinct test, as `may_repair` is (LF.2187): a test never sent
for repair is sent once whatever the room; a test already repaired and ruled wrong again is still held to the cap,
and a test the dispute keeps stays locked.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

from app.graph import acceptance_nodes

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
SUITE = '''def test_ac1_counts_words(run):
    assert run("a b") == "2"


def test_ac4_reads_standard_input(run):
    assert "caf\\u00e9" in run("caf\\u00e9")
'''
EARLIER = ["test_ac1_counts_words"]
FAILING = [("test_ac4_reads_standard_input", "AC-4 standard input is read like a file", "assert 'café' in 'caf'")]
RULING = ["`test_ac4_reads_standard_input` cannot pass for any product that does what its criterion says: it compares "
          "an escaped string with the printed text."]


def _late_dispute(tmp_path, *, repaired: list[str], called_wrong=RULING):
    """A dispute held after two earlier causes spent the room, the lead ruling `called_wrong` on judgement alone."""
    from workflow_nodes import a_dispute

    deferred: list = []
    _, asked = a_dispute(
        tmp_path, FAILING, list(called_wrong), suite_text=SUITE, reopened={"stage": "acceptance_review"},
        state={"suite_reclassified_causes": 2, "suite_reclassified_tests": EARLIER, "suite_repaired_tests": repaired},
        patches={"app.graph.acceptance_nodes.defer_what_is_beyond_repair":
                 lambda state, beyond, why, **_: deferred.append(list(beyond))},
    )
    return asked["reopen"], deferred


def test_a_test_never_repaired_judged_wrong_with_the_room_spent_goes_to_its_repair(tmp_path):
    reopened, deferred = _late_dispute(tmp_path, repaired=EARLIER)

    (reopen,) = reopened
    assert reopen["broken"] == RULING and reopen["reclassifying"] is True
    # It still takes its place: the run's count of rulings on judgement alone goes on rising.
    assert reopen["causes"] == 1
    assert deferred == []


def test_a_test_already_repaired_and_judged_wrong_again_is_still_held_to_the_cap(tmp_path):
    reopened, deferred = _late_dispute(tmp_path, repaired=[*EARLIER, "test_ac4_reads_standard_input"])

    assert reopened == []
    assert deferred == [["AC-4"]]


def test_a_test_the_dispute_keeps_stays_locked(tmp_path):
    reopened, deferred = _late_dispute(tmp_path, repaired=EARLIER, called_wrong=[])

    assert reopened == [] and deferred == []


def test_with_no_room_only_groups_never_sent_for_repair_are_kept_and_each_is_counted(tmp_path):
    state = {"repository": SimpleNamespace(root_path=str(tmp_path)), "suite_reclassified_causes": 2,
             "suite_repaired_tests": ["b"]}

    kept, past, causes = acceptance_nodes.within_the_cap_by_cause(state, [["`a` is wrong"], ["`b` is wrong"],
                                                                          ["`c` is wrong", "`b` too"]])

    assert kept == ["`a` is wrong"] and past == ["`b` is wrong", "`c` is wrong", "`b` too"] and causes == 1


def test_the_reason_a_test_past_the_cap_is_deferred_says_it_had_its_repair():
    reason = acceptance_nodes.PAST_THE_JUDGEMENT_CAP

    assert "again after its repair" in reason and "never sent for repair" not in reason
    assert not BANNED.search(reason)
