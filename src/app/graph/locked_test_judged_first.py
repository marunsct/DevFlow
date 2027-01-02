"""A locked test is judged against the brief before the product is bent to it (LF.2382-LF.2385). Always on: a bug fix.

Measured over a frozen week of small runs: in 5 of the 9 real hidden losses of delivered runs, a wrong locked test
was made to pass by bending the product, or a right change was put back for breaking it, while the evidence that the
test was wrong was already in hand:

- a builder's blocker said the locked test's expected value was wrong and the fix belonged to QA; no dispute
  followed, because only a fix stage's blockers raised one;
- the reading of the suite against the brief said a test asserts a result the brief never gives, and the suite was
  locked with that line open;
- a first fix that followed the specification's rule still failed the test; the candidate rewrite asked next made it
  pass by breaking the brief's rule;
- the project's unit test held the brief's rule; a change that made the locked test pass broke it, and the unit test
  was rewritten to agree (a unit test failing beside a green suite is read as out of step with the product), or two
  right changes were put back for breaking the locked test first.

Kept candidate rewrites on acceptance defects lost a hidden test in 6 of 21 runs, against 11 of 262 elsewhere.

So the existing dispute (`acceptance_dispute`: once per attempt, while the suite may be repaired) is asked first:

- `before_the_fixer`: a defect whose locked tests fail, after a failed fix (where the candidate rewrites are asked),
  goes to the dispute before any fixer when one of these holds for one of its failing locked tests: a builder's or
  fixer's blocker names it; a line of the reading against the brief names it; an earlier change for the defect that
  cites the specification or the brief was measured and its tests still fail; an earlier change for it was put back
  or set aside for breaking a unit test. And a defect about a failing unit test that a measured change tied to a
  locked test (`link`) goes to the dispute, the locked test contested, while no ruling on it exists.
- `after_a_revert` / `after_a_batch_revert`: a fix put back for breaking a locked test - alone, or in a parallel batch,
  each test judged once whatever number of the batch's fixes broke it - goes to the dispute at once, the test contested, when
  a blocker or a line of the reading names that test, the fix cites the specification or the brief, or the fix made
  a failing unit test pass (`link_a_revert`). Before it, a second revert was needed and the judge could not name a
  passing test at all.
- `contested_entries`: a contested test that passes now is judged beside the failing ones, and is not sent to the
  run-alone check, which a passing test always passes.
- The judge is told why, shown the brief's sentences on the behaviour (`the_brief_s_sentences`) and the other side -
  the unit test's code, or the change put back - and asked which of the two the brief supports, quoting it. Its
  ruling on each test is kept (`rule`, `RULINGS`).
- `held_for_a_ruling`: a failing unit test tied to a locked test is not rewritten beside a green suite (LF.2338,
  `unit_tests_repaired`) until a ruling says the brief supports the locked test.

Nothing here names a language, a framework or a runner. Every function never raises.
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

logger = logging.getLogger(__name__)

#: The rulings, the tests waiting for one, and the ties a measured change showed between a unit test and a locked test.
RULINGS = ".harness/locked-test-rulings.json"
#: What a ruling says the brief supports.
SUPPORTS_THE_LOCKED_TEST = "the locked test"
SUPPORTS_THE_OTHER_SIDE = "the other side"
#: Ties kept, newest last.
MOST_LINKS = 60
#: Lines and characters of a unit test's code shown to the judge, and unit tests shown.
MOST_UNIT_LINES = 40
MOST_UNIT_CHARS = 2_400
MOST_UNIT_TESTS = 2
#: Sentences of the brief shown, and the words two texts must share for a sentence to be about the behaviour.
MOST_BRIEF_SENTENCES = 3
LEAST_SHARED_WORDS = 2
#: Characters of a change put back shown to the judge, and of one piece of evidence.
MOST_CHANGE_CHARS = 2_000
MOST_EVIDENCE_CHARS = 400
#: The ledger's word for a defect held for the judge, and the transcript record of each hold.
HELD = "judged before the fixer"
RECORD_KIND = "locked_test_judged_first"

_UNIT = "unit: "
_LOCKED = "acceptance: "
_WHERE = " \u203a "
_TAGS = re.compile(r"^(?:\s*\[[^\]]+\])+\s*|(?:\s*\[[^\]]*\])+\s*$")
_A_TAG = re.compile(r"\b[A-Z]{2,}-\d+\b")
#: A change's own words citing what it followed.
_CITES = re.compile(r"\b(?:specification|spec|brief)\b", re.I)
_STILL_FAILS = re.compile(r"\bstill fail", re.I)
_A_WORD = re.compile(r"[a-z][a-z0-9']{2,}")
_COMMON = frozenset((
    "the", "and", "for", "with", "that", "this", "from", "into", "are", "was", "were", "has", "have", "not", "but",
    "its", "their", "they", "them", "then", "than", "when", "which", "while", "each", "every", "any", "all", "can",
    "may", "must", "should", "will", "would", "one", "two", "test", "tests", "after", "before", "only", "also",
    "returns", "return", "given", "does", "did", "being", "been", "other", "same", "such", "what", "who", "how",
))

#: Said to the judge before the evidence.
OPENING = ("Before the product is changed again to pass a locked test, the harness found evidence that the test may "
           "hold a result the brief does not give.")
#: What the judge is asked; a judge-facing rule, so it is tested for its words.
ASKED = ("For each locked test named here, say which the brief supports: the locked test, or the other side shown "
         "above (the unit test, the change that was put back, or the reading named). Quote the brief's sentence that "
         "decides it. Name the locked test only when the brief supports the other side, so a product that does what "
         "the brief says could not pass it. Keep it when the brief supports it: then the other side is the one out "
         "of step. The specification and the plan were written from the brief and may be wrong.")
#: How a contested test that passes is shown among the failing ones.
PASSES_NOW = ("It passes on the product as it is. It is judged because the evidence under \"Why this is judged now\" "
              "says the product may have been bent to it: rule on it as on the others, by the brief.")


# --- the store --------------------------------------------------------------------------------------------------------


def _read(root: str | Path | None) -> dict[str, Any]:
    if not root:
        return {}
    try:
        data = json.loads((Path(root) / RULINGS).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(root: str | Path, data: dict[str, Any]) -> None:
    try:
        path = Path(root) / RULINGS
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    except OSError:
        logger.debug("Could not keep the locked tests' rulings", exc_info=True)


def title_of(name: Any) -> str:
    """A test's own title: the last part of a measured name, its criterion tags aside."""
    text = str(name or "").removeprefix(_LOCKED).strip()
    return _TAGS.sub("", text.rsplit(_WHERE, 1)[-1]).strip()


def _unit_key(name: Any) -> str:
    return str(name or "").removeprefix(_UNIT).strip()


def _bare(key: str) -> str:
    """A unit test's own name, from a runner's key in any of the forms keys take: `file › name`, `file::name`,
    `module.name`; its parameters aside."""
    name = str(key or "").removeprefix(_UNIT).rsplit(_WHERE, 1)[-1].rsplit("::", 1)[-1].strip()
    name = re.sub(r"\[.*\]$", "", name).strip()
    return name.rsplit(".", 1)[-1] if name and not re.search(r"\s", name) else name


def _distinctive(title: str) -> bool:
    """Whether a title names one test in prose: three words or more, or a name joined by underscores."""
    return len(title.split()) >= 3 or "_" in title


def names_the_test(text: Any, name: Any) -> bool:
    """Whether `text` names the locked test `name` by its title. A plain word or a criterion tag alone does not."""
    title = title_of(name)
    if not title or not _distinctive(title):
        return False
    return re.search(rf"(?<![\w.]){re.escape(title)}(?![\w])", str(text or ""), re.I) is not None


def link(root: str | Path | None, locked: Iterable[Any], unit: Iterable[Any], how: str, *, stage: str = "",
         defect: Any = None) -> None:
    """Keep a tie a measured change showed: the unit tests `unit` and the locked tests `locked` asked for opposite
    things (one passed only while the other failed). `defect`: the defect whose change it was, when the locked tests
    are not known by name. Never raises."""
    try:
        titles = [t for t in dict.fromkeys(title_of(name) for name in locked or ()) if t]
        keys = [k for k in dict.fromkeys(_unit_key(name) for name in unit or ()) if k]
        if not root or not keys or not (titles or defect is not None):
            return
        entry: dict[str, Any] = {"locked": titles, "unit": keys, "how": str(how), "stage": str(stage)}
        if defect is not None:
            from app.graph.kept_fix_candidates import defect_key

            entry["defect"] = defect_key(defect)
        data = _read(root)
        data["links"] = [*(data.get("links") or []), entry][-MOST_LINKS:]
        _write(root, data)
    except Exception:  # noqa: BLE001 - the tie is not kept; the fix goes on
        logger.debug("Could not keep a tie between a unit test and a locked test", exc_info=True)


def link_a_revert(root: str | Path | None, stage: str, broken: Sequence[str], gained: Iterable[str]) -> None:
    """A fix about to be put back for breaking locked tests, which made failing unit tests pass: kept as a tie."""
    locked = [item for item in broken or () if str(item).startswith(_LOCKED)]
    unit = [item for item in gained or () if str(item).startswith(_UNIT)]
    if locked and unit:
        link(root, locked, unit, "a change that made these unit tests pass failed the locked test, and was put back",
             stage=stage)


def link_a_kept_fix(root: str | Path | None, stage: str, locked: Sequence[str], broken: Sequence[str]) -> None:
    """A fix kept because it made locked tests pass while it broke only unit tests: kept as a tie."""
    unit = [item for item in broken or () if str(item).startswith(_UNIT)]
    if locked and unit:
        link(root, locked, unit, "a change that made the locked test pass failed these unit tests, and was kept",
             stage=stage)


def link_a_candidate(root: str | Path | None, defect: Any, stage: str, lost: Sequence[str]) -> None:
    """A candidate rewrite whose own tests passed and that broke unit tests that passed before: kept as a tie with its
    defect's locked tests (LF.2385)."""
    unit = [item for item in lost or () if str(item).startswith(_UNIT)]
    if unit:
        link(root, (), unit, "a candidate rewrite that made its defect's tests pass failed these unit tests",
             stage=stage, defect=defect)


def _links(root: str | Path | None) -> list[dict[str, Any]]:
    return [entry for entry in _read(root).get("links") or [] if isinstance(entry, dict)]


def contest_at_the_lock(root: str | Path | None, open_problems: Iterable[Any], tests: Iterable[Any],
                        also: Mapping[str, str] | None = None) -> list[str]:
    """Keep as contested each locked test of `tests` (their names) that a line the suite is locked with open names as
    asserting a result the brief never gives - the reading against the brief's line, confirmed in the texts
    (`suite_against_the_brief.NEVER_GIVES`) - with that line; the set of the last lock replaces the one before. So is a
    test whose every criterion id a line says is no criterion of the product (LF.2481): no criterion says its
    expectation is right, so the brief is asked before a fixer bends the product to it. Measured on one run: such a
    test typed a good title, expected the refusal of an empty one, and was locked with that line open. `also` is
    {title: line} of the tests contested for another reason (`suite_review_ends.contested`). The titles kept. Never
    raises (LF.2430)."""
    try:
        from app.acceptance.expected_values_blind import SAID as WORKED_OUT_BLIND
        from app.acceptance.suite_against_the_brief import NEVER_GIVES, SAID

        if not root:
            return []
        # The reading against the brief's line, or a value worked out blind that the test gives otherwise (LF.2449).
        lines = [str(line) for line in open_problems or ()
                 if (SAID in str(line) or WORKED_OUT_BLIND in str(line)) and NEVER_GIVES in str(line)]
        contested = {title_of(name): line[:MOST_EVIDENCE_CHARS] for name in tests or () for line in lines
                     if title_of(name) and names_the_test(line, name)}
        contested = {**(also or {}), **_of_no_criterion(open_problems, tests), **contested}
        data = _read(root)
        if contested or data.get("contested_at_the_lock"):
            data["contested_at_the_lock"] = contested
            _write(root, data)
        if contested:
            logger.warning("Locked contested: %s", ", ".join(contested))
        return list(contested)
    except Exception:  # noqa: BLE001 - nothing kept contested; the test is judged as before
        logger.debug("Could not keep the tests locked contested", exc_info=True)
        return []


#: The failing tests whose correction by a repair sent for others was put back, each with what it had changed.
PUT_BACK_UNSEEN = "put_back_unseen"


def contest_what_was_put_back(root: str | Path | None, titles: Iterable[str], corrected: Mapping[str, str],
                              result: Any) -> list[str]:
    """Keep as contested each of `titles` - tests put back as locked, the repair not having been sent for them - that
    fails on the product as it is, with the lines the repair had written (`corrected`: each test's code as the repair
    left it). Measured on one run: a repair put a wrong expectation right in passing, it was put back three times, and a
    fixer then bent the product to it. The titles kept. Never raises (LF.2470)."""
    try:
        from app.acceptance import suite
        from app.acceptance.repair_outcome import its_own_name

        if not root or not getattr(result, "ran", False):
            return []
        failed = {its_own_name(test.name) for test in result.report.tests if test.outcome == "failed"}
        now = suite.test_bodies(root)
        kept: dict[str, str] = {}
        for title in titles:
            if its_own_name(title) not in failed or title not in corrected:
                continue
            as_locked = {" ".join(line.split()) for line in now.get(title, "").splitlines()}
            wrote = [text for line in corrected[title].splitlines()
                     if (text := " ".join(line.split())) and text not in as_locked]
            if wrote:
                kept[title_of(title)] = ("a repair sent for other tests changed this one too, and it was put back as "
                                         "locked unread. The repair had written: " + " | ".join(wrote))[:MOST_EVIDENCE_CHARS]
        if kept:
            data = _read(root)
            data[PUT_BACK_UNSEEN] = {**(data.get(PUT_BACK_UNSEEN) or {}), **kept}
            _write(root, data)
        return list(kept)
    except Exception:  # noqa: BLE001 - the test is judged as before
        logger.debug("Could not keep the corrections put back", exc_info=True)
        return []


#: The suite's own line that a test carries the id of no criterion (`suite.gaps`).
_NO_CRITERION = re.compile(r"\bnames (AC-\d+), which is not a criterion of this product")


def _of_no_criterion(open_problems: Iterable[Any], tests: Iterable[Any]) -> dict[str, str]:
    """Each test of `tests` that carries criterion ids, none of them one of the product's, by its title."""
    from app.acceptance import junit

    unknown = {found.group(1) for line in open_problems or () if (found := _NO_CRITERION.search(str(line)))}
    kept: dict[str, str] = {}
    for name in tests if unknown else ():
        tags = junit.tags_in(str(name))
        if tags and set(tags) <= unknown and title_of(name):
            kept[title_of(name)] = (f"it carries {' and '.join(tags)}, no criterion of this product, so no criterion "
                                    "says that what it expects is right")
    return kept


def contested_at_the_lock(root: str | Path | None, name: Any) -> str:
    """The line the locked test `name` - a title, or a runner's measured name in any of its forms - was locked
    contested on (LF.2430), or what a repair had corrected in it before it was put back (LF.2470), or ""."""
    data = _read(root)
    kept = {**(data.get(PUT_BACK_UNSEEN) or {}), **(data.get("contested_at_the_lock") or {})}
    title = title_of(name)
    found = kept.get(title) or next((line for each, line in kept.items() if each in (_bare(title), _bare(str(name)))),
                                    None)
    return str(found) if found else ""


def ruling_on(root: str | Path | None, name: Any) -> dict[str, Any] | None:
    """The judge's ruling on the locked test `name`, or None when it has none. One on a test of its title in another file
    of the suite is not one on it (LF.2576)."""
    from app.acceptance import which_file

    found = (_read(root).get("rulings") or {}).get(title_of(name))
    if not isinstance(found, dict):
        return None
    return next((ruling for ruling in (found, *(found.get("in_other_files") or []))
                 if which_file.covers(root, ruling.get("files"), name)), None)


def _beside_the_last(last: Any, ruling: dict[str, Any]) -> dict[str, Any]:
    """`ruling` with the earlier rulings on tests of its title in files it is not about."""
    if not isinstance(last, dict) or not last.get("files") or not ruling["files"]:
        return ruling
    before = [{k: v for k, v in last.items() if k != "in_other_files"}, *(last.get("in_other_files") or [])]
    others = [item for item in before if not set(item.get("files") or []) & set(ruling["files"])]
    return {**ruling, "in_other_files": others} if others else ruling


def _awaiting(root: str | Path, tests: Iterable[str], why: dict[str, list[str]], unit: Iterable[str]) -> None:
    data = _read(root)
    from app.acceptance import which_file

    waiting = dict(data.get("awaiting") or {})
    for name in tests:
        waiting[title_of(name)] = {"files": which_file.told(root, name), "why": [str(line)[:MOST_EVIDENCE_CHARS] for line in why.get(name) or []],
                                   "unit": [_unit_key(u) for u in unit]}
    data["awaiting"] = waiting
    _write(root, data)


def rule(root: str | Path | None, judged: Sequence[str], called_wrong: Sequence[str], answer: Any = None,
         *, attempt: str = "") -> list[str]:
    """Keep the judge's ruling on each test of `judged` that was waiting for one: the other side when the judge named
    it (`called_wrong`, its lines), else the locked test. Returns the titles ruled. Never raises."""
    try:
        from app.acceptance import which_file

        data = _read(root)
        waiting = dict(data.get("awaiting") or {})
        if not root or not waiting:
            return []
        quotes = {title_of(getattr(r, "test", "")): str(getattr(r, "the_standard_says", "") or "")
                  for r in getattr(answer, "rulings", None) or []}
        rulings = dict(data.get("rulings") or {})
        ruled: list[str] = []
        for name in judged:
            title = title_of(name)
            if title not in waiting:
                continue
            named = any(f"`{name}`" in line or f"`{title}`" in line for line in called_wrong)
            rulings[title] = _beside_the_last(rulings.get(title), {
                "supports": SUPPORTS_THE_OTHER_SIDE if named else SUPPORTS_THE_LOCKED_TEST,
                "quoted": quotes.get(title, "")[:MOST_EVIDENCE_CHARS],
                "unit": list(waiting[title].get("unit") or []), "attempt": str(attempt),
                "files": waiting[title].get("files") or which_file.told(root, name)})
            waiting.pop(title, None)
            ruled.append(title)
        data["rulings"], data["awaiting"] = rulings, waiting
        _write(root, data)
        if ruled:
            logger.warning("The dispute ruled on %d locked test(s) judged before the product was bent to them: %s",
                           len(ruled), "; ".join(f"{t}: the brief supports {rulings[t]['supports']}" for t in ruled))
        return ruled
    except Exception:  # noqa: BLE001 - no ruling kept; the unit tests wait for one
        logger.debug("Could not keep the dispute's rulings", exc_info=True)
        return []


# --- the evidence -----------------------------------------------------------------------------------------------------


def _field(item: Any, name: str) -> list[str]:
    value = item.get(name) if isinstance(item, dict) else getattr(item, name, None)
    return [str(v) for v in value or [] if str(v).strip()]


def _blockers(state: Any, also: Sequence[Any] = ()) -> list[str]:
    """Every builder's and fixer's blocker of this attempt, and those of `also` (a fix just measured)."""
    outputs = state.get("specialist_outputs") or {}
    found = [line for output in (outputs.values() if isinstance(outputs, dict) else ()) for line in
             _field(output, "blockers")]
    return [*found, *(line for output in also for line in _field(output, "blockers"))]


def _the_reading_against_the_brief(state: Any, root: str | Path) -> list[str]:
    """The lines the reading of the suite against the brief kept, and those the suite was locked with open."""
    from app.acceptance import suite_against_the_brief as against

    lines: list[str] = []
    try:
        kept = json.loads((Path(root) / against.KEPT).read_text(encoding="utf-8"))
        lines = [str(line) for line in (kept.get("lines") if isinstance(kept, dict) else None) or []]
    except (OSError, ValueError):
        pass
    lines += [str(p) for p in state.get("acceptance_open_problems") or [] if against.SAID in str(p)]
    return list(dict.fromkeys(line for line in lines if against.SAID in line))


def _cites(did: Any) -> bool:
    return bool(_CITES.search(str(did or "")))


def _earlier_changes(root: str | Path, defect: Any) -> list[dict[str, Any]]:
    from app.graph import cause_journal

    found = [a for a in getattr(defect, "attempts", None) or [] if isinstance(a, dict)]
    try:
        found += cause_journal._entries(root, defect)
    except Exception:  # noqa: BLE001 - the cycle's own attempts alone
        pass
    return found


def _followed_the_specification(root: str | Path, defect: Any) -> str:
    """An earlier change for `defect` that cites the specification or the brief, measured with its tests failing."""
    for attempt in _earlier_changes(root, defect):
        if attempt.get("files") and _STILL_FAILS.search(str(attempt.get("outcome") or "")) and _cites(attempt.get("did")):
            return (f"an earlier change ({' '.join(str(attempt.get('did')).split())[:200]}) followed the specification "
                    "or the brief, and its tests still failed")
    return ""


def _unit_tests_a_change_broke(root: str | Path, defect: Any, tests: Sequence[str]) -> list[str]:
    """The unit tests an earlier change for `defect` broke, by which it was put back or set aside; or that a measured
    change tied to one of `tests`."""
    from app.graph import kept_fix_candidates, what_a_revert_broke

    found: list[str] = []
    try:
        for entry in what_a_revert_broke._reverts(root, defect):
            found += [str(t.get("name")) for t in entry.get("tests") or [] if str(t.get("name", "")).startswith(_UNIT)]
        mine = (kept_fix_candidates._read(root).get(kept_fix_candidates.defect_key(defect)) or {})
        found += [str(b) for c in mine.get("candidates") or [] for b in c.get("broke") or [] if str(b).startswith(_UNIT)]
        key = kept_fix_candidates.defect_key(defect)
        titles = {title_of(name) for name in tests}
        for entry in _links(root):
            if entry.get("defect") == key or titles & set(entry.get("locked") or []):
                found += [_UNIT + str(u) for u in entry.get("unit") or []]
    except Exception:  # noqa: BLE001 - none found
        logger.debug("Could not read what earlier changes broke", exc_info=True)
    return list(dict.fromkeys(_UNIT + _unit_key(name) for name in found))


def evidence(state: Any, root: str | Path, tests: Sequence[str], *, defect: Any = None,
             also: Sequence[Any] = ()) -> dict[str, list[str]]:
    """For each locked test of `tests` (measured names), the evidence that it may hold a result the brief does not
    give: blockers that name it, lines of the reading against the brief that name it. Only tests with some."""
    blockers = _blockers(state, also)
    reading = _the_reading_against_the_brief(state, root)
    found: dict[str, list[str]] = {}
    for name in tests:
        lines = [f"a builder's or fixer's blocker names it: {' '.join(b.split())[:MOST_EVIDENCE_CHARS]}"
                 for b in blockers if names_the_test(b, name)]
        lines += [f"the reading of the suite against the brief names it: {' '.join(r.split())[:MOST_EVIDENCE_CHARS]}"
                  for r in reading if names_the_test(r, name)]
        if lines:
            found[name] = list(dict.fromkeys(lines))
    return found


# --- what the judge is shown ------------------------------------------------------------------------------------------


def _words(text: Any) -> set[str]:
    plain = re.sub(r"[_\-]+", " ", str(text or "").lower())
    return {w.strip("'") for w in _A_WORD.findall(plain) if w.strip("'") not in _COMMON}


def _sentences(brief: str) -> list[str]:
    pieces = re.split(r"(?<=[.!?])\s+|\n+", str(brief or ""))
    return [" ".join(p.split()) for p in pieces if len(p.split()) >= 4]


def the_brief_s_sentences(brief: Any, *about: Any, most: int = MOST_BRIEF_SENTENCES) -> list[str]:
    """The brief's sentences on a behaviour: those quoted by `about` (a reading's `the brief says "..."`), then those
    sharing at least `LEAST_SHARED_WORDS` words with `about`, the most shared first; in the brief's words."""
    from app.acceptance.suite_against_the_brief import the_brief_s_words

    text = str(brief or "")
    if not text.strip():
        return []
    quoted = [the_brief_s_words(q, text) for item in about for q in re.findall(r'the brief says "([^"]+)"', str(item))]
    wanted = set().union(*(_words(item) for item in about)) if about else set()
    scored = sorted(((len(_words(s) & wanted), i, s) for i, s in enumerate(_sentences(text))), key=lambda x: (-x[0], x[1]))
    chosen = [s for score, _, s in scored if score >= LEAST_SHARED_WORDS]
    return list(dict.fromkeys(q for q in [*quoted, *chosen] if q))[:most]


#: Files looked through for a unit test whose key names no file found, at most.
MOST_FILES_SEARCHED = 300


def _not_searched() -> frozenset[str]:
    """Folders a unit test is never looked for in: the harness's own, and the ones the stack layer knows are not the
    product (installed packages, interpreter caches, version control, build output)."""
    from app.stacks import custom_setup

    return frozenset({".harness"}) | custom_setup.NOT_THE_PRODUCT | custom_setup.BUILT_BY_NAME


def _the_test_files(root: Path, project: str) -> list[Path]:
    """The project's unit test files: as its pack knows them, else every file under the project with "test" or "spec"
    in its path, outside the locked suite and installed folders."""
    from app.acceptance import suite
    from app.stacks import unit_test_home

    known = [root / path for path in unit_test_home.unit_test_files(root)]
    if known:
        return known
    locked = suite.directory(root)
    found: list[Path] = []
    for candidate in sorted((root / project if project else root).rglob("*")):
        if len(found) >= MOST_FILES_SEARCHED:
            break
        if (not candidate.is_file() or any(part in _not_searched() for part in candidate.parts)
                or (locked is not None and locked.resolve() in candidate.resolve().parents)):
            continue
        if re.search(r"test|spec", candidate.relative_to(root).as_posix(), re.I):
            found.append(candidate)
    return found


def _the_unit_test_s_file(root: Path, project: str, key: str, name: str) -> Path | None:
    """The file of the unit test `key`: as the runner's key names it, else the first test file that holds `name`."""
    from app.graph.unit_test_quarantine import finder

    path = finder(root, project)(key)
    if path is not None and path.is_file():
        return path
    for candidate in _the_test_files(root, project):
        try:
            if name in candidate.read_text(encoding="utf-8", errors="replace"):
                return candidate
        except OSError:
            continue
    return None


def _the_unit_test_s_code(root: str | Path, key: str) -> str:
    """The lines of the unit test `key` from its own file, from its name on; "" when its file is not found."""
    try:
        from app.stacks import contract

        project = str((contract.read(root) or {}).get("project") or "")
        name = _bare(key)
        path = _the_unit_test_s_file(Path(root), project, _unit_key(key), name) if name else None
        if path is None:
            return ""
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        start = next((i for i, line in enumerate(lines) if name in line), None)
        if start is None:
            return ""
        shown = "\n".join(lines[start:start + MOST_UNIT_LINES])[:MOST_UNIT_CHARS]
        where = Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
        return f"`{where}`:\n```\n{shown}\n```"
    except Exception:  # noqa: BLE001 - named without its code
        return ""


def reason(root: str | Path, brief: str, why: dict[str, list[str]], *, criteria: Sequence[str] = (),
           unit: Sequence[str] = (), change: str = "") -> str:
    """The dispute's reason: the evidence for each test, the brief's sentences, the other side, and what is asked."""
    lines = [OPENING]
    for name, said in why.items():
        lines.append(f"- `{title_of(name) or name}`: " + "; ".join(said))
    about = [*criteria, *(title_of(name) for name in why), *(line for said in why.values() for line in said),
             *(_bare(_unit_key(u)) for u in unit)]
    sentences = the_brief_s_sentences(brief, *about)
    if sentences:
        lines.append("The brief's own sentences on this behaviour:")
        lines.extend(f'> "{sentence}"' for sentence in sentences)
    shown_unit = [(u, _the_unit_test_s_code(root, u)) for u in list(dict.fromkeys(unit))[:MOST_UNIT_TESTS]]
    if shown_unit:
        lines.append("The other side, the project's unit test that asks for the opposite:")
        lines.extend(f"- `{_unit_key(u)}`" + (f"\n{code}" if code else "") for u, code in shown_unit)
    if change.strip():
        lines.append(f"The other side, the change that was put back:\n```diff\n{change.strip()[:MOST_CHANGE_CHARS]}\n```")
    lines.append(ASKED)
    return "\n".join(lines)


# --- the routes -------------------------------------------------------------------------------------------------------


def _may_be_held(state: Any, tests: Sequence[str]) -> bool:
    """Whether a dispute may be held now for `tests`: once per attempt, and while the suite may be repaired for them.
    A contested test passes, so this does not ask that a locked test fail."""
    from app.graph.acceptance_nodes import may_repair
    from app.graph.workflow import _this_attempt

    if _this_attempt(state) in (state.get("disputed_sprints") or []):
        return False
    return may_repair(state, [f"`{title_of(name)}`" for name in tests])


def _note(state: Any, stage: str, defect: Any, index: int, detail: str) -> None:
    try:
        from app.observability import defect_ledger
        from app.observability.transcript import _run_id_from_config, record

        defect_ledger.note(HELD, stage, defect=defect, round_=state.get("test_round", 0), index=index,
                           sprint=state.get("current_sprint_index", 0), detail=detail[:600])
        record(_run_id_from_config(), stage, RECORD_KIND, message=f"{HELD}: {detail[:300]}")
    except Exception:  # noqa: BLE001 - held unrecorded
        logger.debug("Could not record a locked test judged first", exc_info=True)


def _its_failing_locked_tests(state: Any, defect: Any) -> list[tuple[str, str, str]]:
    from app.acceptance.junit import tags_in
    from app.graph.workflow import _the_locked_tests_still_failing

    criteria = {tag for tag in tags_in(" ".join(str(getattr(defect, f, "") or "") for f in
                                                 ("description", "actual_behavior"))) if tag.startswith(("AC-", "CR-"))}
    if not criteria:
        return []
    return [(name, criterion, message) for name, criterion, message in _the_locked_tests_still_failing(state)
            if "missing from locked suite" not in name and criteria & set(tags_in(criterion))]


def _the_defect_s_text(defect: Any) -> str:
    parts = [str(getattr(defect, f, "") or "") for f in ("description", "actual_behavior", "reproduction_steps")]
    parts += [json.dumps(item) for item in getattr(defect, "evidence", None) or [] if isinstance(item, dict)]
    return "\n".join(parts)


def _unruled_ties(root: str | Path, failing_unit: Sequence[str], defect: Any) -> tuple[list[str], list[str]]:
    """(locked titles, unit keys) tied to a failing unit test this defect names, with no ruling yet."""
    text = _the_defect_s_text(defect)
    named = [key for key in failing_unit if _bare(key) and re.search(rf"(?<![\w]){re.escape(_bare(key))}(?![\w])", text)]
    if not named:
        return [], []
    titles: list[str] = []
    units: list[str] = []
    for entry in _links(root):
        tied = [k for k in named if any(_bare(k) == _bare(str(u)) for u in entry.get("unit") or [])]
        if not tied:
            continue
        for title in entry.get("locked") or []:
            if ruling_on(root, title) is None and title not in titles:
                titles.append(title)
                units += tied
    return titles, list(dict.fromkeys(units))


def before_the_fixer(state: Any, cycle: Any, index: int) -> dict[str, Any] | None:
    """The update holding the dispute before defect `index`'s fixer is sent, when its locked tests are to be judged
    first; else None. The defect is not passed over: after the dispute the round comes back to it. Never raises."""
    try:
        if state.get("pending_inner_thread_id"):
            return None
        from app.acceptance import mutation_guided, suite
        from app.sprint import failed_fix_tries

        defect = cycle.defects[index]
        root = state["repository"].root_path
        if mutation_guided.is_a_finding(defect) or not suite.is_locked(root):
            return None
        brief = str(getattr(state.get("document"), "text", "") or "")
        stage = f"defect_fix_{state.get('test_round', 0)}_{index}"
        failing = _its_failing_locked_tests(state, defect)
        # A test already ruled on is not sent again on the same evidence: the ruling stands.
        failing = [item for item in failing if ruling_on(root, item[0]) is None]
        from app.graph import judged_at_first_failure

        # Nor one a dispute judged on this product with this failure (LF.2577; all of them with its switch off).
        at_first, failing = failing, judged_at_first_failure.not_judged_yet(root, failing)
        # A test locked contested - the reading against the brief, confirmed in the texts, said it asserts a result
        # the brief never gives - goes to the dispute at its first failure, before any fixer (LF.2430).
        contested = {name: line for name, _, _ in failing if (line := contested_at_the_lock(root, name))}
        # So does one that wants a named control without the words the specification fixes for it, where the product
        # shows them: a fixer would take them out (LF.2471).
        from app.acceptance import fixed_page_text
        from app.agents.specification_rulings import _the_specification

        fixed_texts = _the_specification(state.get("technical_specification"), root) if failing else ""
        contested |= {name: line for name, _, message in failing
                      if name not in contested and (line := fixed_page_text.judged_first(fixed_texts, message))}
        tries = failed_fix_tries(cycle, index) if failing else 0
        if failing and (tries >= 1 or contested):
            names = [name for name, _, _ in failing] if tries >= 1 else list(contested)
            why = evidence(state, root, names, defect=defect)
            for name, line in contested.items():
                said = " ".join(line.split())[:MOST_EVIDENCE_CHARS]
                if contested_at_the_lock(root, name):
                    said = f"it was locked contested: {said}"
                if not any(line[:80] in item for item in why.get(name, [])):
                    why[name] = [*why.get(name, []), said]
            followed = _followed_the_specification(root, defect)
            broke = _unit_tests_a_change_broke(root, defect, names)
            for name in names:
                more = [*([followed] if followed else []),
                        *([f"an earlier change for it was put back or set aside for breaking the unit test(s) "
                           + ", ".join(f"`{_unit_key(u)}`" for u in broke[:3])] if broke else [])]
                if more:
                    why[name] = [*why.get(name, []), *more]
            if why and _may_be_held(state, list(why)):
                text = reason(root, brief, why, criteria=[c for _, c, _ in failing], unit=broke)
                _awaiting(root, list(why), why, broke)
                _note(state, stage, defect, index, "; ".join(f"{title_of(n)}: {w[0]}" for n, w in why.items()))
                logger.warning("Defect '%s': its locked test(s) %s are judged against the brief before a fixer is sent",
                               str(defect.description)[:80], ", ".join(title_of(n) for n in why))
                return _to_the_dispute(state, text)
        if (held := judged_at_first_failure.before_the_fixer(state, cycle, index, failing)) is not None:
            return held
        if at_first or not _links(root):
            return None
        from app.graph.workflow import _the_failing_unit_tests

        titles, units = _unruled_ties(root, _the_failing_unit_tests(str(root)), defect)
        if titles and _may_be_held(state, titles):
            why = {title: [f"a measured change showed it and the unit test(s) {', '.join(f'`{u}`' for u in units[:3])}"
                           " ask for opposite things, and no ruling says which the brief supports"] for title in titles}
            _awaiting(root, titles, why, units)
            _note(state, stage, defect, index, "; ".join(f"{t}: tied to {', '.join(units[:3])}" for t in titles))
            logger.warning("Defect '%s': its unit test(s) disagree with the locked test(s) %s; judged against the "
                           "brief before a fixer is sent", str(defect.description)[:80], ", ".join(titles))
            return _to_the_dispute(state, reason(root, brief, why, unit=units), contested=titles)
        return None
    except Exception:  # noqa: BLE001 - the fixer is sent, as before
        logger.debug("Could not judge a locked test before the fixer", exc_info=True)
        return None


def _to_the_dispute(state: Any, text: str, *, contested: Sequence[str] = (), **more: Any) -> dict[str, Any]:
    from app.graph.workflow import _handing_on

    return _handing_on(**{**more, "stage": "acceptance_dispute", "dispute_returns_to": "test_and_triage",
                          "fix_base_commit": "", "dispute_reason": text,
                          "dispute_contested": [title_of(name) for name in contested] or None})


def _judged_after_reverts(state: Any, cycle: Any, fixes: Sequence[tuple[int, Any, str]], broke: Sequence[str],
                          measured_as: str) -> dict[str, Any] | None:
    """The dispute's fields when fixes put back for breaking `broke` leave a locked test to be judged; else None.

    `fixes`: (defect index, its fix's answer, its stage) of each fix put back; `measured_as`: the stage the changes were
    measured under, which the ties they showed carry. Each locked test is judged once, with the evidence of every fix
    that broke it."""
    from app.acceptance import mutation_guided, suite
    from app.graph import what_a_revert_broke

    root = state["repository"].root_path
    fixes = [(index, result, stage) for index, result, stage in fixes
             if not mutation_guided.is_a_finding(cycle.defects[index])]
    locked = list(dict.fromkeys(str(item) for item in broke or () if str(item).startswith(_LOCKED)
                                and ruling_on(root, item) is None))
    if not fixes or not locked or not suite.is_locked(root):
        return None
    why: dict[str, list[str]] = {}
    for index, result, _ in fixes:
        found = evidence(state, root, locked, defect=cycle.defects[index], also=[result] if result is not None else [])
        for name, lines in found.items():
            why[name] = list(dict.fromkeys([*why.get(name, []), *lines]))
    titles = {title_of(n) for n in locked}
    units = list(dict.fromkeys(u for entry in _links(root) if entry.get("stage") == measured_as
                               and titles & set(entry.get("locked") or []) for u in entry.get("unit") or []))
    cites = list(dict.fromkeys(" ".join(_field(result, "decisions"))[:MOST_EVIDENCE_CHARS]
                               for _, result, _ in fixes if _cites(" ".join(_field(result, "decisions")))))
    for name in locked:
        more = [*(f"the change put back cites the specification or the brief: {did}" for did in cites),
                *([f"the change put back made the failing unit test(s) {', '.join(f'`{u}`' for u in units[:3])} "
                   "pass"] if units else [])]
        if more:
            why[name] = list(dict.fromkeys([*why.get(name, []), *more]))
    if not why or not _may_be_held(state, list(why)):
        return None
    changes = []
    for index, _, stage in fixes:
        reverts = what_a_revert_broke._reverts(root, cycle.defects[index])
        if reverts and reverts[-1].get("stage") == stage and reverts[-1].get("diff"):
            changes.append(str(reverts[-1]["diff"]))
    brief = str(getattr(state.get("document"), "text", "") or "")
    text = reason(root, brief, why, unit=units, change="\n".join(changes))
    _awaiting(root, list(why), why, units)
    for index, _, stage in fixes:
        _note(state, stage, cycle.defects[index], index, "; ".join(f"{title_of(n)}: {w[0]}" for n, w in why.items()))
    logger.warning("%d fix(es) put back for breaking the locked test(s) %s; they are judged against the brief now",
                   len(fixes), ", ".join(title_of(n) for n in why))
    return {"stage": "acceptance_dispute", "dispute_returns_to": "test_and_triage", "fix_base_commit": "",
            "dispute_reason": text, "dispute_contested": [title_of(name) for name in why]}


def after_a_revert(state: Any, cycle: Any, index: int, broke: Sequence[str], fix_result: Any, stage: str,
                   update: dict[str, Any]) -> dict[str, Any] | None:
    """The update holding the dispute after a fix was put back for breaking a locked test that is to be judged; else
    None. `cycle` is the remediation with the revert noted; `update`, the fix's update so far. Never raises."""
    try:
        fields = _judged_after_reverts(state, cycle, [(index, fix_result, stage)], broke, stage)
        if fields is None:
            return None
        from app.graph.workflow import _handing_on

        return _handing_on(**{**update, "remediation": cycle, "defect_cursor": index + 1, **fields})
    except Exception:  # noqa: BLE001 - the revert stands, as before
        logger.debug("Could not judge a locked test after a revert", exc_info=True)
        return None


def after_a_batch_revert(state: Any, cycle: Any, put_back: Sequence[tuple[int, str]], broke: Sequence[str],
                         batch_stage: str) -> dict[str, Any] | None:
    """The dispute's fields (stage, reason, contested tests) after fixes of a batch were put back for breaking a locked
    test that is to be judged; else None. `put_back`: (defect index, its fix stage) of each fix put back;
    `batch_stage`: the stage the batch was measured under. Each locked test is judged once. Never raises."""
    try:
        outputs = state.get("specialist_outputs") or {}
        return _judged_after_reverts(state, cycle, [(index, outputs.get(stage), stage) for index, stage in put_back],
                                     broke, batch_stage)
    except Exception:  # noqa: BLE001 - the revert stands, as before
        logger.debug("Could not judge a locked test after a batch was put back", exc_info=True)
        return None


def contested_entries(state: Any, failing: Sequence[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    """(name, criterion, how it stands) for each contested locked test the dispute judges beside the failing ones: one
    the last measurement shows passing, under its measured name. Never raises."""
    try:
        wanted = [str(t) for t in state.get("dispute_contested") or [] if str(t).strip()]
        if not wanted:
            return []
        from app.acceptance import suite

        saved = suite.last_result(state["repository"].root_path) or {}
        failing_titles = {title_of(name) for name, _, _ in failing}
        found: dict[str, tuple[str, str, str]] = {}
        for cid, criterion in (saved.get("criteria") or {}).items():
            if not isinstance(criterion, dict):
                continue
            for test in criterion.get("tests") or []:
                name = str((test or {}).get("name") or "") if isinstance(test, dict) else ""
                title = title_of(name)
                if title in wanted and title not in failing_titles and test.get("outcome") == "passed":
                    text = f"{cid}: {criterion.get('text', '')}"
                    old = found.get(name)
                    found[name] = (name, f"{old[1]}; {text}" if old and text not in old[1] else text, PASSES_NOW)
        return list(found.values())
    except Exception:  # noqa: BLE001 - only the failing tests are judged, as before
        logger.debug("Could not read the contested locked tests", exc_info=True)
        return []


def contested_in(state: Any, judged: Sequence[tuple[str, str, str]]) -> list[str]:
    """The names of `judged` the dispute was held to judge as contested: whether the last measurement shows them
    passing, or failing on a change since put back. Never sent to the run-alone check: there the product as it is
    passes them, which says nothing of whether the brief supports them."""
    wanted = {title_of(t) for t in state.get("dispute_contested") or [] if str(t).strip()}
    return [name for name, _, _ in judged if title_of(name) in wanted]


def held_for_a_ruling(root: str | Path | None, keys: Iterable[str]) -> str:
    """Why the unit tests `keys` (one file's failing tests) are not rewritten beside a green suite: one is tied to a
    locked test with no ruling yet, or a ruling says the brief supports it against the locked test; "" when none is.
    """
    try:
        for key in keys:
            for entry in _links(root):
                if not any(_bare(key) == _bare(str(u)) for u in entry.get("unit") or []):
                    continue
                for title in entry.get("locked") or []:
                    ruled = ruling_on(root, title)
                    if ruled is None:
                        return (f"`{_unit_key(key)}` asks for the opposite of the locked test `{title}`, and no ruling "
                                "says which the brief supports")
                    if ruled.get("supports") == SUPPORTS_THE_OTHER_SIDE:
                        return f"the ruling says the brief supports `{_unit_key(key)}` against the locked test `{title}`"
        return ""
    except Exception:  # noqa: BLE001 - nothing held
        return ""


__all__ = ["ASKED", "HELD", "OPENING", "PASSES_NOW", "RECORD_KIND", "RULINGS", "SUPPORTS_THE_LOCKED_TEST",
           "SUPPORTS_THE_OTHER_SIDE", "after_a_batch_revert", "after_a_revert", "before_the_fixer", "contest_at_the_lock", "contest_what_was_put_back",
           "contested_at_the_lock", "contested_entries", "contested_in", "evidence",
           "held_for_a_ruling", "link", "link_a_candidate", "link_a_kept_fix", "link_a_revert", "names_the_test",
           "reason", "rule", "ruling_on", "the_brief_s_sentences", "title_of"]
