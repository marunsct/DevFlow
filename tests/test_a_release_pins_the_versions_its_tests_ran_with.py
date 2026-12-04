"""A released product's own install takes the versions its tests ran with (LF.2074).

Measured on a delivered Python service: its requirements stated only ranges (`fastapi>=0.115`, `uvicorn>=0.30`). Its
locked suite passed on what the run installed - FastAPI 0.165.1 with `opentelemetry-api` 1.45.3, which FastAPI brings
- and two hours later `opentelemetry-api` 1.46.0 made `get_logger`'s arguments keyword-only. Every fresh install of the
delivered product took 1.46.0, and every request answered 500. Nothing pinned what had been measured.
"""
from __future__ import annotations

import re
from pathlib import Path

from app.stacks import contract, pack_named, release


def _installed(project: Path, name: str, version: str, *requires: str) -> None:
    """One distribution in the product's virtual environment, as pip leaves its metadata."""
    info = project / ".venv" / "lib" / "python3.12" / "site-packages" / f"{name.replace('-', '_')}-{version}.dist-info"
    info.mkdir(parents=True, exist_ok=True)
    (info / "METADATA").write_text("Metadata-Version: 2.4\n" f"Name: {name}\nVersion: {version}\n"
                                   + "".join(f"Requires-Dist: {line}\n" for line in requires) + "\nA description.\n")
    (project / ".venv" / "pyvenv.cfg").write_text("home = /usr/bin\nversion = 3.12.3\n")


def _a_service_as_measured(root: Path, pack: str = "python-http-api", requirements: str = "fastapi>=0.115\n"
                           "uvicorn[standard]>=0.30\n") -> Path:
    contract.write(root, pack_named(pack), "notes", "Notes")
    project = root / "notes"
    project.mkdir(exist_ok=True)
    (project / "requirements.txt").write_text(requirements)
    (project / "requirements-dev.txt").write_text("pytest>=8\n")
    _installed(project, "fastapi", "0.165.1", "starlette>=1.6.0", "opentelemetry-api>=1.44.0",
               'opentelemetry-sdk>=1.44.0; extra == "standard"')
    _installed(project, "starlette", "1.10.0", "anyio<5,>=3.6.2")
    _installed(project, "anyio", "4.16.0", "idna>=2.8")
    _installed(project, "idna", "3.21")
    _installed(project, "opentelemetry-api", "1.45.3", 'importlib-metadata>=6.0; python_version < "3.10"')
    _installed(project, "uvicorn", "0.55.0", "click>=7.0", "h11>=0.8",
               'uvloop>=0.15.1; (sys_platform != "win32" and sys_platform != "cygwin") and '
               'platform_python_implementation != "PyPy" and extra == "standard"')
    _installed(project, "click", "8.5.1", 'colorama; platform_system == "Windows"')
    _installed(project, "h11", "0.16.0")
    _installed(project, "uvloop", "0.22.1")
    _installed(project, "pytest", "9.2.0", "iniconfig>=1", "pluggy<2,>=1.5", "idna>=2")
    _installed(project, "iniconfig", "2.3.1")
    _installed(project, "pluggy", "1.7.0")
    return project


def _pins(path: Path) -> dict[str, str]:
    """Each pinned line of a requirements file: package -> what follows `==` (its version and any marker)."""
    pins = {}
    for line in path.read_text().splitlines():
        found = re.match(r"^([A-Za-z0-9._-]+)(?:\[[^\]]*\])?==([^#]+?)\s*(?:#.*)?$", line)
        if found:
            pins[found.group(1).lower()] = found.group(2).strip()
    return pins


def test_a_release_pins_the_requirements_and_what_they_bring_at_the_versions_measured(tmp_path):
    project = _a_service_as_measured(tmp_path)

    outcome = release.write(tmp_path)

    runtime = _pins(project / "requirements.txt")
    assert runtime == {
        "fastapi": "0.165.1", "uvicorn": "0.55.0", "starlette": "1.10.0", "anyio": "4.16.0", "idna": "3.21",
        "opentelemetry-api": "1.45.3", "click": "8.5.1", "h11": "0.16.0",
        "uvloop": '0.22.1; (sys_platform != "win32" and sys_platform != "cygwin") and '
                  'platform_python_implementation != "PyPy"',
    }
    assert "# stated: >=0.115" in (project / "requirements.txt").read_text()
    # Each package once, in the first file that brings it; test tools stay out of what the service installs.
    assert _pins(project / "requirements-dev.txt") == {"pytest": "9.2.0", "iniconfig": "2.3.1", "pluggy": "1.7.0"}
    assert "versions the tests ran with" in outcome.describe()


def test_a_later_release_follows_what_was_measured_then(tmp_path):
    project = _a_service_as_measured(tmp_path)
    release.write(tmp_path)
    _installed(project, "opentelemetry-api", "1.45.4")
    for old in (project / ".venv" / "lib" / "python3.12" / "site-packages").glob("opentelemetry_api-1.45.3.dist-info"):
        (old / "METADATA").unlink()
        old.rmdir()

    release.write(tmp_path)

    text = (project / "requirements.txt").read_text()
    assert _pins(project / "requirements.txt")["opentelemetry-api"] == "1.45.4"
    assert text.count("# Pinned at release:") == 1
    assert "fastapi==0.165.1  # stated: >=0.115" in text


def test_a_requirement_installed_outside_its_stated_range_is_left_as_written(tmp_path):
    project = _a_service_as_measured(tmp_path, requirements="fastapi>=0.200\n")

    release.write(tmp_path)

    assert (project / "requirements.txt").read_text() == "fastapi>=0.200\n"


def test_a_library_keeps_the_ranges_it_promises(tmp_path):
    project = _a_service_as_measured(tmp_path, pack="python-library", requirements="fastapi>=0.115\n")

    release.write(tmp_path)

    assert (project / "requirements.txt").read_text() == "fastapi>=0.115\n"
    assert (project / "requirements-dev.txt").read_text() == "pytest>=8\n"
