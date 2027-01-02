"""A review finding that files are missing does not hold once those files are there.

Measured: a milestone review ran before a sprint's unit tests were written and called them missing, blocking; the next
work orders wrote them, nothing reviewed again, and the release was held on the claim and ran another round. On six
runs a finding open at release named as missing a file the workspace had.
"""
from types import SimpleNamespace

import pytest

from app.agents import claimed_missing
from app.graph import open_findings_at_release
from app.graph.workflow import _findings_a_present_file_disproves

CLAIM = ("The unit suite in scope does not exist. shop/test/ is empty: there is no validate.test.ts, store.test.ts "
         "or app.test.ts, and test-results/ holds only acceptance.xml.")


def _product(tmp_path, *names):
    for name in names:
        path = tmp_path / "shop" / "test" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("test('x', () => {});\n")
    return tmp_path


@pytest.mark.parametrize("text", [
    CLAIM,
    "`shop/test/app.test.ts` does not exist. The plan lists it in scope.",
    "`shop/test/` is absent, so store.test.ts and app.test.ts were never written.",
    # Measured on a service run: a README the harness wrote after the review was still listed as missing at release.
    "`shop/test/app.test.ts` is in this sprint's in-scope file list (docs/plan.md:20, docs/plan.md:31) and does not "
    "exist in the project directory. A reader has no instructions.",
])
def test_named_files_that_are_there_disprove_the_claim(tmp_path, text):
    root = _product(tmp_path, "validate.test.ts", "store.test.ts", "app.test.ts")

    assert "app.test.ts" in " ".join(claimed_missing.present_files_claimed_missing(text, root))


@pytest.mark.parametrize("text", [
    CLAIM,  # one of the three named is not there
    "There is no app.test.ts handling of an empty title.",
    "shop/test/app.test.ts is missing the case of an empty title.",
    "The list is not sorted.",
    "`shop/test/app.test.ts` is in scope and the route it names does not exist.",
])
def test_a_claim_the_files_do_not_disprove_stands(tmp_path, text):
    root = _product(tmp_path, "validate.test.ts", "app.test.ts")

    assert claimed_missing.present_files_claimed_missing(text, root) == []


def _state(description):
    return {"current_sprint_index": 0, "sprint_attempts": [{"sprint_index": 0, "status": "Completed", "findings": [
        {"description": description, "severity": "blocking", "disposition": "open", "source": "milestone"}]}]}


def test_the_release_neither_names_nor_holds_for_a_disproved_claim(tmp_path):
    root = _product(tmp_path, "validate.test.ts", "store.test.ts", "app.test.ts")

    assert open_findings_at_release.at_release(_state(CLAIM), root) == []


def test_the_release_still_names_a_claim_that_is_true(tmp_path):
    [line] = open_findings_at_release.at_release(_state(CLAIM), _product(tmp_path, "validate.test.ts"))

    assert line.startswith(open_findings_at_release.ACCEPTED_PAST)


def test_a_review_s_disproved_claim_is_recorded_as_minor(tmp_path):
    class Finding(SimpleNamespace):
        def model_copy(self, update):
            return Finding(**{**vars(self), **update})

    class Review(SimpleNamespace):
        def model_copy(self, update):
            return Review(**{**vars(self), **update})

    root = _product(tmp_path, "validate.test.ts", "store.test.ts", "app.test.ts")
    review = Review(findings=[Finding(severity="blocking", description=CLAIM)])

    [finding] = _findings_a_present_file_disproves(review, str(root)).findings

    assert finding.severity == "minor" and finding.description.endswith(CLAIM)
