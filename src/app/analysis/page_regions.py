"""A list, table or region the interface contract names on a page is there in every state, with no records too
(LF.2144).

Measured on a medium full-stack run's workspace, copied and run again without a model: the interface contract named
`page /<path> region "<Name> list"`. The page gave that name to an element with the role `list`, and drew no such
element at all while there were no records, so ten locked page tests found nothing. The fix loop never saw it, because
the suite's own faults failed those tests first, and nothing else compared the page with the contract's regions before
release. The release probe's bare visit cannot pass a sign-in.

Two readings, neither needing a model or a sign-in:
- the page check's tree (`playwright.setup.mjs` loads the page once with nothing driving it, before any test makes a
  record). When the tree shows at least half of the other controls the contract names on the region's page, that view
  is what was loaded, and a region it does not show is missing while there are no records;
- the page's code. When the contract's name is given (`aria-label`, `title`) only to elements of another role - a
  `list` where the contract names a `region` - no locator by role and name finds it, in any state.

Always on: each reading reports only a line of the contract the page does not keep. Which roles hold records is a fact
of ARIA, the same for every stack that draws a page; the element-to-role table is HTML's own.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

#: Roles of an element that holds a page's records, and so has a state with none.
HOLDS_RECORDS = frozenset({"region", "list", "table", "grid", "listbox", "feed"})

#: How the defect begins; the words before its first colon are its kind (`workflow._the_kind_of_page_finding`).
REGIONS_NOT_KEPT = "A list, table or region the interface contract names is not on the page in every state:"

#: The role an HTML element has of itself. Any other lower-case element is `generic`, which no role locator finds; an
#: element written with a capital or a dash is a component whose role is not known here.
_IMPLICIT_ROLES = {
    "section": "region", "ul": "list", "ol": "list", "menu": "list", "table": "table", "nav": "navigation",
    "main": "main", "form": "form", "aside": "complementary", "article": "article", "header": "banner",
    "footer": "contentinfo", "fieldset": "group", "dialog": "dialog", "li": "listitem", "select": "combobox",
    "textarea": "textbox", "input": "textbox", "a": "link", "img": "img",
    **{f"h{level}": "heading" for level in range(1, 7)},
}
#: Roles a bare visit cannot show: a message shown after an action.
_SHOWN_AFTER_AN_ACTION = frozenset({"alert", "status"})
#: A role and its name in the page check's tree: `- region "Note list":`.
_A_SHOWN_ELEMENT = re.compile(r'^\s*-\s+([a-z]+)\s+"([^"\n]{1,120})"', re.M)
#: An opening tag's start: `<section`, `<div`, `<NoteList`.
_A_TAG = re.compile(r"<([A-Za-z][\w.:-]*)")
#: A role written on an element: `role="list"`, `role={'list'}`, `:role="'list'"`.
_A_WRITTEN_ROLE = re.compile(r"\brole\]?\s*=\s*\{?\s*[\"'`][\"'`]?\s*([a-z]+)")
#: A name given by reference to another element; the region may be named so, and is then not judged from the code.
_LABELLED_BY = re.compile(r"\baria-labelledby\]?\s*=", re.I)
#: An element of the page check's tree that has a role and no name: `- list:`, `- list`.
_A_SHOWN_ELEMENT_WITHOUT_A_NAME = re.compile(r"^\s*-\s+([a-z]+)\s*(?::|\[|$)", re.M)
#: A name written as markup writes an id, and never as a person reads one: `entries-list`, `note_rows`, `entries`.
_WRITTEN_LIKE_AN_ID = re.compile(r"[a-z][a-z0-9]*(?:[-_][a-z0-9]+)*")
#: How far before a name its element's tag may start.
_MOST_TAG = 800


def _plain(name: Any) -> str:
    return " ".join(str(name or "").split()).lower()


def _a_name_given(name: str) -> re.Pattern[str]:
    """`aria-label="<name>"` or `title="<name>"`, in markup, JSX (`={'...'}`) or a bound attribute (`:aria-label="'...'"`)."""
    quote = r"[\"'`]"
    return re.compile(r"(?:\baria-label|\btitle)\]?\s*=\s*\{?\s*" + quote + r"?" + quote + r"\s*" + re.escape(name)
                      + r"\s*" + quote, re.I)


def _the_element_at(code: str, at: int, end: int) -> tuple[str, str | None]:
    """(the tag, its role) of the element whose attribute starts at `at`; the role is None for a component."""
    before = code[max(0, at - _MOST_TAG):at]
    tags = list(_A_TAG.finditer(before))
    if not tags:
        return "", None
    tag = tags[-1][1]
    following = code.find("<", end)
    span = before[tags[-1].start():] + code[at:(following if 0 <= following < end + 400 else end + 400)]
    written = _A_WRITTEN_ROLE.search(span)
    if written:
        return tag, written[1].lower()
    if tag[0].isupper() or "-" in tag or "." in tag or ":" in tag:
        return tag, None
    return tag, _IMPLICIT_ROLES.get(tag.lower(), "generic")


def _named_in_the_code(name: str, sources: list[tuple[str, str]]) -> list[tuple[str, int, str, str | None]]:
    """(file, line, tag, role) of each element the code gives `name` to."""
    found = []
    pattern = _a_name_given(name)
    for where, code in sources:
        for match in pattern.finditer(code):
            tag, role = _the_element_at(code, match.start(), match.end())
            if tag:
                found.append((where, code.count("\n", 0, match.start()) + 1, tag, role))
    return found


def _labelled_by_reference(role: str, sources: list[tuple[str, str]]) -> bool:
    """Whether an element of `role` takes its name from another element anywhere in the code."""
    return any(_the_element_at(code, match.start(), match.end())[1] == role
               for _, code in sources for match in _LABELLED_BY.finditer(code))


def names_written_as_ids(contract_lines: Any, specification: Any) -> list[str]:
    """The contract's page lines that name an element by the id the same specification gives it: `list "entries-list"`
    beside `#entries-list` (M2.56). No one is told an id, so no check by role and name finds the element. Pure."""
    from app.acceptance.interface_contract import parse

    text = str(specification or "").replace("\\n", " ")
    return list(dict.fromkeys(
        check.line for check in parse(list(contract_lines or ()))[0]
        if getattr(check, "kind", "") == "page" and _WRITTEN_LIKE_AN_ID.fullmatch(str(check.name or ""))
        and re.search(rf"(?<![\w&/])#{re.escape(check.name)}(?![\w-])|\bid=\\?[\"']{re.escape(check.name)}\\?[\"']",
                      text)))


def ids_for_names_finding(contract_lines: Any, specification: Any) -> str:
    """What the design review says of `names_written_as_ids`; "" when there are none."""
    lines = names_written_as_ids(contract_lines, specification)
    if not lines:
        return ""
    return (f"{len(lines)} page line(s) name an element by its HTML id, which no one using the page is told, so no check "
            "by role and name can find it: " + "; ".join(f"`{line}`" for line in lines[:8])
            + ". Give each the name a person reads or hears for it (`list \"Guest entries\"`), and say in the interface "
              "design that the element carries that name.")


def _has_the_id(name: str, role: str, sources: list[tuple[str, str]]) -> bool:
    """Whether the code gives an element of `role` the id `name`."""
    given = re.compile(r"(?<![\w-])id\]?\s*=\s*\{?\s*[\"'`][\"'`]?" + re.escape(name) + r"[\"'`]")
    return any(_the_element_at(code, match.start(), match.end())[1] == role
               for _, code in sources for match in given.finditer(code))


def _shown(shows: str) -> list[tuple[str, str]]:
    return [(role, _plain(name)) for role, name in _A_SHOWN_ELEMENT.findall(shows or "")]


def _a_control(check: Any) -> str:
    return f'{check.role} "{check.name}"'


def not_kept(checks: list[Any], shows: str, sources: list[tuple[str, str]], *, whole: bool = True) -> list[dict]:
    """One finding per record-holding element the contract's page lines name that the page does not keep; [] when
    none. Each is `{"check", "said", "files"}`.

    `checks` are the contract's parsed lines (`interface_contract.parse`); `shows` the page check's tree of the page as
    it first loads; `sources` the product's page code as (path, text); `whole` False when the tree was cut short, so an
    element past the cut is not called missing.
    """
    from app.acceptance.interface_contract import why_a_bare_visit_cannot_check

    pages = [c for c in checks if getattr(c, "kind", "") == "page" and c.role and c.name]
    shown = _shown(shows)
    unnamed = set(_A_SHOWN_ELEMENT_WITHOUT_A_NAME.findall(shows or ""))
    found: list[dict] = []
    for check in pages:
        if check.role not in HOLDS_RECORDS or (check.role, _plain(check.name)) in shown:
            continue
        if _WRITTEN_LIKE_AN_ID.fullmatch(check.name) and _has_the_id(check.name, check.role, sources):
            continue  # the contract wrote the element's id for its name: the element is there (M2.56)
        said: list[str] = []
        files: list[str] = []
        others = [c for c in pages if c.path == check.path and (c.role, _plain(c.name)) != (check.role, _plain(check.name))
                  and not why_a_bare_visit_cannot_check(c) and c.role not in _SHOWN_AFTER_AN_ACTION]
        seen = [c for c in others if (c.role, _plain(c.name)) in shown]
        if whole and seen and 2 * len(seen) >= len(others):
            elsewhere = sorted({role for role, name in shown if name == _plain(check.name)})
            said.append("not on the page as it first loads, before any record is made, though the page shows "
                        + ", ".join(_a_control(c) for c in seen[:3])
                        + (f'; "{check.name}" is shown there as a ' + " and a ".join(elsewhere) if elsewhere else "")
                        + (f"; a {check.role} is shown there with no accessible name, so if it is this one, the name is "
                           "all it lacks" if not elsewhere and check.role in unnamed else ""))
        named = _named_in_the_code(check.name, sources)
        roles = {role for *_, role in named}
        if named and check.role not in roles and None not in roles and not _labelled_by_reference(check.role, sources):
            said.append(f'the code gives the name "{check.name}" only to '
                        + ", ".join(f"<{tag}> with the role {role} ({where}:{line})"
                                    for where, line, tag, role in named[:3])
                        + f", never to a {check.role}")
            files += [where for where, *_ in named]
        if said:
            found.append({"check": check, "said": "; ".join(said), "files": sorted(set(files))})
    return found


def defect(state: Any, repo_root: str | Path) -> list[Any]:
    """The defect for the page's builder when the page does not keep a record-holding element its contract names;
    [] otherwise. Read from the specification's interface contract, the suite's last page check and the page's code.
    Never raises."""
    try:
        from app.acceptance import suite
        from app.acceptance.interface_contract import parse
        from app.analysis import interface_style_checks, schema_conformance

        lines = getattr(state.get("technical_specification"), "interface_contract", None) or []
        parsed = parse(list(lines))[0]
        if not any(c.kind == "page" and c.role in HOLDS_RECORDS for c in parsed):
            return []
        located = interface_style_checks._the_page_product(repo_root)  # noqa: SLF001 - one test of a page product
        if located is None:
            return []
        _, project = located
        root = Path(repo_root)
        shows = str((suite.last_result(root) or {}).get("shows") or "")
        sources = [(path.relative_to(root).as_posix(), path.read_text(encoding="utf-8", errors="replace"))
                   for path in schema_conformance.product_source_files(project)
                   if path.suffix.lower() not in {".css", ".scss", ".sass", ".less"}]
        found = not_kept(parsed, shows, sources, whole=len(shows) < suite.MOST_SHOWN_CHARS - 10)
        if not found:
            return []
        from app.agents.specialists import ReportedDefect

        named = "; ".join(f"{_a_control(item['check'])} ({item['check'].criterion or 'no criterion'}, page "
                          f"{item['check'].path})" for item in found)
        return [ReportedDefect(
            description=f"{REGIONS_NOT_KEPT} {named}.",
            severity="major",
            reproduction_steps=(
                "Read the interface contract's page lines beside the page check's record of the page as it first "
                "loads (before any record is made) and beside the page's code: the harness compares each role and "
                "name without a model."),
            expected_behavior=(
                "Each list, table or region the interface contract names is on its page in every state, with exactly "
                "the role and the name the contract gives it. While there are no records it is still there, holding "
                "or standing beside the words shown when there is nothing yet, and the records appear inside it once "
                "they exist. The same name on an element of another role is not that element: give the element the "
                "role the contract names - a region may hold a list of the records inside it."),
            actual_behavior="; ".join(f"{_a_control(item['check'])}: {item['said']}" for item in found)[:2000],
            affected_files=sorted({path for item in found for path in item["files"]}),
            owner="ui_ux",
            regression_test_required=False,
        )]
    except Exception:  # noqa: BLE001 - a check that cannot be made says nothing
        return []


__all__ = ["HOLDS_RECORDS", "REGIONS_NOT_KEPT", "defect", "ids_for_names_finding", "names_written_as_ids", "not_kept"]
