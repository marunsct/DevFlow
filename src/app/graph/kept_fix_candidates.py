"""A fix reverted for breaking tests, whose own defect's tests passed, is kept and measured a second time (behind `KEPT_FIX_CANDIDATES`).

Measured per sprint attempt: 4 to 6 fixes were reverted, and the defect was dispatched to a fixer again, which
wrote its change from nothing. A reverted fix is thrown away whole (`engineering.after_a_fix` resets the workspace),
including a fix that did what the defect asked and broke something else - something the next attempt's
circumstances (a repaired test, another fix landed) may no longer break.

With the switch on, a fix reverted for breaking tests is first checked against its own defect's tests
(`_the_defect_s_tests_pass`) while it is still in the workspace. When they pass, it is kept as a candidate for the
defect: the files it changed, each as a patch, and the size of the change (`keep`). At the defect's next attempt,
before a fixer or a rewrite is sent, the candidates are replayed (`replayed`):

- smallest diff first: the candidate that changed the fewest lines is applied first;
- composed across attempts: a further candidate is applied as well when it touches none of the files already
  applied, so a defect whose fix spans several files can be put together from attempts that each got one part;
- the result is measured as any fix is - the whole suite, reverted again when it breaks tests - which is the second
  measurement, at the price of a measurement and no model call;
- a candidate is replayed once: nothing is kept from a replay that is reverted again, and a patch that no longer
  applies to the workspace is dropped.
- a candidate is not replayed on the product it was reverted on: with no file changed since, the measurement would
  be the one already taken (LF.1707). It waits, unspent, until the workspace moves on, and a fixer is sent instead.

The candidates live in `.harness/kept_candidates.json` of the workspace, so a restarted worker has them.

A stuck defect's candidate rewrites (`candidate_fixes_when_stuck`, PF.2) are measured against the regression set
before one is kept: one whose own tests pass and that broke tests that passed before is kept here the same way, from
the workspace as it stands before its files are put back (`keep_from_the_tree`), and replayed at the next attempt.
"""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Callable

from app.observability.degraded import degraded
from app.switches import BUILT, declare_switch, is_on

logger = logging.getLogger(__name__)

#: `KEPT_FIX_CANDIDATES` set to on or off overrides this.
ON_BY_DEFAULT = False

STORE = ".harness/kept_candidates.json"
#: Candidates kept for one defect (the largest are dropped first), files in one, and characters of one file's patch.
MOST_KEPT = 4
MOST_FILES = 8
MOST_PATCH_CHARACTERS = 60_000
#: Paths a candidate never carries: the harness's own, and what installs put in the workspace.
_NOT_A_CHANGE = (".harness/", "node_modules/", ".agent-home/")
#: The transcript record of a candidate kept or replayed, and its words: the switch's firing signal (LF.2088).
RECORD_KIND = "kept_fix_candidate"
SAID = "A reverted fix whose own tests passed, kept for a second measurement"


def enabled() -> bool:
    return is_on("KEPT_FIX_CANDIDATES", ON_BY_DEFAULT)


def _recorded(action: str, stage_name: str, files: list[str], **more: Any) -> None:
    """The switch's firing record (`RECORD_KIND`) in this run's transcript: a candidate `kept` or `replayed`. Never
    raises; nothing in the run reads it."""
    try:
        from app.observability.transcript import _run_id_from_config, record

        record(_run_id_from_config(), stage_name, RECORD_KIND, message=f"{SAID}: {action} ({', '.join(files)})",
               action=action, files=list(files), **more)
    except Exception:  # noqa: BLE001 - the candidate is kept or replayed as it was
        logger.debug("Could not record a kept fix candidate", exc_info=True)


def defect_key(defect: Any) -> str:
    """One defect's name in the store: its description, whitespace and case set aside."""
    text = " ".join(str(getattr(defect, "description", "") or "").lower().split())
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()[:16]


def _read(root: str | Path) -> dict[str, Any]:
    try:
        found = json.loads((Path(root) / STORE).read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(root: str | Path, store: dict[str, Any]) -> None:
    path = Path(root) / STORE
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(store, indent=1) + "\n", encoding="utf-8")
    except OSError:
        logger.debug("Could not write the kept candidates", exc_info=True)


def _version_control(root: str | Path, *args: str) -> Any:
    from app import ci

    return ci._git(root, *args)


def _lines_changed(patch: str) -> int:
    return sum(1 for line in patch.splitlines() if line[:1] in "+-" and not line.startswith(("+++", "---")))


def _patches_since(root: str | Path, base: str) -> dict[str, str]:
    """{file: its patch from `base` to the workspace's last commit}; {} when a change cannot be kept as a patch."""
    from app import ci

    paths = [p for p in ci.changed_since(root, base) if not p.startswith(_NOT_A_CHANGE)]
    if not paths or len(paths) > MOST_FILES:
        return {}
    patches: dict[str, str] = {}
    for path in paths:
        done = _version_control(root, "diff", "--no-color", base, "HEAD", "--", path)
        text = done.stdout if done is not None and done.returncode == 0 else ""
        if not text.strip() or "GIT binary patch" in text or "Binary files" in text or len(text) > MOST_PATCH_CHARACTERS:
            return {}
        patches[path] = text
    return patches


def keep(
    root: str | Path, base: str, defect: Any, stage_name: str, passes: Callable[[], bool | None], broke: list[str],
) -> bool:
    """Keep the fix in the workspace, about to be reverted, as a candidate for `defect` when its own tests pass.

    Called while the reverted fix is still in the workspace. Never raises; True when a candidate was kept.
    """
    if not enabled() or not base:
        return False
    try:
        from app import ci

        store = _read(root)
        mine = store.get(defect_key(defect)) or {"candidates": [], "spent": []}
        if mine.get("replayed_stage") == stage_name:
            return False  # a replay reverted again is not kept again
        ci.commit(root, f"{stage_name} as written, kept as a candidate")
        patches = _patches_since(root, base)
        if not patches or passes() is not True or not _store_candidate(root, defect, stage_name, patches, broke,
                                                                       reverted_to=base):
            return False
        logger.warning("Kept %s as a candidate for its defect: its tests pass, and it broke %d test(s) that passed before",
                       stage_name, len(broke))
        _recorded("kept", stage_name, sorted(patches), broke=len(broke))
        return True
    except Exception as error:  # noqa: BLE001 - the fix is reverted as before
        degraded("kept_candidates.keep", error)
        return False


def _store_candidate(root: str | Path, defect: Any, stage_name: str, patches: dict[str, str], broke: list[str],
                     reverted_to: str = "") -> bool:
    """Add one candidate of `patches` for `defect`; False when it is one kept or spent already. `reverted_to`: the
    commit the workspace was put back to when it was measured and reverted (`replayed` reads it)."""
    store = _read(root)
    mine = store.get(defect_key(defect)) or {"candidates": [], "spent": []}
    text = "".join(patches[p] for p in sorted(patches))
    digest = hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()[:16]
    if digest in mine["spent"] or any(c.get("digest") == digest for c in mine["candidates"]):
        return False
    mine["candidates"].append({
        "digest": digest, "stage": stage_name, "files": patches,
        "size": sum(_lines_changed(t) for t in patches.values()), "broke": [str(item)[:200] for item in broke[:3]],
        **({"reverted_to": reverted_to} if reverted_to else {}),
    })
    mine["candidates"] = sorted(mine["candidates"], key=lambda c: c["size"])[:MOST_KEPT]
    store[defect_key(defect)] = mine
    _write(root, store)
    return True


def keep_from_the_tree(root: str | Path, defect: Any, stage_name: str, paths: list[str], broke: list[str]) -> bool:
    """Keep the change `paths` now hold in the workspace, uncommitted, as a candidate for `defect` (PF.2): a stuck
    defect's candidate rewrite whose own tests passed and that broke `broke`, before its files are put back.

    Each file's patch is against the last commit. Never raises; True when a candidate was kept.
    """
    if not enabled():
        return False
    try:
        wanted = [p for p in dict.fromkeys(paths) if p and not p.startswith(_NOT_A_CHANGE)]
        if not wanted or len(wanted) > MOST_FILES:
            return False
        patches: dict[str, str] = {}
        for path in wanted:
            done = _version_control(root, "diff", "--no-color", "HEAD", "--", path)
            text = done.stdout if done is not None and done.returncode == 0 else ""
            if not text.strip():
                continue
            if "GIT binary patch" in text or "Binary files" in text or len(text) > MOST_PATCH_CHARACTERS:
                return False
            patches[path] = text
        from app import ci

        if not patches or not _store_candidate(root, defect, stage_name, patches, broke, reverted_to=ci.head(root)):
            return False
        logger.warning("Kept a candidate rewrite of %s for its defect: its tests pass, and it broke %d test(s) that "
                       "passed before", ", ".join(sorted(patches)), len(broke))
        _recorded("kept", stage_name, sorted(patches), broke=len(broke))
        return True
    except Exception as error:  # noqa: BLE001 - the candidate is dropped as before
        degraded("kept_candidates.keep_from_the_tree", error)
        return False


def _applies(root: str | Path, patch: str, *, check_only: bool) -> bool:
    file = Path(root) / ".harness" / "candidate.patch"
    try:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(patch, encoding="utf-8")
        done = _version_control(root, "apply", "--whitespace=nowarn", *(("--check",) if check_only else ()), str(file))
        return done is not None and done.returncode == 0
    except OSError:
        return False
    finally:
        file.unlink(missing_ok=True)


def _measured_on_this_product(root: str | Path, candidate: dict[str, Any]) -> bool:
    """Whether the product is exactly as it was when `candidate` was measured and reverted, so a replay would measure
    the same change on the same product again (LF.1707). Kept for when the workspace moves on, not spent.

    Measured on one run: a fix reverted for breaking two unit tests was replayed at its defect's next attempt with
    nothing changed in between, and was reverted for the same two tests - an attempt of the defect's spent on a
    measurement already taken, in each of two plans of the sprint.
    """
    from app import ci

    reverted_to = str(candidate.get("reverted_to") or "")
    return bool(reverted_to) and ci.unchanged_since(root, reverted_to) is True


def held_for(root: str | Path, defect: Any) -> bool:
    """Whether a kept candidate waits to be replayed for `defect` - one not measured on the product as it is now; False
    when off. Never raises."""
    try:
        candidates = (_read(root).get(defect_key(defect)) or {}).get("candidates") or [] if enabled() else []
        return any(not _measured_on_this_product(root, candidate) for candidate in candidates)
    except Exception:  # noqa: BLE001
        return False


def replayed(root: str | Path, defect: Any, stage_name: str) -> Any | None:
    """The fix stage's answer for `defect` put together from its kept candidates and applied; None when there is none.

    Smallest diff first; a further candidate is applied when it touches no file already applied. Each candidate
    applied is spent - replayed once - and one that no longer applies is dropped. The caller measures the result.
    """
    if not enabled():
        return None
    try:
        store = _read(root)
        mine = store.get(defect_key(defect))
        if not mine or not mine.get("candidates"):
            return None
        applied_files: list[str] = []
        used: list[str] = []
        remaining = []
        for candidate in sorted(mine["candidates"], key=lambda c: c.get("size", 0)):
            files = candidate.get("files") or {}
            if set(files) & set(applied_files) or _measured_on_this_product(root, candidate):
                remaining.append(candidate)
                continue
            # One that does not apply is dropped: the workspace has moved on from what it was written for.
            if all(_applies(root, patch, check_only=True) for patch in files.values()) and all(
                    _applies(root, patch, check_only=False) for patch in files.values()):
                applied_files.extend(files)
                used.append(candidate["stage"])
                mine["spent"].append(candidate["digest"])
        mine["candidates"] = remaining
        if applied_files:
            mine["replayed_stage"] = stage_name
        _write(root, store)
        if not applied_files:
            return None
        from app.agents.specialists import SpecialistOutput

        logger.warning("Replaying %d kept candidate(s) for a defect before a fixer is sent: %s", len(used), ", ".join(used))
        _recorded("replayed", stage_name, applied_files, kept_by=used)
        return SpecialistOutput(
            changed_files=applied_files,
            tests=["the defect's own tests passed when this change was first made; the whole suite measures it again"],
            decisions=[f"Applied the kept change(s) of {', '.join(used)}, smallest diff first, for a second measurement."],
        )
    except Exception as error:  # noqa: BLE001 - a fixer is sent as before
        degraded("kept_candidates.replay", error)
        return None


__all__ = ["MOST_KEPT", "ON_BY_DEFAULT", "RECORD_KIND", "SAID", "defect_key", "enabled", "held_for", "keep",
           "keep_from_the_tree", "replayed"]


#: Measured and kept: it changes what a run proves or how it repairs, so it is quality, not an option (owner,
#: 2026-11-05: bug fixes and changes that affect quality are always on, with no switch).
declare_switch("KEPT_FIX_CANDIDATES", BUILT, signal=SAID, record=RECORD_KIND)
