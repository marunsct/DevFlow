"""A dependency release known to break the framework that brings it is held back in the product's own requirements.

Measured: FastAPI asks for `opentelemetry-api>=1.44.0` with no upper bound; opentelemetry-api 1.46.0 made the
arguments of a call FastAPI makes keyword-only, and from its publication every fresh install of a FastAPI product
answered each request with a TypeError raised inside FastAPI. The release already pinned what was measured, but new
runs installed the broken release at their scaffold and failed inside the run, and a run scaffolded earlier would
install it at its next install. The fix: the held-back requirement is written into the requirements file that declares
the framework - at the scaffold, before every install (which a resumed run reaches at its next measurement), and back
again when a stage removes or loosens it - and every stage that writes code is told it is the harness's.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from packaging.specifiers import SpecifierSet

from app.stacks import contract, held_back, pack_named
from app.stacks.installed_before_a_command import before
from app.stacks.scaffold import scaffold

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
#: The release measured to break FastAPI's request handling.
BROKEN = "1.46.0"
FASTAPI_REQUIREMENTS = "fastapi>=0.115\nuvicorn>=0.30\n"


def _held_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if re.match(r"\s*opentelemetry[-_.]api\b", line, re.I)]


def _rules_out_the_broken_release(text: str) -> bool:
    lines = _held_lines(text)
    ranges = [re.sub(r"^\s*opentelemetry[-_.]api\s*", "", line.split("#")[0], flags=re.I).strip() for line in lines]
    return bool(lines) and all(r and BROKEN not in SpecifierSet(r) for r in ranges)


class _Runner:
    """The sandbox as the harness drives it: every command answered 0, and each install's requirements file kept as
    the install read it."""

    def __init__(self, root: Path, project: str) -> None:
        self.requirements = root / project / "requirements.txt"
        self.installs: list[tuple[list[str], str]] = []

    def __call__(self, argv, category, working_directory):
        if category == "install":
            text = self.requirements.read_text(encoding="utf-8") if self.requirements.is_file() else ""
            self.installs.append((list(argv), text))
        return {"returncode": "0", "stdout": "", "stderr": ""}


def _project(root: Path, pack_name: str, requirements: str) -> Path:
    pack = pack_named(pack_name)
    contract.write(root, pack, "service", "Service")
    project = root / "service"
    project.mkdir(exist_ok=True)
    (project / "requirements.txt").write_text(requirements, encoding="utf-8")
    (project / "requirements-dev.txt").write_text("pytest>=8\nhttpx>=0.27\npytest-timeout>=2\n", encoding="utf-8")
    return project


@pytest.mark.parametrize("name", [
    "python-http-api", "fullstack-react-fastapi", "fullstack-vue-fastapi", "fullstack-page-fastapi",
])
def test_a_fastapi_scaffold_installs_with_the_broken_release_ruled_out(tmp_path: Path, name: str) -> None:
    runner = _Runner(tmp_path, "service")

    scaffold(tmp_path, pack_named(name), "service", "Service", run=runner)

    read = [text for argv, text in runner.installs if "requirements.txt" in argv]
    assert read and all(_rules_out_the_broken_release(text) for text in read)
    # The delivered file says why, and when the line can go.
    assert "remove when" in _held_lines(read[0])[0]


@pytest.mark.parametrize("name", ["python-flask-api", "fullstack-django"])
def test_a_scaffold_that_declares_no_fastapi_is_installed_as_its_template_says(tmp_path: Path, name: str) -> None:
    pack = pack_named(name)
    runner = _Runner(tmp_path, "service")

    scaffold(tmp_path, pack, "service", "Service", run=runner)

    read = [text for argv, text in runner.installs if "requirements.txt" in argv]
    assert read and set(read) == {pack.render("service", "Service", None)["requirements.txt"]}


def test_a_product_scaffolded_before_the_hold_gets_it_and_installs_again(tmp_path: Path) -> None:
    project = _project(tmp_path, "python-http-api", FASTAPI_REQUIREMENTS)
    runner = _Runner(tmp_path, "service")
    contract.installed(tmp_path)  # as an earlier scaffold left it, with the broken release installed

    notes = contract.install_if_the_manifests_changed(tmp_path, runner)

    assert [argv for argv, _text in runner.installs] == [
        list(argv) for argv in pack_named("python-http-api").commands("service", None)["install"]]
    assert _rules_out_the_broken_release(runner.installs[0][1])
    assert _rules_out_the_broken_release((project / "requirements.txt").read_text(encoding="utf-8"))
    assert any("opentelemetry-api" in note for note in notes)


@pytest.mark.parametrize("written", [
    "",  # removed
    "opentelemetry-api>=1.44.0\n",  # loosened
    "opentelemetry-api\n",
    "opentelemetry_api==1.46.0\n",  # pinned to the broken release
])
def test_a_line_a_stage_removed_or_loosened_is_written_back_once(tmp_path: Path, written: str) -> None:
    project = _project(tmp_path, "python-http-api", FASTAPI_REQUIREMENTS + written)
    contract.installed(tmp_path)
    runner = _Runner(tmp_path, "service")

    contract.install_if_the_manifests_changed(tmp_path, runner)

    text = (project / "requirements.txt").read_text(encoding="utf-8")
    assert len(_held_lines(text)) == 1 and _rules_out_the_broken_release(text)
    assert [line for line in text.splitlines() if line not in _held_lines(text)] == FASTAPI_REQUIREMENTS.splitlines()


@pytest.mark.parametrize("written", [
    "opentelemetry-api==1.45.3  # stated: <1.46 - pinned at release\n",
    "opentelemetry-api<1.46\n",
])
def test_a_line_that_already_rules_out_the_broken_release_is_left_as_written(tmp_path: Path, written: str) -> None:
    project = _project(tmp_path, "python-http-api", FASTAPI_REQUIREMENTS + written)

    notes = held_back.apply(project, pack_named("python-http-api").commands("service", None)["install"])

    assert notes == []
    assert (project / "requirements.txt").read_text(encoding="utf-8") == FASTAPI_REQUIREMENTS + written


def test_a_command_after_the_hold_was_written_reads_that_the_install_succeeded(tmp_path: Path) -> None:
    project = _project(tmp_path, "python-http-api", "uvicorn>=0.30\n")
    contract.installed(tmp_path)
    (project / "requirements.txt").write_text(FASTAPI_REQUIREMENTS, encoding="utf-8")  # a stage adds the framework

    said = before(tmp_path, [".venv/bin/python", "-m", "pytest", "tests"], _Runner(tmp_path, "service"))

    assert said.startswith("Before this command the harness installed")
    assert "did not succeed" not in said


def test_every_stage_that_writes_code_is_told_the_line_is_the_harness_s(tmp_path: Path) -> None:
    _project(tmp_path, "python-http-api", FASTAPI_REQUIREMENTS)

    setup = contract.describe(tmp_path, with_reference_code=False)

    told = [line for line in setup.splitlines() if "opentelemetry-api<1.46" in line]
    assert told and "Keep that line" in told[0] and "service/requirements.txt" in told[0]
    assert not BANNED.search(told[0])


def test_a_product_without_the_framework_is_told_nothing_of_it(tmp_path: Path) -> None:
    _project(tmp_path, "python-flask-api", "flask>=3.1\ngunicorn>=23\n")

    assert "opentelemetry" not in contract.describe(tmp_path, with_reference_code=False)


def test_what_the_held_line_says_in_the_delivered_file_uses_none_of_the_banned_words() -> None:
    assert held_back.entries()
    assert not any(BANNED.search(entry.written) for entry in held_back.entries())
