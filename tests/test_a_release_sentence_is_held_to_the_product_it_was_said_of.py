"""A release sentence carried from an earlier stage counts only while it is true of the product that ships.

Measured over one batch of runs: of 84 review findings that decided a verdict, 23 quoted or named what the shipped
files no longer held, and 17 products that passed every hidden test were called "delivered with known defects" for
them. The findings here are those of a milestone review; `tests/test_review_findings_survive_an_escalation.py` holds the
ones a code review raises after an escalation.
"""
from __future__ import annotations

import subprocess
from types import SimpleNamespace

import pytest
from workflow_nodes import a_milestone_finding, a_milestone_review, a_milestone_verdict

from app import completion_verdict, delivery_notes
from app.graph import delivery, open_findings_at_release

AGGREGATE = "export function total(lines) {\n  if (seen[key.toLowerCase()]) continue;\n  return sum(lines);\n}\n"
QUOTES_ITS_CODE = ("src/aggregate.js drops lines of a client spelled with other capitals: "
                   "`if (seen[key.toLowerCase()]) continue;` skips them, so the total is wrong.")
QUOTES_NOTHING = "src/aggregate.js never adds the hours of the last line of a file, so the total is wrong."
NAMES_NO_FILE = "The total leaves out the last line of a file."
DESTROYS = "src/aggregate.js deletes every stored record when the page is opened again."
SAID_EARLIER = "Said earlier, not checked again"


def _a_product(root):
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    for name, text in {"src/aggregate.js": AGGREGATE, "src/main.js": "run();\n", "README.md": "# Hours\n"}.items():
        (root / name).parent.mkdir(exist_ok=True)
        (root / name).write_text(text)
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "built"], check=True)


def _reviewed(root, finding: str, severity: str = "major") -> dict:
    """The state a milestone review that raises `finding` and accepts leaves behind."""
    _a_product(root)
    update = a_milestone_review(root, a_milestone_verdict("accepted", a_milestone_finding(severity, description=finding)))
    return {"current_sprint_index": 0, "sprint_attempts": [], "sprint_findings": update["sprint_findings"],
            "sprint_reviews": update.get("sprint_reviews")}


def _verdict(root, state) -> str:
    return completion_verdict.verdict(open_findings_at_release.at_release(state, root))


def test_a_finding_whose_quoted_code_is_gone_is_printed_apart_and_changes_no_verdict(tmp_path):
    state = _reviewed(tmp_path, QUOTES_ITS_CODE)
    (tmp_path / "src/aggregate.js").write_text("export function total(lines) {\n  return sum(lines);\n}\n")

    (line,) = open_findings_at_release.at_release(state, tmp_path)

    assert line.startswith(SAID_EARLIER) and QUOTES_ITS_CODE in line
    assert completion_verdict.verdict([line]) == completion_verdict.DELIVERED


def test_a_finding_whose_file_was_rewritten_since_is_printed_apart(tmp_path):
    state = _reviewed(tmp_path, QUOTES_NOTHING)
    (tmp_path / "src/aggregate.js").write_text("export function total(lines) {\n  return sum(all(lines));\n}\n")

    assert _verdict(tmp_path, state) == completion_verdict.DELIVERED


@pytest.mark.parametrize("finding, change", [
    (QUOTES_ITS_CODE, {}),
    (QUOTES_ITS_CODE, {"src/aggregate.js": "// Totals.\n" + AGGREGATE}),
    (QUOTES_ITS_CODE, {"src/aggregate.js": "export * from './sums.js';\n", "src/sums.js": AGGREGATE}),
    (QUOTES_NOTHING, {"README.md": "# Hours\n\nRun it.\n", "src/main.js": "run(all);\n"}),
    (QUOTES_NOTHING, {"src/aggregate.js": AGGREGATE.replace("  return", "\n  return  ")}),
    (NAMES_NO_FILE, {"src/aggregate.js": "export const total = 0;\n"}),
], ids=["nothing changed", "its file changed around the code", "the code moved to another file", "other files changed",
        "only the layout changed", "it names no file"])
def test_a_real_defect_still_in_the_product_keeps_its_verdict(tmp_path, finding, change):
    state = _reviewed(tmp_path, finding)
    for name, text in change.items():
        (tmp_path / name).write_text(text)

    assert _verdict(tmp_path, state) == completion_verdict.DELIVERED_WITH_KNOWN_DEFECTS


def test_a_finding_that_stored_data_is_destroyed_blocks_though_its_file_was_edited_since(tmp_path):
    state = _reviewed(tmp_path, DESTROYS, severity="blocking")
    (tmp_path / "src/aggregate.js").write_text("export function total(lines) {\n  return 0;\n}\n")

    assert _verdict(tmp_path, state) == completion_verdict.NOT_DELIVERABLE


def test_a_finding_kept_with_no_product_stays_a_current_one(tmp_path):
    """No repository: git cannot say what the product was, so nothing says the finding was answered."""
    (tmp_path / "src").mkdir()
    (tmp_path / "src/aggregate.js").write_text(AGGREGATE)
    update = a_milestone_review(tmp_path, a_milestone_verdict("accepted", a_milestone_finding(description=QUOTES_NOTHING)))
    (tmp_path / "src/aggregate.js").write_text("export const total = 0;\n")

    assert _verdict(tmp_path, {"current_sprint_index": 0, **update}) == completion_verdict.DELIVERED_WITH_KNOWN_DEFECTS


def test_a_finding_raised_again_is_held_to_the_later_product(tmp_path):
    first = _reviewed(tmp_path, QUOTES_NOTHING)
    (tmp_path / "src/aggregate.js").write_text("export const total = 0;\n")
    kept = {key: first[key] for key in ("sprint_findings", "sprint_reviews")}
    second = a_milestone_review(tmp_path, a_milestone_verdict("accepted", a_milestone_finding(description=QUOTES_NOTHING)),
                                state=kept)

    assert _verdict(tmp_path, {"current_sprint_index": 0, **kept, **second}) == completion_verdict.DELIVERED_WITH_KNOWN_DEFECTS


def _released(root, **state) -> list[str]:
    update = delivery.release({"repository": SimpleNamespace(root_path=str(root)), **state}, {"configurable": {}},
                              SimpleNamespace(judgement_model=None, checkpointer=None, repo_root=str(root),
                                              allow_subdirectories=True))
    return [str(gap) for gap in update.get("completion_gaps") or []]


def test_findings_recorded_as_risks_block_only_while_they_are_of_the_product_that_ships(tmp_path):
    _reviewed(tmp_path, QUOTES_ITS_CODE, severity="blocking")
    risks = {"id": "DR-4", "decision": delivery.RECORDED_AS_RISKS,
             "rationale": f"Fast delivery:\n[blocking] logic: {QUOTES_ITS_CODE} -> Count them."}

    def gaps():
        return [gap for gap in _released(tmp_path, decisions=[risks]) if "other capitals" in gap]

    assert completion_verdict.verdict(gaps()) == completion_verdict.NOT_DELIVERABLE
    (tmp_path / "src/aggregate.js").write_text("export const total = (lines) => sum(lines);\n")
    (line,) = gaps()
    assert line.startswith(SAID_EARLIER) and completion_verdict.verdict([line]) == completion_verdict.DELIVERED


def test_a_sentence_said_earlier_has_a_heading_of_its_own_and_is_not_among_those_shown():
    line = f"{SAID_EARLIER} (of product 1a2b3c4d; `src/a.js` has changed since): A review finding: the total is wrong."

    page = delivery_notes.all_notes_page([line, "A fact about the product."])

    assert line in page.split(f"## {SAID_EARLIER}")[1]
    assert line in delivery_notes.capped([line])["filed"]
