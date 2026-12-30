"""The egress proxy's list is generated from the stack layer, so a host a toolchain fetches from is let through.

Measured on a guestbook service, 9 of 9 hidden tests, "not deliverable": the release's fresh install of a native module
fetched the running runtime's headers from the runtime's own host; the proxy logged "refused: ... is not on the list",
the install failed, and the release blocked on it - the same as for another product the day before. The list was
written by hand beside the registries, and nobody had written that host down.
"""
from __future__ import annotations

import importlib.util
import sys
from dataclasses import replace
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EGRESS = ROOT / "deploy" / "sandbox-egress" / "egress.py"
LIST = ROOT / "deploy" / "sandbox-egress" / "allowed-hosts.txt"


def _the_proxy_s_list():
    spec = importlib.util.spec_from_file_location("egress", EGRESS)
    module = importlib.util.module_from_spec(spec)
    sys.modules["egress"] = module
    spec.loader.exec_module(module)
    return module, module.read_allowed(LIST.read_text(encoding="utf-8").splitlines())


def test_the_proxy_lets_through_the_host_a_native_build_fetches_the_runtime_s_headers_from():
    egress, listed = _the_proxy_s_list()

    assert egress.allowed("nodejs.org", 443, listed)


@pytest.mark.parametrize("host", ["registry.npmjs.org", "files.pythonhosted.org", "static.crates.io",
                                  "storage.googleapis.com", "static.rust-lang.org", "cdn.playwright.dev",
                                  "playwright.download.prss.microsoft.com", "proxy.golang.org", "api.nuget.org"])
def test_every_host_the_hand_written_list_let_through_still_is(host):
    egress, listed = _the_proxy_s_list()

    assert egress.allowed(host, 443, listed)


@pytest.mark.parametrize("host", ["example.com", "nodejs.org.example.com", "db", "10.0.0.1"])
def test_a_host_no_toolchain_needs_is_still_refused(host):
    egress, listed = _the_proxy_s_list()

    assert not egress.allowed(host, 443, listed)


def test_the_proxy_s_list_is_the_one_the_stack_layer_gives():
    """A repository guard: the file the proxy is built with is `scripts/loop/egress_list.py`'s output."""
    from app.tools.egress_hosts import render

    assert LIST.read_text(encoding="utf-8") == render()


def test_a_host_a_language_s_row_declares_is_written_into_the_list_once(monkeypatch):
    from app.stacks import languages
    from app.tools import egress_hosts

    rows = list(languages.LANGUAGES)
    rows[0] = replace(rows[0], fetch_hosts=("Builds.Example.org", "registry.npmjs.org"))
    rows[1] = replace(rows[1], fetch_hosts=("builds.example.org",))
    monkeypatch.setattr(languages, "LANGUAGES", tuple(rows))

    lines = egress_hosts.render().splitlines()

    assert lines.count("builds.example.org") == 1 and lines.count("registry.npmjs.org") == 1
