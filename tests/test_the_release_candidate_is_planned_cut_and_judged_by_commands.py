"""The release candidate is planned, cut and judged by commands, not by hand (launch plan L10).

Found in the 12-02 reviews: "release candidate" was only "three clean runs per family", counted by hand; the build
measured was not the build deployed (no tag, so nothing said which commit a batch measured); the release rule (no
silent loss, hidden score at a floor) was applied by reading results one by one; and nothing cheap told a bad bundle
from a good one before a two-day batch was spent on it. `loop.sh rc plan|status|tag` and `loop.sh canary` do it.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _rc():
    spec = importlib.util.spec_from_file_location("loop_rc_under_test", ROOT / "scripts" / "loop" / "rc.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _a_loop_tree(tmp_path: Path) -> Path:
    """A copy of the loop's scripts with the real Python behind `.venv/bin/python` and a `docker` that does nothing."""
    for script in ("loop.sh", "rc.py", "memory_ready.py"):
        (tmp_path / "scripts" / "loop").mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / "scripts" / "loop" / script, tmp_path / "scripts" / "loop" / script)
    (tmp_path / "scripts" / "bench").mkdir(parents=True)
    shutil.copy(ROOT / "scripts" / "bench" / "score.py", tmp_path / "scripts" / "bench" / "score.py")
    python = tmp_path / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text(f'#!/bin/sh\nexec {sys.executable} "$@"\n')
    python.chmod(python.stat().st_mode | stat.S_IEXEC)
    fake = tmp_path / "fakebin"
    fake.mkdir()
    (fake / "docker").write_text("#!/bin/sh\nexit 1\n")
    (fake / "docker").chmod(0o755)
    return tmp_path / "scripts" / "loop" / "loop.sh"


def _loop(script: Path, *args: str, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k not in ("COMPOSE_FILE", "PYTHONPATH")}
    env["PATH"] = f"{script.parent.parent.parent / 'fakebin'}:/usr/bin:/bin"
    env["SUITE_MIN_FREE_GB"] = "0"  # the copied tree's one-test suite, whatever the host has free
    return subprocess.run(["bash", str(script), *args], capture_output=True, text=True, env=env, timeout=timeout,
                          cwd=script.parent.parent.parent)


def _a_bench(root: Path, name: str, brief_from: str, **spec) -> None:
    folder = root / "benchmarks" / name
    folder.mkdir(parents=True)
    shutil.copy(ROOT / "benchmarks" / brief_from / "brief.md", folder / "brief.md")
    (folder / "bench.json").write_text(json.dumps(spec))


# ---------------------------------------------------------------------------------------------------------------- plan

def test_the_plan_names_alternating_runs_measures_the_held_out_and_estimates_from_the_ledger(tmp_path):
    script = _a_loop_tree(tmp_path)
    (tmp_path / "src").symlink_to(ROOT / "src")
    _a_bench(tmp_path, "lib-a", "textkit-lib", kind="library", runner="pytest", tests=8)
    _a_bench(tmp_path, "service-b", "shortlinks-api", kind="http_api", runner="pytest", tests=8,
             held_out_since="2026-01-01")
    _a_bench(tmp_path, "service-rust", "notes-api-rust", kind="http_api", runner="pytest", tests=9)
    _a_bench(tmp_path, "change-c", "tasks-api-change", kind="http_api", runner="pytest", tests=15, base="base")
    (tmp_path / "data" / "kpi").mkdir(parents=True)
    (tmp_path / "data" / "kpi" / "ledger.csv").write_text(
        "run,benchmark,wall_minutes\nr1,lib-a,30\nr2,lib-a,50\nr3,lib-a,40\nr4,other,999\n")

    done = _loop(script, "rc", "plan", "--per-family", "2")

    assert done.returncode == 0, done.stdout + done.stderr
    starts = [line for line in done.stdout.splitlines() if "loop.sh bench" in line]
    assert [line.split("RUN_NAME=")[1].split('"')[1] for line in starts] == [
        "RC lib-a 1", "RC service-b 1", "RC lib-a 2", "RC service-b 2"]
    assert all(("MEASURE=1" in line) == ("bench service-b" in line) for line in starts)
    assert "left out service-rust" in done.stdout and "left out change-c" in done.stdout
    # lib-a: the ledger's median, 40 minutes; service-b: no run, the table's 70 for a service. 2 x 110 = 220 minutes.
    assert "3.7 run-hours" in done.stdout and "1.8 hours on 2 slot(s)" in done.stdout


# -------------------------------------------------------------------------------------------------------------- status

def _scored(family: str, passed: int, total: int, *, edges: tuple[int, int] = (5, 5), verdict: str = "delivered",
            status: str = "completed") -> dict:
    kept, of = edges
    return {
        "benchmark": family, "passed": passed, "total": total, "score": round(passed / total, 3),
        "tests": [{"name": f"hidden_{i}", "outcome": "passed" if i < passed else "failed"} for i in range(total)],
        "quality_passed": kept, "quality_total": of,
        "quality_tests": [{"name": f"edge_{i}", "outcome": "passed" if i < kept else "failed"} for i in range(of)],
        "harness": {"status": status}, "verdict": verdict, "unscored": False, "brief_mismatch": False,
    }


def _a_bench_dir(tmp_path: Path, runs: dict[str, tuple[str, dict]]) -> tuple[Path, dict[str, str]]:
    bench = tmp_path / "bench"
    bench.mkdir()
    names = {}
    for run, (name, result) in runs.items():
        (bench / f"{run}.json").write_text(json.dumps(result))
        names[run] = name
    return bench, names


def test_rc_status_fails_a_family_with_a_silent_edge_loss_or_too_few_runs_and_passes_the_rest(tmp_path):
    bench, names = _a_bench_dir(tmp_path, {
        "run-a1": ("RC alpha 1", _scored("alpha", 8, 8)),
        "run-a2": ("RC alpha 2", _scored("alpha", 8, 8)),
        "run-a3": ("RC alpha 3", _scored("alpha", 8, 8)),
        "run-b1": ("RC beta 1", _scored("beta", 9, 9)),
        "run-b2": ("RC beta 2", _scored("beta", 9, 9, edges=(4, 5))),
        "run-b3": ("RC beta 3", _scored("beta", 9, 9)),
        "run-g1": ("RC gamma 1", _scored("gamma", 10, 10)),
        "run-g2": ("RC gamma 2", _scored("gamma", 10, 10)),
        "run-x1": ("a learning run", _scored("gamma", 2, 10)),
    })

    lines, passed = _rc().status(bench, names, [], ["alpha", "beta", "gamma"], floor=0.9, per_family=3)

    assert passed is False
    verdict = lines[-1]
    assert verdict.startswith("RC FAIL:")
    assert "beta" in verdict and "SILENT LOSS" in verdict and "edge_4" in verdict
    assert "gamma" in verdict and "2 of 3 runs scored" in verdict
    assert "alpha" not in verdict
    alpha = next(line for line in lines if line.strip().startswith("alpha"))
    assert "scored 3" in alpha and "hidden-pass 3/3" in alpha and "edges 15/15" in alpha and alpha.endswith("PASS")


def test_rc_status_counts_a_held_out_family_s_lost_tests_without_naming_them(tmp_path):
    bench, names = _a_bench_dir(tmp_path, {
        "run-h1": ("RC sealed 1", _scored("sealed", 7, 8, edges=(4, 5))),
    })

    lines, passed = _rc().status(bench, names, [], ["sealed"], floor=0.5, per_family=1, sealed=["sealed"])

    assert passed is False
    text = "\n".join(lines)
    assert "1 hidden test(s) and 1 edge(s) lost" in text
    assert "hidden_7" not in text and "edge_4" not in text


def test_rc_status_holds_a_run_below_the_floor_even_when_its_verdict_warned(tmp_path):
    bench, names = _a_bench_dir(tmp_path, {
        f"run-a{n}": (f"RC alpha {n}", _scored("alpha", 8 if n < 3 else 6, 8, verdict="delivered" if n < 3 else "not_deliverable"))
        for n in (1, 2, 3)
    })

    lines, passed = _rc().status(bench, names, [], ["alpha"], floor=0.9, per_family=3)

    assert passed is False
    assert "below 0.9" in lines[-1] and "SILENT LOSS" not in lines[-1]


def test_rc_status_passes_when_every_family_has_its_runs_on_the_tag_and_counts_no_other_commit(tmp_path):
    bench, names = _a_bench_dir(tmp_path, {
        **{f"run-a{n}": (f"RC alpha {n}", _scored("alpha", 8, 8)) for n in (1, 2, 3)},
        "run-old": ("RC alpha 4", _scored("alpha", 1, 8)),
    })
    rows = [{"run": f"run-a{n}", "harness_commits": "abc123def456", "mixed_versions": "False"} for n in (1, 2, 3)]
    rows.append({"run": "run-old", "harness_commits": "0123456789ab", "mixed_versions": "False"})

    lines, passed = _rc().status(bench, names, rows, ["alpha"], floor=0.9, per_family=3,
                                 tag={"tag": "rc-1", "sha": "abc123def4567890"})

    assert passed is True
    assert lines[-1] == "RC PASS"
    assert any("1 RC run(s) on another commit" in line for line in lines)


# ----------------------------------------------------------------------------------------------------------- suite marks

@pytest.mark.parametrize(("log", "again", "ui_failed", "green"), [
    ("..\n120 passed in 60.0s\n", "", False, True),
    ("FAILED tests/test_x.py::test_y - boom\n1 failed, 119 passed in 60s\n", "1 passed in 2.0s\n", False, True),
    ("FAILED tests/test_x.py::test_y - boom\n1 failed, 119 passed in 60s\n", "FAILED tests/test_x.py::test_y\n1 failed in 2s\n", False, False),
    ("tests/test_x.py ....\nTerminated\n", "", False, False),
    ("120 passed in 60.0s\n", "", True, False),
], ids=["green", "flaky-passed-alone", "failed-alone-too", "cut-off", "ui-types-failed"])
def test_the_suite_is_green_only_when_every_failure_passed_alone(log, again, ui_failed, green):
    assert _rc().suite_green(log, again, ui_failed) is green


@pytest.mark.parametrize(("log", "green"), [
    ("FAILED tests/test_known.py::test_k - x\n1 failed, 10 passed in 3s\n", True),
    ("FAILED tests/test_new.py::test_n - x\n1 failed, 10 passed in 3s\n", False),
    ("tests ....\n", False),
], ids=["known-failure", "new-failure", "cut-off"])
def test_the_production_suite_is_green_only_with_no_failure_past_its_baseline(log, green):
    assert _rc().production_green(log, ["# baseline", "tests/test_known.py::test_k"]) is green


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def git_identity(monkeypatch):
    for key, value in {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
                       "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_CONFIG_GLOBAL": os.devnull,
                       "GIT_CONFIG_NOSYSTEM": "1"}.items():
        monkeypatch.setenv(key, value)


def test_a_green_suite_on_a_committed_tree_is_recorded_for_its_commit(tmp_path, git_identity):
    script = _a_loop_tree(tmp_path)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_one.py").write_text("def test_one():\n    assert True\n")
    (tmp_path / ".gitignore").write_text("data/\n.venv/\nfakebin/\n")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "base")

    done = _loop(script, "suite", timeout=300)

    marks = json.loads((tmp_path / "data" / "loop" / "suite-marks.json").read_text())
    assert marks["suite"]["sha"] == _git(tmp_path, "rev-parse", "HEAD"), done.stdout + done.stderr
    assert marks["suite"]["green"] is True
    assert marks["suite"]["tree"] == "clean"


# ----------------------------------------------------------------------------------------------------------------- tag

def _a_pushed_repo(tmp_path: Path) -> tuple[Path, Path]:
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    repo = tmp_path / "work"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "work")
    (repo / "fix-log.md").write_text("| id | measured |\n|---|---|\n| LF.12 | a |\n| LF.30 | b |\n| LF.29 | c |\n")
    (repo / "app.txt").write_text("one\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "one")
    _git(repo, "remote", "add", "origin", str(remote))
    _git(repo, "push", "-q", "-u", "origin", "work")
    state = tmp_path / "state"
    state.mkdir()
    return repo, state


def _green_marks(state: Path, sha: str, **override) -> None:
    marks = {kind: {"sha": sha, "green": True, "tree": "clean", "at": "x"} for kind in ("suite", "suite-production")}
    for kind, change in override.items():
        marks[kind.replace("_", "-")].update(change)
    (state / "suite-marks.json").write_text(json.dumps(marks))


def test_a_clean_pushed_green_ready_head_is_tagged_and_recorded(tmp_path, git_identity):
    repo, state = _a_pushed_repo(tmp_path)
    head = _git(repo, "rev-parse", "HEAD")
    _green_marks(state, head)
    rc = _rc()
    assert rc.tag_refusals(repo, "1", state, "ALL READY", remote="origin") == []

    record = rc.cut(repo, "1", state, repo / "fix-log.md", now=0)

    assert _git(repo, "cat-file", "-t", "rc-1") == "tag"  # annotated
    assert _git(repo, "rev-parse", "rc-1^{commit}") == head
    written = json.loads((state / "rc.json").read_text())
    assert written == record
    assert written["tag"] == "rc-1" and written["sha"] == head and written["fixes"] == "LF.30"
    assert written["time"] == "1970-01-01 09:00 JST"


def _refusals_after(tmp_path: Path, change) -> list[str]:
    repo, state = _a_pushed_repo(tmp_path)
    _green_marks(state, _git(repo, "rev-parse", "HEAD"))
    ready = change(repo, state) or "ALL READY"
    return _rc().tag_refusals(repo, "1", state, ready, remote="origin", allow=["owner-local.txt"])


def _dirty(repo, state):
    (repo / "app.txt").write_text("changed\n")


def _unpushed(repo, state):
    (repo / "app.txt").write_text("two\n")
    _git(repo, "commit", "-qam", "two")
    _green_marks(state, _git(repo, "rev-parse", "HEAD"))


def _suite_on_another_commit(repo, state):
    _green_marks(state, _git(repo, "rev-parse", "HEAD"), suite={"sha": "0" * 40})


def _production_red(repo, state):
    _green_marks(state, _git(repo, "rev-parse", "HEAD"), suite_production={"green": False})


def _suite_on_a_dirty_tree(repo, state):
    _green_marks(state, _git(repo, "rev-parse", "HEAD"), suite={"tree": "dirty"})


def _not_ready(repo, state):
    return "NOT ALL READY"


def _tagged_already(repo, state):
    _git(repo, "tag", "-a", "rc-1", "-m", "earlier")


@pytest.mark.parametrize(("change", "said"), [
    (_dirty, "uncommitted changes: app.txt"),
    (_unpushed, "not pushed to origin/work"),
    (_suite_on_another_commit, "`loop.sh suite` last ran on 000000000000"),
    (_production_red, "`loop.sh suite-production` was not green"),
    (_suite_on_a_dirty_tree, "`loop.sh suite` ran on a tree that was dirty"),
    (_not_ready, "did not say ALL READY"),
    (_tagged_already, "rc-1 exists already"),
], ids=["dirty", "unpushed", "suite-elsewhere", "production-red", "suite-dirty", "not-ready", "tag-exists"])
def test_a_tag_is_refused_with_its_reason(tmp_path, git_identity, change, said):
    refusals = _refusals_after(tmp_path, change)

    assert len(refusals) == 1, refusals
    assert said in refusals[0]


def test_a_change_the_owner_keeps_uncommitted_does_not_refuse_the_tag(tmp_path, git_identity):
    def owner_edit(repo, state):
        (repo / "owner-local.txt").write_text("a\n")
        _git(repo, "add", "owner-local.txt")
        _git(repo, "commit", "-qm", "owner file")
        _git(repo, "push", "-q")
        _green_marks(state, _git(repo, "rev-parse", "HEAD"))
        (repo / "owner-local.txt").write_text("b\n")

    assert _refusals_after(tmp_path, owner_edit) == []


# -------------------------------------------------------------------------------------------------------------- canary

class _Runs:
    """The run service as the canary sees it: each start makes the next run, each run walks through its statuses."""

    def __init__(self, live: int = 0, statuses: dict[str, list[str]] | None = None, scores: dict | None = None):
        self.live, self.statuses, self.scores, self.started = live, statuses or {}, scores or {}, []

    def start(self, family: str) -> str:
        self.started.append(family)
        return f"run-{family}"

    def status(self, run: str) -> str:
        walk = self.statuses.get(run.removeprefix("run-"), ["completed"])
        return walk.pop(0) if len(walk) > 1 else walk[0]

    def score(self, run: str, family: str) -> dict | None:
        return self.scores.get(family, _scored(family, 8, 8))


def _canary(runs: _Runs, families=("textkit-lib", "wordstats-cli", "notes-api"), **kw) -> tuple[int, list[str]]:
    said: list[str] = []
    code = _rc().canary(families, live_count=lambda: runs.live, start=runs.start, status=runs.status,
                        score=runs.score, sleep=lambda _s: None, say=said.append, **kw)
    return code, said


def test_the_canary_never_starts_beside_a_live_run():
    runs = _Runs(live=1)

    code, said = _canary(runs)

    assert code == 2
    assert runs.started == []


def test_the_canary_passes_when_every_family_delivers_every_hidden_test():
    runs = _Runs(statuses={"textkit-lib": ["running", "running", "completed"]})

    code, said = _canary(runs)

    assert code == 0
    assert runs.started == ["textkit-lib", "wordstats-cli", "notes-api"]
    assert said[-1] == "CANARY PASS"
    assert sum(line.startswith("canary ") and ": PASS" in line for line in said) == 3


def test_the_canary_fails_a_family_whose_run_failed_or_lost_a_hidden_test():
    runs = _Runs(statuses={"wordstats-cli": ["running", "failed", "failed"]},
                 scores={"notes-api": _scored("notes-api", 7, 9, verdict="delivered")})

    code, said = _canary(runs)

    assert code == 1
    verdict = said[-1]
    assert verdict.startswith("CANARY FAIL:")
    assert "wordstats-cli (ended failed)" in verdict
    assert "notes-api" in verdict and "below 0.9" in verdict
    assert "textkit-lib" not in verdict


def test_a_run_resumed_after_a_deploy_is_waited_for_not_failed():
    runs = _Runs(statuses={"textkit-lib": ["running", "failed", "running", "completed"]})

    code, said = _canary(runs, families=("textkit-lib",))

    assert code == 0, said


def test_the_canary_stops_at_a_run_that_outlasts_its_time_and_starts_no_other():
    runs = _Runs(statuses={"textkit-lib": ["running"]})

    code, said = _canary(runs, most_minutes=5, poll_seconds=60)

    assert code == 1
    assert runs.started == ["textkit-lib"]
    assert "textkit-lib (not finished)" in said[-1]
