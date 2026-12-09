"""A review finding of a gating severity still open at release holds the release once, with the finding as the work.

Measured on a delivered product: the milestone review rated "the project declares Python 3.11 and calls a method that
exists only from 3.12" major, a check could have confirmed it, and the run shipped as delivered with it named only as
a note; it was never sent back for it. With `GATING_FINDING_HOLDS_RELEASE` on, the last sprint goes again once with
the finding as its work order; the release after that goes on, naming it if it is still open. Never a loop.
"""
from __future__ import annotations

import os
import re
from types import SimpleNamespace
from unittest import mock

import pytest

from app.graph import delivery
from app.sprint.record import findings_of

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
FINDING = ("The project declares requires-python >=3.11 and calls int.is_integer(), which exists only from Python "
           "3.12; on 3.11 the count raises AttributeError.")


def _findings(severity: str) -> list[dict]:
    review = SimpleNamespace(findings=[SimpleNamespace(severity=severity, description=FINDING,
                                                       required_remediation="Use a check 3.11 has.")])
    return findings_of(review, "milestone", 1)


def _release(root, monkeypatch, switch: str, severity: str = "major", **state):
    from app.analysis import integration_checks

    (root / ".project-directory").write_text("app")
    (root / "app").mkdir(exist_ok=True)
    monkeypatch.setattr(integration_checks, "problems_that_break_the_product", lambda root, stack=None, brief="": [])
    monkeypatch.setattr(delivery, "_unit_tests_failing", lambda root: [])
    with mock.patch.dict(os.environ, {"GATING_FINDING_HOLDS_RELEASE": switch}):
        return delivery.release(
            {"repository": SimpleNamespace(root_path=str(root)), "current_sprint_index": 0, "sprint_attempts": [],
             "sprint_findings": _findings(severity), **state},
            {"configurable": {}},
            SimpleNamespace(judgement_model=None, checkpointer=None, repo_root=str(root), allow_subdirectories=True),
        )


def test_on_the_last_sprint_goes_again_once_with_the_finding_as_its_work(tmp_path, monkeypatch):
    held = _release(tmp_path, monkeypatch, "on")

    assert held["stage"] == "technical_lead"
    assert held["release_attempts"] == 1
    assert any("int.is_integer()" in comment for comment in held["revision_comments"])


def test_on_the_release_after_that_pass_goes_on_and_names_the_finding_still_open(tmp_path, monkeypatch):
    first = _release(tmp_path, monkeypatch, "on")
    after = {key: first[key] for key in ("release_attempts", "revision_comments") if key in first}
    after.update({key: value for key, value in first.items() if key.startswith("gating_")})

    released = _release(tmp_path, monkeypatch, "on", **after)

    assert released["stage"] != "technical_lead"
    assert any("int.is_integer()" in gap for gap in released.get("completion_gaps") or [])


@pytest.mark.parametrize(("switch", "severity"), [("off", "major"), ("on", "minor")])
def test_off_or_below_a_gating_severity_the_release_goes_on(tmp_path, monkeypatch, switch, severity):
    released = _release(tmp_path, monkeypatch, switch, severity)

    assert released["stage"] != "technical_lead"


def test_the_work_order_the_lead_reads_avoids_the_banned_words(tmp_path, monkeypatch):
    held = _release(tmp_path, monkeypatch, "on")

    assert not [comment for comment in held["revision_comments"] if BANNED.search(comment)]
