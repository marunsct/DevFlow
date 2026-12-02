"""A drafted manifest is told to write the registry's release as a floor, in its own range form, not as an exact pin.

Measured on a Rust service: the drafted `Cargo.toml` held `thiserror = "=2.0.17"` beside a crate that needs
`^2.0.18`; nothing installed for about 70 minutes of fix rounds. The registry section said "Pin each at the release
shown". An exact pin is written only where the brief names that exact version.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest

from app.agents.principal_architect import TechnicalSpecificationOutput
from app.graph import drafting, registry_versions
from app.tools import package_registry

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
SPECIFICATION = TechnicalSpecificationOutput(
    product_scope="Notes.", library_usage=["hono 4.6: import { Hono } from 'hono'; new Hono() -> the app"])


@pytest.fixture
def registry(monkeypatch):
    def fetch(url, most_bytes=0):
        name = url.removeprefix("https://registry.npmjs.org/").removesuffix("/latest")
        return (200, json.dumps({"name": name, "version": "4.10.2"}).encode()) if name == "hono" else (404, b"{}")

    monkeypatch.setattr(package_registry, "_fetch", fetch)
    monkeypatch.setattr(package_registry, "_CACHE", {})
    monkeypatch.setattr(package_registry, "runtime_here", lambda ecosystem: "v22.12.0")
    monkeypatch.setattr(registry_versions, "_SHOWN", {})
    monkeypatch.setenv("REGISTRY_VERSIONS_BEFORE_A_MANIFEST", "on")


def test_the_drafting_of_a_manifest_is_told_a_floor_in_its_range_form_and_no_exact_pin(tmp_path, registry):
    request = drafting.draft_request(tmp_path, "package.json", SimpleNamespace(task_description="Set up the service"),
                                     SPECIFICATION, SimpleNamespace(language="TypeScript", framework="Hono"))

    shown = request[request.index(registry_versions.HEADING):]
    assert "Pin each at the release shown" not in shown
    assert "newer compatible one" in shown and '`"^1.4.2"`' in shown and "exact pin only where the brief" in shown
    assert "`hono`: 4.10.2" in shown and not BANNED.search(shown)


@pytest.mark.parametrize("registry_name", sorted(registry_versions.RANGE_FORMS))
def test_every_registry_s_form_says_what_an_exact_pin_is_or_that_its_plain_form_is_a_floor(registry_name):
    note = registry_versions.the_note(registry_name)

    assert "exact pin only where the brief names that exact version" in note
    assert "exact pin" in registry_versions.RANGE_FORMS[registry_name] or "least" in note
    assert not BANNED.search(note)


def test_a_registry_with_no_form_is_told_the_rule_alone():
    note = registry_versions.the_note("somewhere")

    assert "for example" not in note and "newer compatible one, so" in note
