"""The failing direction of the pack contract, checked on outputs captured from real runs (`scripts/loop/pack_conformance.py`).

Root-cause review 2026-12-12, item T4: `verify_packs.py` proves that a pack's tests pass; nothing proved that the harness
reads a failing test or a compile error right, which is where false alarms come from. Each case below is an output
kept under `tests/` from a real run: the unit report names the failing test as failed, its file and line are read, the
counts are the runner's own, and a compile error is named by file and line while a warning is not.
"""
from __future__ import annotations

import dataclasses
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "loop" / "pack_conformance.py"
_spec = importlib.util.spec_from_file_location("pack_conformance", SCRIPT)
kit = importlib.util.module_from_spec(_spec)
sys.modules.setdefault(_spec.name, kit)  # its dataclasses look their module up there
_spec.loader.exec_module(kit)

#: Found by this kit: .NET writes a failing test's frame as `in /path/NotesApiTests.cs:line 362`, a form no harness
#: locator reads, so a C# failure is never located in a file (the unit-failure side, the first-failing step).
_DOTNET_FRAME = "gap: no harness locator reads .NET's `in <file>:line N` frame"


def _report_params():
    for case in kit.REPORTS:
        marks = [pytest.mark.xfail(strict=True, reason=_DOTNET_FRAME)] if case.runner == "dotnet" else []
        yield pytest.param(case, id=case.runner, marks=marks)


@pytest.mark.parametrize("case", list(_report_params()))
def test_a_failing_unit_report_names_the_test_where_it_failed_and_the_runner_s_counts(case):
    assert kit.check_report(kit.captured(case.source), case) == []


@pytest.mark.parametrize("case", kit.TOTALS, ids=lambda case: "+".join(case.runners))
def test_a_runner_s_printed_totals_are_read_as_it_printed_them(case):
    assert kit.check_totals(kit.captured(case.source), case) == []


@pytest.mark.parametrize("case", kit.DIAGNOSTICS, ids=lambda case: f"{case.language}-{case.at[0]}")
def test_a_compile_error_is_named_by_file_and_line_and_a_warning_is_not(case):
    assert kit.check_diagnostics(kit.captured(case.source), case) == []


def test_each_check_says_what_was_read_wrong():
    """The checks fail when the reading is wrong: a test the report does not fail, counts the runner did not say, a
    place no error is at, and a warning's place taken for an error."""
    go = next(case for case in kit.REPORTS if case.runner == "gotestsum")
    text = kit.captured(go.source)
    passing = dataclasses.replace(go, failing="TestHandleCreateNoteValidBody")
    miscounted = dataclasses.replace(go, passed=67, failed=1)
    elsewhere = dataclasses.replace(go, at=("handlers_test.go", 620))

    assert kit.check_report(text, passing) == ["gotestsum: 'TestHandleCreateNoteValidBody' read as passed, not failed"]
    assert kit.check_report(text, miscounted) == [
        "gotestsum: read 66 passed and 2 failed; the runner said 67 and 1"]
    assert "handlers_test.go:620, which no locator read" in kit.check_report(text, elsewhere)[0]

    totals = kit.TOTALS[0]
    assert kit.check_totals(kit.captured(totals.source), dataclasses.replace(totals, failed=8)) != []

    rust = next(case for case in kit.DIAGNOSTICS if case.language == "rust")
    output = kit.captured(rust.source)
    assert kit.check_diagnostics(output, dataclasses.replace(rust, at=("main.rs", 4)))[0].startswith(
        "rust: the error at main.rs:4 was not named")
    assert kit.check_diagnostics(output, dataclasses.replace(rust, not_at=(("main.rs", 3),))) == [
        "rust: a warning at main.rs:3 was named as an error"]


def test_every_pack_s_unit_runner_is_recognised():
    """A pack whose runner the kit cannot name is checked against nothing; a new pack's runner is added here."""
    from app.stacks.packs import ALL_PACKS

    assert [pack.name for pack in ALL_PACKS if not kit.runners_of(pack)] == []


@pytest.mark.parametrize("name, runners", [
    ("rust-axum-api", ("nextest",)),
    ("go-http-api", ("gotestsum",)),
    ("node-http-api", ("node-test",)),
    ("fullstack-react-fastapi", ("vitest", "pytest")),
    ("java-spring-api", ("maven",)),
    ("ruby-rails-api", ("minitest",)),
])
def test_a_pack_s_runners_are_read_from_its_unit_command_and_the_script_it_runs(name, runners):
    from app.stacks import pack_named

    assert kit.runners_of(pack_named(name)) == runners


def test_a_pack_with_no_captured_output_for_its_runner_is_listed_as_a_gap():
    pack = SimpleNamespace(name="some-pack", language="elixir", unit_test=("mix", "test"), kept_scripts={}, files={})

    found = kit.conformance(pack)

    assert found.problems == []
    assert found.gaps == [("report", "(no runner recognised)"), ("totals", "(no runner recognised)"),
                          ("diagnostics", "elixir"), ("pins", "no resolution")]


def test_a_pack_s_captured_outputs_are_checked_and_a_report_without_a_location_is_a_gap():
    from app.stacks import pack_named

    found = kit.conformance(pack_named("python-cli"))

    assert found.runners == ("pytest",) and found.problems == []
    assert ("location", "pytest") in found.gaps and ("diagnostics", "python") in found.gaps


class _Osv:
    """OSV as the harness's lookups fetch it: the embedded server's release the Java pack's pin brings has a critical
    advisory fixed one patch later; every request kept."""

    def __init__(self, status=200):
        self.status, self.asked = status, []

    def __call__(self, url, headers, body=None):
        import json

        self.asked.append(url)
        if self.status != 200:
            return self.status, "", {}
        if url.endswith("/v1/querybatch"):
            queries = json.loads(body)["queries"]
            return 200, json.dumps({"results": [
                {"vulns": [{"id": "GHSA-t1"}]} if (q["package"]["name"], q["version"]) == (
                    "org.apache.tomcat.embed:tomcat-embed-core", "11.0.27") else {} for q in queries]}), {}
        if url.endswith("/v1/vulns/GHSA-t1"):
            return 200, json.dumps({"id": "GHSA-t1", "summary": "Request smuggling",
                                    "database_specific": {"severity": "CRITICAL"},
                                    "affected": [{"package": {"name": "org.apache.tomcat.embed:tomcat-embed-core",
                                                              "ecosystem": "Maven"},
                                                  "ranges": [{"type": "ECOSYSTEM", "events": [
                                                      {"introduced": "11.0.0"}, {"fixed": "11.0.29"}]}]}]}), {}
        return 404, "", {}


@pytest.fixture
def osv_answers(monkeypatch, tmp_path):
    from app.tools import lookups, public_data

    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    public_data.forget()
    fake = _Osv()
    monkeypatch.setattr(lookups, "_get", fake)
    yield fake
    public_data.forget()


def test_a_pack_whose_pin_ships_an_advisory_fixed_in_the_same_major_line_fails_naming_the_bump(osv_answers, tmp_path):
    """Measured on four Java service runs, every hidden test passing: the pack's Spring Boot pin brought the embedded
    server at a release with a critical advisory fixed one patch later, and each was "not deliverable" for it alone.
    The resolution is such a run's, as captured on the pack's present pin: the embedded server at 11.0.27, and a release
    used only to test, which is never asked."""
    import json

    from app.stacks import pack_named

    pack = pack_named("java-spring-api")
    capture = tmp_path / kit.RESOLUTIONS / f"{pack.name}.json"
    capture.parent.mkdir(parents=True)
    capture.write_text(json.dumps({"pack": pack.name,
                                   "pins": {"org.springframework.boot:spring-boot-starter-parent": "4.1.4"},
                                   "resolved": [
        {"ecosystem": "maven", "name": "org.apache.tomcat.embed:tomcat-embed-core", "version": "11.0.27",
         "direct": False, "development": False},
        {"ecosystem": "maven", "name": "org.springframework.boot:spring-boot", "version": "4.1.4",
         "direct": True, "development": False},
        {"ecosystem": "npm", "name": "@playwright/test", "version": "1.64.0", "direct": True, "development": True}]}))

    problems, gaps = kit.check_pins(pack, root=tmp_path)

    assert gaps == []
    assert problems == ["pins: `org.apache.tomcat.embed:tomcat-embed-core` 11.0.27 (maven) ships GHSA-t1 (critical); "
                        "fixed in 11.0.29, in the same major line: bump the pack's pin to a release that brings it"]


def test_the_pack_s_present_pin_no_longer_ships_the_embedded_server_with_that_advisory(osv_answers):
    """The pack's own capture, on its present pin, holds the embedded server past the release with the advisory."""
    from app.stacks import pack_named

    assert kit.check_pins(pack_named("java-spring-api")) == ([], [])


def test_the_release_a_product_uses_only_to_test_is_not_asked(osv_answers):
    from app.stacks import pack_named

    kit.check_pins(pack_named("java-spring-api"))

    asked = " ".join(osv_answers.asked)
    assert "querybatch" in asked and "playwright" not in asked


def test_a_resolution_captured_on_other_pins_is_a_gap_not_a_verdict(osv_answers):
    from app.stacks import pack_named

    pack = pack_named("java-spring-api")
    moved = dataclasses.replace(pack, files={**pack.files, "pom.xml": pack.files["pom.xml"].replace(
        "<artifactId>spring-boot-starter-parent</artifactId>\n    <version>4.1.4</version>",
        "<artifactId>spring-boot-starter-parent</artifactId>\n    <version>4.1.9</version>")})

    assert kit.check_pins(moved) == ([], [("pins", "captured on other pins")])
    assert osv_answers.asked == []


def test_osv_not_reached_is_a_gap_never_a_pass(osv_answers):
    from app.stacks import pack_named

    osv_answers.status = 503

    assert kit.check_pins(pack_named("java-spring-api")) == ([], [("pins", "OSV not reached")])
