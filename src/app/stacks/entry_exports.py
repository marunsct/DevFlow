"""A pack's entry file keeps exporting what the pack's own files import from it (behind `PACK_ENTRY_EXPORTS_KEPT`).

Measured on a small-model run: the Hono pack builds its app in `createApp()` in `src/app.ts`, which `src/main.ts` serves
and its unit smoke test calls. Drafting rewrote `src/app.ts` with a default export and no `createApp`, and seven test
files the same model wrote imported the missing name; one fix restored it, but only after a round of reverts.

A pack names the exports of its entry files that the rest of its scaffold depends on (`StackPack.required_exports`).
When a stage drops one, the round raises a defect that says which name, which files import it, and what the pack
wrote, before the importers' own errors arrive one by one.
"""
from __future__ import annotations

import re
from pathlib import Path

from app.switches import BUILT, declare_switch, is_on

#: Off in code like every switch; the compose file turns it on.
ON_BY_DEFAULT = False


def enabled() -> bool:
    return is_on("PACK_ENTRY_EXPORTS_KEPT", ON_BY_DEFAULT)


def _exports(text: str, name: str) -> bool:
    declared = re.search(rf"^\s*export\s+(?:declare\s+)?(?:async\s+)?(?:function\*?|const|let|var|class)\s+{re.escape(name)}\b", text, re.M)
    if declared:
        return True
    for listed in re.findall(r"^\s*export\s*(?:type\s*)?\{([^}]*)\}", text, re.M):
        for part in listed.split(","):
            if re.split(r"\s+as\s+", part.strip())[-1].strip() == name:
                return True
    return False


def what_the_entry_no_longer_exports(repo_root: str | Path) -> list[tuple[str, str]]:
    """(file relative to the workspace, name) for each export the pack's scaffold depends on that its file lost.

    Never raises: a project without a pack, or a file that cannot be read, has nothing to report.
    """
    if not enabled():
        return []
    try:
        from app.stacks import contract

        found = contract.the_pack(repo_root)
        if found is None or not contract.scaffolded(found[1]):
            return []
        pack, record = found
        wanted = getattr(pack, "required_exports", None) or {}
        project = str(record.get("project") or "")
        lost: list[tuple[str, str]] = []
        for relative, names in wanted.items():
            path = Path(repo_root) / project / relative
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                lost += [(f"{project}/{relative}" if project else relative, name) for name in names]
                continue
            lost += [(f"{project}/{relative}" if project else relative, name) for name in names if not _exports(text, name)]
        return lost
    except Exception:  # noqa: BLE001 - a check that cannot run finds nothing
        return []


def _a_required_parameter(text: str, name: str) -> str:
    """The first parameter `name`'s declaration requires (no default, not optional, not a rest); "" when none or unread."""
    found = re.search(rf"^\s*export\s+(?:default\s+)?(?:async\s+)?function\*?\s+{re.escape(name)}\s*(?:<[^>]*>)?\s*\(([^)]*)\)", text, re.M) \
        or re.search(rf"^\s*(?:export\s+)?(?:const|let|var)\s+{re.escape(name)}\s*(?::[^=]+)?=\s*(?:async\s+)?\(([^)]*)\)\s*(?::[^=]+)?=>", text, re.M)
    if not found:
        return ""
    for part in [p.strip() for p in found.group(1).split(",") if p.strip()]:
        head = re.split(r"[:=]", part, 1)[0].strip()
        if "=" in part or head.endswith("?") or head.startswith("..."):
            continue
        return head
    return ""


def what_the_start_file_cannot_call(repo_root: str | Path) -> list[tuple[str, str, str]]:
    """(file, name, parameter) for each required export the scaffold calls bare that now requires an argument.

    Measured on one run: `createApp(storage)` took the store as a parameter; the pack's start file calls `createApp()`
    with none, every handler read `undefined.storage` and answered 500, and two sprint attempts went on fixes to the
    routes. Never raises.
    """
    if not enabled():
        return []
    try:
        from app.stacks import contract

        found = contract.the_pack(repo_root)
        if found is None or not contract.scaffolded(found[1]):
            return []
        pack, record = found
        if not getattr(pack, "required_exports_called_bare", False):
            return []
        project = str(record.get("project") or "")
        wrong: list[tuple[str, str, str]] = []
        for relative, names in (getattr(pack, "required_exports", None) or {}).items():
            try:
                text = (Path(repo_root) / project / relative).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for name in names:
                needed = _a_required_parameter(text, name)
                if needed:
                    wrong.append((f"{project}/{relative}" if project else relative, name, needed))
        return wrong
    except Exception:  # noqa: BLE001 - a check that cannot run finds nothing
        return []


def what_the_entry_no_longer_declares(repo_root: str | Path) -> list[tuple[str, str]]:
    """(file relative to the workspace, declaration) for each declaration the pack keeps that its file no longer has.

    Only a file that exists and reads: one not written yet is the drafting's to write. Never raises.
    """
    if not enabled():
        return []
    try:
        from app.stacks import contract

        found = contract.the_pack(repo_root)
        if found is None or not contract.scaffolded(found[1]):
            return []
        pack, record = found
        project = str(record.get("project") or "")
        changed: list[tuple[str, str]] = []
        for relative, kept in (getattr(pack, "required_signatures", None) or {}).items():
            try:
                text = (Path(repo_root) / project / relative).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            where = f"{project}/{relative}" if project else relative
            changed += [(where, written) for pattern, written in kept if not re.search(pattern, text, re.M)]
        return changed
    except Exception:  # noqa: BLE001 - a check that cannot run finds nothing
        return []


#: Folders a project's callers are never in: build output, installed packages, the harness's own.
_NOT_SOURCE = frozenset({".git", ".harness", ".agent-home", "node_modules", "target", "vendor", "dist", "build",
                         "bin", "obj", "__pycache__", ".venv", "venv"})
#: The most files read looking for callers: a project the size the harness builds has far fewer.
_MOST_FILES = 2000


def callers_passing_arguments(repo_root: str | Path, path: str, written: str) -> list[tuple[str, str]]:
    """(file relative to the workspace, line) for each call that passes arguments to a declaration kept with none.

    Measured on one run: `app` was changed to take the store and `main.rs` called `app(Arc::new(store))`; the defect
    named only the declaring file, so each fix restored the declaration there alone, the caller no longer compiled,
    the product did not start, and three fixes were reverted. [] when the declaration takes parameters. Never raises.
    """
    try:
        named = re.search(r"(\w+)\s*\(\s*\)", written)
        if named is None:
            return []
        name = named.group(1)
        call = re.compile(rf"(?<![\w])(?<!fn )(?<!def )(?<!function ){re.escape(name)}\s*\(\s*(?!\))\S")
        root = Path(repo_root)
        declaring = (root / path).resolve()
        suffix = Path(path).suffix
        found: list[tuple[str, str]] = []
        seen = 0
        for candidate in sorted(root.rglob(f"*{suffix}")) if suffix else []:
            relative = candidate.relative_to(root)
            if _NOT_SOURCE & set(relative.parts[:-1]) or not candidate.is_file() or candidate.resolve() == declaring:
                continue
            seen += 1
            if seen > _MOST_FILES:
                break
            for line in candidate.read_text(encoding="utf-8", errors="replace").splitlines():
                code = line.strip()
                if code.startswith(("//", "#", "*", "/*", "--")) or not call.search(code):
                    continue
                found.append((relative.as_posix(), code[:160]))
                break
        return found
    except Exception:  # noqa: BLE001 - a search that cannot run names no one
        return []


#: How a defect about a changed declaration begins, after its file: what `still_raised` reads back.
NO_LONGER_DECLARES = " no longer declares `"


def still_raised(repo_root: str | Path, description: str) -> bool | None:
    """Whether a pack-contract defect with this description would be raised again now; None when it is not one.

    A defect about the scaffold's contract is settled by the check that raised it, not by unit tests: measured on one
    run, `createApp()` was made callable bare, and the defect was left open because unrelated unit tests failed; the
    attempt was spent and the sprint planned again over a green suite.
    """
    text = str(description or "")
    if " no longer exports `" not in text and " but the scaffold's start file" not in text and NO_LONGER_DECLARES not in text:
        return None
    current = [f"{path} no longer exports `{name}`" for path, name in what_the_entry_no_longer_exports(repo_root)]
    current += [f"{path}{NO_LONGER_DECLARES}{written}`" for path, written in what_the_entry_no_longer_declares(repo_root)]
    current += [f"{path} declares `{name}(" for path, name, _ in what_the_start_file_cannot_call(repo_root)]
    return any(text.startswith(found) for found in current)


def what_a_stage_broke(repo_root: str | Path, touched: object) -> list[str]:
    """One line for each pack-contract check that fails in a file the stage changed, in the post-write findings' form.

    The checks a test round raises as defects (`acceptance_nodes.pack_contract_defects`), run on the stage's own
    writes as it ends, so the stage that dropped a declaration puts it back before it returns. Measured on one Java
    run: a work order rewrote `pom.xml` without the jar name the pack's start file runs, and the next stage worked 30
    minutes and 76 model calls on a product that could not start until a test round raised it. No model call; nothing
    for a file the stage did not change; never raises.
    """
    try:
        changed = {str(name).removeprefix("./") for name in (touched or ())}
        if not changed:
            return []
        lines: list[str] = []
        for path, written in what_the_entry_no_longer_declares(repo_root):
            if path not in changed:
                continue
            callers = callers_passing_arguments(repo_root, path, written)
            also = "".join(f" `{where}` calls `{line}`: change that call to match in the same edit." for where, line in callers)
            lines.append(
                f"- In `{path}`: {path}{NO_LONGER_DECLARES}{written}`, the declaration the scaffold's build, start file "
                f"and tests rely on. Restore this exact line: `{written}`. Change what the file does, not this "
                f"declaration.{also}"
            )
        for path, name, needed in what_the_start_file_cannot_call(repo_root):
            if path in changed:
                lines.append(
                    f"- In `{path}`: `{name}` now requires `{needed}`, but the scaffold's start file and unit smoke "
                    f"test call `{name}()` with no arguments. Make `{needed}` optional, with a default that makes what "
                    "it needs itself."
                )
        for path, name in what_the_entry_no_longer_exports(repo_root):
            if path in changed:
                lines.append(
                    f"- In `{path}`: {path} no longer exports `{name}`, which the scaffold's start file and unit smoke "
                    f"test import. Export `{name}` again under that exact name."
                )
        return lines
    except Exception:  # noqa: BLE001 - a check that cannot run finds nothing
        return []


declare_switch("PACK_ENTRY_EXPORTS_KEPT", BUILT)
