"""Whether a page was designed at all, by checks that need no eyes.

Nothing measured how a product looks. The acceptance suite, the milestone
review and the benchmark's hidden tests all check function, so a page in the
browser's own defaults passed every one of them. Measured over the last 26
stored products: 20 shipped the scaffold's stylesheet untouched by any stage -
a reset of box sizing, the font and the page width, and nothing designed.

Two checks a script can make without judging taste: whether anything styles the
page beyond the scaffold's reset, and - for a brief that asks for phones -
whether the page fits a phone's width. The harness's page probe measures the
second (`app.stacks.packs._javascript.page_check`); a reviewer that can see
judges the rest from its screenshots.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

#: Product kinds whose interface is a page.
_A_PAGE = frozenset({"browser_app", "fullstack"})

#: Directories a product's own styles are never in.
_NOT_THE_PRODUCT = frozenset({"node_modules", "test-results", "dist", "build", ".harness", "coverage"})

#: A brief that asks for the product to work on small screens.
_SMALL_SCREENS = re.compile(
    r"\b(?:responsive|mobile|phones?|smartphones?|small[- ]screens?|tablets?|narrow (?:screens?|viewports?))\b",
    re.I,
)


def asks_for_small_screens(brief_text: str) -> bool:
    """Whether the brief asks for the product to work on a phone's screen."""
    return bool(_SMALL_SCREENS.search(brief_text or ""))


#: A sentence about something a person operates on a page.
_A_CONTROL = re.compile(
    r"\b(?:field|text ?area|box|button|checkbox|check box|link|menu|tab|switch|toggle|select|"
    r"drop-?down|input|control|radio|slider|combo ?box)e?s?\b",
    re.I,
)

#: The names a sentence gives: `labelled "Title"`, `named "All", "Active" and "Completed"`.
_GIVES_NAMES = re.compile(
    r"""\b(?:labell?ed|named|titled)\s+((?:["“][^"”\n]{1,60}["”](?:\s*(?:,|\band\b|\bor\b)\s*)*)+)""",
    re.I,
)
_A_QUOTED_NAME = re.compile(r"""["“]([^"”\n]{1,60})["”]""")


def controls_the_brief_names(brief_text: str) -> list[str]:
    """Every name the brief gives a control a person operates, in order, once each.

    Read from sentences that are about a control (a field, a box, a link ...)
    and give it a quoted name: `a text field labelled "Title"`, `three
    buttons named "All", "Active" and "Completed"`. A product that gives the
    control another name, or none, is not the product the brief describes - and
    a test that finds it some other way cannot tell the two apart.
    """
    names: list[str] = []
    for sentence in re.split(r"\n+|(?<=[.;!?])\s+", brief_text or ""):
        if not _A_CONTROL.search(sentence):
            continue
        for run in _GIVES_NAMES.finditer(sentence):
            for name in _A_QUOTED_NAME.findall(run.group(1)):
                name = name.strip()
                if name and name not in names:
                    names.append(name)
    return names


#: What the brief says a named control does, straight after its name: `named "Delete" that removes it`.
_ITS_EFFECT = re.compile(r"""\s*,?\s*(?:that|which)\s+([^.;\n]+)""", re.I)


def controls_the_brief_gives_an_effect(brief_text: str) -> list[tuple[str, str]]:
    """(name, the brief's sentence) for each control the brief names and says, in the same breath, what it does.

    `a button named "Delete" that removes it`, `a box labelled "Done" that marks it complete`. A control whose effect
    names another control (`that shows a field labelled "Edit title"`) brings up more to operate, so it is not one.
    """
    found: list[tuple[str, str]] = []
    for sentence in re.split(r"\n+|(?<=[.;!?])\s+", brief_text or ""):
        if not _A_CONTROL.search(sentence):
            continue
        for run in _GIVES_NAMES.finditer(sentence):
            names = [name.strip() for name in _A_QUOTED_NAME.findall(run.group(1)) if name.strip()]
            effect = _ITS_EFFECT.match(sentence, run.end())
            if len(names) != 1 or effect is None or _A_QUOTED_NAME.search(effect.group(1)):
                continue
            if not any(_same(names[0], name) for name, _ in found):
                found.append((names[0], " ".join(sentence.split()).lstrip("-*+ ")))
    return found


def names_the_brief_quotes(brief_text: str) -> set[str]:
    """Every quoted text of the brief, folded to lower case with its spaces evened: what the brief names at all."""
    return {" ".join(name.split()).casefold() for name in _A_QUOTED_NAME.findall(brief_text or "") if name.strip()}


#: Words letting a person move a thing from any of its values to any other, in one step: `any status to any other`,
#: `from any stage to any other`, `between any two`, `in either direction`, `back and forth`.
_FREE_MOVES = re.compile(
    r"\bany\s+(?:[a-z-]+\s+){0,2}?(?:to|into)\s+any\b|\bbetween\s+any\b|\bin\s+(?:any|either)\s+direction\b"
    r"|\bback\s+and\s+forth\b",
    re.I,
)
#: A quoted value is a few words, not a sentence.
_MOST_WORDS_IN_A_VALUE = 4
#: With two values, a control that swaps them is already a move from either to the other.
FEWEST_FREE_VALUES = 3


def values_the_brief_lets_move_freely(brief_text: str) -> tuple[list[str], str]:
    """(the values, the brief's sentence) when the brief lets a person move a thing from any of its values to any
    other; ([], "") when it does not, or names fewer than `FEWEST_FREE_VALUES` of them.

    The values are the short quoted texts of the paragraph that says so - `A new book starts as "want to read". I can
    move it to "reading" and then to "finished" ... any status to any other is fine.` - leaving out the names it gives
    controls. Quoted only: a brief that names its values without quotes asks nothing here, by design (a value read
    wrong would hold a right product to it). Lines are evened first, since a brief wraps inside a quote.
    """
    controls = {" ".join(name.split()).casefold() for name in controls_the_brief_names(brief_text)}
    for paragraph in re.split(r"\n\s*\n", brief_text or ""):
        flat = " ".join(paragraph.split())
        said = _FREE_MOVES.search(flat)
        if said is None:
            continue
        values: list[str] = []
        for quoted in _A_QUOTED_NAME.findall(flat):
            value = " ".join(quoted.split()).strip(" .,;:!?")
            folded = value.casefold()
            if (value and len(value.split()) <= _MOST_WORDS_IN_A_VALUE and folded not in controls
                    and folded not in (known.casefold() for known in values)):
                values.append(value)
        if len(values) >= FEWEST_FREE_VALUES:
            sentences = re.split(r"(?<=[.;!?])\s+", flat)
            sentence = next((s for s in sentences if _FREE_MOVES.search(s)), flat)
            return values, sentence.lstrip("-*+ ")
    return [], ""


def a_value_said(text: str, values: list[str]) -> str:
    """The value of `values` that `text` says as whole words (the longest when it says more than one), else ""."""
    folded = " ".join(str(text or "").split()).casefold()
    said = [value for value in values
            if re.search(r"(?<![\w-])" + re.escape(" ".join(value.split()).casefold()) + r"(?![\w-])", folded)]
    return max(said, key=len) if said else ""


#: A text saying values are gone through in a fixed order: `cycles`, `steps through`, `rotates through`, `the next
#: status in order`. A noun ("the status cycle control", "lifecycle") is not one.
_A_FIXED_ORDER = re.compile(
    r"(?<![\w-])cycl(?:es|ed|ing)\b|(?<![\w-])cycle\s+(?:through|between|among|from)\b|\bsteps?\s+through\b|\brotat(?:e|es|ed|ing)\s+(?:through|between|among)\b"
    r"|\bnext\s+(?:status|state|stage|step|value|one)\s+in\s+(?:order|turn|sequence)\b|\badvanc(?:e|es|ed|ing)\s+"
    r"(?:it\s+|them\s+|the\s+\w+\s+)?to\s+the\s+next\b",
    re.I,
)


def a_fixed_order_through(values: list[str], text: str) -> list[str]:
    """Each sentence of `text` that moves through two or more of `values` in a fixed order (LF.2063).

    `Clicking status button cycles: 'want to read' -> 'reading' -> 'finished' -> 'want to read'.` A sentence that
    itself lets the values move freely, or says "any", is not one: it describes the moves the brief allows.
    """
    found = []
    for line in str(text or "").splitlines():
        for sentence in re.split(r"(?<=[.;!?])\s+", " ".join(line.split())):
            if not _A_FIXED_ORDER.search(sentence) or _FREE_MOVES.search(sentence) or re.search(r"\bany\b", sentence, re.I):
                continue
            named = {value for value in values if a_value_said(sentence, [value])}
            if len(named) >= 2 and sentence not in found:
                found.append(sentence.lstrip("-*+ "))
    return found


def _same(one: str, other: str) -> bool:
    return " ".join(one.split()) == " ".join(other.split())


def _the_product_s(base: Path, pattern: str) -> list[Path]:
    from app.analysis.walk import files_under

    return [
        path for path in files_under(base, _NOT_THE_PRODUCT, pattern)
        if not any(part in _NOT_THE_PRODUCT for part in path.relative_to(base).parts)
    ]


def nobody_styled_it(repo_root: str | Path | None) -> str:
    """The scaffold's stylesheet when it is all that styles a page, else "". Never raises.

    Styled means any of: a stylesheet the scaffold did not write, the
    scaffold's own changed, or a `<style>` block in a page. A product that is
    not a page, or a workspace no pack scaffolded, is never called unstyled.
    """
    try:
        from app.stacks import contract

        found = contract.the_pack(repo_root)
        if found is None:
            return ""
        pack, record = found
        if pack.kind not in _A_PAGE:
            return ""
        base = Path(repo_root) / str(record.get("project") or "")
        scaffolded = {path: text for path, text in pack.files.items() if path.endswith(".css")}
        if not scaffolded or not base.is_dir():
            return ""
        for sheet in _the_product_s(base, "*.css"):
            relative = sheet.relative_to(base).as_posix()
            if relative not in scaffolded:
                return ""
            if not _same(sheet.read_text(encoding="utf-8", errors="replace"), scaffolded[relative]):
                return ""
        for page in _the_product_s(base, "*.html"):
            if re.search(r"<style\b", page.read_text(encoding="utf-8", errors="replace"), re.I):
                return ""
        return f"{record.get('project')}/{sorted(scaffolded)[0]}"
    except Exception:  # noqa: BLE001 - a check that cannot be made says nothing
        return ""


def named_controls_disabled_on_load(brief_text: str, shows: str) -> list[str]:
    """The controls the brief names that the page, as it loads, shows disabled.

    `shows` is the page's accessibility tree as the page check records it
    (`- button "Name" [disabled]`). Measured on one run: the interface design
    disabled the brief's "add" control until its required field held text; the
    product refused nothing, because nothing could be tried, and the customer's
    check that an empty entry is refused timed out waiting for the control.
    """
    disabled = []
    for name in controls_the_brief_names(brief_text):
        quoted = f'"{name}"'
        if any(quoted in line and "[disabled" in line for line in (shows or "").splitlines()):
            disabled.append(name)
    return disabled


#: The product's own page and script files, where a control is marked or set disabled.
_PAGE_SOURCES = frozenset({".html", ".htm", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".vue", ".svelte"})
_NOT_ITS_OWN = frozenset({"tests", "test", "__tests__", "acceptance", "e2e", "spec"})
#: `disabled` as an attribute or property - `<button disabled>`, `.disabled = `, `disabled={...}`,
#: `setAttribute('disabled'` - and not `aria-disabled` or a longer word.
_DISABLES = re.compile(r"(?<![\w-])disabled(?![\w-])")


def _product_lines(repo_root: str | Path | None, suffixes: frozenset[str], matches: Any, most: int) -> list[str]:
    """`path:line: text` for the product's lines that `matches`, in files with `suffixes`; tests and hidden folders
    skipped. Never raises."""
    try:
        from app.analysis.walk import files_under

        base = Path(repo_root or "")
        if not base.is_dir():
            return []
        found: list[str] = []
        for path in sorted(files_under(base, _NOT_THE_PRODUCT, "*", skip_hidden=True)):
            relative = path.relative_to(base)
            if path.suffix.lower() not in suffixes or any(part in _NOT_ITS_OWN for part in relative.parts):
                continue
            if re.search(r"\.(?:spec|test)\.[a-z]+$", path.name):
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if matches(line):
                    found.append(f"{relative.as_posix()}:{number}: {line.strip()[:120]}")
                    if len(found) >= most:
                        return found
        return found
    except Exception:  # noqa: BLE001 - a hint that cannot be found says nothing
        return []


_STYLE_SOURCES = _PAGE_SOURCES | {".css", ".scss", ".sass", ".less"}
#: The last `#id` or `.class` of a selector axe reports: `main > ul#task-list li.empty-state` -> `empty-state`.
_A_NAMED_PART = re.compile(r"[#.]([A-Za-z_][\w-]*)")


def where_selectors_are_defined(repo_root: str | Path | None, selectors: list[str], most: int = 10) -> list[str]:
    """`path:line: text` for the product's lines that name the id or class each of `selectors` ends in.

    Measured over 30 runs: accessibility defects carried no files and 0 of 10 attempts fixed one - a colour-contrast
    fix went to a script, not the stylesheet that sets the colour. The selectors axe reports name the element; the
    lines that define its id or class are where it is made and styled.
    """
    names = []
    for selector in selectors or []:
        parts = _A_NAMED_PART.findall(str(selector))
        if parts and parts[-1] not in names:
            names.append(parts[-1])
    if not names:
        return []
    pattern = re.compile(r"(?<![\w-])(?:" + "|".join(re.escape(name) for name in names) + r")(?![\w-])")
    return _product_lines(repo_root, _STYLE_SOURCES, pattern.search, most)


def where_controls_are_disabled(repo_root: str | Path | None, most: int = 8) -> list[str]:
    """`path:line: text` for each line of the product's page and script files that disables a control. Never raises.

    Measured on one run: the disabled-on-load defect named the control but no file, and three fixers in a row
    read it as "disable it in more cases" - each fix made the control disabled for blank text too, broke the
    product's own empty-entry tests and was reverted, and the run shipped with the control disabled.
    """
    return _product_lines(repo_root, _PAGE_SOURCES, _DISABLES.search, most)


#: A control in the page check's accessibility tree: `- button "All (0)"`, its role and its name.
_A_SHOWN_CONTROL = re.compile(r'^\s*-\s+([a-z]+)\s+"([^"\n]{1,120})"', re.M)


def named_controls_renamed(brief_text: str, shows: str) -> list[tuple[str, str]]:
    """(the brief's name, the name the page gives it) for each control the page shows under another name.

    A control counts as renamed when no control on the page has the brief's name exactly and one has a name that
    holds it as a whole word: the brief's "All" shown as "All (0)". Measured on one run: the filters read "All (0)",
    "Active (0)" and "Completed (0)", the suite found them some other way, and every customer check that asked for
    "All", "Active" or "Completed" by name timed out. A name the page does not show at all - a control that appears
    only once there are records - is not judged here; `controls_renamed_in_the_page_s_code` reads the page's code
    for it.
    """
    shown = [(role, " ".join(name.split())) for role, name in _A_SHOWN_CONTROL.findall(shows or "")]
    renamed: list[tuple[str, str]] = []
    for name in controls_the_brief_names(brief_text):
        if any(_same(name, other) for _, other in shown):
            continue
        word = re.compile(rf"(?<![\w]){re.escape(name)}(?![\w])", re.I)
        holding = [other for _, other in shown if word.search(other)]
        if holding:
            renamed.append((name, holding[0]))
    return renamed


#: An accessible-name override and what it is set to: the attribute (`aria-label="..."`), a binding of it
#: (`aria-label={...}`, `:aria-label="..."`, `[attr.aria-label]="..."`), a call (`setAttribute('aria-label', ...)`),
#: the property (`.ariaLabel = ...`) or an object's key (`'aria-label': ...`). Not `aria-labelledby`, and not a
#: selector that reads one (`[aria-label="..."]`).
_A_LABEL_SET = re.compile(
    r"""(?:\[(?:attr\.)?aria-label\]|(?<![\w\[-])(?:aria-label|ariaLabel))(?![\w-])["']?\s*(?:=(?!=)|:|,)\s*"""
)
#: What opens a value before its text: a binding's brace, a quote, a template's backtick, `${`, a parenthesis.
_OPENS_A_VALUE = re.compile(r"""^[\s{("'`$]*""")
#: What closes a value's text, and a concatenation that adds to it after: `'Edit ' + entry.title`.
_CLOSES_A_VALUE = re.compile(r"""^\s*(?:["'`}\])]|$)""")
_ADDS_TO_IT = re.compile(r"""^\s*["'`]\s*\+""")


def the_brief_s_name_an_aria_label_extends(line: str, names: list[str]) -> str:
    """The name of `names` that an accessible-name override on `line` starts with and adds to, else "".

    `setAttribute('aria-label', `Edit ${entry.title}`)` extends "Edit"; `aria-label="Edit"` is "Edit" exactly and
    extends nothing. Where the value is another of `names` exactly ("Edit title" beside "Edit"), it extends nothing.
    """
    longest_first = sorted({name for name in names if name.strip()}, key=len, reverse=True)
    for found in _A_LABEL_SET.finditer(line or ""):
        value = line[found.end():]
        value = value[_OPENS_A_VALUE.match(value).end():]
        for name in longest_first:
            if not value.startswith(name) or re.match(r"\w", value[len(name):len(name) + 1]):
                continue
            rest = value[len(name):]
            if not _CLOSES_A_VALUE.match(rest) or _ADDS_TO_IT.match(rest):
                return name
            break
    return ""


def controls_renamed_in_the_page_s_code(
    brief_text: str, shows: str, repo_root: str | Path | None, most: int = 8,
) -> list[tuple[str, str, str]]:
    """(the brief's name, `path:line`, the line as written) for each override in the product's page and script
    files that gives a control the brief names a longer accessible name - `aria-label` set to the name and more.

    `aria-label` replaces the name a control's text gives it, so the control is no longer found by the brief's name.
    Measured on one run: each record's "Edit" and "Delete" read so on the page, with `aria-label` set to the name
    and the record's title; three hidden checks asking for "Edit" by name timed out or matched several, and no
    defect was raised, because `named_controls_renamed` reads the page as loaded, before any record exists. A name a
    control on the page already has exactly is not judged here. Never raises.
    """
    names = controls_the_brief_names(brief_text)
    if not names:
        return []
    shown = [" ".join(name.split()) for _, name in _A_SHOWN_CONTROL.findall(shows or "")]
    judged = [name for name in names if not any(_same(name, other) for other in shown)]
    extended: list[str] = []

    def renames(line: str) -> bool:
        name = the_brief_s_name_an_aria_label_extends(line, names)
        if name and name in judged:
            extended.append(name)
            return True
        return False

    found = _product_lines(repo_root, _PAGE_SOURCES, renames, most)
    renamed: list[tuple[str, str, str]] = []
    for name, entry in zip(extended, found):
        where, _, written = entry.partition(": ")
        renamed.append((name, where, written))
    return renamed


__all__ = [
    "a_fixed_order_through",
    "a_value_said",
    "asks_for_small_screens",
    "controls_renamed_in_the_page_s_code",
    "controls_the_brief_names",
    "named_controls_disabled_on_load",
    "named_controls_renamed",
    "where_controls_are_disabled",
    "where_selectors_are_defined",
    "nobody_styled_it",
    "values_the_brief_lets_move_freely",
]
