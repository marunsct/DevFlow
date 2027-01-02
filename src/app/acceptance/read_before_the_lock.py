"""Tests no right product passes, or that read their result too early, found in the suite's code before its first lock.

Each was locked on a measured run and found again only after a build, by a fix round, a dispute or a product given up:

- a control's whole text expected to be a number alone, where the specification gives it words around the number
  (LF.2476);
- records narrowed by a text none of the values the test writes holds (LF.2482);
- a wait for a word the text the item was found by already holds, so the wait is over before the step before it has
  done anything (LF.2482);
- a form sent without the one field a create refuses to go without (LF.2482);
- a test for a criterion about the suite itself that starts the suite again (LF.2484, `about_the_suite`).

A finding sends the suite back once: the same one about the same test is never raised again, whatever the repair left.
Nothing is raised on a suite that was locked before - a failing test of it goes to the dispute, which has a
measurement to judge by. `first_steps_that_differ` is advice for the QA lead and sends nothing back.
"""
from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

#: The findings raised already, by check, file, test and what the test holds the product to.
RAISED = ".harness/read-before-the-lock.json"
ABOUT_THE_TEST = "This is about the test, not the product."
#: What an assertion after a form is sent says when the test wants it refused.
_A_REFUSAL = re.compile(r"\b(?:required|missing|must|cannot|can't|invalid|error|refused|alert|enter)\b|\(none\)", re.I)
MOST_FINDINGS = 6


def _numbers_alone(reading: Any, text: str, helpers: str, specification: str) -> list[tuple[int, str, str, str]]:
    from app.acceptance.fixed_by_the_specification import labelled_number

    found = []
    for line, title, control in reading.numbers_expected_alone(text, helpers):
        if fixed := labelled_number(specification, control):
            found.append((line, title, control, (
                f"expects the whole text of \"{control}\" to be a number alone, and the specification gives it the text "
                f"`{fixed}`: a product built to the specification fails it. Expect the whole text as the specification "
                "writes it, with the number in its place")))
    return found


def _markers(reading: Any, text: str, helpers: str, specification: str) -> list[tuple[int, str, str, str]]:
    return [(line, title, marker, (
        f"narrows what it reads to the records whose text holds \"{marker}\", and no value the test writes holds it "
        f"(\"{sent}\" does not): it finds none of its own records, whatever the product does. Write the marker whole "
        "into every name the test creates and expects to find"))
        for line, title, marker, sent in reading.markers_no_value_holds(text)]


def _waits(reading: Any, text: str, helpers: str, specification: str) -> list[tuple[int, str, str, str]]:
    return [(line, title, word, (
        f"waits for \"{word}\", ignoring case, in an item it found by its own text \"{own}\", which holds that word "
        "already: the wait is over before the step before it has changed anything, and what follows reads too early. "
        "Give the test's own data a text without that word, or wait for the word where the product shows the change"))
        for line, title, word, own in reading.waits_its_own_text_meets(text, helpers)]


def _fields(reading: Any, text: str, helpers: str, specification: str) -> list[tuple[int, str, str, str]]:
    from app.acceptance.fixed_by_the_specification import field_never_given

    found = []
    for form in reading.forms_sent(text):
        if _A_REFUSAL.search(form.said):
            continue
        name, create = field_never_given(specification, form.fields)
        if name:
            found.append((form.line, form.title, f"{form.press} {name}", (
                f"fills {', '.join(form.fields)} and uses \"{form.press}\", and never gives a value for `{name}`, which "
                f"`{create}` refuses to go without in the specification: the form is refused. Fill that field too, by "
                "the label the specification gives it")))
    return found


#: Each check by the name its findings are recorded under.
CHECKS: dict[str, Callable[[Any, str, str, str], list[tuple[int, str, str, str]]]] = {
    "numbers_expected_without_their_label": _numbers_alone,
    "markers_no_value_holds": _markers,
    "waits_its_own_text_meets": _waits,
    "forms_sent_without_a_required_field": _fields,
}


def _read_files(root: Path) -> list[tuple[str, Any, str, str]]:
    """(path, its reading, its text, the text of the suite's files that are not tests) for each file read."""
    from app.acceptance import suite
    from app.stacks.languages import readings_before_the_lock_by_suffix

    readings = readings_before_the_lock_by_suffix()
    texts = {path: path.read_text(encoding="utf-8", errors="replace") for path in suite.suite_files(root)
             if path.suffix.lower() in readings}
    helpers = "\n".join(text for path, text in texts.items() if not re.search(r"^\s*(?:test|it)\b[.(]", text, re.M))
    return [(path.relative_to(root).as_posix(), readings[path.suffix.lower()], text, helpers)
            for path, text in texts.items()]


def findings(root: str | Path, specification: str) -> dict[str, list[str]]:
    """What each check says of the suite as written, by the check's name; each finding raised once. {} for a suite
    locked before, and for one it cannot read. Never raises."""
    try:
        from app.acceptance import suite

        base = Path(root)
        if suite.is_locked(base) or suite.is_being_repaired(base):
            return {}
        try:
            raised = set(json.loads((base / RAISED).read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            raised = set()
        found: dict[str, list[str]] = {}
        new: list[str] = []
        for path, reading, text, helpers in _read_files(base):
            for check, read in CHECKS.items():
                said: dict[str, tuple[list[int], str, str]] = {}
                for line, title, held_to, what in read(reading, text, helpers, specification):
                    key = "|".join((check, path, title, held_to))
                    if key in raised:
                        continue
                    new.append(key)
                    # One finding for each thing a file's tests get wrong, with every line that does.
                    lines = said.setdefault(what, ([], title, what))[0]
                    if line not in lines:
                        lines.append(line)
                for lines, title, what in said.values():
                    found.setdefault(check, []).append(
                        f"`{path}` line{'(s)' if len(lines) > 1 else ''} {', '.join(map(str, lines))} (`{title.rstrip(chr(92))}`) "
                        f"{what}. {ABOUT_THE_TEST}")
        from app.acceptance import about_the_suite

        for name, what in about_the_suite.findings(base):
            key = f"tests_that_run_their_own_suite|{name}"
            if key not in raised:
                new.append(key)
                found.setdefault("tests_that_run_their_own_suite", []).append(what)
        if new:
            (base / RAISED).parent.mkdir(parents=True, exist_ok=True)
            (base / RAISED).write_text(json.dumps(sorted(raised | set(new)), indent=1) + "\n", encoding="utf-8")
        return {check: lines[:MOST_FINDINGS] for check, lines in found.items()}
    except Exception:  # noqa: BLE001 - a check that cannot read the suite finds nothing
        logger.debug("Could not read the suite before its lock", exc_info=True)
        return {}


def first_steps_that_differ(root: str | Path) -> list[str]:
    """Advice for the QA lead and for a dispute, one line for each file: tests that fill the same fields on the page as
    it opens and then use different controls.

    Measured on one run: the specification had two forms, one shown at a time, with a link between them. Every page
    test filled the fields as the page opened and used the control of the form it wanted, so no product with two plain
    forms could pass them all; ten of eleven failures stopped there, two disputes called none wrong and the product was
    bent to the tests. One form with two controls is as right, so the specification decides."""
    used: dict[tuple[str, ...], dict[str, dict[str, list[int]]]] = {}
    for path, reading, text, _ in _read_files(Path(root)):
        for form in reading.forms_sent(text):
            if form.first and len(form.fields) > 1:
                used.setdefault(tuple(sorted(form.fields)), {}).setdefault(path, {}).setdefault(
                    form.press, []).append(form.line)
    said = []
    for fields, files in used.items():
        controls = list(dict.fromkeys(press for by_press in files.values() for press in by_press))
        for path, by_press in files.items() if len(controls) > 1 else ():
            here = "; ".join(f"line(s) {', '.join(map(str, lines))} use \"{press}\"" for press, lines in by_press.items())
            said.append(
                f"`{path}` fills {' and '.join(fields)} on the page as it opens and then uses a control: {here}. The "
                f"suite's tests go on from those same fields to {' and '.join(f'"{press}"' for press in controls)}. Read "
                "what the specification says is shown on opening. Where it shows one form at a time, a test of the other "
                "form first needs the step that shows it, or no product passes them all; where one form holds these "
                "controls, the tests are right.")
    return said[:MOST_FINDINGS]
