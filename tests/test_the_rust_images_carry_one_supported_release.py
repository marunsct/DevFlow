"""The Rust toolchain of the sandbox image and of the worker's image is one supported release, named in the image tag.

Measured: both images carried Debian's rustc 1.85, past Rust's support (Rust supports only its newest stable), and
crates needing 1.86-1.88 could not be used. The sandbox image's tag named only the Playwright release, so a new
toolchain could only be built over the image a live Rust run was using. And the worker's toolchain is what the
harness reads for the stack facts and for the release a package lookup offers, so it must match the image the
commands run in.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from app.stacks.packs import ALL_PACKS, _sandbox

ROOT = Path(__file__).resolve().parents[1]
RELEASE = "1.100.1"


def _arg(dockerfile: Path, name: str) -> str:
    found = re.search(rf"^ARG {name}=(\S+)$", dockerfile.read_text(encoding="utf-8"), re.M)
    assert found, f"{dockerfile} declares no {name}"
    return found.group(1)


def test_every_rust_pack_runs_in_an_image_whose_tag_names_its_rust_release():
    images = {pack.sandbox_image for pack in ALL_PACKS if pack.language == "rust"}
    assert images == {f"harness-sandbox-rust:pw1.64.0-rust{RELEASE}"}


def test_the_worker_and_the_rust_image_carry_the_same_release_from_rust_s_own_installer():
    sandbox_image = ROOT / "deploy" / "sandbox-images" / "rust" / "Dockerfile"
    worker = ROOT / "Dockerfile"
    assert _arg(sandbox_image, "TOOLCHAIN_RELEASE") == RELEASE
    assert _arg(worker, "RUST_RELEASE") == RELEASE
    for dockerfile in (sandbox_image, worker):
        text = dockerfile.read_text(encoding="utf-8")
        assert "static.rust-lang.org/dist/" in text and "sha256sum -c" in text, dockerfile
    # Debian's own Rust is not installed beside it.
    assert not re.search(r"^\s+rustc cargo \\$", worker.read_text(encoding="utf-8"), re.M)


def test_the_build_script_builds_a_pinned_release_under_a_tag_of_its_own(tmp_path):
    spy = tmp_path / "docker"
    calls = tmp_path / "calls"
    spy.write_text(f'#!/bin/sh\necho "$@" >> "{calls}"\n', encoding="utf-8")
    spy.chmod(0o755)
    done = subprocess.run(
        ["sh", str(ROOT / "scripts" / "loop" / "build_sandbox_images.sh"), "rust", "go"],
        env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"}, capture_output=True, text=True, check=False,
    )
    assert done.returncode == 0, done.stderr
    rust, go = calls.read_text(encoding="utf-8").splitlines()
    assert f"-t harness-sandbox-rust:pw1.64.0-rust{RELEASE} " in rust
    assert f"--build-arg TOOLCHAIN_RELEASE={RELEASE}" in rust
    # A toolchain with no pinned release keeps its tag and gets no release argument.
    assert "-t harness-sandbox-go:pw1.64.0 " in go and "TOOLCHAIN_RELEASE" not in go


def _freshness():
    import importlib.util

    spec = importlib.util.spec_from_file_location("pack_freshness", ROOT / "scripts" / "loop" / "pack_freshness.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CHANNEL = ('manifest-version = "2"\ndate = "2027-01-10"\n[pkg.cargo]\nversion = "0.102.0 (abc 2027-01-01)"\n'
           '[pkg.rustc]\nversion = "1.102.0 (def 2027-01-08)"\n')


def test_the_nightly_report_names_a_pinned_toolchain_a_release_behind_its_stable_one():
    fresh = _freshness()
    behind = fresh.toolchains_behind({"rust": "1.100.1"}, lambda url: CHANNEL)
    current = fresh.toolchains_behind({"rust": "1.102.0"}, lambda url: CHANNEL)

    assert len(behind) == 1 and "1.100.1" in behind[0] and "1.102.0" in behind[0]
    assert current == []


def test_a_stable_release_that_cannot_be_read_is_said_so_not_taken_as_current():
    def down(url):
        raise OSError("no route")

    said = _freshness().toolchains_behind({"rust": "1.100.1"}, down)

    assert len(said) == 1 and "could not be read" in said[0]
