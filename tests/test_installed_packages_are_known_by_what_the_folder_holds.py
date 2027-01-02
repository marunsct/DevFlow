"""An environment inside the product is not the product, whatever its folder is called.

Measured: an agent made a second environment in the project under a name of its own and deleted only its marker file.
506 files were committed, and a check raised six defects in the packaged installer's code; the fixing took 23 minutes.
Three readers of a product each had their own list of folder names, and no list held this one.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

MARKED, UNMARKED, TARGET = "with its marker file", "its marker file deleted", "packages put straight into it"


@pytest.fixture(params=[MARKED, UNMARKED, TARGET])
def project(request, tmp_path) -> Path:
    """A small package, and beside it a folder of installed packages under a name no list holds."""
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "main.py").write_text("def main():\n    return 1\n")
    probe = tmp_path / "probe"
    site = probe if request.param == TARGET else probe / "lib" / "python3.12" / "site-packages"
    (site / "installer").mkdir(parents=True)
    (site / "installer" / "main.py").write_text("import tomllib\nraise NotImplementedError\n")
    (site / "installer-1.0.dist-info").mkdir()
    (site / "installer-1.0.dist-info" / "METADATA").write_text("Name: installer\n")
    (site / "installer-1.0.dist-info" / "RECORD").write_text("installer/main.py,,\ninstaller-1.0.dist-info/METADATA,,\n")
    if request.param == MARKED:
        (probe / "pyvenv.cfg").write_text("home = /usr/bin\n")
    return tmp_path


def _inside(paths) -> list[str]:
    return [str(path) for path in paths if "installer" in str(path)]


def test_no_check_reads_it(project):
    from app.analysis.walk import files_under

    assert [path.name for path in files_under(project)] == ["main.py"]


def test_no_listing_shows_it(project):
    from app.tools.repository import list_repository_files

    assert _inside(list_repository_files(project)) == []


def test_an_agent_s_search_does_not_show_it_unless_it_names_the_folder(project):
    from app.agents.workspace_backend import WorkspaceBackend

    backend = WorkspaceBackend(root_dir=str(project), virtual_mode=True)

    assert _inside(m["path"] for m in backend.glob("**/*.py").matches) == []
    named = "/" + next(project.glob("**/installer")).parent.relative_to(project).as_posix()
    assert _inside(m["path"] for m in backend.glob("**/*.py", named).matches) != []


@pytest.mark.parametrize("commit", ["commit_all", "commit_milestone", "snapshot_workspace"])
def test_it_is_never_committed(project, commit):
    from app.tools import version_control

    version_control.initialise_repository(project)
    (project / "app" / "more.py").write_text("x = 1\n")
    if commit == "commit_milestone":
        version_control.commit_milestone(project, sprint=1, goal="g")
        ref = "HEAD"
    else:
        ref = getattr(version_control, commit)(project, "a stage")

    tree = subprocess.run(["git", "ls-tree", "-r", "--name-only", str(ref)], cwd=project, capture_output=True, text=True)

    assert "app/more.py" in tree.stdout
    assert _inside(tree.stdout.splitlines()) == []


def test_its_modules_are_not_the_product_s_own(project):
    """Read as the product's own, an import of a package the manifest lacks was not reported."""
    from app.analysis.dependency_drift import _the_project_s_modules

    assert "installer" not in _the_project_s_modules(project)
    assert "main" in _the_project_s_modules(project)


def test_the_type_check_leaves_it_out(project, monkeypatch):
    """The checker is a program of its own: what it is told to leave out is the contract with it."""
    import json

    from app.analysis import language_service

    told: list[str] = []

    def run(argv, **_given):
        config = json.loads(Path(argv[-1]).read_text())
        told.extend(str((Path(argv[-1]).parent / name).resolve()) for name in config["exclude"])
        return subprocess.CompletedProcess(argv, 0, "{}", "")

    monkeypatch.setattr(language_service, "_pyright", lambda: "pyright")
    monkeypatch.setattr(language_service.shutil, "which", lambda _name: "node")
    monkeypatch.setattr(language_service.subprocess, "run", run)

    language_service._pyright_diagnostics(project)

    assert str(project / "probe") in told


def test_a_folder_of_the_product_s_own_called_lib_is_read(tmp_path):
    from app.analysis.walk import files_under

    (tmp_path / "web" / "lib").mkdir(parents=True)
    (tmp_path / "web" / "lib" / "api.ts").write_text("export const a = 1;\n")

    assert [path.name for path in files_under(tmp_path)] == ["api.ts"]


def test_a_package_built_in_place_does_not_hide_the_product_beside_it(tmp_path):
    """Its record sits among the product's own files: the folder is still the product's."""
    from app.stacks.languages import holds_installs

    (tmp_path / "app-1.0.dist-info").mkdir()
    (tmp_path / "app-1.0.dist-info" / "RECORD").write_text("app/__init__.py,,\n")
    for name in ("main.py", "store.py", "models.py"):
        (tmp_path / name).write_text("x = 1\n")

    assert not holds_installs(tmp_path)
