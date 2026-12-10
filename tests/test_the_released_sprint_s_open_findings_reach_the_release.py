"""The review findings of the sprint being released reach the release, though its attempt is recorded only after it.

Measured on one release candidate: the last sprint's milestone review raised a major finding (a field of only spaces
taken with 201, which the specification refused), no test showed it, so the evidence gate made it advice and the
sprint was accepted. The Sprint Record listed it as "Major, open" - but the record of the last sprint is written by
the run's end, after the release, so the release read no attempt for it, named nothing, and the run shipped with the
loss named nowhere. An earlier sprint's open finding is still not the release's: the sprint after it may have fixed it.
"""
from types import SimpleNamespace

from app import completion_verdict
from app.graph import open_findings_at_release
from app.sprint.record import findings_of

SPACES_TAKEN = ("The create model accepts a name of only spaces with a 201 response; the specification refuses it, and "
                "a unit test passes either way.")


def _milestone(*findings: tuple[str, str], round_number: int = 1) -> list[dict]:
    review = SimpleNamespace(findings=[SimpleNamespace(severity=severity, description=text,
                                                       required_remediation="Refuse it.")
                                       for severity, text in findings])
    return findings_of(review, "milestone", round_number)


def test_a_major_the_last_sprint_was_accepted_past_is_named_at_its_release(tmp_path):
    state = {"current_sprint_index": 0, "sprint_attempts": [],
             "sprint_findings": _milestone(("major", SPACES_TAKEN), ("minor", "A name could be clearer."))}

    lines = open_findings_at_release.at_release(state, tmp_path)

    assert len(lines) == 1
    assert lines[0].startswith(open_findings_at_release.ACCEPTED_PAST) and "[major]" in lines[0]
    assert "only spaces" in lines[0]
    # A gating finding still open is a known defect, never plain "delivered" (LF.2153).
    assert completion_verdict.verdict(lines) == completion_verdict.DELIVERED_WITH_KNOWN_DEFECTS


def test_an_earlier_sprint_s_open_finding_is_not_named_for_the_sprint_released(tmp_path):
    earlier = {"sprint_index": 0, "status": "Completed",
               "findings": [{**_milestone(("major", SPACES_TAKEN))[0], "disposition": "open"}]}
    state = {"current_sprint_index": 1, "sprint_attempts": [earlier],
             "sprint_findings": _milestone(("minor", "A name could be clearer."))}

    assert open_findings_at_release.at_release(state, tmp_path) == []
