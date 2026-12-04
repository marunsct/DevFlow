"""`module_exports` finds names a package gathers from its own modules, and never calls a partial reading whole.

After TR.1 (tool review 2026-11-26) the tool gave every name it read and said when its list was cut. Checked against
real installed packages, what it read was still short of what they export, while the answer said "These are all N
names it exports": PyYAML 6.0.3 read 29 of 104 names (its entry file gathers them with `from .loader import *` and the
like, which were skipped, so `SafeLoader` was called missing); a package defining names under a top-level `if` or
`try` (a version check, an optional speed-up) lost them; `__all__` grown with `+=` or `.extend` kept only its first
list; a submodule (`from kit import testing`) was "not exported"; and a type file's `export * from 'other-package'`
was dropped. The fixtures for PyYAML are its own entry and loader files, copied as installed.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.analysis import installed_packages, package_exports

CAPTURED = Path(__file__).parent / "captured"
BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


@pytest.fixture(autouse=True)
def _on(monkeypatch):
    monkeypatch.setenv("PACKAGE_EXPORTS_NAMED", "on")


def _site(project: Path) -> Path:
    site = project / ".venv" / "lib" / "python3.12" / "site-packages"
    site.mkdir(parents=True, exist_ok=True)
    return site


def _pyyaml(project: Path) -> None:
    """PyYAML's entry file and its loader module; the other modules it gathers with `*` are not there."""
    package = _site(project) / "yaml"
    package.mkdir()
    (package / "__init__.py").write_text((CAPTURED / "pyyaml-6.0.3-init.py.txt").read_text(encoding="utf-8"))
    (package / "loader.py").write_text((CAPTURED / "pyyaml-6.0.3-loader.py.txt").read_text(encoding="utf-8"))


def _python_package(project: Path, name: str, files: dict[str, str]) -> None:
    package = _site(project) / name
    package.mkdir()
    for relative, text in files.items():
        (package / relative).write_text(text, encoding="utf-8")


def _script_package(project: Path, name: str, type_file: str) -> None:
    package = project / "node_modules" / name
    package.mkdir(parents=True)
    (package / "package.json").write_text(json.dumps({"name": name, "types": "index.d.ts"}))
    (package / "index.d.ts").write_text(type_file, encoding="utf-8")


def _ask(project: Path, **arguments) -> dict:
    [module_exports] = package_exports.exports_tools(project)
    return module_exports.invoke(arguments)


def test_a_name_gathered_with_a_star_import_is_exported(tmp_path):
    _pyyaml(tmp_path)

    answered = _ask(tmp_path, module="yaml", name="SafeLoader")

    assert answered["exported"] is True


def test_a_package_whose_gathered_modules_cannot_all_be_read_is_not_called_whole(tmp_path):
    _pyyaml(tmp_path)

    answered = _ask(tmp_path, module="yaml")

    assert {"SafeLoader", "FullLoader", "safe_load", "dump"} <= set(answered["exports"])
    assert answered["complete"] is False
    assert "may" in answered["note"]


def test_a_name_missing_from_a_partial_reading_is_not_said_to_be_missing(tmp_path):
    _pyyaml(tmp_path)

    answered = _ask(tmp_path, module="yaml", name="YAMLError")

    assert answered["exported"] is None
    assert "may" in answered["note"]


def test_names_defined_under_a_top_level_if_or_try_are_exported(tmp_path):
    _python_package(tmp_path, "kit", {"__init__.py": (
        "import sys\n"
        "if sys.version_info >= (3, 13):\n"
        "    from types import CapsuleType as CapsuleType\n"
        "else:\n"
        "    CapsuleType = type\n"
        "try:\n"
        "    from ._speedups import fast_parse as fast_parse\n"
        "except ImportError:\n"
        "    def fast_parse(text):\n"
        "        return text\n"
        "def slow_parse(text):\n"
        "    return text\n"
    )})

    answered = _ask(tmp_path, module="kit")

    assert {"CapsuleType", "fast_parse", "slow_parse"} <= set(answered["exports"])
    assert answered["complete"] is True


def test_an_all_list_grown_after_it_is_set_gives_every_name(tmp_path):
    _python_package(tmp_path, "kit", {"__init__.py": (
        "__all__ = ['first']\n"
        "__all__ += ['second']\n"
        "__all__.extend(['third'])\n"
        "__all__.append('fourth')\n"
        "first = second = third = fourth = 1\n"
    )})

    assert sorted(_ask(tmp_path, module="kit")["exports"]) == ["first", "fourth", "second", "third"]


def test_a_package_that_makes_names_when_it_loads_is_not_called_whole(tmp_path):
    _python_package(tmp_path, "kit", {"__init__.py": (
        "def __getattr__(name):\n"
        "    import importlib\n"
        "    return getattr(importlib.import_module('kit._impl'), name)\n"
        "def helper():\n"
        "    pass\n"
    )})

    answered = _ask(tmp_path, module="kit", name="Client")

    assert answered["exported"] is None


def test_a_submodule_asked_for_by_name_is_importable_from_its_package(tmp_path):
    _python_package(tmp_path, "kit", {"__init__.py": "def helper():\n    pass\n", "testing.py": "def run():\n    pass\n"})

    answered = _ask(tmp_path, module="kit", name="testing")

    assert answered["exported"] is True and "module" in answered["note"]


def test_a_type_file_that_passes_on_another_package_s_names_exports_them(tmp_path):
    _script_package(tmp_path, "core-lib", "export declare function makeThing(): void;\n")
    _script_package(tmp_path, "front-lib", "export * from 'core-lib';\nexport declare function useThing(): void;\n")

    answered = _ask(tmp_path, module="front-lib")

    assert sorted(answered["exports"]) == ["makeThing", "useThing"] and answered["complete"] is True


def test_a_type_file_passing_on_a_package_that_is_not_installed_is_not_called_whole(tmp_path):
    _script_package(tmp_path, "front-lib", "export * from 'absent-lib';\nexport declare function useThing(): void;\n")

    answered = _ask(tmp_path, module="front-lib", name="makeThing")

    assert answered["exported"] is None


def test_a_type_file_that_assigns_a_namespace_exports_its_members(tmp_path):
    """The shape of `@types/react` and `axios`: `export = X` with the names in `declare namespace X`, no `export`."""
    _script_package(tmp_path, "ui-lib", (
        "/** A component: `function Box(props: { size: number }): Element` */\n"
        "export = UiLib;\n"
        "export as namespace UiLib;\n"
        "declare namespace UiLib {\n"
        "    function useState<S>(initial: S): [S, (next: S) => void];\n"
        "    const version: string;\n"
        "    interface Props { children?: unknown; nested: { inner(): void } }\n"
        "    type Key = string | number;\n"
        "    namespace Inner { function hidden(): void; }\n"
        "}\n"
    ))

    answered = _ask(tmp_path, module="ui-lib")

    assert sorted(answered["exports"]) == ["Inner", "Key", "Props", "useState", "version"]
    assert answered["complete"] is True


def test_a_package_whose_types_sit_beside_its_code_is_read(tmp_path):
    """The shape of `vite`: `exports` points at `./dist/index.js`, and `./dist/index.d.ts` is beside it."""
    package = tmp_path / "node_modules" / "build-lib"
    (package / "dist").mkdir(parents=True)
    (package / "package.json").write_text(json.dumps({"name": "build-lib", "exports": {".": "./dist/index.js"}}))
    (package / "dist" / "index.js").write_text("export function defineConfig(c) { return c; }\n")
    (package / "dist" / "index.d.ts").write_text("export declare function defineConfig(c: object): object;\n")

    answered = _ask(tmp_path, module="build-lib", name="defineConfig")

    assert answered["exported"] is True


def test_a_subpath_typed_by_its_types_package_is_read(tmp_path):
    """The shape of `react-dom/client`: the package ships code only, `@types/react-dom/client.d.ts` the names."""
    package = tmp_path / "node_modules" / "dom-lib"
    package.mkdir(parents=True)
    (package / "package.json").write_text(json.dumps({"name": "dom-lib", "exports": {"./client": "./client.js"}}))
    (package / "client.js").write_text("export function createRoot() {}\n")
    types = tmp_path / "node_modules" / "@types" / "dom-lib"
    types.mkdir(parents=True)
    (types / "package.json").write_text(json.dumps({"name": "@types/dom-lib"}))
    (types / "client.d.ts").write_text("export function createRoot(container: unknown): unknown;\n")

    answered = _ask(tmp_path, module="dom-lib/client", name="createRoot")

    assert answered["exported"] is True


def test_the_stuck_fix_lookup_does_not_call_a_partial_reading_the_only_names(tmp_path):
    _python_package(tmp_path, "kit", {"__init__.py": (
        "def __getattr__(name):\n"
        "    import importlib\n"
        "    return getattr(importlib.import_module('kit._impl'), name)\n"
        "def helper():\n"
        "    pass\n"
    )})

    found = installed_packages.answer(tmp_path, "ImportError: cannot import name 'helpers' from 'kit'")

    assert found is not None
    assert "only" not in found.sentence and "`helper`" in found.sentence


def test_the_new_answers_avoid_the_banned_words(tmp_path):
    _pyyaml(tmp_path)
    _python_package(tmp_path, "kit", {"__init__.py": "def helper():\n    pass\n", "testing.py": ""})
    answers = [_ask(tmp_path, module="yaml"), _ask(tmp_path, module="yaml", name="YAMLError"),
               _ask(tmp_path, module="kit", name="testing")]
    said = installed_packages.answer(tmp_path, "ImportError: cannot import name 'safe_loads' from 'yaml'").sentence

    for text in [a["note"] for a in answers] + [said]:
        assert not BANNED.search(text), text
