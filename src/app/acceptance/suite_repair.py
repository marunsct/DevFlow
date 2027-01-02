"""The one record of a locked suite's repair: what was sent, each version measured, and the best of them.

Suite-repair design review 2026-11-20: four fixes in one day (a rewrite read as "not changed", a put-back that lost the
harness's own better rewrite, and two more) shared one cause - each check read its own store (`repair_bodies`,
`before_repair`, `repair_best`, a folder of the best files) while another writer changed what that store described.
This module alone writes `.harness/suite-repair.json`, and the suite's repair checks (`app.acceptance.suite`) read it:

- `opened`: when, and the lock version the repair began from;
- `sent`: each test sent for repair with its code as the repair began (a sibling added later with its own);
- `sent_on`: what sent each test, when its sender said - the harness's own checks (`ON_THE_CHECKS`), which can be run
  again, or a judgement (`ON_A_JUDGEMENT`: a dispute's ruling, a reviewer's finding), which cannot;
- `shown`: the tests a dispute sent that the harness itself showed cannot pass as written (a settling check's finding, a
  measured isolation fault); with those sent on the checks, the only tests a repair may take a check out of (LF.2010);
- `versions`: version 0 is the lock as measured before the repair; each later one is a measured version of the suite
  - who left it (`writers`, or `put back` by the harness), its digest, the tests run (a skipped test did not run),
  passed and failed, whether the product started, the failing names, and the sent tests it had changed;
- `best`: the index of the last version that lost nothing against the one before it (`no_worse_than`). Its files are kept under
  `.harness/suite-repair/vN/`; version 0's are the lock's snapshot. A version measured while the product did not start
  is never the best: it measured nothing about the tests.

Every lock removes the record. The suite's names under repair stay in its own state (`repairing`), read by many
writing-time guards; the once-per-lock send-backs at the review's limit stay there too, since a first writing has them
with no repair open. Neither is a measured version, so neither can disagree with this record.
"""
from __future__ import annotations

import hashlib
import json
import logging
import shutil
import time
from pathlib import Path
from typing import Any

from app.stacks import contract

logger = logging.getLogger(__name__)

FILE = f"{contract.HARNESS_DIR}/suite-repair.json"
VERSIONS_DIR = f"{contract.HARNESS_DIR}/suite-repair"
#: Who left a measured version.
BY_THE_WRITERS = "writers"
BY_A_PUT_BACK = "put back"
#: What sent a test for repair: a finding of the harness's own checks, or a judgement (a dispute, a reviewer).
ON_THE_CHECKS = "the harness's checks"
ON_A_JUDGEMENT = "a judgement"
#: The stores this record replaced, read once from a workspace a repair was open in when the harness changed.
_EARLIER_KEYS = ("repair_bodies", "before_repair", "repair_best")
_EARLIER_BEST_DIR = f"{contract.HARNESS_DIR}/acceptance-repair-best"


def read(repo_root: str | Path) -> dict[str, Any]:
    """The open repair's record; {} when no repair is open. Never raises."""
    try:
        record = json.loads((Path(repo_root) / FILE).read_text(encoding="utf-8"))
        return record if isinstance(record, dict) else {}
    except (OSError, ValueError):
        return _from_the_earlier_stores(repo_root)


def _write(repo_root: str | Path, record: dict[str, Any]) -> None:
    path = Path(repo_root) / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2), encoding="utf-8")


def _from_the_earlier_stores(repo_root: str | Path) -> dict[str, Any]:
    """A repair opened before this record existed, as a record; {} when there was none."""
    from app.acceptance import suite

    state = suite._state(repo_root)
    if "lock" in state or not any(key in state for key in _EARLIER_KEYS):
        return {}
    before = state.get("before_repair") or {}
    record: dict[str, Any] = {
        "opened": {"lock_version": state.get("lock_version")},
        "sent": {str(name): str(body) for name, body in (state.get("repair_bodies") or {}).items()},
        "versions": [{"by": "lock", **({"tests": int(before.get("tests") or 0), "passed": int(before.get("passed") or 0)}
                                       if before else {})}],
        "best": 0,
    }
    best = state.get("repair_best") or {}
    earlier = Path(repo_root) / _EARLIER_BEST_DIR
    if best and earlier.is_dir():
        target = Path(repo_root) / VERSIONS_DIR / "v1"
        shutil.rmtree(target, ignore_errors=True)
        shutil.copytree(earlier, target)
        record["versions"].append({"by": BY_THE_WRITERS, "tests": int(best.get("tests") or 0),
                                   "passed": int(best.get("passed") or 0), "changed": list(best.get("changed") or []),
                                   "files": f"{VERSIONS_DIR}/v1"})
        record["best"] = 1
    return record


def opened(repo_root: str | Path, tests: list[str], bodies: dict[str, str], *, on: str | None = None) -> None:
    """Open the record, when no repair is open, with version 0 as the lock last measured; and add each of `tests` to
    what was sent with its code in `bodies`, a test already sent keeping the code it had when first sent.

    `on` is what sent them (`ON_THE_CHECKS`, `ON_A_JUDGEMENT`), when the caller knows: a test first sent on the checks
    and then by a judgement is held to the judgement's rule (`suite.tests_left_unrepaired`)."""
    from app.acceptance import repair_outcome, suite

    record = read(repo_root)
    if not record:
        last = suite.last_result(repo_root)
        lock = {"by": "lock"}
        if last.get("ran"):
            tests_run, passed = suite._run_and_passed(int(last.get("passed") or 0), int(last.get("failed") or 0))
            lock.update(tests=tests_run, passed=passed, outcomes=repair_outcome.of_the_saved(last))
        record = {"opened": {"at": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
                             "lock_version": suite._state(repo_root).get("lock_version")},
                  "sent": {}, "versions": [lock], "best": 0}
    sent = record.setdefault("sent", {})
    sent_on = record.setdefault("sent_on", {})
    for name in map(str, tests):
        if name in bodies and name not in sent:
            sent[name] = bodies[name]
            if on:
                sent_on[name] = on
        elif name in sent and on == ON_A_JUDGEMENT:
            sent_on[name] = on
    _write(repo_root, record)


def sent(repo_root: str | Path) -> dict[str, str]:
    """Each test sent for repair, with its code as the repair began; {} when no repair is open."""
    return dict(read(repo_root).get("sent") or {})


def sent_on_the_checks(repo_root: str | Path) -> set[str]:
    """The tests sent for repair on a finding of the harness's own checks alone; empty when no repair is open."""
    return {str(name) for name, on in (read(repo_root).get("sent_on") or {}).items() if on == ON_THE_CHECKS}


def shown(repo_root: str | Path, tests: list[str]) -> None:
    """Mark `tests`, already sent, as ones the harness itself showed cannot pass as written: a finding of a check that
    settles a dispute, or a measured isolation fault - though the dispute sent them (LF.2010). Never raises."""
    try:
        record = read(repo_root)
        if not record or not tests:
            return
        record["shown"] = sorted({*map(str, record.get("shown") or []), *map(str, tests)})
        _write(repo_root, record)
    except Exception as error:  # noqa: BLE001 - unmarked, the test keeps every check it had
        logger.debug("The tests the harness showed could not be marked: %s", error)


def marked(repo_root: str | Path, key: str) -> None:
    """Keep `key` as done for this repair; gone with the record at the lock. Nothing when no repair is open."""
    record = read(repo_root)
    if record:
        record[key] = True
        _write(repo_root, record)


def shown_by_the_harness(repo_root: str | Path) -> set[str]:
    """The tests under repair whose fault the harness itself showed - sent on its checks alone, or marked `shown` - and
    so may lose a check the repair finds cannot hold; every other test keeps each check it was locked with (LF.2010)."""
    return sent_on_the_checks(repo_root) | {str(name) for name in read(repo_root).get("shown") or []}


def before(repo_root: str | Path) -> dict[str, Any]:
    """What the suite measured before the repair ({"tests", "passed", "outcomes"}); {} when that was never measured."""
    versions = read(repo_root).get("versions") or [{}]
    kept = ("tests", "passed", "outcomes")
    return {key: versions[0][key] for key in kept if key in versions[0]} if "tests" in versions[0] else {}


def ruled_wrong(repo_root: str | Path) -> set[str]:
    """The tests a judgement sent for repair - a dispute's ruling, a reviewer's finding; empty when no repair is open."""
    return {str(name) for name, on in (read(repo_root).get("sent_on") or {}).items() if on == ON_A_JUDGEMENT}


def no_worse_than(repo_root: str | Path, result: Any, than: dict[str, Any]) -> bool:
    """Whether the suite as `result` measured it lost nothing against `than`, an earlier version of this repair: no
    fewer tests run and passing, or - read test by test - nothing lost (`repair_outcome.loses_nothing`, LF.2468)."""
    from app.acceptance import repair_outcome, suite

    tests, passed = suite._counted(result)
    if tests >= int(than.get("tests") or 0) and passed >= int(than.get("passed") or 0):
        return True
    return repair_outcome.loses_nothing(
        than.get("outcomes") or {}, _outcomes_of(result), suite._state(repo_root).get("repairing") or [],
        sorted(ruled_wrong(repo_root)))


def _outcomes_of(result: Any) -> dict[str, str]:
    from app.acceptance import repair_outcome

    return repair_outcome.outcomes({"name": test.name, "outcome": test.outcome} for test in result.report.tests)


def best(repo_root: str | Path) -> dict[str, Any]:
    """The repair's best measured version other than the lock ({"tests", "passed", "changed", "files"}); {} when the
    lock is still the best, or its files are gone."""
    record = read(repo_root)
    index = int(record.get("best") or 0)
    versions = record.get("versions") or []
    if not index or index >= len(versions):
        return {}
    version = versions[index]
    if not version.get("files") or not (Path(repo_root) / version["files"]).is_dir():
        return {}
    return version


def did_not_start(result: Any) -> bool:
    """Whether a measurement says the product never came up: its problem, or every failure, says so."""
    from app.acceptance import suite

    if str(getattr(result, "problem", "") or "").startswith(suite.PRODUCT_DID_NOT_START):
        return True
    failed = [test for test in result.report.tests if test.outcome == "failed"]
    return bool(failed) and len(failed) >= result.report.passed and all(
        suite.failed_because_the_product_did_not_start(test.message) for test in failed)


def measured(repo_root: str | Path, result: Any, *, by: str = BY_THE_WRITERS) -> bool:
    """Record the suite as it stands, as `result` measured it, as the repair's next version; keep it as the best when
    it lost nothing against the best so far (version 0, the lock, to begin with; `no_worse_than`), the product
    started, and it is not the lock itself. Whether it became the best. No model call. Never raises.

    A version that passes more by losing tests it was not sent for is never the best: a loss of tests is not a gain.
    """
    from app.acceptance import suite

    try:
        record = read(repo_root)
        if not record or not result.ran:
            return False
        root = Path(repo_root)
        now = {path.relative_to(root).as_posix(): path.read_text(encoding="utf-8", errors="replace")
               for path in suite.suite_files(repo_root)}
        bodies = suite._test_bodies(repo_root)
        tests, passed = suite._counted(result)
        started = not did_not_start(result)
        version: dict[str, Any] = {
            "by": by,
            "at": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
            "digest": hashlib.sha1(json.dumps(now, sort_keys=True).encode("utf-8")).hexdigest()[:16],
            "tests": tests, "passed": passed, "failed": result.report.failed, "started": started,
            "outcomes": _outcomes_of(result),
            "failing": [str(test.name) for test in result.report.tests if test.outcome == "failed"][:200],
            # The tests sent for repair this version changed: a test a kept version has rewritten is a changed one.
            "changed": sorted(name for name, body in (record.get("sent") or {}).items()
                              if name in bodies and bodies[name].strip() != str(body).strip()),
        }
        versions = record.setdefault("versions", [{"by": "lock"}])
        versions.append(version)
        bar = versions[int(record.get("best") or 0)]
        better = bool("tests" in versions[0] and started and now
                      and now != suite._the_files_of(root / suite.SNAPSHOT_DIR) and no_worse_than(repo_root, result, bar))
        if better:
            number = len(versions) - 1
            kept = root / VERSIONS_DIR / f"v{number}"
            shutil.rmtree(kept, ignore_errors=True)
            for path in suite.suite_files(repo_root):
                target = kept / path.relative_to(root)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)
            version["files"] = f"{VERSIONS_DIR}/v{number}"
            earlier = versions[int(record.get("best") or 0)].get("files")
            if earlier:
                shutil.rmtree(root / earlier, ignore_errors=True)
            record["best"] = number
        _write(repo_root, record)
        return better
    except Exception as error:  # noqa: BLE001 - without it, the best kept so far is what comes back
        logger.debug("The repair's version could not be recorded: %s", error)
        return False


def closed(repo_root: str | Path) -> None:
    """At every lock: the repair's record and its kept versions are gone, and so are the stores it replaced."""
    root = Path(repo_root)
    (root / FILE).unlink(missing_ok=True)
    shutil.rmtree(root / VERSIONS_DIR, ignore_errors=True)
    shutil.rmtree(root / _EARLIER_BEST_DIR, ignore_errors=True)


__all__ = ["BY_A_PUT_BACK", "BY_THE_WRITERS", "FILE", "ON_A_JUDGEMENT", "ON_THE_CHECKS", "VERSIONS_DIR", "before", "best",
           "closed", "did_not_start", "marked", "measured", "no_worse_than", "opened", "read",
           "ruled_wrong", "sent", "sent_on_the_checks", "shown",
           "shown_by_the_harness"]
