"""Another product's scaffold left in the project, taken out at release by the product's kind (LF.2151).

Measured on one library run that passed every hidden test and was counted clean: the project shipped a package
holding another product's web service, a `start.sh` that ran it, an empty package named after the project, and a
`requirements.txt` pinning a dependency the library never imports, because a setup proven for a service had been
replayed into it. Its README told the reader to start the library. Every later stage saw the files and stepped round
them ("leftovers from a different product ... not touched"), as the setup's files are the harness's.

At release, before the locked suite measures the product as it ships, and decided from the files alone, no model:

- **a start script in a product with nothing to start**: `start.sh` in a library (unless the brief names it);
- **a top-level source folder nothing names**: in a library or a command-line tool, a folder of source files (the
  language table's suffixes) whose name no other file of the project names as a word - its code, its tests, the
  locked suite, its manifests, its README. The files the harness keeps from the setup and a start script taken out
  above do not count as naming it;
- **dependencies of a setup proven for another kind**: where the project was set up from a proven setup recorded for
  another kind of product, each line of the project's runtime `requirements.txt` whose package nothing left in the
  project imports or names (a development list pins test tools and what they pull in, and is left as it is).

A service or a page is never stripped: its start script is its product, and its folders are named by what serves
them. What was taken out is named in the release notes (a note: the suite measured after it says whether the
product works) and kept in `.harness/stray-scaffold.json`, so a release run again still names it.
"""
from __future__ import annotations

import json
import logging
import re
import shutil
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

#: How the release note begins; `app.completion_verdict` reads it as a note.
NOTED = "Taken out at release, another product's scaffold the product does not use:"
#: Kinds with nothing to start and no folder served by name.
_NOTHING_TO_START = frozenset({"library", "cli"})
_RECORD = ".harness/stray-scaffold.json"
_MOST_BYTES = 400_000
#: Folders that are never a source folder of the product's own: tests, the workflow's, installed and built ones.
_NEVER_STRAY = frozenset({"tests", "test", "spec", "acceptance", "docs", "doc", "scripts", "examples", "src", "lib",
                          "bin", "cmd", "internal", "pkg", "app"})
_A_REQUIREMENT = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)(\[[^\]]*\])?\s*(?:[<>=!~;@#]|$)")


def _the_kind(kind: str) -> str:
    return str(kind or "").strip().lower().replace("-", "_")


def _source_suffixes() -> frozenset[str]:
    from app.stacks.languages import LANGUAGES

    return frozenset(suffix for row in LANGUAGES for suffix in row.suffixes)


def _never_read() -> frozenset[str]:
    from app.stacks.languages import BUILT_BY_NAME, NOT_THE_PRODUCT

    return NOT_THE_PRODUCT | BUILT_BY_NAME | {".harness", ".agent-home", "test-results", "__pycache__"}


def _texts(base: Path, skip: set[str]) -> dict[str, str]:
    """Each readable text file of the project by its path from `base`, but folders never read and `skip`."""
    never = _never_read()
    found: dict[str, str] = {}
    for path in base.rglob("*"):
        try:
            relative = path.relative_to(base)
            if not path.is_file() or set(relative.parts[:-1]) & never \
                    or any(part.endswith(".egg-info") for part in relative.parts[:-1]) \
                    or relative.as_posix() in skip or path.stat().st_size > _MOST_BYTES:
                continue
            found[relative.as_posix()] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError, ValueError):
            continue
    return found


def _named(name: str, texts: dict[str, str], inside: str = "") -> bool:
    """Whether a file outside the folder `inside` names `name` as a word (a module, a path part, an import)."""
    word = re.compile(rf"(?<![\w-]){re.escape(name)}(?![\w-])")
    return any(word.search(text) for path, text in texts.items() if not (inside and path.startswith(inside + "/")))


def _a_source_folder(folder: Path, suffixes: frozenset[str]) -> bool:
    return any(path.is_file() and path.suffix.lower() in suffixes for path in folder.rglob("*"))


def _kept_by_the_setup(root: Path, project: str) -> set[str]:
    """The project-relative paths of the files the harness keeps from the setup."""
    from app.stacks import contract

    prefix = f"{project}/" if project else ""
    return {path[len(prefix):] for path in contract.kept_paths(root) if path.startswith(prefix)}


def _the_setup_s_kind(record: dict[str, Any]) -> str:
    """The kind a proven setup the project was set up from was proven for, or ""."""
    from app.stacks.custom_setup import PROVEN_SETUP

    if str(record.get("pack") or "") != PROVEN_SETUP:
        return ""
    setup = record.get("setup") if isinstance(record.get("setup"), dict) else {}
    return _the_kind(setup.get("kind") or "")


def find(repo_root: str | Path, kind: str, brief: str = "") -> list[str]:
    """The project-relative paths of another product's scaffold, by the product's `kind`; `requirements*.txt` lines
    come back as `<file>: <line>`. [] when the kind is not known or nothing is stray. Reads only."""
    from app.stacks import contract

    root = Path(repo_root)
    kind = _the_kind(kind)
    record = contract.read(root) or {}
    project = str(record.get("project") or "")
    base = root / project if project else root
    setup_kind = _the_setup_s_kind(record)
    across_kinds = bool(setup_kind and kind and setup_kind != kind)
    if kind not in _NOTHING_TO_START and not across_kinds:
        return []
    stray: list[str] = []
    if kind == "library" and (base / "start.sh").is_file() and "start.sh" not in (brief or ""):
        stray.append("start.sh")
    kept = _kept_by_the_setup(root, project)
    texts = _texts(base, {*kept, *stray})
    if kind in _NOTHING_TO_START:
        suffixes = _source_suffixes()
        never = _never_read()
        for folder in sorted(p for p in base.iterdir() if p.is_dir()):
            name = folder.name
            if name in never or name in _NEVER_STRAY or name.startswith(".") or name.endswith(".egg-info"):
                continue
            if not _a_source_folder(folder, suffixes) or _named(name, texts, inside=name):
                continue
            stray.append(name + "/")
    if across_kinds:
        left = {path: text for path, text in texts.items()
                if not any(path.startswith(folder) for folder in stray if folder.endswith("/"))}
        code = {path: text for path, text in left.items() if not Path(path).name.startswith("requirements")}
        for path, text in sorted(left.items()):
            # The runtime list only: a development list pins the test tools and what they pull in, imported by name
            # nowhere, and a kept test setup reads them.
            if path != "requirements.txt":
                continue
            for line in text.splitlines():
                requirement = _A_REQUIREMENT.match(line)
                if not requirement:
                    continue
                package = requirement.group(1)
                names = {package, package.replace("-", "_"), package.lower(), package.lower().replace("-", "_")}
                if not any(_named(name, code) for name in names):
                    stray.append(f"{path}: {line.strip()}")
    return stray


def take_out(repo_root: str | Path, kind: str, brief: str = "") -> list[str]:
    """Remove what `find` names; the release notes for it (also those of an earlier attempt). Never raises."""
    try:
        from app.stacks import contract

        root = Path(repo_root)
        record = contract.read(root) or {}
        project = str(record.get("project") or "")
        base = root / project if project else root
        stray = find(root, kind, brief)
        lines: dict[str, list[str]] = {}
        for item in stray:
            if ": " in item and not item.endswith("/"):
                path, _, line = item.partition(": ")
                lines.setdefault(path, []).append(line)
            elif item.endswith("/"):
                shutil.rmtree(base / item.rstrip("/"), ignore_errors=True)
            else:
                (base / item).unlink(missing_ok=True)
        for path, gone in lines.items():
            target = base / path
            text = target.read_text(encoding="utf-8")
            kept = [line for line in text.splitlines() if line.strip() not in gone]
            target.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8")
        before = taken_out(root)
        named = list(dict.fromkeys([*before, *stray]))
        if stray:
            logger.info("Took out of the release another product's scaffold: %s", ", ".join(stray))
            record_path = root / _RECORD
            record_path.parent.mkdir(parents=True, exist_ok=True)
            record_path.write_text(json.dumps(named), encoding="utf-8")
        return [NOTED + " " + ", ".join(f"`{item}`" for item in named[:12])
                + (f" and {len(named) - 12} more" if len(named) > 12 else "") + "."] if named else []
    except Exception as error:  # noqa: BLE001 - the release goes on with the files as they were
        from app.observability.degraded import degraded

        degraded("release.stray_scaffold", error)
        return []


def taken_out(repo_root: str | Path) -> list[str]:
    """What an earlier release attempt of this run took out; [] when nothing."""
    try:
        named = json.loads((Path(repo_root) / _RECORD).read_text(encoding="utf-8"))
        return [str(item) for item in named] if isinstance(named, list) else []
    except (OSError, ValueError):
        return []


__all__ = ["NOTED", "find", "take_out", "taken_out"]
