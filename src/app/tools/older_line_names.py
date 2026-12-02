"""A name from another release line than the project's is refused at the write, with the pack's known cause.

Measured on a Java service: the pack pins Spring Boot 4 (Jackson 3, `tools.jackson.*`) and shows a golden example that
imports it; in both runs of a batch the code and the unit tests were written with Jackson 2's `com.fasterxml.jackson`
imports anyway. The pack's known error carried the right replacement, but only once the compiler had failed on it - a
build and a test round later, once per file - and one run spent 14 fix stages against a family median of 5.

So a pack declares the names that belong to another line, each with its cause (`StackPack.older_line_names`; a release
line the brief chose replaces them with its own), and a product or test file whose write adds one is refused with the
cause, in the words the compile-error path gives it (`known_errors.KNOWN_CAUSE`). A write that leaves fewer of them than
the file held is let through, so a file is repaired one change at a time; one that keeps as many, a whole file written
again from memory included, is refused. Documents, build files and vendored files are not checked. Nothing here names
a stack: the names live in the pack.
"""

from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

#: The file kinds a name is refused in (`app.analysis.file_kinds.classify_file`).
CHECKED_KINDS = ("application", "test")


def _the_project_s_names(target: Path) -> tuple[tuple[str, str], ...]:
    """The older-line names of the pack the workspace above `target` was built from; () when there is none."""
    from app.stacks import contract

    root = next((folder for folder in target.parents if (folder / ".harness").is_dir()), None)
    found = contract.the_pack(root) if root is not None else None
    return tuple(getattr(found[0], "older_line_names", ()) or ()) if found else ()


def refusal(target: Path, relative_path: str, content: str, original: str = "") -> str:
    """Why writing `content` over `original` is refused: a name of another release line it adds, with the pack's
    cause; "" when it adds none, the file is not checked, or the check cannot run. Never raises."""
    try:
        if not content:
            return ""
        from app.analysis.file_kinds import classify_file

        if classify_file(relative_path) not in CHECKED_KINDS:
            return ""
        names = [(name, cause) for name, cause in _the_project_s_names(target) if name]
        added = [(name, cause) for name, cause in names if name in content]
        # A write that leaves fewer of them than the file held is a repair under way, and goes through.
        if not added or (sum(content.count(name) for name, _ in names)
                         < sum((original or "").count(name) for name, _ in names)):
            return ""
    except Exception:  # noqa: BLE001 - a check that cannot run refuses nothing
        logger.debug("Could not check a write for names of another release line", exc_info=True)
        return ""
    from app.stacks.known_errors import KNOWN_CAUSE

    names = ", ".join(f"`{name.rstrip('.')}`" for name, _ in added)
    causes = "\n".join(f"{KNOWN_CAUSE} {cause}" for cause in dict.fromkeys(cause for _, cause in added))
    return (f"Refusing to write '{relative_path}': it names {names}, from another release line than the one this "
            f"project is built on, so it would not compile.\n{causes}\nNothing was written; write it with the names "
            "above instead.")


__all__ = ["CHECKED_KINDS", "refusal"]
