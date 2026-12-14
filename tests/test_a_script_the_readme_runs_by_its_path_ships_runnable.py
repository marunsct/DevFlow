"""A script the README tells a stranger to run by its path ships with the execute bit set.

Measured on one run: the README's start line was `PORT=8080 DATA_DIR=./data ./start.sh` and `start.sh` (a `#!/bin/bash`
launcher the harness keeps) was on disk as mode 644. The stranger replay got `sh: 1: ./start.sh: Permission denied`,
the release was held once to "make the README and the product agree", and no stage could set the bit (no role may run
`chmod`), so the run ended not deliverable on a product that passed every hidden test. The release's packaging step,
the last change to the product before the replay, now sets it.
"""
from __future__ import annotations

import stat
from pathlib import Path

from app.stacks import contract, pack_named, release

# The run's own start file and README lines.
START = """#!/bin/bash
cd "$(dirname "$0")"
export DATA_DIR="${DATA_DIR:-./data}"
export HOST="${HOST:-127.0.0.1}"
export PORT="${PORT:-8000}"
mkdir -p "$DATA_DIR"
exec .venv/bin/python -m notes_api.main
"""
README = """# Notes API

## Install

```bash
cd notes-api && python3 -m venv .venv && .venv/bin/python -m pip install pytest
```

## Starting the Service

Start the service with:

```bash
PORT=8080 DATA_DIR=./data ./start.sh
```

## Maintenance

```bash
DATA_DIR=./data scripts/compact.sh && echo done
```
"""


def _a_product(root: Path, readme: str = README) -> Path:
    contract.write(root, pack_named("python-http-api"), "notes-api", "Notes API")
    project = root / "notes-api"
    (project / "scripts").mkdir(parents=True)
    (project / "README.md").write_text(readme)
    for relative in ("start.sh", "scripts/compact.sh", "scripts/unused.sh"):
        (project / relative).write_text(START)
        (project / relative).chmod(0o644)
    return project


def _runnable(path: Path) -> bool:
    return bool(path.stat().st_mode & stat.S_IXUSR)


def test_a_script_the_readme_runs_by_its_path_is_runnable_after_the_release_packaging(tmp_path):
    project = _a_product(tmp_path)

    release.write(tmp_path)

    assert _runnable(project / "start.sh")
    assert _runnable(project / "scripts" / "compact.sh")


def test_a_script_the_readme_does_not_run_by_its_path_keeps_its_mode(tmp_path):
    project = _a_product(tmp_path, README.replace("./start.sh", "sh start.sh"))

    release.write(tmp_path)

    assert not _runnable(project / "start.sh")
    assert not _runnable(project / "scripts" / "unused.sh")


def test_a_path_the_readme_names_outside_what_ships_is_left_alone(tmp_path):
    outside = tmp_path.parent / f"{tmp_path.name}-outside.sh"
    outside.write_text(START)
    outside.chmod(0o644)
    _a_product(tmp_path, README.replace("./start.sh", f"../../{outside.name}"))

    release.write(tmp_path)

    assert not _runnable(outside)
