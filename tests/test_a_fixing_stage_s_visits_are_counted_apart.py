"""A run's KPIs count each fixing stage per visit, keyed by sprint and attempt as well as by name.

Measured over a window of runs (fixer review 2026-12-07, section 4 item 2): a stage name like `defect_fix_1_0` repeats
across sprints and re-plans, because the test round counts from one again, so every per-stage count mixed visits -
72 of 371 names held more than 17 calls, up to 76 - and no per-visit question (calls, writes, the call of the first
write, commands run) could be answered.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "scripts" / "loop"


def _kpis(records):
    spec = importlib.util.spec_from_file_location("loop_kpi_per_visit", ROOT / "kpi.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.kpis(records)


_clock = iter(range(10_000))


def _at() -> str:
    second = next(_clock)
    return f"2026-12-07T{second // 3600:02d}:{second % 3600 // 60:02d}:{second % 60:02d}+00:00"


def _raised(round_: int, sprint: int, **more) -> dict:
    return {"at": _at(), "stage": f"test_round_{round_}", "kind": "defect", "event": "raised", "round": round_,
            "index": 0, "sprint": sprint, **more}


def _calls(stage: str, n: int) -> list[dict]:
    out = []
    for _ in range(n):
        out += [{"at": _at(), "stage": stage, "kind": "model_request"},
                {"at": _at(), "stage": stage, "kind": "model_response", "usage": {"output_tokens": 10}}]
    return out


def _tool(stage: str, call_id: str, tool: str, result: str) -> list[dict]:
    return [{"at": _at(), "stage": stage, "kind": "tool_call", "call_id": call_id, "tool": tool, "args": {}},
            {"at": _at(), "stage": stage, "kind": "tool_result", "call_id": call_id, "content": result}]


def _outcome(stage: str, event: str) -> dict:
    return {"at": _at(), "stage": stage, "kind": "defect", "event": event, "round": 1, "index": 0}


def _the_visits(records) -> list[tuple]:
    return [(v["stage"], v["sprint"], v["attempt"], v["calls"], v["wrote"], v["first_write_call"], v["commands"],
             v["outcome"]) for v in _kpis(records)["fix_visits"]]


def test_a_defect_fixed_on_the_second_visit_of_a_stage_name_is_not_merged_with_the_first():
    stage = "defect_fix_1_0"
    records = [
        _raised(1, 0),
        *_calls(stage, 3),
        *_tool(stage, "a", "run_terminal_command", '{"returncode": 1}'),
        *_tool(stage, "b", "edit_artifact", 'Error: the old text matched nowhere'),
        _outcome(stage, "left open"),
        # The sprint is planned again: its test rounds count from one again.
        *_calls("technical_lead", 2),
        _raised(1, 0),
        *_calls(stage, 1),
        *_tool(stage, "c", "run_terminal_command", '{"returncode": 1}'),
        *_calls(stage, 1),
        *_tool(stage, "d", "write_artifact", "Wrote app/count.js (12 lines)."),
        _outcome(stage, "fixed"),
    ]

    assert _the_visits(records) == [
        (stage, 0, 0, 3, False, None, 1, "left open"),
        (stage, 0, 1, 2, True, 2, 1, "fixed"),
    ]


def test_the_same_stage_name_in_the_next_sprint_is_a_visit_of_that_sprint():
    stage = "defect_fix_1_0"
    records = [_raised(1, 0), *_calls(stage, 2), _outcome(stage, "fixed"),
               *_calls("technical_lead", 1), _raised(1, 1), *_calls(stage, 4), _outcome(stage, "left open")]

    assert [(v[1], v[2], v[3]) for v in _the_visits(records)] == [(0, 0, 2), (1, 0, 4)]


def test_two_fixers_side_by_side_are_one_visit_each():
    """Parallel mode interleaves the records of a round's fixers; that is not a new visit of either."""
    first, second = "defect_fix_2_0", "defect_fix_2_1"
    records = [_raised(2, 0)]
    for _ in range(3):
        records += [*_calls(first, 1), *_calls(second, 1)]

    assert [(v[0], v[3]) for v in _the_visits(records)] == [(first, 3), (second, 3)]


def test_a_raised_defect_s_record_names_the_sprint_attempt_it_was_raised_in(tmp_path, monkeypatch):
    """The attempt is the run's own count of the sprint's re-plans, so a visit's key does not rest on inference."""
    import workflow_nodes
    from app.observability import transcript

    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("RUN_TRANSCRIPT", "true")
    with transcript.asked_for("test_round_1", "run-attempts"):
        workflow_nodes.a_test_round(tmp_path, [workflow_nodes.reported("The count is wrong")],
                                    state={"current_sprint_index": 1, "sprint_replan_count": 2})

    raised = [r for r in transcript.read_transcript("run-attempts", {"defect"}) if r.get("event") == "raised"]
    assert [(r["sprint"], r["attempt"]) for r in raised] == [(1, 2)]
