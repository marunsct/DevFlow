"""A deliberate change judged equivalent once is not raised, or asked about, again (behind `EQUIVALENT_MUTANTS_REMEMBERED`).

A change that behaves exactly as the original - `>=` for `>` on a value that is never
equal, a constant no caller can reach - can never be noticed by a test. The testing
role says so when it is asked (`mutation_guided.equivalent_because`) and the finding is
closed; but the verdict lived only in that one finding. The probe of the next sprint
attempt, or of the next sprint over the same file, chose the same change again, raised
it again, and spent another fix stage and the same reasoning to reach the same verdict.

With the switch on, the verdict is written down in the workspace's `.harness/` folder
(git-ignored, kept through reverts): the file, the line's text, and the operator with
what it was changed to. The line's text rather than its number: a fix that adds a line
above it moves it, and it is the same change. The probe leaves a remembered change out
before it counts its few changes per sprint, so the budget goes to changes still worth
asking about. A change is remembered only on a reason the fixer gave
(`mutation_guided.EQUIVALENT`); a change closed as a gap is not, since a better test
may yet notice it.

The fixer's verdict is also read in its usual spellings - "Equivalent mutant: ...",
"This is an equivalent change - ..." - not only as the single prefix the request names.

One repeated setting is judged once (OR.8). Measured on one run: three findings, each `False` made `True` in
`check_same_thread=False` on three lines of one file, went to three fix stages, and each fixer judged its change
equivalent with the same reason - the third naming all three lines. The probe now tries one change of a setting a file
repeats (the same change of the value given to the same name, or of the same line), its finding names the other lines,
and a verdict of equivalent on it is kept for each of them.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

from app.switches import BUILT_SWITCHES_GO_ON, declare_switch, is_on

logger = logging.getLogger(__name__)

#: `EQUIVALENT_MUTANTS_REMEMBERED` set to on or off overrides this.
ON_BY_DEFAULT = False
#: Where the verdicts are kept, relative to the workspace.
FILE = ".harness/equivalent_mutants.json"
#: The fixer's verdict in its usual spellings: "Equivalent: why", "Equivalent mutant - why",
#: "This is an equivalent change: why".
_SAYS_EQUIVALENT = re.compile(
    r"^\s*(?:this\s+(?:mutant\s+|change\s+)?is\s+(?:an?\s+)?|an?\s+)?equivalent(?:\s+(?:mutant|change|mutation))?\s*[:\-–—]\s*(?P<why>.+)$",
    re.I | re.S,
)


def enabled() -> bool:
    return is_on("EQUIVALENT_MUTANTS_REMEMBERED", ON_BY_DEFAULT)


def says_equivalent(said: str) -> str:
    """The reason in a verdict of "equivalent" in any of its usual spellings; "" when it is not one."""
    found = _SAYS_EQUIVALENT.match(str(said or ""))
    return found["why"] if found else ""


def key_of(site: dict, text: str | None = None) -> str:
    """The identity of a change: its file, its line's text and the operator with what it became."""
    line = " ".join(str((site.get("text") if text is None else text) or "").split())
    return "␟".join([str(site["file"]), line, str(site["original"]), str(site["replacement"])])


def _known(root: str | Path) -> dict[str, str]:
    try:
        data = json.loads((Path(root) / FILE).read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def record(root: str | Path, site: dict, why: str) -> None:
    """Write down that this change behaves as the original. Never raises."""
    try:
        known = _known(root)
        known[key_of(site)] = " ".join(str(why).split())[:400]
        path = Path(root) / FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(known, indent=1, sort_keys=True), encoding="utf-8")
    except Exception:  # noqa: BLE001 - a verdict not kept is asked again, as before
        logger.debug("Could not keep an equivalent-mutant verdict", exc_info=True)


def remember(root: str | Path, defect: Any, why: str) -> None:
    """Write down the verdict on a mutation finding closed as equivalent; nothing when off or the finding names no change."""
    if not enabled():
        return
    from app.acceptance import mutation_guided

    site = mutation_guided.site_of(defect)
    if site is not None:
        record(root, site, why)
        # The same change of the same setting elsewhere in the file: judged with it (OR.8).
        try:
            for other in _the_same_setting_elsewhere(Path(root), site):
                record(root, other, why)
        except Exception:  # noqa: BLE001 - each is then asked about on its own, as before
            logger.debug("Could not keep the verdict for the same setting elsewhere", exc_info=True)


#: The name a changed value is given to, just before it: `check_same_thread=`, `recursive: `, `required = `.
_A_NAMED_SETTING = re.compile(r"([A-Za-z_][\w.]*)\s*[:=]\s*$")
#: A comparison just before the change, which is no setting: `x == `, `n >= `.
_A_COMPARISON_BEFORE = re.compile(r"(?:[=!<>]=|[<>])\s*$")


def setting_of(site: dict, text: str) -> str:
    """What a change changes, for telling one repeated setting: the name its value is given to, else its whole line."""
    before = str(text or "")[: int(site.get("column") or 0)]
    named = _A_NAMED_SETTING.search(before)
    if named and not _A_COMPARISON_BEFORE.search(before):
        return "setting " + named.group(1)
    return "line " + " ".join(str(text or "").split())


def _the_lines(root: Path, files: Any) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for file in dict.fromkeys(files):
        try:
            found[file] = (root / file).read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            found[file] = []
    return found


def one_per_setting(project: Path, candidates: list[dict]) -> list[dict]:
    """`candidates` (sites relative to `project`) with one change for each setting a file repeats; all when off.

    The one kept is the first, with `repeats`: the line numbers of the same change of the same setting elsewhere in its
    file, which its finding names so its fixer judges them together.
    """
    if not enabled():
        return candidates
    lines = _the_lines(project, (site["file"] for site in candidates))
    kept: dict[tuple[str, str, str, str], dict] = {}
    for site in candidates:
        text = lines[site["file"]][site["line"] - 1] if 0 < site["line"] <= len(lines[site["file"]]) else ""
        key = (site["file"], setting_of(site, text), str(site["original"]), str(site["replacement"]))
        if key in kept:
            first = kept[key]
            if site["line"] != first["line"]:
                first["repeats"] = [*first.get("repeats", []), site["line"]]
            continue
        kept[key] = dict(site)
    return list(kept.values())


def _the_same_setting_elsewhere(root: Path, site: dict) -> list[dict]:
    """The same change of the same setting at the other places of the site's file, each with its line's text."""
    from app.acceptance import mutation

    lines = _the_lines(root, [site["file"]])[site["file"]]
    setting = setting_of(site, site.get("text") or "")
    others = []
    for other in mutation.sites([root / site["file"]], root):
        text = lines[other["line"] - 1] if 0 < other["line"] <= len(lines) else ""
        if (other["original"], other["replacement"]) == (site["original"], site["replacement"]) \
                and other["line"] != site["line"] and setting_of(other, text) == setting:
            others.append({**other, "text": text})
    return others


def is_known(root: str | Path, site: dict, text: str | None = None) -> bool:
    """Whether this change was judged equivalent before."""
    return key_of(site, text) in _known(root)


def without_the_known(root: Path, project: Path, candidates: list[dict]) -> list[dict]:
    """`candidates` (sites relative to `project`) without those judged equivalent before; all of them when off."""
    if not enabled():
        return candidates
    known = _known(root)
    if not known:
        return candidates
    lines: dict[str, list[str]] = {}
    kept = []
    for site in candidates:
        file = (project / site["file"]).relative_to(root).as_posix()
        if file not in lines:
            try:
                lines[file] = (root / file).read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                lines[file] = []
        text = lines[file][site["line"] - 1] if 0 < site["line"] <= len(lines[file]) else ""
        if key_of({**site, "file": file}, text) not in known:
            kept.append(site)
    return kept


def why_known(root: str | Path, site: dict) -> str:
    return _known(root).get(key_of(site), "")


__all__: list[Any] = [
    "FILE", "ON_BY_DEFAULT", "enabled", "is_known", "key_of", "one_per_setting", "record", "remember", "says_equivalent",
    "setting_of", "why_known", "without_the_known",
]


declare_switch("EQUIVALENT_MUTANTS_REMEMBERED", "Efficiency", on=BUILT_SWITCHES_GO_ON, review_by="2027-01-15")
