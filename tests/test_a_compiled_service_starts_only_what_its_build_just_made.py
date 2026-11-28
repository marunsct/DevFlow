"""A compiled service's kept start runs only what its build has just made, never an output an earlier build left.

Measured on a Rust run: a renamed package made the build write another file, the start ran the one an earlier build
had left, and the smoke, the suite, every fixer and the hidden tests measured code the sources no longer held (0 of 9).
The Rust start was fixed alone; the Java start ran `target/app.jar` and the TypeScript starts `dist/main.js`, paths an
earlier build can leave behind when the build writes elsewhere (`<finalName>` dropped, an entry file renamed, an
`outDir` or `rootDir` changed).

The start script is run for real, with the build tool and the runtime replaced by small programs on `PATH` (they are
the unmanaged edge): the build writes where the test says, the runtime says which file it was handed.
"""
from __future__ import annotations

import stat
import subprocess
from pathlib import Path

import pytest

from app.stacks import pack_named

#: pack, its build tool, the file the start runs, where a build that changed its output path writes instead.
COMPILED = [
    ("java-spring-api", "mvn", "java", "target/app.jar", "target/notes-api-1.0.0.jar"),
    ("node-hono-api", "npm", "node", "dist/main.js", "dist/src/main.js"),
    ("node-nest-api", "npm", "node", "dist/main.js", "dist/src/main.js"),
]


def _tool(directory: Path, name: str, body: str) -> None:
    path = directory / name
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _started(tmp_path: Path, pack_name: str, build_tool: str, runtime: str, writes: str) -> tuple[Path, dict]:
    pack = pack_named(pack_name)
    project = tmp_path / "notes-api"
    project.mkdir()
    (project / "start.sh").write_text(pack.filled_files(pack.files, "notes-api", "Notes", "notes_api")["start.sh"])
    tools = tmp_path / "tools"
    tools.mkdir()
    _tool(tools, build_tool, f'mkdir -p "$(dirname {writes})" && echo "this build" > {writes}\n')
    _tool(tools, runtime, 'for last in "$@"; do :; done; echo "ran $last: $(cat "$last")"\n')
    return project, {"PATH": f"{tools}:/usr/bin:/bin", "HOME": str(tmp_path)}


def _run(project: Path, env: dict) -> subprocess.CompletedProcess:
    return subprocess.run(["sh", "start.sh"], cwd=project, env=env, capture_output=True, text=True, timeout=30)


def _left_by_an_earlier_build(project: Path, output: str) -> None:
    old = project / output
    old.parent.mkdir(parents=True, exist_ok=True)
    old.write_text("an earlier build")


@pytest.mark.parametrize("pack_name,build_tool,runtime,output,elsewhere", COMPILED)
def test_an_output_an_earlier_build_left_is_never_run(tmp_path, pack_name, build_tool, runtime, output, elsewhere):
    project, env = _started(tmp_path, pack_name, build_tool, runtime, writes=elsewhere)
    _left_by_an_earlier_build(project, output)

    finished = _run(project, env)

    assert "an earlier build" not in finished.stdout
    assert finished.returncode != 0
    assert output in finished.stderr and "without writing" in finished.stderr


@pytest.mark.parametrize("pack_name,build_tool,runtime,output,elsewhere", COMPILED)
def test_the_output_this_build_wrote_is_what_starts(tmp_path, pack_name, build_tool, runtime, output, elsewhere):
    project, env = _started(tmp_path, pack_name, build_tool, runtime, writes=output)
    _left_by_an_earlier_build(project, output)

    finished = _run(project, env)

    assert finished.returncode == 0, finished.stderr
    assert finished.stdout.strip() == f"ran {output}: this build"


def test_the_rust_container_copies_the_binary_its_build_made_not_one_named_at_scaffold():
    """The release Dockerfile copied `target/release/<package as scaffolded>`: a renamed package failed its build."""
    pack = pack_named("rust-axum-api")
    dockerfile = pack.render_release_files("notes-api", "Notes", "notes_api")["Dockerfile"]

    assert "target/release/notes_api" not in dockerfile and "target/release/notes-api" not in dockerfile
    assert "--message-format=json" in dockerfile and '"executable"' in dockerfile
