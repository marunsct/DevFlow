"""Source files a product ships that hold no code and that nothing names: reported at release, and deleted with
`DELETION_PASS_AT_RELEASE` on (Fable review 2026-12-09, item S12).

Read in five delivered products: a page shipped `src/App.css`, `src/styles.css` and `src/types.ts` as one-line stubs
reading "scaffold leftover; left as is". The release already removes a pack template that is still byte-equal to the
pack's and that nothing loads (HR2.PR.4), but a template the builder emptied into a comment is no longer the pack's,
so it shipped.

The narrowest version that is safe in every language, decided from the files and no model:

- **holds no code** - the file's own grammar (the language rows' tree readings in `app.stacks.languages`, and the
  stylesheet grammar of `app.analysis.grammar_parse`) reads nothing in it but comments, a lone string (a module's
  documentation) and a language's opening tag. A file no grammar reads, or one that does not parse, is never judged;
- **nothing names it** - no other file of the workspace names it by path, file name or module, as the untouched
  templates are judged (`scaffold._the_ways_a_file_is_named`), nor by an import ending in its name. A package marker,
  which a folder's name loads, is never a candidate; nor is a file the pack keeps, a test, a configuration file or one
  of the locked suite's.

Such a file changes nothing the product does, and no test can import it, since nothing names it. The list is always
part of the release's notes ("Code the product does not run:", a note, never a hold). With the switch on, the release
deletes them before the suite measures the product as it ships, and puts them back if that measurement then fails a
test that passed before.

Dead code inside a file that runs - an unused function or import, a test double in product code - and unit tests that
repeat each other are not judged here: none can be told from the files alone in every language.
"""
from __future__ import annotations

import logging
from pathlib import Path, PurePosixPath
from typing import Any

from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

#: Off in code like every switch; the compose file and each run's own setting decide.
ON_BY_DEFAULT = False

#: What the release says when it deletes them, in its log and the transcript's record: the switch's firing signal.
SAID = "Deleted at release: source files that hold no code and that nothing names"
#: The transcript record of the deletion.
RECORD_KIND = "deletion_pass"
#: How the note naming them begins: a kind of gap `app.completion_verdict` reads as a note.
NOTED = "Code the product does not run:"
#: How many files the note names before it says how many more.
MOST_NAMED = 8

#: Folders never read: installed dependencies, caches, reports, the harness's and the workflow's own.
_NOT_READ = frozenset({"node_modules", ".venv", "venv", "__pycache__", ".git", "dist", "build", "test-results",
                       "coverage", ".harness", ".agent-home", ".pytest_cache", "playwright-report"})
#: Folders at the workspace's top that are the workflow's, not the product's.
_THE_WORKFLOW_S = frozenset({"docs"})
#: The largest file read for a name.
_MOST_BYTES = 400_000
#: Top-level nodes that are no code in any grammar: a comment of any kind and a language's opening tag (`<?php`).
_NO_CODE_TYPES = ("comment",)
_AN_OPENING_TAG = frozenset({"php_tag"})


def enabled() -> bool:
    return is_on("DELETION_PASS_AT_RELEASE", ON_BY_DEFAULT)


def _grammar_for(relative: str) -> str:
    """The grammar the file is read with, from the existing per-language tables; "" for none."""
    suffix = PurePosixPath(relative).suffix.lower()
    try:
        from app.analysis.parsed_definitions import row_for

        found = row_for(relative)
        if found is not None:
            return found[2]
    except Exception:  # noqa: BLE001 - the stylesheet table may still read it
        pass
    from app.analysis.grammar_parse import _STYLESHEETS

    return _STYLESHEETS.get(suffix, "")


def _no_code(node: Any) -> bool:
    kind = str(node.type)
    if any(word in kind for word in _NO_CODE_TYPES) or kind in _AN_OPENING_TAG:
        return True
    if kind == "string":
        return True
    named = list(node.named_children)
    return kind == "expression_statement" and len(named) == 1 and named[0].type == "string"


def holds_no_code(relative: str, text: str) -> bool | None:
    """Whether the file's grammar reads nothing in it but comments, a lone string and an opening tag; None when no
    grammar reads it or it does not parse (never judged). Never raises."""
    grammar = _grammar_for(relative)
    if not grammar:
        return None
    try:
        from tree_sitter_language_pack import get_parser

        root = get_parser(grammar).parse(text.encode("utf-8")).root_node  # type: ignore[arg-type]
        if root.has_error:
            return None
        return all(_no_code(child) for child in root.children)
    except Exception:  # noqa: BLE001 - not read is not judged
        return None


def _names_of(relative: str) -> list[str]:
    """How another file would name `relative`; [] for a file a folder's name loads (never a candidate)."""
    from app.stacks.scaffold import _the_ways_a_file_is_named

    names = _the_ways_a_file_is_named(relative)
    if not names:
        return []
    stem = PurePosixPath(relative).stem
    # An import through an alias or a parent folder ends in the name: `'@/types'`, `"../lib/types"`.
    return [*names, f"/{stem}'", f'/{stem}"', f"/{stem}`"]


def _texts(root: Path) -> dict[str, str]:
    """Every readable text file of the workspace, by its path from the root, but the folders never read."""
    found: dict[str, str] = {}
    for path in root.rglob("*"):
        try:
            relative = path.relative_to(root)
            if not path.is_file() or set(relative.parts[:-1]) & _NOT_READ or relative.parts[0] in _THE_WORKFLOW_S \
                    or path.stat().st_size > _MOST_BYTES:
                continue
            found[relative.as_posix()] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError, ValueError):
            continue
    return found


def _kept(repo_root: Path) -> frozenset[str]:
    """The files the pack keeps and its test helpers, by path from the workspace root."""
    try:
        from app.stacks import contract

        found = contract.the_pack(repo_root)
        if not found:
            return frozenset()
        pack, record = found
        project = str((record or {}).get("project") or "")
        names = [*(getattr(pack, "kept_files", ()) or ()), *(getattr(pack, "test_helpers", ()) or ())]
        return frozenset(f"{project}/{name}" if project else str(name) for name in names)
    except Exception:  # noqa: BLE001 - nothing known kept: the other rules still hold
        return frozenset()


def files_nothing_runs(repo_root: str | Path) -> list[str]:
    """The product's source files that hold no code and that nothing names, by path from the workspace root, sorted.
    Never raises."""
    try:
        from app.analysis.file_kinds import classify_file

        root = Path(repo_root)
        texts = _texts(root)
        try:
            from app.acceptance import suite

            the_suite = suite.relative_directory(root).rstrip("/")
        except Exception:  # noqa: BLE001 - no suite folder known
            the_suite = ""
        kept = _kept(root)
        found: list[str] = []
        for relative, text in texts.items():
            if relative in kept or (the_suite and relative.startswith(the_suite + "/")):
                continue
            if classify_file(relative) != "application" or holds_no_code(relative, text) is not True:
                continue
            names = _names_of(relative)
            if not names:
                continue
            if any(name in other for path, other in texts.items() if path != relative for name in names):
                continue
            found.append(relative)
        return sorted(found)
    except Exception:  # noqa: BLE001 - a leftover is untidy, not wrong
        logger.debug("Could not look for files that hold no code", exc_info=True)
        return []


def note(paths: list[str], *, put_back: bool = False) -> str:
    """The release's note naming `paths`; "" for none."""
    if not paths:
        return ""
    named = ", ".join(f"`{path}`" for path in paths[:MOST_NAMED])
    more = f" and {len(paths) - MOST_NAMED} more" if len(paths) > MOST_NAMED else ""
    why = (" They were deleted at release and put back: the suite failed a test without them."
           if put_back else " They can be deleted.")
    return (f"{NOTED} {len(paths)} source file(s) hold no code - only comments - and no file of the project names "
            f"them: {named}{more}.{why}")


def report(repo_root: str | Path) -> list[str]:
    """The note for what ships holding no code and named by nothing, as a list of at most one gap. Never raises."""
    found = note(files_nothing_runs(repo_root))
    return [found] if found else []


def _measured_by_the_suite(repo_root: str | Path) -> bool:
    """Whether a locked suite measured the product, so the release can measure it again without them. Never raises."""
    try:
        from app.acceptance import suite

        return suite.is_locked(repo_root) and bool((suite.last_result(repo_root) or {}).get("fingerprint"))
    except Exception:  # noqa: BLE001 - not measured: nothing is deleted
        return False


def remove(repo_root: str | Path) -> dict[str, str]:
    """With the switch on, and a locked suite that measured the product to measure it again, delete each file
    `files_nothing_runs` finds; {path from the root: its text} of those deleted, so `put_back` can undo it. {} with the
    switch off. Never raises."""
    if not enabled() or not _measured_by_the_suite(repo_root):
        return {}
    root = Path(repo_root)
    removed: dict[str, str] = {}
    for relative in files_nothing_runs(root):
        try:
            path = root / relative
            text = path.read_text(encoding="utf-8")
            path.unlink()
            removed[relative] = text
        except (OSError, UnicodeDecodeError):
            continue
    if removed:
        message = f"{SAID}: " + ", ".join(sorted(removed))
        logger.info(message)
        try:
            from app.observability.transcript import _run_id_from_config, record

            record(_run_id_from_config(), "release", RECORD_KIND, message=message)
        except Exception:  # noqa: BLE001 - the deletion stands without its record
            pass
    return removed


def put_back(repo_root: str | Path, removed: dict[str, str]) -> list[str]:
    """Write back what `remove` deleted; the paths written. Never raises."""
    root = Path(repo_root)
    written: list[str] = []
    for relative, text in (removed or {}).items():
        try:
            path = root / relative
            if path.exists():
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            written.append(relative)
        except OSError:
            continue
    return written


__all__ = ["MOST_NAMED", "NOTED", "ON_BY_DEFAULT", "RECORD_KIND", "SAID", "enabled", "files_nothing_runs",
           "holds_no_code", "note", "put_back", "remove", "report"]


declare_switch("DELETION_PASS_AT_RELEASE", "Release clean-up", signal=SAID, record=RECORD_KIND, review_by="2027-01-15")
