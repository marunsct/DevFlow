"""After the release probes the locked suite with deliberate changes, the suite's report describes the product as delivered.

Measured on a library run: the probe at release ran the locked suite once per deliberate change, each run rewrote
the runner's JUnit report, and the project was handed over with a report of 10 failures of 66 from the last change
tried. Run on the delivered code, all 66 passed. The report a person opens must be the product's own.
"""
from __future__ import annotations

from types import SimpleNamespace

from app.acceptance import mutation, suite
from app.stacks import contract

REPORT = "test-results/acceptance.xml"


def _project(tmp_path, monkeypatch):
    (tmp_path / "svc" / "src").mkdir(parents=True)
    source = tmp_path / "svc" / "src" / "rules.js"
    source.write_text(
        "export function adult(age) { return age >= 18; }\nexport function pages(n) { return n + 1; }\n",
        encoding="utf-8",
    )
    pack = SimpleNamespace(kind="http_api", kept_files=(), acceptance_test=["runner"], acceptance_report=REPORT)
    monkeypatch.setattr(contract, "the_pack", lambda root: (pack, {"project": "svc"}))
    monkeypatch.setattr(suite, "is_locked", lambda root: True)
    return source


def _a_runner_that_writes_its_report(tmp_path, source):
    """A suite runner as a real one behaves: it writes its report on every run."""
    report = tmp_path / "svc" / REPORT

    def run():
        text = source.read_text(encoding="utf-8")
        outcomes = {"adult at 18": ">= 18" in text, "pages count on": "n + 1" in text}
        report.parent.mkdir(parents=True, exist_ok=True)
        failed = sum(not held for held in outcomes.values())
        report.write_text(f'<testsuite tests="2" failures="{failed}"/>', encoding="utf-8")
        tests = [SimpleNamespace(name=name, outcome="passed" if held else "failed") for name, held in outcomes.items()]
        return SimpleNamespace(report=SimpleNamespace(tests=tests))

    return run, report


def test_the_report_left_after_the_probe_is_the_delivered_product_s(tmp_path, monkeypatch):
    source = _project(tmp_path, monkeypatch)
    run, report = _a_runner_that_writes_its_report(tmp_path, source)

    mutation.what_the_suite_does_not_notice(tmp_path, run=run)

    assert report.read_text(encoding="utf-8") == '<testsuite tests="2" failures="0"/>'
