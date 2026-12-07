"""The release runs the suite again when its own clean-ups changed the product after the last run (HR2.G.9).

Command lines, throwaways, untouched templates and the run's own data are cleared after the release's suite run, so
what shipped was never measured as it shipped.

It never removes a module Python runs by itself, and undoes a removal that broke the product: measured on one run, the
release removed an untouched `__main__.py` as a template "nothing loads"; `python -m` then failed 19 of 19 locked
tests, and a product that had passed them all shipped failing every hidden test.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

from app import completion_verdict
from app.graph import delivery
from app.stacks import scaffold


def _suite(monkeypatch, *, changed: bool, failed: list[str], ran: bool = True):
    runs = []
    monkeypatch.setattr("app.acceptance.suite.is_locked", lambda root: True)
    monkeypatch.setattr("app.acceptance.suite.last_result", lambda root: {"fingerprint": "abc", "criteria": {
        "AC-2": {"tests": [{"name": n, "outcome": "passed"} for n in failed]},
        "AC-9": {"tests": [{"name": "[AC-9] failing all along", "outcome": "failed"}]}}})
    monkeypatch.setattr("app.acceptance.unstable.unchanged_since_the_suite_measured", lambda root: not changed)
    tests = [SimpleNamespace(name=n, outcome="failed") for n in failed] + [SimpleNamespace(name="ok", outcome="passed")]

    def run(root):
        runs.append(root)
        return SimpleNamespace(ran=ran, report=SimpleNamespace(tests=tests), problem="no report")

    monkeypatch.setattr("app.acceptance.suite.run", run)
    return runs


def test_a_changed_product_is_measured_again_and_a_failure_is_a_gap_that_blocks(monkeypatch, tmp_path) -> None:
    runs = _suite(monkeypatch, changed=True, failed=["[AC-2] lists every note"])
    gaps = delivery._measured_again_if_it_changed(tmp_path)
    assert runs == [tmp_path]
    assert gaps and gaps[0].startswith(delivery.CHANGED_AT_RELEASE) and "[AC-2] lists every note" in gaps[0]
    assert completion_verdict.is_blocking(gaps[0])


def test_an_unchanged_product_is_not_run_again(monkeypatch, tmp_path) -> None:
    runs = _suite(monkeypatch, changed=False, failed=[])
    assert delivery._measured_again_if_it_changed(tmp_path) == [] and runs == []


def test_a_changed_product_that_still_passes_ships_without_a_gap(monkeypatch, tmp_path) -> None:
    _suite(monkeypatch, changed=True, failed=[])
    assert delivery._measured_again_if_it_changed(tmp_path) == []


def test_a_test_that_was_failing_before_the_clean_ups_is_not_blamed_on_them(monkeypatch, tmp_path) -> None:
    """The first time this fired, the four tests it named were the deferred criteria's, failing all along."""
    monkeypatch.setattr("app.acceptance.suite.is_locked", lambda root: True)
    monkeypatch.setattr("app.acceptance.suite.last_result", lambda root: {"fingerprint": "abc", "criteria": {
        "AC-9": {"tests": [{"name": "[AC-9] failing all along", "outcome": "failed"}]}}})
    monkeypatch.setattr("app.acceptance.unstable.unchanged_since_the_suite_measured", lambda root: False)
    monkeypatch.setattr("app.acceptance.suite.run", lambda root: SimpleNamespace(
        ran=True, report=SimpleNamespace(tests=[SimpleNamespace(name="[AC-9] failing all along", outcome="failed")])))
    assert delivery._measured_again_if_it_changed(tmp_path) == []


def test_main_and_init_are_loaded_by_python_itself():
    assert scaffold._the_ways_a_file_is_named("wordstats/__main__.py") == []
    assert scaffold._the_ways_a_file_is_named("wordstats/__init__.py") == []
    assert scaffold._the_ways_a_file_is_named("wordstats/cli.py")


def test_a_removal_that_broke_the_suite_is_put_back_and_measured_again(tmp_path, monkeypatch):
    """Through the release, on a scaffolded product whose untouched template the product does need; the suite run (the
    product's own runner) is stood in for and fails while that file is missing."""
    from app.acceptance import junit, suite
    from app.acceptance.criteria import number
    from app.stacks import contract, pack_named

    pack = pack_named("rust-cli")
    for relative, content in pack.render("notes", "Notes").items():
        (tmp_path / "notes" / relative).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "notes" / relative).write_text(content)
    contract.write(tmp_path, pack, "notes", "Notes")
    (tmp_path / ".project-directory").write_text("notes\n")
    removable = scaffold.remove_untouched_templates_nothing_loads(tmp_path)
    assert removable, "the scaffold has a template nothing names"
    scaffold.put_back_templates(tmp_path, removable)
    suite.save_criteria(tmp_path, number("# Brief\n## Features\n- Add a note\n"))
    spec = tmp_path / "notes" / str(contract.read(tmp_path).get("acceptance_dir") or "acceptance") / "notes.spec.js"
    spec.parent.mkdir(parents=True, exist_ok=True)
    spec.write_text("test('[AC-1] adds', async () => {});\n")
    suite.lock(tmp_path)
    (tmp_path / suite.RESULT_FILE).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / suite.RESULT_FILE).write_text(json.dumps({"ran": True, "fingerprint": "another product", "criteria": {
        "AC-1": {"status": "passed", "tests": [{"name": "[AC-1] adds", "outcome": "passed"}]}}}))

    def run(repo, *args, **kwargs):
        whole = all((tmp_path / path).exists() for path in removable)
        return suite.AcceptanceResult(ran=True, command="npm test", report=junit.Report(found=True, tests=[
            junit.TestResult(name="[AC-1] adds", outcome="passed" if whole else "failed", message="")]))

    monkeypatch.setattr(suite, "run", run)
    monkeypatch.setattr("app.graph.workflow._stop_if_cancelled", lambda run_id: None)

    update = delivery.release({"repository": SimpleNamespace(root_path=str(tmp_path)),
                               "product_intake": SimpleNamespace(product_name="Notes")},
                              {"configurable": {"thread_id": "t"}}, None)

    assert all((tmp_path / path).exists() for path in removable), "put back"
    assert not any(delivery.CHANGED_AT_RELEASE in str(gap) for gap in update.get("completion_gaps") or [])
