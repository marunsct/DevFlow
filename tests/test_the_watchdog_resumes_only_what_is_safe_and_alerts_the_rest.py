"""The watchdog outside any chat session resumes only what is safe and alerts the rest (combined plan 12-22, item 9).

Measured at the deep review of 12-22: only the session's crons watched the runs; they ended with the session, nothing
told the owner, and the gaps before a run was resumed came to a mean of 34 minutes a run. `scripts/loop/watchdog.py`
is one check a host timer runs every five minutes. These tests drive its decision and its actions with stand-ins for
the resume, the model start and the webhook: what it resumes, what it never touches, and what it writes.
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import stat
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "scripts" / "loop"
NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
STOPPED = ("The worker running this stage stopped without finishing - the host or the container went away mid-task. "
           "Nothing was lost: resume continues from the last checkpoint and repeats only the interrupted step.")


def _watchdog():
    spec = importlib.util.spec_from_file_location("watchdog_under_test", SOURCE / "watchdog.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses read their module's namespace
    spec.loader.exec_module(module)
    return module


W = _watchdog()


def _run(run_id="run-0000aaaa", status="failed", error=STOPPED, minutes_ago=15, owner="operator", **more):
    return W.Run(run_id=run_id, status=status, error=error, updated_at=NOW - timedelta(minutes=minutes_ago),
                 owner=owner, **more)


def _seen(*runs, model=("READY default", "ALL READY"), disk=(0, ["DISK OK /data: 400 GB free (40%)"]), memory=40.0,
          deploying="", gate_held=False, held=(), worker_up=True):
    return W.Observation(now=NOW, worker_up=worker_up, model_ready=list(model)[-1:] == ["ALL READY"],
                         model_lines=list(model), disk_code=disk[0], disk_lines=list(disk[1]), memory_gb=memory,
                         deploying=deploying, gate_held=gate_held, runs=list(runs), held=set(held))


def _settings(**more):
    return W.Settings(**{"operator": "operator", "has_password": True, **more})


class Stand:
    def __init__(self, resume_ok=True, start_ok=True, send_ok=True):
        self.resumed, self.started, self.sent = [], [], []
        self.resume_ok, self.start_ok, self.send_ok = resume_ok, start_ok, send_ok

    def resume(self, run_id):
        self.resumed.append(run_id)
        return self.resume_ok

    def start(self, command):
        self.started.append(command)
        return self.start_ok

    def send(self, url, lines, now):
        self.sent.append((url, list(lines)))
        return self.send_ok


def _check(seen, tmp_path, state=None, settings=None, stand=None):
    stand = stand or Stand()
    state = {} if state is None else state
    decision = W.check(seen, settings or _settings(), state, resume=stand.resume, start_model=stand.start,
                       alerts=tmp_path / "alerts.log", send=stand.send)
    log = (tmp_path / "alerts.log").read_text() if (tmp_path / "alerts.log").exists() else ""
    return decision, stand, state, log


def test_a_run_its_stopped_worker_left_failed_is_resumed_with_no_session_open(tmp_path):
    decision, stand, state, log = _check(_seen(_run()), tmp_path)

    assert stand.resumed == ["run-0000aaaa"]
    assert "DID resumed:run-0000aaaa: run-0000aaaa resumed by the watchdog" in log
    assert state["resumes"]["run-0000aaaa"] == [NOW.isoformat()]


@pytest.mark.parametrize("error", [
    "The model server could not be reached at the configured address. Check that it is running...",
    "The model server would not serve the model this run asked for: either nothing is loaded...",
    "This run hit the worker's task time limit while it was still making progress.",
    "OpenAIAPIError: Error code: 502 - {'error': {'message': 'the upstream went away'}}",
])
def test_each_failure_a_resume_cures_is_resumed(tmp_path, error):
    _, stand, _, _ = _check(_seen(_run(error=error)), tmp_path)

    assert stand.resumed == ["run-0000aaaa"]


def test_the_workers_own_recovery_goes_first(tmp_path):
    _, stand, _, log = _check(_seen(_run(minutes_ago=4)), tmp_path)

    assert stand.resumed == [] and log == ""


@pytest.mark.parametrize("why, seen", [
    ("a deploy", lambda run: _seen(run, deploying="loop.sh deploy")),
    ("the call gate", lambda run: _seen(run, gate_held=True)),
    ("the model", lambda run: _seen(run, model=("NOTREADY default (HTTP 500 no model loaded)", "NOT ALL READY"))),
    ("the disk", lambda run: _seen(run, disk=(1, ["DISK FULL SOON /data: 10 GB free (1%)"]))),
    ("memory", lambda run: _seen(run, memory=2.0)),
])
def test_nothing_is_resumed_while_a_deploy_runs_or_the_host_is_not_ready_and_the_wait_is_said(tmp_path, why, seen):
    _, stand, _, log = _check(seen(_run()), tmp_path)

    assert stand.resumed == []
    assert "ALERT waiting:run-0000aaaa: run-0000aaaa can be resumed but waits:" in log


def test_a_server_busy_with_our_own_runs_does_not_hold_a_resume(tmp_path):
    busy = ("NOTREADY default provider=openai (BUSY: it lists the model, and a small request timed out while run-x of "
            "ours use this server)", "NOT ALL READY")
    _, stand, _, log = _check(_seen(_run(), model=busy), tmp_path)

    assert stand.resumed == ["run-0000aaaa"] and "ALERT model" not in log


@pytest.mark.parametrize("run, held", [
    (_run(owner="admin"), ()),                                   # the owner's own run
    (_run(cancel_requested=True), ()),                           # asked to cancel
    (_run(run_id="run-deadbeef-1111-2222-3333-444455556666"), {"run-deadbeef"}),  # named as held by the owner
    (_run(status="paused", error=""), ()),                       # someone's decision
    (_run(error=STOPPED + "\n\nThis worker container has been OOM-killed at least once"), ()),
    (_run(minutes_ago=13 * 60), ()),                             # past the window
])
def test_runs_that_are_not_the_watchdogs_to_resume_are_left_alone(tmp_path, run, held):
    _, stand, _, _ = _check(_seen(run, held=held), tmp_path)

    assert stand.resumed == []


def test_a_run_held_in_the_owners_documents_or_the_hold_file_is_found_by_its_short_id():
    held = W.held_runs(["- The owner's hosted medium run run-deadbeef failed; resume after funds (owner).",
                        "- notes-api run-0000beef scored 9/9."], "run-abc12345\n")

    assert held == {"run-deadbeef", "run-abc12345"}
    assert W.is_held("run-deadbeef-1111-2222-3333-444455556666", held)
    assert not W.is_held("run-0000beef-1111-2222-3333-444455556666", held)


def test_a_failure_of_the_product_is_told_once_and_never_resumed(tmp_path):
    run = _run(error="The milestone review still required changes after 3 revisions, so the run stopped", minutes_ago=20)
    state: dict = {}
    _, stand, _, log = _check(_seen(run), tmp_path, state)
    _, _, _, log_again = _check(_seen(run), tmp_path, state)

    assert stand.resumed == []
    assert log_again.count("ALERT failed:run-0000aaaa") == 1


def test_a_running_run_gone_quiet_is_told_and_never_resumed(tmp_path):
    quiet = _run(status="running", error="", last_activity=NOW - timedelta(minutes=45))
    _, stand, _, log = _check(_seen(quiet), tmp_path)

    assert stand.resumed == []
    assert "ALERT stalled:run-0000aaaa: run-0000aaaa is running and wrote nothing for 45 min" in log


def test_a_run_that_keeps_failing_is_resumed_twice_and_then_left_for_a_look(tmp_path):
    state = {"resumes": {"run-0000aaaa": [(NOW - timedelta(hours=3)).isoformat(), (NOW - timedelta(hours=1)).isoformat()]}}
    _, stand, _, log = _check(_seen(_run()), tmp_path, state)

    assert stand.resumed == []
    assert "ALERT resume-limit:run-0000aaaa" in log


def test_an_alert_is_written_once_an_hour_and_its_end_is_said(tmp_path):
    state: dict = {}
    low = _seen(memory=2.0)
    _check(low, tmp_path, state)
    _check(low, tmp_path, state)
    _, _, _, log = _check(_seen(memory=40.0), tmp_path, state)

    assert log.count("ALERT memory:") == 1
    assert "OK memory: cleared" in log


def test_the_model_server_is_only_alerted_on_unless_the_operator_declared_its_start(tmp_path):
    gone = ("NOTREADY default provider=openai (URLError: <urlopen error [Errno 111] Connection refused>)", "NOT ALL READY")
    state: dict = {}
    _, stand, _, _ = _check(_seen(model=gone), tmp_path, state)
    seen = _seen(model=gone)
    seen.now = NOW + timedelta(minutes=5)
    _, stand_again, _, log = _check(seen, tmp_path, state)

    assert stand.started == [] and stand_again.started == []
    assert "ALERT model: the model is not ready" in log


def test_a_declared_start_command_runs_after_two_unreachable_checks_and_not_again_within_half_an_hour(tmp_path):
    gone = ("NOTREADY default provider=openai (URLError: <urlopen error [Errno 111] Connection refused>)", "NOT ALL READY")
    settings = _settings(model_start_command="/opt/models/manage.sh start")
    state: dict = {}
    first = Stand()
    _check(_seen(model=gone), tmp_path, state, settings, first)
    started = []
    for minutes in (5, 10, 40):
        seen = _seen(model=gone)
        seen.now = NOW + timedelta(minutes=minutes)
        stand = Stand()
        _check(seen, tmp_path, state, settings, stand)
        started.append(stand.started)

    assert first.started == []
    assert started == [["/opt/models/manage.sh start"], [], ["/opt/models/manage.sh start"]]


def test_a_declared_command_that_does_not_start_is_refused(tmp_path):
    gone = ("NOTREADY default (ConnectionRefusedError: Connection refused)", "NOT ALL READY")
    settings = _settings(model_start_command="/opt/models/manage.sh stop")
    state = {"unreachable_since": (NOW - timedelta(minutes=10)).isoformat()}
    _, stand, _, log = _check(_seen(model=gone), tmp_path, state, settings)

    assert stand.started == []
    assert "ALERT model-start-refused" in log


def test_a_server_that_answers_but_refuses_is_never_started_again(tmp_path):
    refusing = ("NOTREADY default (HTTP 401 with the configured key)", "NOT ALL READY")
    settings = _settings(model_start_command="/opt/models/manage.sh start")
    state = {"unreachable_since": (NOW - timedelta(minutes=10)).isoformat()}
    _, stand, _, _ = _check(_seen(model=refusing), tmp_path, state, settings)

    assert stand.started == []


def test_with_no_operator_login_it_alerts_and_resumes_nothing(tmp_path):
    _, stand, _, log = _check(_seen(_run()), tmp_path, settings=W.Settings())

    assert stand.resumed == []
    assert "no operator login is declared" in log


def test_new_alerts_go_to_a_declared_webhook_and_without_one_to_the_file_alone(tmp_path):
    _, stand, _, _ = _check(_seen(memory=2.0), tmp_path, settings=_settings(webhook_url="https://hooks.example/x"))
    _, quiet, _, log = _check(_seen(memory=2.0, deploying=""), tmp_path / "b", settings=_settings())

    assert stand.sent and stand.sent[0][0] == "https://hooks.example/x"
    assert [key for key, _ in stand.sent[0][1]] == ["memory"]
    assert quiet.sent == [] and "ALERT memory" in log


def test_the_notification_target_is_read_from_env_file_by_its_one_key(tmp_path):
    dotenv = tmp_path / ".env"
    dotenv.write_text("SECRET_KEY=never-read\nNOTIFY_WEBHOOK_URL=\"https://hooks.example/from-env-file\"\n")

    assert W.notification_target({}, dotenv) == "https://hooks.example/from-env-file"
    assert W.notification_target({"WATCHDOG_NOTIFY_WEBHOOK_URL": "https://a.example"}, dotenv) == "https://a.example"
    assert W.notification_target({}, tmp_path / "none") == ""


def test_a_deploy_build_rewind_or_ship_live_is_seen_in_the_process_list():
    seen = W.deploying([["bash", "/repo/scripts/loop/loop.sh", "status"],
                        ["/bin/bash", "scripts/loop/loop.sh", "deploy", "abc123"]])

    assert seen == "loop.sh deploy"
    assert W.deploying([["bash", "/repo/scripts/loop/ship_live.sh"]]) == "ship_live.sh"
    assert W.deploying([["bash", "/repo/scripts/loop/loop.sh", "wait", "18"]]) == ""


def test_the_worker_facts_give_the_gate_and_each_transcripts_last_write():
    held, activity = W.read_worker_facts("GATE-HOLD\nrun-0000aaaa.jsonl 1766404800\n")

    assert held is True
    assert activity == {"run-0000aaaa": datetime.fromtimestamp(1766404800, tz=timezone.utc)}


def test_the_words_it_resumes_on_are_the_ones_recovery_and_the_runner_write():
    from app.server import manage, runner

    hints = " ".join(text for _, text in runner._PROVIDER_FAILURE_HINTS)
    assert manage.STOPPED_WORKER_MARKER in W.RESUMABLE
    for words in ("The model server could not be reached at the configured address",
                  "The model server would not serve the model this run asked for",
                  "This run hit the worker's task time limit"):
        assert words in W.RESUMABLE and words in hints


def test_loop_sh_runs_one_check_and_the_timer_runs_it_every_five_minutes(tmp_path):
    scripts = tmp_path / "scripts" / "loop"
    scripts.mkdir(parents=True)
    shutil.copy(SOURCE / "loop.sh", scripts / "loop.sh")
    (scripts / "watchdog.py").write_text("import sys; print('one check', sys.argv[1:])\n")
    (tmp_path / ".venv" / "bin").mkdir(parents=True)
    (tmp_path / ".venv" / "bin" / "python").symlink_to(sys.executable)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "docker").write_text("#!/bin/sh\nexit 0\n")
    (bin_dir / "docker").chmod(0o755)
    done = subprocess.run(["bash", str(scripts / "loop.sh"), "watchdog", "--dry-run"], capture_output=True, text=True,
                          env={"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "HOME": str(tmp_path)}, timeout=60)
    timer = (ROOT / "deploy" / "watchdog" / "devflow-watchdog.timer").read_text()
    service = (ROOT / "deploy" / "watchdog" / "devflow-watchdog.service").read_text()

    assert done.returncode == 0, done.stderr
    assert "one check ['--dry-run']" in done.stdout
    assert "OnUnitActiveSec=5min" in timer
    assert "ExecStart=%h/Desktop/langchain/scripts/loop/loop.sh watchdog" in service
    assert "Type=oneshot" in service
