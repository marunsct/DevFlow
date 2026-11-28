"""Each step the harness takes itself is in the run's transcript with its seconds, and the timing report says which
step held the time no model call or tool did (LF.1670-1672).

Measured on 13 runs: 248 of 1,489 minutes passed with neither a model call nor a tool in flight, and the transcript
did not say what ran - unit runs, acceptance runs, installs, probes, the mutation probe. One run lost 65 of 194
minutes so; six of its gaps sat inside fix and builder stages, between a tool's result and the next request, with no
record at all.
"""
from __future__ import annotations

import importlib.util
import io
import json
import re
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path

import pytest

from app.observability.log_context import for_the_run
from app.observability.transcript import read_transcript

RUN = "run-steps-timed"
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts" / "loop"


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch) -> Path:
    root = tmp_path / "workspace"
    (root / "notes-api").mkdir(parents=True)
    monkeypatch.setenv("ALLOW_COMMAND_EXECUTION", "true")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MODEL_CALL_GATE_DIR", str(tmp_path / "gate"))
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "container")
    from app.tools import resources, sandbox

    monkeypatch.setattr(sandbox, "_docker_binary", lambda: "/usr/bin/docker")
    monkeypatch.setattr(resources, "enough_headroom", lambda *args, **kwargs: (True, ""))
    monkeypatch.setattr(sandbox.subprocess, "run", lambda argv, *a, **k: subprocess.CompletedProcess(argv, 0, "ok", ""))
    return root


def _steps() -> list[dict]:
    return read_transcript(RUN, {"harness_step"})


def test_a_command_the_harness_runs_is_recorded_with_its_seconds(workspace):
    from app.tools.sandbox import SandboxExecutor

    with for_the_run(RUN):
        SandboxExecutor.execute(["npm", "test"], str(workspace), "testing_specialist", "test",
                                working_directory="notes-api", for_the_harness=True)

    [step] = _steps()
    assert (step["step"], step["command"], str(step["exit"])) == ("test", "npm test", "0")
    assert step["seconds"] >= 0 and step["started"] <= step["at"]


def test_a_stage_s_own_command_is_left_to_its_tool_record(workspace):
    from app.tools.sandbox import SandboxExecutor

    with for_the_run(RUN):
        SandboxExecutor.execute(["npm", "test"], str(workspace), "testing_specialist", "test",
                                working_directory="notes-api")

    assert _steps() == []


def test_an_acceptance_run_is_one_step_with_what_it_found(workspace):
    from app.acceptance import suite

    with for_the_run(RUN):
        suite.run(workspace, runner=lambda argv, category, project: {"returncode": 0})

    [step] = _steps()
    assert (step["step"], step["ok"], step["ran"]) == ("acceptance run", True, False)


def test_a_step_that_raises_is_recorded_as_not_ok_and_raises_as_before(workspace):
    from app.observability import harness_steps

    with for_the_run(RUN), pytest.raises(RuntimeError, match="the runner broke"):
        with harness_steps.step("page check"):
            raise RuntimeError("the runner broke")

    [step] = _steps()
    assert (step["step"], step["ok"]) == ("page check", False)


def test_a_model_call_is_recorded_as_it_returns(workspace, monkeypatch):
    """A call a stage's callbacks never saw (a history summary's) is then still not idle time."""
    from app.models import call_gate, server_profile

    monkeypatch.setattr(server_profile, "check_again", lambda *a, **k: "")
    with for_the_run(RUN), call_gate.a_model_call("http://model.test"):
        pass

    [step] = _steps()
    assert step["step"] == "model call"


@pytest.mark.parametrize("frames, named", [
    (["app.graph.nodes.triage:test_and_triage_node", "app.graph.workflow:_run_unit_tests_procedurally",
      "app.stacks.scaffold:run", "app.stacks.contract:install_if_the_manifests_changed"], "unit run"),
    (["app.graph.nodes.triage:test_and_triage_node", "app.graph.workflow:_the_mutation_probe",
      "app.acceptance.suite:run", "app.acceptance.suite:_run_once"], "mutation probe"),
    (["app.graph.nodes.fixes:_fix_one", "app.agents.compaction:_create_summary"], "history summary"),
    (["app.graph.nodes.fixes:_fix_one", "app.tools.sandbox:execute"], ""),
], ids=["unit run", "mutation probe over the suite", "history summary", "nothing known"])
def test_what_ran_a_step_is_named_by_the_outermost_code_that_says(frames, named):
    from app.observability.harness_steps import what_ran

    assert what_ran(frames) == named


def _at(seconds: int) -> str:
    return f"2026-11-28T10:{seconds // 60:02d}:{seconds % 60:02d}+00:00"


def _timing(records: list[dict], tmp_path: Path, monkeypatch) -> str:
    transcript = tmp_path / "run-t.jsonl"
    transcript.write_text("\n".join(json.dumps(r) for r in records))
    monkeypatch.setattr(sys, "argv", ["run_timing.py"])
    spec = importlib.util.spec_from_file_location("run_timing_steps", SCRIPTS / "run_timing.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.glob, "glob", lambda pattern: [str(transcript)])
    out = io.StringIO()
    with redirect_stdout(out):
        module.analyse("run-t")
    return out.getvalue()


def _minutes(text: str, name: str) -> str:
    """The idle minutes the report gives `name`."""
    return next(found.group(1) for line in text.splitlines()
                if (found := re.match(re.escape(name) + r"\s+([\d.]+) min", line.strip())))


def test_the_timing_report_names_the_step_that_held_each_idle_minute(tmp_path, monkeypatch):
    records = [
        {"at": _at(0), "stage": "drafting", "kind": "model_request"},
        {"at": _at(60), "stage": "drafting", "kind": "model_response"},
        {"at": _at(270), "stage": "test_round_0", "kind": "harness_step", "step": "test", "within": "acceptance run",
         "started": _at(90), "seconds": 180},
        {"at": _at(300), "stage": "test_round_0", "kind": "harness_step", "step": "acceptance run", "within": "",
         "started": _at(60), "seconds": 240},
        {"at": _at(360), "stage": "defect_fix_0_0", "kind": "harness_step", "step": "model call",
         "within": "history summary", "started": _at(300), "seconds": 60},
        {"at": _at(420), "stage": "defect_fix_0_0", "kind": "model_request"},
        {"at": _at(480), "stage": "defect_fix_0_0", "kind": "model_response"},
    ]

    text = _timing(records, tmp_path, monkeypatch)

    assert "idle (neither) 6 min by what held it: 83% in recorded harness steps" in text
    assert _minutes(text, "acceptance run > test") == "3.0"
    assert _minutes(text, "acceptance run") == "1.0"
    assert _minutes(text, "history summary > model call") == "1.0"
    assert _minutes(text, "not recorded: before defect_fix model_request") == "1.0"


def test_an_older_transcript_s_idle_time_is_named_by_the_record_that_ended_it(tmp_path, monkeypatch):
    records = [
        {"at": _at(0), "stage": "drafting", "kind": "model_request"},
        {"at": _at(60), "stage": "drafting", "kind": "model_response"},
        {"at": _at(240), "stage": "test_round_0", "kind": "foundation_smoke"},
        {"at": _at(300), "stage": "defect_fix_0_0", "kind": "model_request"},
        {"at": _at(360), "stage": "defect_fix_0_0", "kind": "model_response"},
    ]

    text = _timing(records, tmp_path, monkeypatch)

    assert _minutes(text, "not recorded: before test_round foundation_smoke") == "3.0"
    assert _minutes(text, "not recorded: before defect_fix model_request") == "1.0"
