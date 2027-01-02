"""A review finding's claim that named files are missing, checked against the files.

Measured on six runs: a finding open at release said a unit test file did not exist and the workspace had it, either
written after the review or never seen by it; one held a release for another round. Only the plain claim is read
("there is no X", "X does not exist"), and it is disproved only when every file it names is there with content, so a
claim about what a file lacks ("X is missing the case ...") is left alone.
"""
from __future__ import annotations

import re
from pathlib import Path

_FILE = r"`?[\w./-]*\w\.[A-Za-z]\w{0,7}`?"
_LIST = rf"{_FILE}(?:(?:\s*,\s*|\s+(?:and|or|nor)\s+){_FILE})*"
#: The claim ends here: what follows is not what the named files lack.
_ENDS = r"(?=\s*(?:[.,;:)]|$)|\s+(?:in|under|at|anywhere)\b)"
_CLAIMS = (
    re.compile(rf"(?i)\bthere (?:is|are) no ({_LIST}){_ENDS}"),
    re.compile(rf"(?i)({_LIST})\s+(?:(?:does|do) not exist|(?:is|are) absent|(?:was|were) never written"
               rf"|(?:is|are) missing{_ENDS})"),
    # The finding opens with the file, then says where it was asked for, then that it is not there.
    re.compile(rf"(?i)^\s*({_FILE})\s+(?:is|was)\s+(?:in|named|listed|planned|part|required|asked)\b"
               r"(?:(?!\.\s|\n).){0,300}?\band\s+(?:does not exist|is absent|was never written)\b"),
)
def _there(root: Path, name: str) -> bool:
    from app.tools.repository import IGNORED_DIRECTORIES

    # Installed and built folders, and the harness's own: their files are not the product's.
    ignored = IGNORED_DIRECTORIES | {".harness", "docs"}
    wanted = name.strip("`").removeprefix("./")
    for path in root.rglob(wanted.rsplit("/", 1)[-1]):
        relative = path.relative_to(root)
        if (path.is_file() and not ignored & set(relative.parts[:-1])
                and ("/" + relative.as_posix()).endswith("/" + wanted) and path.stat().st_size > 0):
            return True
    return False


def present_files_claimed_missing(text: str, root: str | Path) -> list[str]:
    """The files `text` says are missing, when every one of them is in `root` with content; else []. Never raises."""
    try:
        named = [name.strip("`") for claim in _CLAIMS for found in claim.finditer(str(text or ""))
                 for name in re.findall(_FILE, found.group(1))]
        named = list(dict.fromkeys(named))
        if not root or not named or not all(_there(Path(root), name) for name in named):
            return []
        return named
    except (OSError, ValueError):
        return []


__all__ = ["present_files_claimed_missing"]
