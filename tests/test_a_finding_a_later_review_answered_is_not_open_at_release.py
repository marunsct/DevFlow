"""A finding fixed by the pass a release hold ordered, and reviewed again since, is not open at the release.

Measured on five delivered products: a held release sent the last sprint round again, its revisions counted from
nothing, the finding was fixed, and the next review said so or raised nothing. Both passes' findings were "round 1", so
the release still listed the fixed one as open and the product shipped "with known defects" it did not have.
"""
import subprocess
from types import SimpleNamespace

from workflow_nodes import a_milestone_finding, a_milestone_review, a_milestone_verdict

from app.graph import open_findings_at_release
from app.sprint import record

DROPPED_NAME = "The report drops an entry whose name is `__proto__`, so the totals it prints are wrong."


def _major(text: str = DROPPED_NAME) -> dict:
    return record.findings_of(SimpleNamespace(findings=[SimpleNamespace(
        severity="major", description=text, required_remediation="Keep the entry.")]), "milestone", 1)[0]


def _review(findings: int, product: str, round_number: int = 1) -> dict:
    return {"findings": findings, "round": round_number, "product": product}


def _released(findings: list[dict], reviews: list[dict], root) -> list[str]:
    return open_findings_at_release.at_release(
        {"current_sprint_index": 0, "sprint_attempts": [], "sprint_findings": findings, "sprint_reviews": reviews}, root)


def test_a_finding_the_held_pass_fixed_and_a_later_review_read_is_not_listed(tmp_path):
    assert _released([_major()], [_review(1, "before"), _review(1, "after")], tmp_path) == []


def test_a_finding_raised_by_the_last_review_is_listed_though_an_earlier_pass_reached_a_higher_round(tmp_path):
    new = "A vote with an unknown option is counted for the first option."
    earlier = {**_major(), "round": 2}
    lines = _released([earlier, _major(new)], [_review(1, "before", 2), _review(2, "after")], tmp_path)
    assert len(lines) == 1 and "unknown option" in lines[0]


def test_a_finding_stays_open_when_the_held_pass_changed_nothing(tmp_path):
    lines = _released([_major()], [_review(1, "same"), _review(1, "same")], tmp_path)
    assert len(lines) == 1 and "__proto__" in lines[0]


def test_a_finding_raised_since_the_last_milestone_review_stays_open(tmp_path):
    lines = _released([_major()], [_review(0, "before")], tmp_path)
    assert len(lines) == 1


def test_the_sprint_record_says_the_finding_was_fixed_and_carries_nothing_answered():
    minor = {**_major("The help text names an option twice."), "severity": "minor", "gating": False}
    reviews = [_review(2, "before"), _review(2, "after")]
    findings = [_major(), minor]
    said = record.with_dispositions(findings, completed=True, more_sprints=True, reviews=reviews)
    assert [f["disposition"] for f in said] == ["fixed in a revision", "superseded by a later review"]
    assert record.carried_from(findings, 1, reviews) == []


def _a_repository(root):
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    (root / "report.js").write_text("print()\n")
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "add", "report.js"], check=True)
    subprocess.run([*git, "commit", "-qm", "first"], check=True)


def test_two_reviews_around_a_hold_leave_the_release_nothing_to_list(tmp_path):
    _a_repository(tmp_path)
    first = a_milestone_review(tmp_path, a_milestone_verdict("accepted", a_milestone_finding(description=DROPPED_NAME)))
    (tmp_path / "report.js").write_text("print(everything)\n")
    kept = {key: first[key] for key in ("sprint_findings", "sprint_reviews") if key in first}
    second = a_milestone_review(tmp_path, a_milestone_verdict("accepted"), state=kept)

    assert open_findings_at_release.at_release({"current_sprint_index": 0, **kept, **second}, tmp_path) == []
