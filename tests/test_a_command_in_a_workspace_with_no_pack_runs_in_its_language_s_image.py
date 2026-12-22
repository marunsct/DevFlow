"""A command in a workspace with no pack record runs in the image of the language its own files are written in.

Measured on a sealed change-request run: the run started from an earlier product (`server.py`, `start.sh`) and so had
no pack record. Its acceptance suite passed 40 of 40, then the harness started the product its user's way, `sh
start.sh`, in a container chosen by the executable alone: a bare Debian, `exec: python3: not found`, exit code 127.
The run ended "not ready to release" for a correct product.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app.stacks.languages import image_of, language, language_of_files
from app.tools.sandbox import _image_for


def _project(root: Path, files: dict[str, str]) -> Path:
    for relative, text in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


@pytest.mark.parametrize(("files", "expected"), [
    ({"tasks-api/server.py": "print(1)\n", "tasks-api/start.sh": "exec python3 server.py\n"}, "python"),
    ({"svc/server.js": "1\n", "svc/lib/a.js": "1\n", "svc/start.sh": "exec node server.js\n"}, "javascript"),
    ({"svc/main.go": "package main\n", "svc/go.mod": "module x\n", "svc/tool.py": "1\n", "svc/x.go": "1\n"}, "go"),
])
def test_a_workspace_s_language_is_the_one_most_of_its_source_is_written_in(tmp_path, files, expected):
    root = _project(tmp_path, files)

    assert language_of_files(root).name == expected


def test_installed_folders_do_not_decide_the_language(tmp_path):
    files = {"svc/server.py": "1\n", **{f"svc/node_modules/pkg/f{i}.js": "1\n" for i in range(9)}}
    root = _project(tmp_path, files)

    assert language_of_files(root).name == "python"


def test_a_workspace_with_no_source_has_no_language(tmp_path):
    root = _project(tmp_path, {"README.md": "hello\n"})

    assert language_of_files(root) is None


def test_a_shell_start_with_no_pack_record_runs_in_the_projects_language_image(tmp_path):
    root = _project(tmp_path, {"tasks-api/server.py": "print(1)\n", "tasks-api/start.sh": "exec python3 server.py\n"})

    assert _image_for("sh", root) == image_of(language("python"))
    assert _image_for(".venv/bin/pytest", root) == image_of(language("python"))
