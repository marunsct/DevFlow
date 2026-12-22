"""The offline count of review findings a check could be built from (plan item 3, LF.2348), on fixture runs.

Before `FINDINGS_CLOSE_ON_A_FAILING_CHECK` enters the frozen week, the main session reads about 50 stored runs with
`scripts/loop/finding_checks_offline.py` to see how much of the reviewers' output it would touch.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRIEF = "Listing the notes with --json prints them as a JSON array. Notes are kept between runs."


def _script():
    spec = importlib.util.spec_from_file_location("finding_checks_offline",
                                                  ROOT / "scripts" / "loop" / "finding_checks_offline.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _answered(stage: str, *findings: dict) -> dict:
    return {"kind": "model_response", "stage": stage,
            "tool_calls": [{"name": "MilestoneReviewOutput", "args": {"findings": list(findings)}}]}


def _runs() -> list:
    records = [
        _answered("milestone_review",
                  {"severity": "major", "description": "AC-3 fails: the list prints nothing.",
                   "required_remediation": "Print the notes."},
                  {"severity": "blocking", "description": "Work order 2 of the milestone was not performed.",
                   "required_remediation": "Do it."},
                  {"severity": "minor", "description": "Style.", "required_remediation": ""}),
        _answered("code_review_0_0",
                  {"severity": "major", "problem": 'Running `notes list --json` breaks "Listing the notes with --json '
                                                   'prints them as a JSON array".', "work_order": "List"},
                  {"severity": "major", "problem": "The error catalogue wording differs.", "work_order": "Errors"}),
        # The same answer again after a pause is one finding, not two.
        _answered("milestone_review", {"severity": "major", "description": "AC-3 fails: the list prints nothing.",
                                       "required_remediation": "Print the notes."}),
        {"kind": "defect", "event": "raised", "source": "code review"},
    ]
    return [("run-a", records, BRIEF)]


def test_each_gating_finding_is_sorted_by_what_a_check_could_be_built_from() -> None:
    result = _script().summary(_runs())

    assert result["gating findings"] == 4
    assert result["by review"] == {"milestone_review": 2, "code_review": 2}
    assert result["kinds"] == {"test": 1, "order": 1, "command": 1, "brief": 1, "none": 1}
    assert result["could carry a check"] == 0.5
    assert result["could carry a check on the brief's words"] == 0.25
    assert result["work orders said not performed"] == 1
    assert result["code review defects a test or check showed"] == 1


def test_the_script_reads_the_latest_scored_runs_from_their_files(tmp_path: Path, capsys) -> None:
    (tmp_path / "bench").mkdir()
    (tmp_path / "transcripts").mkdir()
    (tmp_path / "briefs" / "notes-cli").mkdir(parents=True)
    (tmp_path / "briefs" / "notes-cli" / "brief.md").write_text(BRIEF)
    (tmp_path / "bench" / "run-a.json").write_text(json.dumps({"benchmark": "notes-cli", "product": "/nowhere"}))
    (tmp_path / "transcripts" / "run-a.jsonl").write_text("\n".join(json.dumps(r) for r in _runs()[0][1]))
    out = tmp_path / "summary.json"

    _script().main(["--bench", str(tmp_path / "bench"), "--transcripts", str(tmp_path / "transcripts"),
                    "--briefs", str(tmp_path / "briefs"), "--json", str(out)])

    assert json.loads(out.read_text())["could carry a check on the brief's words"] == 0.25
    assert "run-a: 4 gating finding(s), 1 with nothing a check could be built from" in capsys.readouterr().out
