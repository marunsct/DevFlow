"""What ships is read from the manifests at release, with what only a development package brings left out.

Measured on a delivered part that passed every locked test: a token library was installed before any manifest named it,
so the sheet kept it as shipping; only the development requirements named it later. Its advisory and that of the
signing package it brings blocked the release, and the next part never started.
"""
from __future__ import annotations

import json

import pytest

from app import completion_verdict
from app.analysis.development_only import development_only
from app.stacks import advisories, stack_facts


def _installed(project, name: str, *needs: str) -> None:
    record = project / ".venv/lib/python3.12/site-packages" / f"{name}-1.0.dist-info" / "METADATA"
    record.parent.mkdir(parents=True)
    record.write_text(f"Metadata-Version: 2.1\nName: {name}\n" + "".join(f"Requires-Dist: {n}\n" for n in needs)
                      + "\nRequires-Dist: a-word-of-its-description\n")


@pytest.fixture
def product(tmp_path, monkeypatch):
    monkeypatch.setenv("STACK_FACTS", "on")
    project = tmp_path / "app"
    project.mkdir()
    (project / "requirements.txt").write_text("webkit==3.0\n")
    (project / "requirements-dev.txt").write_text("-r requirements.txt\ntoken_kit[fast]==1.0\n")
    _installed(project, "webkit", "both", 'rare; extra == "more"')
    _installed(project, "token-kit", "signer>=0.1", "both", "rare")
    _installed(project, "signer")
    found = [{"id": f"GHSA-{name}", "severity": "HIGH", "fixed": "2.0", "same_major": False, "ecosystem": "pypi",
              "package": name, "version": "1.0", "direct": False, "development": False}
             for name in ("token-kit", "signer", "both")]
    sheet = tmp_path / stack_facts.SHEET
    sheet.parent.mkdir()
    sheet.write_text(json.dumps({"advisories": {"app": {"state": "known", "found": found, "support": []}}}))
    return tmp_path


def _blocked_for(root) -> set[str]:
    gaps = [gap for gap in advisories.release_gaps(root) if completion_verdict.is_blocking(gap)]
    return {name for name in ("token-kit", "signer", "both") if any(f"`{name}`" in gap for gap in gaps)}


def test_only_what_ships_blocks_whatever_the_sheet_kept(product):
    assert _blocked_for(product) == {"both"}


def test_a_package_the_product_s_own_requirements_name_later_ships_with_what_it_brings(product):
    (product / "app" / "requirements.txt").write_text("webkit==3.0\ntoken-kit==1.0\n")

    assert _blocked_for(product) == {"token-kit", "signer", "both"}


def test_what_a_shipped_package_may_bring_by_an_extra_is_not_called_development_only(product):
    found = development_only(product / "app")

    assert found.holds("pypi", "signer") and not found.holds("pypi", "rare")


@pytest.mark.parametrize(("ecosystem", "files"), [
    ("crates", {"Cargo.toml": '[dependencies]\nserve = "1"\n[target."cfg(unix)".dependencies]\nsocket = "1"\n'
                   '[dev-dependencies]\nprobe = "1"\n',
     "Cargo.lock": '[[package]]\nname = "probe"\nversion = "1.0.0"\ndependencies = ["brought", "shared 1.0.0"]\n'
                   '[[package]]\nname = "socket"\nversion = "1.0.0"\ndependencies = ["shared 1.0.0"]\n'}),
    ("rubygems", {"Gemfile": 'gem "serve"\ngroup :test do\n  gem "probe"\nend\n',
     "Gemfile.lock": "GEM\n  specs:\n    probe (1.0)\n      brought (>= 1)\n      shared\n    brought (1.2)\n"
                     "    serve (1.0)\n      shared (~> 1.0)\n    shared (1.0)\n"}),
], ids=["cargo", "bundler"])
def test_a_lock_tells_what_only_a_development_package_brings(tmp_path, ecosystem, files):
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    found = development_only(tmp_path)

    assert [found.holds(ecosystem, name) for name in ("probe", "brought", "shared", "serve")] == [
        True, True, False, False]
