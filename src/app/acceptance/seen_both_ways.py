"""The locked tests the harness has seen both pass and fail on one and the same product.

Measured: a page test read a count once, straight after the change it caused. It failed on the very product that had
passed the whole suite an hour before, and passed when it ran alone. The harness recorded it as unstable, then in half
an hour undid four fixes whole and the product half of a fifth for "breaking" it.

Each whole-suite measurement is compared with the earlier ones of the same product (`unstable.fingerprint`): a test
whose outcome differs is kept here with both results (`noted`), and so is one that fails in the whole suite and passes
alone (`passes_alone`). Such a test undoes no fix (`graph/broken_tests_run_again.py`), and the criterion it fails goes
to the one who repairs tests, with both results (`reason`), not to a product fixer.

Kept for the suite as it is: a repair of its files starts the record afresh. A measurement in which many tests changed
at once says something of the place it ran in, not of the tests, and marks none.
"""
from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

logger = logging.getLogger(__name__)

FILE = ".harness/unstable-tests.json"
#: More tests than this differing between two measurements of one product is the machine, not the tests.
MOST_AT_ONCE = 3
#: Products whose outcomes are kept to compare with.
MOST_PRODUCTS = 8
MOST_SAID = 300


def _the_suite_now(root: Path) -> str:
    """A digest of the locked suite's files: the record is of these tests."""
    from app.acceptance import suite

    held = hashlib.sha256()
    for path in sorted(suite.suite_files(root)):
        held.update(f"{path.name}\0".encode())
        held.update(path.read_bytes())
    return held.hexdigest()[:20]


def _read(root: Path) -> dict[str, Any]:
    fresh = {"suite": _the_suite_now(root), "measured": [], "tests": {}}
    try:
        held = json.loads((root / FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return fresh
    return held if isinstance(held, dict) and held.get("suite") == fresh["suite"] else fresh


def _write(root: Path, held: dict[str, Any]) -> None:
    (root / FILE).parent.mkdir(parents=True, exist_ok=True)
    (root / FILE).write_text(json.dumps(held, indent=1), encoding="utf-8")


def changed_outcome(before: Mapping[str, str], now: Mapping[str, str]) -> list[str]:
    """The tests that passed in one of two measurements of one product and failed in the other; [] when more than
    `MOST_AT_ONCE` did. Pure."""
    found = [key for key in now if {before.get(key), now[key]} == {"passed", "failed"}]
    return found if len(found) <= MOST_AT_ONCE else []


def noted(repo_root: str | Path, tests: Sequence[Any], product: str) -> list[str]:
    """Keep a whole-suite measurement of `product`; the tests it shows passing and failing on that one product. Never
    raises."""
    if not product or not tests:
        return []
    try:
        from app import ci

        root = Path(repo_root)
        held = _read(root)
        now = ci.outcomes_of(tests)
        said = {ci.key_of(test): (str(test.name), str(test.message or "")) for test in tests}
        found: list[str] = []
        for entry in held["measured"]:
            if entry.get("product") == product:
                found += [key for key in changed_outcome(entry.get("outcomes") or {}, now) if key not in found]
        for key in found:
            name, message = said.get(key, (key, ""))
            _keep(held, key, name, "the whole suite passed it once and failed it once on the same product", message)
        held["measured"] = [*held["measured"], {"product": product, "outcomes": now}][-MOST_PRODUCTS:]
        _write(root, held)
        return found
    except Exception:  # noqa: BLE001 - the measurement stands without it
        logger.debug("Could not compare a measurement with the earlier ones of its product", exc_info=True)
        return []


def _keep(held: dict[str, Any], key: str, name: str, how: str, message: str) -> None:
    before = held["tests"].get(key) or {}
    said = " ".join(str(message or "").split())[:MOST_SAID] or str(before.get("said") or "")
    if not before:
        logger.warning("%s is unstable: %s", name, how)
    held["tests"][key] = {"name": name, "how": str(before.get("how") or how), "said": said}


def marked(repo_root: str | Path, keys: Iterable[str], how: str) -> None:
    """Keep `keys` (as `ci.outcomes_of` names them) as seen both ways, `how` saying when. Never raises."""
    keys = list(keys)
    if not keys:
        return
    try:
        from app import ci

        root = Path(repo_root)
        held = _read(root)
        for key in keys:
            _keep(held, key, ci._bare(key), how, "")
        _write(root, held)
    except Exception:  # noqa: BLE001 - as before
        logger.debug("Could not keep an unstable test", exc_info=True)


def _failing_tests_of(root: Path, criteria: Sequence[str]) -> list[dict[str, Any]]:
    from app.acceptance import suite

    saved = (suite.last_result(root) or {}).get("criteria") or {}
    return [test for criterion in criteria for test in (saved.get(criterion) or {}).get("tests") or []
            if test.get("outcome") == "failed"]


def passes_alone(repo_root: str | Path, criteria: Sequence[str]) -> None:
    """Keep the tests of `criteria` the last whole-suite run failed, which pass alone on the same product - unless the
    product itself failed there (an error of its own, a dropped connection): that is a right test. Never raises."""
    try:
        from app.acceptance.order_dependence import the_product_failed

        root = Path(repo_root)
        held = _read(root)
        for test in _failing_tests_of(root, criteria):
            if not the_product_failed(str(test.get("message") or "")):
                _keep(held, str(test.get("name")), str(test.get("name")),
                      "it failed in the whole suite and passed alone on the same product", str(test.get("message") or ""))
        _write(root, held)
    except Exception:  # noqa: BLE001 - as before
        logger.debug("Could not keep a test that passes alone", exc_info=True)


def unstable(repo_root: str | Path, keys: Iterable[str]) -> list[str]:
    """Those of `keys` (as `ci.outcomes_of` names them) the harness has seen both ways. Never raises."""
    try:
        from app import ci

        names = {ci.stable(str(entry.get("name"))) for entry in _read(Path(repo_root))["tests"].values()}
        return [key for key in keys if ci.stable(ci._bare(key)) in names]
    except Exception:  # noqa: BLE001 - none known
        return []


def behind(repo_root: str | Path, criteria: Sequence[str]) -> list[dict[str, Any]]:
    """What is kept of the tests `criteria` fail on, when every one of them was seen both ways; [] otherwise."""
    try:
        root = Path(repo_root)
        failing = _failing_tests_of(root, criteria)
        from app import ci

        kept = {ci.stable(str(entry.get("name"))): entry for entry in _read(root)["tests"].values()}
        found = [kept.get(ci.stable(str(test.get("name")))) for test in failing]
        return [entry for entry in found if entry] if found and all(found) else []
    except Exception:  # noqa: BLE001 - none known
        return []


def reason(entries: Sequence[Mapping[str, Any]]) -> str:
    """What the one who judges the tests is told of them: both results."""
    lines = [f"- `{entry.get('name')}`: {entry.get('how')}." + (f" When it failed: {entry['said']}" if entry.get("said")
                                                                else "") for entry in entries]
    return ("These locked tests were measured both passing and failing on one and the same product, with nothing "
            "changed in between, so no fix to the product can be judged by them:\n" + "\n".join(lines) + "\n"
            "Find what each depends on besides the product: a value read once before the product had settled, the order "
            "of the tests, or data another test leaves behind. Repair that and keep what its criterion asserts: wait for "
            "the value the criterion gives instead of comparing one early reading. If the product itself answers the same "
            "request differently from one time to the next, the test is right: say so.")


__all__ = ["FILE", "MOST_AT_ONCE", "behind", "changed_outcome", "marked", "noted", "passes_alone", "reason", "unstable"]
