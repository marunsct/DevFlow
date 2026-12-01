"""An exact pin the installer cannot resolve against another package's need is loosened by the harness (LF.1903-1905).

Measured on a Rust service: `Cargo.toml` pinned `thiserror = "=2.0.17"` while `sqlx 0.9.1` needs `^2.0.18`. Cargo listed
the versions that meet that need, the fixers were shown it and never changed the pin, and nothing installed for about
70 minutes of fix rounds. The installer's outputs below are captured in the installers' own format.
"""
from __future__ import annotations

import re

import pytest

from app.acceptance import interface_contract
from app.stacks import contract, pack_named

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

CARGO_SAID = """    Updating crates.io index
error: failed to select a version for `thiserror`.
    ... required by package `sqlx-core v0.9.1`
    ... which satisfies dependency `sqlx-core = "=0.9.1"` of package `sqlx v0.9.1`
    ... which satisfies dependency `sqlx = "^0.9.1"` of package `notes_api v0.1.0 (/workspace/notes-api)`
versions that meet the requirements `^2.0.18` are: 2.0.21, 2.0.20, 2.0.19, ...

all possible versions conflict with previously selected packages.

  previously selected package `thiserror v2.0.17`
    ... which satisfies dependency `thiserror = "=2.0.17"` of package `notes_api v0.1.0 (/workspace/notes-api)`

failed to select a version for `thiserror` which could resolve this conflict
"""

CARGO_TOML = """[package]
name = "notes_api"
version = "0.1.0"
edition = "2021"

[dependencies]
axum = "0.8"
sqlx = { version = "0.9.1", features = ["sqlite", "runtime-tokio"] }
thiserror = "=2.0.17"
"""

NPM_SAID = """npm error code ERESOLVE
npm error ERESOLVE unable to resolve dependency tree
npm error
npm error While resolving: notes-web@0.1.0
npm error Found: vite@5.4.0
npm error node_modules/vite
npm error   dev vite@"5.4.0" from the root project
npm error
npm error Could not resolve dependency:
npm error peer vite@"^5.4.2 || ^6.0.0" from @vitejs/plugin-react@4.3.4
npm error node_modules/@vitejs/plugin-react
npm error   dev @vitejs/plugin-react@"4.3.4" from the root project
npm error
npm error Fix the upstream dependency conflict, or retry
npm error this command with --force or --legacy-peer-deps
"""

PACKAGE_JSON = """{
  "name": "notes-web",
  "version": "0.1.0",
  "devDependencies": {
    "@vitejs/plugin-react": "4.3.4",
    "vite": "5.4.0"
  }
}
"""

BRIEF = "# Notes service\n\nBuild a small notes service in Rust. Notes have a title and a body.\n"


def _project(tmp_path, pack_name, manifest, text, brief=BRIEF):
    contract.write(tmp_path, pack_named(pack_name), "notes-api", "Notes", "notes_api", scaffolded=True)
    (tmp_path / "notes-api").mkdir(exist_ok=True)
    (tmp_path / "notes-api" / manifest).write_text(text)
    if brief is not None:
        interface_contract.the_brief_kept(tmp_path, brief)
    return tmp_path / "notes-api" / manifest


class _Installer:
    """The package manager: refuses while the manifest holds `refused`, else installs."""

    def __init__(self, manifest, refused, said):
        self.manifest, self.refused, self.said, self.calls, self.refusals = manifest, refused, said, 0, 0

    def __call__(self, argv, category, project):
        self.calls += 1
        if self.refused in self.manifest.read_text():
            self.refusals += 1
            return {"returncode": "101", "network": "bridge", "stdout": "", "stderr": self.said}
        return {"returncode": "0", "network": "bridge", "stdout": "", "stderr": ""}


def test_a_cargo_exact_pin_another_crate_needs_newer_is_set_to_the_newest_version_cargo_named(tmp_path):
    manifest = _project(tmp_path, "rust-axum-api", "Cargo.toml", CARGO_TOML)
    installer = _Installer(manifest, '"=2.0.17"', CARGO_SAID)

    notes = contract.install_if_the_manifests_changed(tmp_path, runner=installer)

    assert 'thiserror = "2.0.21"' in manifest.read_text()
    assert installer.refusals == 1
    assert not any("failed after the project's manifest changed" in note for note in notes)
    said = " ".join(notes)
    assert "thiserror" in said and "=2.0.17" in said and "2.0.21" in said and "Cargo.toml" in said
    assert not BANNED.search(said)


def test_a_cargo_exact_pin_older_than_the_release_cargo_selected_for_another_crate_is_set_to_that_release(tmp_path):
    said = CARGO_SAID.replace("versions that meet the requirements `^2.0.18` are: 2.0.21, 2.0.20, 2.0.19, ...",
                              "versions that meet the requirements `=2.0.17` are: 2.0.17").replace(
        "previously selected package `thiserror v2.0.17`\n"
        "    ... which satisfies dependency `thiserror = \"=2.0.17\"` of package `notes_api v0.1.0 (/workspace/notes-api)`",
        "previously selected package `thiserror v2.0.20`\n"
        "    ... which satisfies dependency `thiserror = \"^2.0.18\"` of package `sqlx-core v0.9.1`")
    manifest = _project(tmp_path, "rust-axum-api", "Cargo.toml", CARGO_TOML)

    contract.install_if_the_manifests_changed(tmp_path, runner=_Installer(manifest, '"=2.0.17"', said))

    assert 'thiserror = "2.0.20"' in manifest.read_text()


def test_an_npm_exact_pin_below_a_peer_range_is_set_to_the_range_on_its_own_major(tmp_path):
    manifest = _project(tmp_path, "node-http-api", "package.json", PACKAGE_JSON)
    installer = _Installer(manifest, '"vite": "5.4.0"', NPM_SAID)

    notes = contract.install_if_the_manifests_changed(tmp_path, runner=installer)

    assert '"vite": "^5.4.2"' in manifest.read_text()
    assert '"@vitejs/plugin-react": "4.3.4"' in manifest.read_text()
    assert not any("failed after the project's manifest changed" in note for note in notes)


@pytest.mark.parametrize("brief", [
    "Build a notes service in Rust, with thiserror 2.0.17 for its errors.",
    "Build a notes service in Rust. Its Cargo.toml keeps `thiserror = \"=2.0.17\"`.",
])
def test_a_pin_whose_release_the_brief_names_is_left_to_the_fixers(tmp_path, brief):
    manifest = _project(tmp_path, "rust-axum-api", "Cargo.toml", CARGO_TOML, brief=brief)
    installer = _Installer(manifest, '"=2.0.17"', CARGO_SAID)

    notes = contract.install_if_the_manifests_changed(tmp_path, runner=installer)

    assert manifest.read_text() == CARGO_TOML
    assert installer.calls == 1
    assert "failed after the project's manifest changed" in notes[0]


def test_a_pin_is_left_to_the_fixers_while_the_brief_cannot_be_read(tmp_path):
    manifest = _project(tmp_path, "rust-axum-api", "Cargo.toml", CARGO_TOML, brief=None)

    contract.install_if_the_manifests_changed(tmp_path, runner=_Installer(manifest, '"=2.0.17"', CARGO_SAID))

    assert manifest.read_text() == CARGO_TOML


def test_a_pin_is_not_moved_to_another_release_line(tmp_path):
    said = CARGO_SAID.replace("`^2.0.18` are: 2.0.21, 2.0.20, 2.0.19, ...", "`^3.0.1` are: 3.0.4, 3.0.3, 3.0.2, ...")
    manifest = _project(tmp_path, "rust-axum-api", "Cargo.toml", CARGO_TOML)

    contract.install_if_the_manifests_changed(tmp_path, runner=_Installer(manifest, '"=2.0.17"', said))

    assert manifest.read_text() == CARGO_TOML


def test_a_pin_that_still_fails_after_it_is_loosened_is_installed_once_more_and_no_more(tmp_path):
    manifest = _project(tmp_path, "rust-axum-api", "Cargo.toml", CARGO_TOML)
    installer = _Installer(manifest, "thiserror", CARGO_SAID)

    notes = contract.install_if_the_manifests_changed(tmp_path, runner=installer)

    assert installer.calls == 2
    assert "failed after the project's manifest changed" in notes[0]
    assert any("2.0.21" in note for note in notes[1:])
