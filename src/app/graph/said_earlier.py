"""A release sentence carried from an earlier stage is held to the product it was said of (LF.2586, LF.2587).

Most release sentences are measured as the product ships. A review's finding is not: it was read from the product as it
was then. Measured over one batch of runs: of 84 such findings that decided a verdict, 23 quoted or named what the
shipped files no longer held, 17 right products were called doubtful for it, and the few true findings were lost among
them. Each kind of sentence had been given a comparison of its own, and two kinds had none.

So a finding is kept with the product it was read on (`observe`): the product's fingerprint, the code it quotes and the
content of the files it names. At release (`why_earlier`):

- its quoted code is looked for again: still there, or moved to another file, the finding stands, whatever else
  changed; gone, it was said of an earlier product;
- with no quoted code, it stands while the file it is about reads as it did then: the one it was raised on, or the
  first it names;
- one that does not stand is not dropped: it is printed under `SAID_EARLIER`, with why, and cannot change the verdict
  (`completion_verdict`).

**Anything unknown leaves the sentence as it is, a current one:** no record of it, a product git cannot name, a finding
that names no file of the product. A file counts as changed only when its words did, not its spacing. Code counts
before tests, and a document never does: the release itself writes in the README, which answers nothing. One that says the product destroys what a person stored is only answered by its quoted code being gone
(`only_by_its_code`): a file edited since is no sign that the data is safe.

A finding that rests on a command the run recorded failing is settled by that command, not by its files
(`app.graph.measured_again`): run once more on the product as it ships when its last run was on an earlier one.

A failing locked test, a product that does not start and every other check made at release never come here.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Mapping, Protocol

from app.completion_verdict import SAID_EARLIER
from app.observability.degraded import degraded

logger = logging.getLogger(__name__)

#: Where each finding's product is kept, by its words.
STORE = ".harness/findings-seen-on.json"
MOST_KEPT = 400
#: Characters of a finding it is kept by, and the first of them a longer line is known to carry it by.
KEY_CHARACTERS = 2_000
CARRIED_CHARACTERS = 240
MOST_FILES = 8
MOST_QUOTES = 12
#: A file the finding names that the product did not hold.
ABSENT = "absent"

_A_QUOTED_SPAN = re.compile(r"`([^`\n]{4,200})`")
#: A quoted span that is code, not a name or a word: a call, a bracket, an assignment, or two words.
_CODE = re.compile(r"[()\[\]{}=;]|\w\s+\w")
_A_NAMED_FILE = re.compile(r"(?<![\w./@-])(?:[\w@.-]+/)*[\w@-][\w@.-]*\.[A-Za-z]\w{0,9}(?![\w/-])")
#: The kinds of file a finding can be about, in the order they count (`file_kinds.classify_file`).
_KINDS = ("application", "config", "test")


class Product(Protocol):
    """The product as it is now."""

    version: str

    def text(self, path: str) -> str | None: ...

    def find(self, name: str) -> str: ...

    def holding(self, span: str) -> list[str]: ...


def _plain(text: Any) -> str:
    return " ".join(str(text or "").split())


def _code(text: Any) -> str:
    """Code as its characters read: each escape as its character, every run of space as one."""
    from app.graph.review_after_escalation import _AN_ESCAPE, _the_character

    return _plain(_AN_ESCAPE.sub(_the_character, str(text or "")))


def _key(text: Any) -> str:
    return _plain(text)[:KEY_CHARACTERS]


def _digest(text: str | None) -> str:
    from app.graph.review_after_escalation import as_written

    return ABSENT if text is None else hashlib.sha256(as_written(text).encode("utf-8", "replace")).hexdigest()[:16]


def _the_file_it_is_about(files: Mapping[str, str]) -> str:
    """The first file named of the first kind that counts, one the product held before one it did not; "" for none."""
    from app.analysis.file_kinds import classify_file

    for there in (True, False):
        for kind in _KINDS:
            for path, was in files.items():
                if (was != ABSENT) is there and classify_file(path) == kind:
                    return path
    return ""


def seen_on(text: str, product: Product, named: Iterable[str] = (), quoted: Iterable[str] = ()) -> dict[str, Any]:
    """What is kept of one finding: the product's version, the files it was raised on (`named`) or else names, with
    their content, and each span of code it quotes that one of them holds, with every file that holds it.

    `quoted`: the code it quoted as its reviewer read it, when a pass has changed the file since."""
    from app.analysis.file_kinds import names_a_file

    files: dict[str, str] = {}
    for name in dict.fromkeys([str(n).strip() for n in named if str(n).strip()] or _A_NAMED_FILE.findall(str(text or ""))):
        name = name.removeprefix("./").lstrip("/")
        if not name or len(files) >= MOST_FILES:
            continue
        path = product.find(name)
        if path or names_a_file(name):
            files[path or name] = _digest(product.text(path) if path else None)
    spans: dict[str, list[str]] = {_code(span): list(files) for span in quoted}
    for span in dict.fromkeys(_code(s) for s in _A_QUOTED_SPAN.findall(str(text or ""))):
        if len(spans) >= MOST_QUOTES:
            break
        if span not in spans and _CODE.search(span) and not names_a_file(span):
            held = product.holding(span)
            if set(held) & set(files):
                spans[span] = held
    return {"product": product.version, "files": files, "quoted": spans}


def _still_held(span: str, files: Mapping[str, str], then: list[str], product: Product) -> bool:
    """Whether a file the finding names still holds the code it quotes, or a file that did not hold it then does now."""
    now = product.holding(span)
    return any(path in files or path not in then for path in now)


def why_earlier(seen: Mapping[str, Any] | None, product: Product, *, only_by_its_code: bool = False) -> str:
    """Why a finding was said of an earlier product than this one; "" when it stands, or nothing can be told."""
    if not seen or not seen.get("product") or not product.version:
        return ""
    files = {str(path): str(was) for path, was in (seen.get("files") or {}).items()}
    quoted = {str(span): list(then or []) for span, then in (seen.get("quoted") or {}).items()}
    if quoted:
        return "" if any(_still_held(span, files, then, product) for span, then in quoted.items()) \
            else "the product no longer holds the code it quotes"
    path = _the_file_it_is_about(files)
    if only_by_its_code or not path or seen["product"] == product.version:
        return ""
    if _digest(product.text(product.find(path) or path)) == files[path]:
        return ""
    return f"`{path}` is there now" if files[path] == ABSENT else f"`{path}` has changed since"


def told(sentence: str, seen: Mapping[str, Any], why: str) -> str:
    """The sentence as the release prints it once it was said of an earlier product."""
    return f"{SAID_EARLIER} (of product {str(seen.get('product'))[:8]}; {why}): {sentence}"


# --- the workspace ------------------------------------------------------------------------------------------------------


class _Workspace:
    """The product in a workspace, its files read once."""

    def __init__(self, root: str | Path) -> None:
        from app.acceptance.unstable import fingerprint

        self.root = Path(root)
        self.version = fingerprint(self.root)
        self._files: list[str] | None = None
        self._texts: dict[str, str | None] = {}
        self._read: dict[str, str] = {}

    def _ours(self) -> list[str]:
        if self._files is None:
            from app.acceptance import suite
            from app.acceptance.unstable import _the_harness_s
            from app.graph.unfinished_build import product_sources
            from app.tools.version_control import shipped_files

            files = {*(shipped_files(self.root) or []), *product_sources(self.root)}
            # Not the locked suite: a finding on it is judged where the suite is, and it is no part of the product.
            locked = (suite.relative_directory(self.root) or "").strip("/")
            self._files = sorted(path for path in files if not _the_harness_s(path) and not path.startswith(".")
                                 and not (locked and path.startswith(locked + "/")) and (self.root / path).is_file())
        return self._files

    def find(self, name: str) -> str:
        same = [path for path in self._ours() if path == name or path.endswith("/" + name)]
        return name if name in same else same[0] if len(same) == 1 else ""

    def text(self, path: str) -> str | None:
        if path not in self._texts:
            try:
                target = self.root / path
                self._texts[path] = (target.read_text(encoding="utf-8", errors="replace")
                                     if target.stat().st_size <= 1_000_000 else "")
            except OSError:
                self._texts[path] = None
        return self._texts[path]

    def holding(self, span: str) -> list[str]:
        for path in self._ours():
            if path not in self._read:
                self._read[path] = _code(self.text(path))
        return [path for path in self._ours() if span in self._read[path]]


def _read(root: str | Path) -> dict[str, Any]:
    try:
        found = json.loads((Path(root) / STORE).read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def observe(root: str | Path, findings: Iterable[tuple[str, Iterable[str], Iterable[str]]]) -> None:
    """Keep each finding (its words, the files it was raised on, the code it quoted; the last two may be empty) with the
    product as it is now; one raised again is kept with the later product. Never raises: one not kept stays current."""
    try:
        rows = [(text, list(named), list(quoted)) for text, named, quoted in findings if _key(text)]
        if not rows:
            return
        product = _Workspace(root)
        if not product.version:
            return
        kept = _read(root)
        for text, named, quoted in rows:
            kept.pop(_key(text), None)
            kept[_key(text)] = seen_on(text, product, named, quoted)
        path = Path(root) / STORE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(dict(list(kept.items())[-MOST_KEPT:]), indent=1) + "\n", encoding="utf-8")
    except Exception as error:  # noqa: BLE001
        degraded("said_earlier.observe", error)


def observe_new(root: str | Path, findings: list[Any], reviews: Iterable[Mapping[str, Any]] | None) -> None:
    """`observe` the sprint's findings raised since its last review mark (`review_rounds.mark`)."""
    before = [int(mark.get("findings", 0) or 0) for mark in reviews or () if isinstance(mark, Mapping)]
    observe(root, [(str(item.get("description") or ""), (), ()) for item in findings[(before[-1] if before else 0):]
                   if isinstance(item, Mapping)])


class AtRelease:
    """The findings kept, read against the product as it ships. Never raises: what cannot be read stands."""

    def __init__(self, root: str | Path) -> None:
        self._root, self._product = root, None
        self._kept = _read(root)

    def _seen(self, finding: str) -> Mapping[str, Any] | None:
        words = _plain(finding)
        return self._kept.get(_key(words)) or next(
            (seen for key, seen in self._kept.items() if len(key) >= 40 and key[:CARRIED_CHARACTERS] in words), None)

    def sentence(self, line: str, finding: str = "") -> str:
        """`line` as it is, or under `SAID_EARLIER` when the finding it carries was said of an earlier product."""
        try:
            from app.agents.data_loss_findings import says_stored_data_is_destroyed
            from app.graph import measured_again

            # A finding that a recorded command fails is settled by running it, whatever its files say (LF.2614).
            ran = measured_again.read(self._root, finding or line)
            if ran is not None:
                return measured_again.told(line, ran)
            seen = self._seen(finding or line)
            if not seen:
                return line
            if self._product is None:
                self._product = _Workspace(self._root)
            why = why_earlier(seen, self._product,
                              only_by_its_code=says_stored_data_is_destroyed(f"{finding} {line}"))
            if why:
                logger.info("Said earlier, not of the product as it ships (%s): %s", why, line[:200])
            return told(line, seen, why) if why else line
        except Exception as error:  # noqa: BLE001
            degraded("said_earlier.at_release", error)
            return line


__all__ = ["ABSENT", "AtRelease", "STORE", "observe", "observe_new", "seen_on", "told", "why_earlier"]
