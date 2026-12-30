"""A shipped advisory that a bump within the same major line fixes is a defect for a fixer before release.

Measured on four Java service runs (every hidden test passed in each): the pack's pin shipped a release of the embedded
server with a critical advisory fixed one patch later. The release named it ("A dependency that ships has a known
advisory ... bump to it") and blocked, so each run was "not deliverable" for it alone; the security review had named it
twice in one run and no fixer was ever given it, and three of the runs reached release through an escalation with no
security review at all. The network is the edge: OSV is stood in for at the lookups' fetch.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest

from app.agents.specialists import SpecialistOutput
from app.graph import probed_before_acceptance, workflow
from app.stacks import stack_facts, toolchain_fit
from app.tools import lookups, public_data
from app.tools import package_registry as pr
from app.tools import release_fit

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: (package, release) -> (advisory id, severity, fixed release).
ADVISORIES = {
    ("quickserve", "5.5.1"): ("GHSA-q1", "CRITICAL", "5.5.4"),  # fixed one patch later: a bump
    ("bigframe", "1.2.0"): ("GHSA-b1", "HIGH", "2.0.0"),  # fixed only in a new major line: an upgrade to weigh
    ("lintkit", "2.0.0"): ("GHSA-l1", "CRITICAL", "2.0.1"),  # development only: does not ship
}


class Osv:
    """OSV as the lookups' fetch sees it."""

    def __call__(self, url, headers, body=None):
        if url.endswith("/v1/querybatch"):
            queries = json.loads(body)["queries"]
            return 200, json.dumps({"results": [
                {"vulns": [{"id": ADVISORIES[key][0]}] if (key := (q["package"]["name"], q["version"])) in ADVISORIES
                 else []} for q in queries]}), {}
        if "/v1/vulns/" in url:
            wanted = url.rsplit("/", 1)[-1]
            for (name, _), (advisory, severity, fixed) in ADVISORIES.items():
                if advisory == wanted:
                    return 200, json.dumps({
                        "id": advisory, "summary": "Request smuggling", "database_specific": {"severity": severity},
                        "affected": [{"package": {"name": name, "ecosystem": "npm"}, "ranges": [
                            {"type": "SEMVER", "events": [{"introduced": "0"}, {"fixed": fixed}]}]}]}), {}
            return 404, "", {}
        return 404, "", {}


@pytest.fixture
def facts(monkeypatch, tmp_path):
    monkeypatch.setenv("STACK_FACTS", "on")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(pr, "_RUNTIMES", {e: "not installed" for e in pr._ECOSYSTEMS} | {"npm": "v24.11.1"})  # noqa: SLF001
    monkeypatch.setattr(pr, "_fetch", lambda url, *a, **k: (404, b""))
    for cache in (pr._CACHE, release_fit._CACHE, release_fit._NEEDS):  # noqa: SLF001
        cache.clear()
    public_data.forget()
    monkeypatch.setattr(lookups, "_get", Osv())
    yield
    public_data.forget()


def _installed(root, quickserve="5.5.1"):
    """The project's install as it resolved: three packages, each with an advisory of its own kind."""
    app = root / "app"
    app.mkdir(parents=True, exist_ok=True)
    (app / "package.json").write_text(json.dumps({"dependencies": {"quickserve": "^5.0.0", "bigframe": "^1.0.0"},
                                                  "devDependencies": {"lintkit": "^2.0.0"}}))
    (app / "package-lock.json").write_text(json.dumps({"lockfileVersion": 3, "packages": {
        "": {"dependencies": {"quickserve": "^5.0.0", "bigframe": "^1.0.0"}, "devDependencies": {"lintkit": "^2.0.0"}},
        "node_modules/quickserve": {"version": quickserve},
        "node_modules/bigframe": {"version": "1.2.0"},
        "node_modules/lintkit": {"version": "2.0.0", "dev": True},
    }}))
    toolchain_fit.after_resolving(root, app)


def _state(root):
    return {"repository": SimpleNamespace(root_path=str(root))}


MILESTONE = SimpleNamespace(delegated_tasks=[SimpleNamespace(specialist_role="backend")], milestone_scope=[])


def test_a_round_raises_the_same_major_bump_for_a_fixer(tmp_path, facts):
    _installed(tmp_path)

    [defect] = probed_before_acceptance.what_the_probes_find(_state(tmp_path), MILESTONE)

    assert "`quickserve` 5.5.1" in defect.description and "fixed in 5.5.4" in defect.description
    assert "bigframe" not in defect.description and "lintkit" not in defect.description
    assert defect.owner == "backend"


def test_the_fixer_is_told_how_to_make_the_bump_for_a_package_another_dependency_brings(tmp_path, facts):
    _installed(tmp_path)

    [defect] = probed_before_acceptance.what_the_probes_find(_state(tmp_path), MILESTONE)

    said = " ".join([defect.description, defect.expected_behavior, defect.actual_behavior, defect.reproduction_steps])
    assert "set its version there" in said and "overriding a version a dependency brings" in said
    assert "install again" in said and "5.5.4 or a later release of the same major line" in said
    assert not BANNED.search(said)


def test_the_bump_is_settled_once_the_install_resolves_the_fixed_release(tmp_path, facts):
    _installed(tmp_path)
    [defect] = probed_before_acceptance.what_the_probes_find(_state(tmp_path), MILESTONE)
    _installed(tmp_path, quickserve="5.5.4")

    assert workflow._the_defect_s_tests_pass(tmp_path, defect) is True
    assert probed_before_acceptance.what_the_probes_find(_state(tmp_path), MILESTONE) == []


def test_a_bump_still_needed_is_not_settled(tmp_path, facts):
    _installed(tmp_path)
    [defect] = probed_before_acceptance.what_the_probes_find(_state(tmp_path), MILESTONE)

    assert workflow._the_defect_s_tests_pass(tmp_path, defect) is False


def test_with_the_facts_off_nothing_is_raised(tmp_path, facts, monkeypatch):
    _installed(tmp_path)
    monkeypatch.setenv("STACK_FACTS", "off")

    assert probed_before_acceptance.what_the_probes_find(_state(tmp_path), MILESTONE) == []


def test_a_round_that_already_holds_the_bump_does_not_raise_it_twice(tmp_path, facts):
    _installed(tmp_path)
    [defect] = probed_before_acceptance.what_the_probes_find(_state(tmp_path), MILESTONE)
    held = SpecialistOutput(changed_files=[], defects=[defect], decisions=[])

    again = workflow._with_a_shipped_advisory_bump_defect(_state(tmp_path), held, MILESTONE)

    assert again.defects == [defect]
