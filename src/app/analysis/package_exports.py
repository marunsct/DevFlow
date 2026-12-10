"""What an installed package really exports, read from its files, for a name an import asks for that it does not have (behind `PACKAGE_EXPORTS_NAMED`).

Measured over one night with a small model: it imported `createClient` and `createTestClient` from `hono/testing`,
which exports one name, `testClient`; the compiler said the name was missing and not which exist, so each rewrite guessed
again and four runs ended with a product that did not build. The harness can read the package: this reads the type
file the package's manifest points at (TypeScript and JavaScript) or the package's `__init__.py` (Python), statically -
nothing of the package is run.

The answer is the names a statement of the form `export ...` or a top-level definition gives, followed through
`export * from './x'` to a few files deep; a package it cannot read gives None and the finding goes out as it was.
"""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path

from app.switches import BUILT, declare_switch, is_on

#: Off in code like every switch; the compose file turns it on.
ON_BY_DEFAULT = False

#: How many files `export * from` is followed through, and how many import paths `package_paths` lists.
MOST_DEPTH = 3
MOST_NAMES = 60
#: How many characters of names the `module_exports` tool answers with before it says its list is cut (LF.1515).
#: The readers return every name: a list cut at 60 that read as whole told a fixer `ValidationError` and
#: `field_validator` did not exist in `pydantic`, which exports 151 names (about 2,100 characters).
MOST_ANSWER_CHARACTERS = 4000
#: How many near names an answer about one name gives.
MOST_NEAR_NAMES = 8


def enabled() -> bool:
    return is_on("PACKAGE_EXPORTS_NAMED", ON_BY_DEFAULT)


class Exports(list):
    """The names a package's files declare, sorted; `whole` is False when its files gather or make names this reading
    cannot follow, so a name not in it may still be exported (LF.2031).

    That is: a star import (`from .x import *`, `export * from 'pkg'`) of a module not there or past `MOST_DEPTH`, a
    module-level `__getattr__` with no literal `__all__`, an `__all__` grown from another module, or `export =`.
    Measured against real packages, a reading that said "These are all 29 names" of PyYAML, which exports 104, called
    `SafeLoader` missing.
    """

    def __init__(self, names: object = (), whole: bool = True) -> None:
        super().__init__(names)  # type: ignore[arg-type]
        self.whole = whole


def is_whole(names: list[str]) -> bool:
    """Whether `names` is all a package exports, as far as its files say; True for a plain list."""
    return getattr(names, "whole", True)


# --- JavaScript and TypeScript ---------------------------------------------------

_DECLARED = re.compile(
    r"^\s*export\s+(?:declare\s+)?(?:default\s+)?(?:abstract\s+)?"
    r"(?:async\s+)?(?:function\*?|class|const|let|var|interface|type|enum|namespace)\s+([A-Za-z_$][\w$]*)",
    re.M,
)
_LISTED = re.compile(r"^\s*export\s*(?:type\s*)?\{([^}]*)\}(?:\s*from\s*['\"]([^'\"]+)['\"])?", re.M)
_STAR = re.compile(r"^\s*export\s*\*\s*(?:as\s+([A-Za-z_$][\w$]*)\s*)?from\s*['\"]([^'\"]+)['\"]", re.M)
_DEFAULT = re.compile(r"^\s*export\s+default\b", re.M)
_TYPE_FILES = (".d.ts", ".d.mts", ".d.cts", ".ts", ".mts", ".cts")


def _split(specifier: str) -> tuple[str, str]:
    """`hono/testing` -> ("hono", "./testing"); `@hono/node-server` -> ("@hono/node-server", ".")."""
    parts = specifier.split("/")
    size = 2 if specifier.startswith("@") else 1
    name = "/".join(parts[:size])
    rest = "/".join(parts[size:])
    return name, ("./" + rest if rest else ".")


def _types_of(entry: object) -> str:
    """The `types` path in an `exports` entry, however its conditions nest."""
    if isinstance(entry, str):
        return entry if entry.endswith(_TYPE_FILES) else ""
    if isinstance(entry, dict):
        if isinstance(entry.get("types"), str):
            return entry["types"]
        for value in entry.values():
            found = _types_of(value)
            if found:
                return found
    return ""


_CODE_FILES = (".js", ".mjs", ".cjs")


def _code_of(entry: object) -> str:
    """The first code path in an `exports` entry, however its conditions nest: its type file may sit beside it."""
    if isinstance(entry, str):
        return entry if entry.endswith(_CODE_FILES) and "*" not in entry else ""
    if isinstance(entry, dict):
        for value in entry.values():
            found = _code_of(value)
            if found:
                return found
    return ""


def _type_file(package: Path, subpath: str) -> Path | None:
    try:
        manifest = json.loads((package / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    exports = manifest.get("exports")
    found = code = ""
    if isinstance(exports, dict):
        entry = exports.get(subpath) if subpath in exports else (
            exports if subpath == "." and not any(k.startswith(".") for k in exports) else None)
        found, code = _types_of(entry), _code_of(entry)
    if not found and subpath == ".":
        found = str(manifest.get("types") or manifest.get("typings") or "")
        code = code or str(manifest.get("main") or "")
    candidates = [package / found] if found else []
    stem = subpath[2:] if subpath != "." else ""
    candidates += [package / f"{stem}{ext}" for ext in _TYPE_FILES] if stem else []
    candidates += [package / stem / f"index{ext}" for ext in _TYPE_FILES]
    chosen = next((path for path in candidates if path.is_file()), None)
    if chosen is None and code:
        # The type file beside the code an entry names (`./dist/index.js` -> `./dist/index.d.ts`), as TypeScript
        # finds it: without this a package such as `vite` was answered "not installed" (LF.2031).
        chosen = _resolve(package / "package.json", code if code.startswith(".") else "./" + code)
    return chosen


def _resolve(importer: Path, specifier: str) -> Path | None:
    stem = (importer.parent / specifier).resolve()
    base = stem.with_suffix("") if stem.suffix in (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts") else stem
    options = [Path(f"{base}{ext}") for ext in _TYPE_FILES] + [base / f"index{ext}" for ext in _TYPE_FILES]
    return next((path for path in options if path.is_file()), None)


#: `export = name;`: the module is one value; its names are the members of `declare namespace name { ... }`.
_ASSIGNED = re.compile(r"^\s*export\s*=\s*([A-Za-z_$][\w$]*)?", re.M)
_COMMENT = re.compile(r"/\*.*?\*/|//[^\n]*", re.S)
_MEMBER = re.compile(
    r"^\s*(?:export\s+)?(?:declare\s+)?(?:abstract\s+)?(?:async\s+)?"
    r"(?:function\*?|class|const|let|var|interface|type|enum|namespace)\s+([A-Za-z_$][\w$]*)",
    re.M,
)


def _namespace_members(text: str, name: str) -> list[str] | None:
    """The names `declare namespace name { ... }` declares at its own level - each is exported, `export` written or
    not - or None when the file declares no such namespace (LF.2031: `@types/react` gives `useState` this way)."""
    bare = _COMMENT.sub("", text)
    opening = re.compile(rf"^\s*(?:export\s+)?(?:declare\s+)?namespace\s+{re.escape(name)}\s*\{{", re.M)
    members: list[str] | None = None
    for found in opening.finditer(bare):
        depth, level = 1, []
        for character in bare[found.end():]:
            if character == "{":
                depth += 1
            elif character == "}":
                depth -= 1
                if depth == 0:
                    break
            if (depth == 1 and character not in "{}") or character == "\n":
                level.append(character)
        members = (members or []) + _MEMBER.findall("".join(level))
    return members


def _entry_of(node_modules: Path, specifier: str) -> Path | None:
    """The type file `specifier` names in one `node_modules` folder where it is installed; with no type file of its
    own, its `@types` package's."""
    name, subpath = _split(specifier)
    package = node_modules / name
    if not package.is_dir():
        return None
    entry = _type_file(package, subpath)
    if entry is None:
        # A subpath too (`react-dom/client` is `@types/react-dom/client.d.ts`), LF.2031.
        entry = _type_file(node_modules / "@types" / name.replace("@", "").replace("/", "__"), subpath)
    return entry


def _installed_entry(importer: Path, specifier: str) -> Path | None:
    """The type file of the package `specifier` as `importer` would find it: the nearest `node_modules` up from it."""
    for folder in importer.parents:
        if folder.name == "node_modules":
            continue
        entry = _entry_of(folder / "node_modules", specifier)
        if entry is not None:
            return entry
    return None


def _names_of_type_file(path: Path, depth: int, seen: set[Path]) -> tuple[list[str], bool]:
    """The names a type file exports and whether the reading followed all of them (see `Exports`)."""
    if path in seen:
        return [], True
    if depth > MOST_DEPTH:
        return [], False
    seen.add(path)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return [], False
    names = list(_DECLARED.findall(text))
    whole = True
    assigned = _ASSIGNED.search(text)
    if assigned:
        members = _namespace_members(text, assigned.group(1)) if assigned.group(1) else None
        whole = members is not None
        names += members or []
    for listed, _source in _LISTED.findall(text):
        for part in listed.split(","):
            name = re.split(r"\s+as\s+", re.sub(r"^\s*type\s+", "", part.strip()))[-1].strip()
            if name and name != "default":
                names.append(name)
    if _DEFAULT.search(text):
        names.append("default")
    for alias, source in _STAR.findall(text):
        if alias:
            names.append(alias)
            continue
        # `export * from 'other-package'` passes on that package's names (LF.2031): read where it is installed.
        target = _resolve(path, source) if source.startswith(".") else _installed_entry(path, source)
        if target is None:
            whole = False
            continue
        more, followed = _names_of_type_file(target, depth + 1, seen)
        names += more
        whole = whole and followed
    return names, whole


def script_package_exports(project: Path, specifier: str) -> Exports | None:
    """The names a JavaScript or TypeScript package's entry exports, or None when it cannot be read here."""
    if not enabled() or not specifier or specifier.startswith((".", "/", "node:")):
        return None
    for base in (project, project.parent):
        entry = _entry_of(base / "node_modules", specifier)
        if entry is not None:
            names, whole = _names_of_type_file(entry, 0, set())
            return Exports(sorted(dict.fromkeys(names)), whole)
    return None


# --- Python ----------------------------------------------------------------------

def _site_packages(project: Path) -> list[Path]:
    found: list[Path] = []
    for base in (project, project.parent):
        found += sorted((base / ".venv" / "lib").glob("python*/site-packages"))
    return found


def _module_file(site: Path, parts: list[str]) -> Path | None:
    stem = site.joinpath(*parts)
    return next((c for c in (stem / "__init__.py", stem.with_suffix(".py")) if c.is_file()), None)


def _top_level(body: list[ast.stmt]):
    """The statements a module runs at its top level, those under an `if`, `try` or `with` there included.

    A version check (`if sys.version_info >= ...`) or an optional speed-up (`try: from ._c import f`) defines names
    a reading of the bare top level lost (LF.2031); every branch's names are taken.
    """
    for node in body:
        if isinstance(node, ast.If):
            yield from _top_level(node.body)
            yield from _top_level(node.orelse)
        elif isinstance(node, (ast.Try, getattr(ast, "TryStar", ast.Try))):
            yield from _top_level(node.body)
            for handler in node.handlers:
                yield from _top_level(handler.body)
            yield from _top_level(node.orelse)
            yield from _top_level(node.finalbody)
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            yield from _top_level(node.body)
        else:
            yield node


def _literal_names(value: ast.expr | None) -> list[str] | None:
    """The strings of a literal list or tuple (or a sum of them), or None when it is built some other way."""
    if isinstance(value, (ast.List, ast.Tuple)):
        if all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in value.elts):
            return [e.value for e in value.elts]  # type: ignore[attr-defined]
        return None
    if isinstance(value, ast.BinOp) and isinstance(value.op, ast.Add):
        left, right = _literal_names(value.left), _literal_names(value.right)
        return left + right if left is not None and right is not None else None
    return None


def _python_names(site: Path, parts: list[str], depth: int, seen: set[Path]) -> tuple[list[str], bool] | None:
    """The names module `parts` exports - its `__all__`, else its public top-level names - and whether the reading
    followed all of them (see `Exports`); None when it is not under `site` or cannot be parsed."""
    candidate = _module_file(site, parts)
    if candidate is None:
        return None
    if candidate in seen:
        return [], True
    seen.add(candidate)
    try:
        tree = ast.parse(candidate.read_text(encoding="utf-8", errors="replace"))
    except (SyntaxError, OSError, ValueError):
        return None
    package = parts if candidate.name == "__init__.py" else parts[:-1]
    names: list[str] = []
    listed: list[str] | None = None
    listed_whole = True
    followed = True
    lazy = False

    def to_all(value: ast.expr | None, replace_it: bool) -> None:
        nonlocal listed, listed_whole
        literal = _literal_names(value)
        if literal is None:
            listed_whole = False
            literal = []
        listed = literal if replace_it else (listed or []) + literal

    for node in _top_level(tree.body):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.append(node.name)
            lazy = lazy or node.name == "__getattr__"
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__all__":
                    to_all(node.value, replace_it=True)
                elif isinstance(target, ast.Name):
                    names.append(target.id)
                elif isinstance(target, (ast.Tuple, ast.List)):
                    names += [e.id for e in target.elts if isinstance(e, ast.Name)]
        elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and node.target.id == "__all__":
            to_all(node.value, replace_it=False)
        elif (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
              and isinstance(node.value.func, ast.Attribute) and isinstance(node.value.func.value, ast.Name)
              and node.value.func.value.id == "__all__" and node.value.func.attr in ("extend", "append")):
            argument = node.value.args[0] if node.value.args else None
            if node.value.func.attr == "append" and argument is not None:
                argument = ast.List(elts=[argument], ctx=ast.Load())
            to_all(argument, replace_it=False)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.append(node.target.id)
        elif isinstance(node, ast.Import):
            names += [(a.asname or a.name).split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names += [a.asname or a.name for a in node.names if a.name != "*"]
            if any(a.name == "*" for a in node.names):
                # `from .loader import *` gathers that module's names (LF.2031): read them where they are.
                base = package[:len(package) - (node.level - 1)] if node.level else []
                target = base + (node.module.split(".") if node.module else [])
                read = _python_names(site, target, depth + 1, seen) if depth < MOST_DEPTH and target else None
                if read is None:
                    followed = False
                else:
                    names += read[0]
                    followed = followed and read[1]
    if listed and listed_whole:
        return list(listed), True
    public = [n for n in names if not n.startswith("_")]
    if listed:
        return list(listed) + public, False
    return public, followed and not lazy


def python_package_exports(project: Path, dotted: str) -> Exports | None:
    """The public names an installed Python module exports, or None when it cannot be read here."""
    if not enabled() or not dotted or dotted.startswith("."):
        return None
    parts = dotted.split(".")
    for site in _site_packages(project):
        if _module_file(site, parts) is None:
            continue
        read = _python_names(site, parts, 0, set())
        if read is None:
            return None
        return Exports(sorted(dict.fromkeys(read[0])), read[1])
    return None


def python_submodule(project: Path, dotted: str, name: str) -> bool:
    """Whether the installed Python package `dotted` has a module `name`, which `from dotted import name` imports."""
    if not enabled() or not dotted or not name or dotted.startswith(".") or not name.isidentifier():
        return False
    parts = dotted.split(".")
    return any(_module_file(site, parts) is not None and (site.joinpath(*parts) / "__init__.py").is_file()
               and _module_file(site, parts + [name]) is not None for site in _site_packages(project))


# --- the tool a model can look with ------------------------------------------------

def _project_of(repo_root: str | Path) -> Path:
    root = Path(repo_root)
    try:
        from app.tools.repository import pinned_project_directory

        pinned = pinned_project_directory(root)
    except Exception:  # noqa: BLE001 - the workspace root is searched instead
        pinned = None
    return root / pinned if pinned else root


def nearest_names(names: list[str], wanted: str, most: int = MOST_NEAR_NAMES) -> list[str]:
    """The names closest to `wanted`: those containing it or contained in it (any case), then the most alike."""
    import difflib

    if not wanted:
        return []
    low = wanted.lower()
    others = [n for n in names if n != wanted]
    near = [n for n in others if low in n.lower() or n.lower() in low]
    near += difflib.get_close_matches(wanted, others, n=most, cutoff=0.6)
    return list(dict.fromkeys(near))[:most]


def exports_said(names: list[str], most: int, wanted: str = "", quote: bool = False) -> str:
    """The names for a sentence that goes on from "exports": "only: a, b" when all of them fit in `most`; past it,
    how many there are, those nearest `wanted` first, and how many are left out - never a cut list read as whole."""
    shown = (lambda n: f"`{n}`") if quote else (lambda n: n)
    if not names:
        return "nothing readable"
    # A partial reading is never "only" these (LF.2031).
    whole = is_whole(names)
    if len(names) <= most:
        return ("only: " if whole else f"{_PARTIAL_SAID}: ") + ", ".join(shown(n) for n in names)
    first = list(dict.fromkeys(nearest_names(names, wanted) + names))[:most]
    return (f"{len(names)} names" + ("" if whole else f" ({_PARTIAL_SAID})") + ", among them: "
            + ", ".join(shown(n) for n in first) + f" and {len(names) - most} more")


#: How a sentence names a partial reading's list.
_PARTIAL_SAID = "at least these, read from its files; it may export more that they gather or make as it loads"


def _fitted(names: list[str], most: int = MOST_ANSWER_CHARACTERS) -> list[str]:
    """The names, in order, as far as they fit in `most` characters of a list."""
    kept: list[str] = []
    used = 0
    for name in names:
        used += len(name) + 4
        if used > most:
            break
        kept.append(name)
    return kept


#: What an answer from a partial reading adds (LF.2031).
_PARTIAL_NOTE = ("Its files also gather or make names as it loads that this reading cannot follow, so a name not "
                 "here may still be exported: a one-line import of it in a command settles it.")


def _answer(module: str, names: list[str], name: str, submodule: bool = False) -> dict:
    """The tool's answer: the whole list, a list that says it is cut or partial, or, asked for one `name`, whether
    it is there - `exported` None when a partial reading does not have it."""
    whole = is_whole(names)
    if name:
        if name in names:
            return {"module": module, "name": name, "exported": True,
                    "note": f"`{module}` exports `{name}`: import it from `{module}`."}
        if submodule:
            return {"module": module, "name": name, "exported": True,
                    "note": f"`{name}` is a module of `{module}`: `from {module} import {name}` imports it, and "
                            f"`{module}.{name}` names it for this tool."}
        near = nearest_names(names, name)
        nearest = f"; the nearest: {', '.join(f'`{n}`' for n in near)}" if near else ""
        if not whole:
            return {"module": module, "name": name, "exported": None, "nearest": near,
                    "note": f"`{module}`'s files declare no `{name}` among the {len(names)} names read{nearest}. "
                            + _PARTIAL_NOTE}
        return {"module": module, "name": name, "exported": False, "nearest": near,
                "note": f"`{module}` exports no `{name}` (it exports {len(names)} names){nearest}. "
                        "Import one of those, or write the function yourself."}
    shown = _fitted(names)
    if len(shown) == len(names):
        if not whole:
            return {"module": module, "exports": list(names), "count": len(names), "complete": False,
                    "note": f"These are the {len(names)} names its files declare. " + _PARTIAL_NOTE}
        return {"module": module, "exports": list(names), "count": len(names), "complete": True,
                "note": f"These are all {len(names)} names it exports; import from this list or write the function "
                        "yourself."}
    return {"module": module, "exports": shown, "count": len(names), "cut": True, "complete": False,
            "note": f"The list is cut: {len(shown)} of its {len(names)} names are shown, so a name not shown may "
                    "still be exported. Ask again with `name` set to the name you mean to import to learn whether it "
                    "is exported, and its nearest names if not." + ("" if whole else " " + _PARTIAL_NOTE)}


def exports_of(repo_root: str | Path, module: str, name: str = "") -> dict:
    """What the installed package or module `module` exports, for the tool; {"error": ...} when it cannot be read.

    With `name`, whether it exports that one name and, if not, the names nearest it. A list past
    `MOST_ANSWER_CHARACTERS` is cut and says so, with how many names there are (LF.1515).
    """
    module = str(module or "").strip()
    name = str(name or "").strip()
    if not module or module.startswith((".", "/")):
        return {"error": "Name an installed package or one of its subpaths, as an import writes it "
                         "(`hono/testing`, `@hono/node-server`, `fastapi`, `jwt`); for a file of this project, read it."}
    project = _project_of(repo_root)
    names = script_package_exports(project, module)
    if names is not None:
        return _answer(module, names, name)
    names = python_package_exports(project, module)
    if names is not None:
        submodule = bool(name) and name not in names and python_submodule(project, module, name)
        return _answer(module, names, name, submodule)
    return {"error": f"`{module}` is not installed in this project, or its files cannot be read. "
                     "Install it first, or check the name with look_up_package."}


#: The languages whose installed packages `exports_of` reads.
READABLE_LANGUAGES = frozenset({"javascript", "typescript", "python"})


def _its_packages_are_readable(repo_root: str | Path) -> bool:
    """Whether the project's pack is in a language this tool reads; True with no pack, as before. Never raises."""
    try:
        from app.stacks import contract

        found = contract.the_pack(Path(repo_root))
        return found is None or str(getattr(found[0], "language", "") or "").lower() in READABLE_LANGUAGES
    except Exception:  # noqa: BLE001 - offered, as before
        return True


def exports_tools(repo_root: str | Path) -> list:
    """The `module_exports` tool as a list, empty when it is switched off or the stack's packages are not ones it reads.

    It reads JavaScript and Python packages only. Measured on a PHP run: asked for `Slim\\Factory\\AppFactory`, installed
    under `vendor/`, it answered "not installed in this project ... Install it first", and the builder was sent the
    wrong way.
    """
    if not enabled() or not _its_packages_are_readable(repo_root):
        return []
    from langchain_core.tools import tool

    @tool
    def module_exports(module: str, name: str = "") -> dict:
        """Read the names an installed package really exports, before importing a name from it.

        Use it whenever you are about to import something from a package you are not sure of: a name you remember
        may not exist (a test client, a helper). Reads the installed files; runs nothing. A long list is cut and
        says so; set `name` to learn whether one name is exported.

        Args:
            module: the package or subpath as an import writes it - `hono/testing`, `@hono/node-server`,
                `fastapi`, `jwt`, `sqlalchemy.orm`.
            name: optional - one name you mean to import; the answer says whether the package exports it and,
                if not, the names nearest it.
        """
        return exports_of(repo_root, module, name)

    return [module_exports]


#: The tool's name, as a stack's guidance names it where that guidance tells the writers to use it.
TOOL_NAME = "module_exports"


def _the_stack_s_guidance_names_it(repo_root: str | Path) -> bool:
    """Whether the guidance of the pack the project was set up with names the tool. Never raises."""
    try:
        from app.stacks import contract

        found = contract.the_pack(Path(repo_root))
    except Exception:  # noqa: BLE001 - not offered
        return False
    return found is not None and TOOL_NAME in str(getattr(found[0], "guide", "") or "")


def exports_tools_in_the_tool_list(repo_root: str | Path) -> list:
    """`exports_tools`, for a stage's default list of tools: only where the stack's own guidance names the tool.

    Measured over 15 runs (Fable review 2026-12-10, D1): offered in 919 requests and called in none. Its schema is
    carried by every request it is offered in, so it is offered only where a stack's guidance tells the writers to
    check an installed package's exports with it; the harness's own answers that quote a package's exports (an import
    of a name the package lacks) read the packages directly and are unchanged.
    """
    return exports_tools(repo_root) if _the_stack_s_guidance_names_it(repo_root) else []


# --- a path the package does not export ---------------------------------------------

def package_paths(project: Path, specifier: str) -> list[str] | None:
    """The import paths an installed JavaScript package offers (`hono`, `hono/cors`, ...) when `specifier` is not one.

    Measured on a small-model run: `import { bodyLimit } from 'hono/middleware'`, a path Hono does not export; the compiler
    said only "cannot find module", Node `ERR_PACKAGE_PATH_NOT_EXPORTED`. The package's manifest lists the paths it exports.
    None when the package is not installed, the path is one it exports, or its manifest lists none.
    """
    if not enabled() or not specifier or specifier.startswith((".", "/", "node:")):
        return None
    name, subpath = _split(specifier)
    for base in (project, project.parent):
        package = base / "node_modules" / name
        if not package.is_dir():
            continue
        try:
            exports = json.loads((package / "package.json").read_text(encoding="utf-8")).get("exports")
        except (OSError, ValueError):
            return None
        if not isinstance(exports, dict):
            return None
        keys = [key for key in exports if key.startswith(".") and "*" not in key and key != "./package.json"]
        if not keys or subpath in exports:
            return None
        offered = sorted(name if key == "." else f"{name}/{key[2:]}" for key in keys)
        return offered[:MOST_NAMES]
    return None


declare_switch("PACKAGE_EXPORTS_NAMED", BUILT)
