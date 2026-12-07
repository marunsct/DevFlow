"""An import no manifest declares is one bundled defect at the CI gate.

Measured: one run's product imported `jsdom` under an empty
`devDependencies`, a full `node_modules` and a lockfile of thirty-nine
packages - the bare install had landed it somewhere the product's own
commands never read, and a clean install (`npm ci`) provides none of it.
The reconciliation is deterministic - parse the imports, read the
manifests, name the gap - and the CI gate bundles the gaps into one
defect for the fixer instead of a model discovering them in a failing
runner (Initiative K.4).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.analysis import dependency_drift
from app.graph import workflow
from app.stacks import contract

BANNED = ("task", "tasks", "to-do", "todo", "button", "click", "checkbox")


def _a_javascript_project(tmp_path: Path, *, manifest: dict | None, code: str) -> Path:
    project = tmp_path / "project"
    (project / "src").mkdir(parents=True)
    if manifest is not None:
        (project / "package.json").write_text(json.dumps(manifest), encoding="utf-8")
    (project / "src" / "app.js").write_text(code, encoding="utf-8")
    return project


def test_a_javascript_import_no_manifest_declares_is_found(tmp_path: Path) -> None:
    project = _a_javascript_project(
        tmp_path,
        manifest={"dependencies": {"express": "^4.0.0"}},
        code='import express from "express";\nimport { JSDOM } from "jsdom";\n',
    )

    found = dependency_drift.undeclared(project)

    assert [(name, lang) for name, _, lang in found] == [("jsdom", "javascript")]
    assert found[0][1] == str(Path("src") / "app.js")


def test_a_scoped_package_is_named_whole(tmp_path: Path) -> None:
    project = _a_javascript_project(
        tmp_path,
        manifest={"dependencies": {}},
        code='import { Hono } from "hono";\nimport x from "@acme/widgets/gear";\n',
    )

    names = sorted(name for name, _, _ in dependency_drift.undeclared(project))

    assert names == ["@acme/widgets", "hono"]


@pytest.mark.parametrize("manifest, code", [
    ({"devDependencies": {"@playwright/test": "^1.40.0"}}, 'import { test } from "@playwright/test";\n'),
    # Without a manifest there is nothing to reconcile against.
    (None, 'import { JSDOM } from "jsdom";\n'),
    ({"dependencies": {}}, 'import fs from "node:fs";\nimport path from "path";\nimport { test } from "node:test";\n'
                           'import store from "./store.mjs";\nimport data from "#data";\n'),
], ids=["a-dev-dependency", "no-manifest", "built-ins-and-relative-specifiers"])
def test_a_javascript_import_that_needs_no_declaring_is_not_found(tmp_path: Path, manifest, code) -> None:
    assert dependency_drift.undeclared(_a_javascript_project(tmp_path, manifest=manifest, code=code)) == []


def test_a_python_import_no_manifest_declares_is_found_by_its_distribution_name(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "requirements.txt").write_text("fastapi\n", encoding="utf-8")
    (project / "app.py").write_text(
        "import fastapi\nimport yaml\nfrom PIL import Image\n", encoding="utf-8"
    )

    found = dependency_drift.undeclared(project)

    # The names a fixer must declare are the distributions', not the imports'.
    assert sorted((name, lang) for name, _, lang in found) == [
        ("pillow", "python"),
        ("pyyaml", "python"),
    ]


@pytest.mark.parametrize("files", [
    {"requirements.txt": "flask\n", "helper.py": "",
     "src/app.py": "import os, sys, json\nimport helper\nimport flask\nfrom pathlib import Path\n"},
    # A dash-suffixed distribution declares its import.
    {"requirements.txt": "psycopg2-binary==2.9\n", "db.py": "import psycopg2\n"},
], ids=["stdlib-and-project-modules", "a-dash-suffixed-distribution"])
def test_a_python_import_that_needs_no_declaring_is_not_found(tmp_path: Path, files) -> None:
    project = tmp_path / "project"
    for name, text in files.items():
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_text(text, encoding="utf-8")

    assert dependency_drift.undeclared(project) == []


def test_a_pyproject_manifest_is_read(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "notes"\ndependencies = [\n  "flask>=3",\n]\n',
        encoding="utf-8",
    )
    (project / "app.py").write_text("import flask\nimport requests\n", encoding="utf-8")

    found = dependency_drift.undeclared(project)

    assert [(name, lang) for name, _, lang in found] == [("requests", "python")]


def test_the_gate_bundles_the_drift_into_one_defect(tmp_path: Path, monkeypatch) -> None:
    """Every undeclared import of a batch rides one defect, named by package
    and file - not one defect per import, which is how thirteen defects from
    one root cause were measured."""
    from app.analysis import language_service as service
    from app.graph import engineering

    project = tmp_path / "project"
    project.mkdir()
    (project / "pyproject.toml").write_text('[project]\nname = "notes"\ndependencies = [\n  "flask>=3",\n]\n')
    (project / "app.py").write_text("import flask\nimport requests\n")
    (project / "store.py").write_text("import yaml\n")
    monkeypatch.setattr(engineering.ci, "changed_since", lambda root, since: ["project/app.py", "project/store.py"])
    monkeypatch.setattr("app.tools.repository.pinned_project_directory", lambda root: "project")
    monkeypatch.setattr(service, "underlined", lambda *a, **k: service.Underlined())
    monkeypatch.setattr(service, "_pyright_diagnostics", lambda project: [], raising=False)

    found = engineering.underlined_in_the_batch({}, str(tmp_path), "base")

    [defect] = found
    text = f"{defect.description} {defect.actual_behavior}"
    assert "requests" in text and "pyyaml" in text.lower() and "flask" not in defect.description


def test_the_defect_text_is_plain_language() -> None:
    from app.agents.specialists import ReportedDefect

    defect = dependency_drift.the_bundled_defect(
        [("jsdom", "src/app.js", "javascript"), ("pyyaml", "tools/notes.py", "python")],
        owner="backend",
    )

    assert isinstance(defect, ReportedDefect)
    assert "jsdom" in defect.description and "pyyaml" in defect.description
    assert "no manifest declares" in defect.description
    assert defect.severity == "major"
    assert defect.affected_files == ["package.json", "requirements.txt"]
    text = " ".join(str(v) for v in defect.model_dump().values() if v)
    for word in BANNED:
        assert not re.search(rf"\b{word}\b", text, re.IGNORECASE), word


def _installed(project, name, version, *, tops=(), requires=()):
    info = project / ".venv" / "lib" / "python3.12" / "site-packages" / f"{name.replace('-', '_')}-{version}.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n"
                                   + "".join(f"Requires-Dist: {r}\n" for r in requires))
    if tops:
        (info / "top_level.txt").write_text("\n".join(tops) + "\n")


def test_an_import_the_installed_packages_name_and_a_required_one_are_declared(tmp_path):
    """Measured on one run: `jose` (what `python-jose` installs) and `starlette` (what
    `fastapi` requires) were reported undeclared, and a fixer that declared `jose` would
    install an unrelated package of that name."""
    project = tmp_path / "shop"
    (project / "shop_pkg").mkdir(parents=True)
    (project / "pyproject.toml").write_text(
        '[project]\nname = "shop"\ndependencies = ["fastapi>=0.149", "python-jose[cryptography]>=3.5.0"]\n')
    (project / "shop_pkg" / "auth.py").write_text(
        "from jose import jwt\nfrom starlette.middleware import Middleware\nimport requests\n")
    _installed(project, "python-jose", "3.5.0", tops=("jose",))
    _installed(project, "fastapi", "0.149.0", requires=("starlette>=0.46.0", "pydantic>=2", 'httpx; extra == "all"'))
    _installed(project, "starlette", "1.9.0", tops=("starlette",))

    found = dependency_drift.undeclared(project)

    assert [name for name, _, _ in found] == ["requests"]


def test_a_bundled_defect_raised_before_is_closed_once_the_reconciliation_finds_them_declared(tmp_path):
    """Measured live: the defect was raised by the reconciliation before it read the installed
    packages, and two fixers in turn "declared" `jose` - each broke the product and was reverted."""
    from app.analysis import dependency_drift
    from app.graph import engineering

    project = tmp_path / "shop"
    (project / "shop_pkg").mkdir(parents=True)
    (tmp_path / ".project-directory").write_text("shop\n")
    (project / "pyproject.toml").write_text('[project]\nname = "shop"\ndependencies = ["python-jose>=3.5.0"]\n')
    (project / "shop_pkg" / "auth.py").write_text("from jose import jwt\nimport requests\n")
    _installed(project, "python-jose", "3.5.0", tops=("jose",))
    stale = dependency_drift.the_bundled_defect([("jose", "shop_pkg/auth.py", "python")], owner="backend")
    real = dependency_drift.the_bundled_defect([("requests", "shop_pkg/auth.py", "python")], owner="backend")

    assert "declared now" in engineering.no_longer_underlined(str(tmp_path), stale.description)
    assert engineering.no_longer_underlined(str(tmp_path), real.description) == ""


def test_the_defect_names_the_manifests_where_the_change_is(tmp_path) -> None:
    """Measured on one gate run: it named the importing files, and the fix rewrote them, not the manifests."""
    (tmp_path / "requirements-dev.txt").write_text("pytest\n")
    (tmp_path / "package.json").write_text("{}")

    defect = dependency_drift.the_bundled_defect(
        [("sqlalchemy", "shop/database.py", "python"), ("axios", "src/api.ts", "javascript"),
         ("bcrypt", "shop/auth.py", "python")],
        owner="backend", project=tmp_path,
    )

    assert defect.affected_files == ["requirements-dev.txt", "package.json"]


def test_a_cause_leads_the_symptoms_it_is_merged_with() -> None:
    from app.agents.specialists import ReportedDefect
    from app.graph.workflow import _one_defect_per_cause

    symptom = ReportedDefect(
        description="`shop/acceptance/orders.spec.js` fails. Its output ends: No module named `sqlalchemy`",
        severity="major", reproduction_steps="Run the suite.", expected_behavior="It passes.",
        actual_behavior="ModuleNotFoundError", affected_files=["shop/database.py"], owner="backend")
    cause = dependency_drift.the_bundled_defect([("sqlalchemy", "shop/database.py", "python")], owner="backend")
    cause = cause.model_copy(update={"affected_files": ["requirements.txt", "shop/database.py"]})

    merged = _one_defect_per_cause([symptom, cause])

    assert len(merged) == 1
    assert merged[0].description.startswith(dependency_drift.OPENING)
    assert merged[0].affected_files[0] == "requirements.txt"


def test_a_symptom_does_not_join_causes_in_different_files() -> None:
    """Measured on one gate run: unknown imports in five files and the undeclared packages, merged under one failing test."""
    from app.agents.specialists import ReportedDefect
    from app.graph.workflow import _one_defect_per_cause

    def finding(path: str, name: str) -> ReportedDefect:
        return ReportedDefect(
            description=f"shop/{path} line 3: \"{name}\" is unknown import symbol - this fails when the code runs.",
            severity="major", reproduction_steps="Read it.", expected_behavior="It resolves.",
            actual_behavior="unknown import symbol", affected_files=[f"shop/{path}"], owner="backend",
            source="language service")

    symptom = ReportedDefect(
        description="`shop/acceptance/orders.spec.js` fails. Its output ends: cannot import \"get_db\", \"tag_response\", \"tag_create\"",
        severity="major", reproduction_steps="Run the suite.", expected_behavior="It passes.",
        actual_behavior="ImportError", affected_files=[], owner="backend")
    auth = finding("routers/auth.py", "get_db")
    schemas = [finding("schemas/__init__.py", "tag_response"), finding("schemas/__init__.py", "tag_create")]

    merged = _one_defect_per_cause([symptom, auth, *schemas])

    assert len(merged) == 2
    assert {tuple(d.affected_files) for d in merged} == {("shop/routers/auth.py",), ("shop/schemas/__init__.py",)}


def test_the_defect_says_which_manifest_each_package_goes_in(tmp_path) -> None:
    """Measured on one gate run: the fix put a JavaScript package into `requirements.txt`, which then failed to install."""
    (tmp_path / "requirements.txt").write_text("fastapi\n")
    (tmp_path / "package.json").write_text("{}")

    defect = dependency_drift.the_bundled_defect(
        [("recharts", "src/pages/Analytics.tsx", "javascript"), ("passlib", "shop/auth.py", "python"),
         ("python-dotenv", "shop/config.py", "python")],
        owner="backend", project=tmp_path,
    )

    assert "declare `recharts` in `package.json`" in defect.expected_behavior
    assert "declare `passlib`, `python-dotenv` in `requirements.txt`" in defect.expected_behavior


# --- a defect settled once declared; imports read from the syntax tree, and a local module is never one ---------------

def _a_python_service(tmp_path, declared: bool) -> str:
    (tmp_path / contract.CONTRACT_FILE).parent.mkdir(parents=True)
    (tmp_path / contract.CONTRACT_FILE).write_text(json.dumps({"pack": "python-http-api", "project": "items-api",
        "install": [[".venv/bin/python", "-m", "pip", "install", "-r", "requirements.txt"]]}))
    package = tmp_path / "items-api" / "items_api"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "auth.py").write_text("import bcrypt\n")
    (tmp_path / "items-api" / "requirements.txt").write_text("fastapi\n" + ("bcrypt>=4\n" if declared else ""))
    return str(tmp_path)


def test_an_undeclared_package_defect_is_settled_once_declared_and_not_before(tmp_path):
    """Measured on a gate run: the fixer declared both packages in the manifest the install reads, and the defect was
    left open - "its own tests" were unit tests that mentioned the package and failed for another reason."""
    defect = SimpleNamespace(description=f"{dependency_drift.OPENING} `bcrypt` (imported in `items_api/auth.py`).")
    assert workflow._the_defect_s_tests_in(_a_python_service(tmp_path / "a", True), "after defect_fix_1_0", defect) is True
    assert workflow._the_defect_s_tests_in(_a_python_service(tmp_path / "b", False), "after defect_fix_1_0", defect) is False


def test_prose_in_a_docstring_is_no_import_and_real_imports_are():
    """Measured on a Measure run: a docstring line "import of ``app.main`` which would trigger..." raised a package
    called `of`, and the fast rewrite declared `of==0.0.1` in the manifest."""
    imported = dependency_drift._imports_in_source(
        '"""Routes.\n\n    import of ``pkg.main`` which would trigger re-execution of its\n    startup.\n"""\n'
        "import bcrypt\nfrom fastapi import APIRouter\nimport os, requests\nfrom . import models\n"
    )
    assert "of" not in imported and {"bcrypt", "fastapi", "os", "requests"} <= set(imported)


def test_a_namespace_package_a_sibling_module_and_the_test_tree_are_local(tmp_path):
    project = tmp_path / "app"
    (project / "src" / "models").mkdir(parents=True)
    (project / "tests").mkdir()
    (project / "tests" / "conftest.py").write_text("x = 1\n")
    (project / "tests" / "helpers.py").write_text("y = 2\n")
    script = project / "tests" / "test_x.py"
    script.write_text("import conftest\nimport helpers\nfrom src import models\nimport models\nimport requests\n")
    local = lambda m: dependency_drift._a_local_module(project, script, m)
    assert local("conftest") and local("helpers") and local("src") and local("models") and not local("requests")


def test_a_project_module_imported_by_the_wrong_path_is_no_package_to_declare(tmp_path):
    """`from database import` in the tests, for `tasks_api/database.py`, was reported as an undeclared
    package `database`."""
    project = tmp_path / "tasks-api"
    (project / "tasks_api").mkdir(parents=True)
    (project / "tasks_api" / "database.py").write_text("def init_db():\n    pass\n")
    (project / "tests").mkdir()
    script = project / "tests" / "test_database.py"
    script.write_text("from database import init_db\nimport bcrypt\n")
    assert dependency_drift._a_local_module(project, script, "database")
    assert not dependency_drift._a_local_module(project, script, "bcrypt")
