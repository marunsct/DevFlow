"""What the Go packs set up, each fact from a measured Go run.

- Tidied where there is a network: the drafted `go.mod` did not match the imports, every build said "go mod tidy",
  but only the install has a network, so no fixer could run it and the product never started.
- The module path named: the folder was `notes-api`, `go.mod` said `module notes_api`, and `server.go` imported
  `notes-api/store` ("is not in std"), so the product did not build.
- The `go` line kept at 1.22 or later: a work order rewrote it to `go 1.21`, and routing by method and path answered
  404 on every route.
- `net/http` chosen: the selector wrote "net/http (stdlib)"; split on its slash it left a word `net` no pack
  implements, the run was set up by hand and an hour went on the suite stage.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app.stacks import choose_pack, pack_named

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


@pytest.mark.parametrize("name", ["go-http-api", "go-gin-api", "go-cli", "go-library"])
def test_every_go_pack_tidies_before_it_builds(name):
    pack = pack_named(name)

    assert pack.install[0] == ("go", "mod", "tidy")
    assert ("go", "build", "./...") in pack.install


@pytest.mark.parametrize("name", ["go-http-api", "go-gin-api"])
def test_the_guide_names_the_module_path_a_subpackage_is_imported_by(name):
    pack = pack_named(name)
    guide = pack.filled(pack.guide, "notes-api", "Notes", "notes_api")
    assert "The module path is `notes_api`" in guide
    assert "imported as `notes_api/store`" in guide
    assert "module notes_api" in pack.render("notes-api", "Notes", "notes_api")["go.mod"]
    assert not BANNED.search(guide)


def _go_line_put_back(text: str) -> list[str]:
    signatures = pack_named("go-http-api").required_signatures.get("go.mod", ())
    return [line for pattern, line in signatures if not re.search(pattern, text, re.M)]


def test_a_go_line_lowered_below_1_22_is_told_to_be_put_back():
    assert _go_line_put_back("module notes-api\n\ngo 1.21\n") == ["go 1.26"]


@pytest.mark.parametrize("line", ["go 1.22", "go 1.26", "go 1.26.1", "go 1.30"])
def test_a_go_line_at_1_22_or_later_is_kept_as_written(line):
    assert _go_line_put_back(f"module notes-api\n\n{line}\n") == []


@pytest.mark.parametrize("framework, chosen", [("net/http (stdlib)", "go-http-api"), ("net/http", "go-http-api"),
                                               ("chi", None)])
def test_a_go_stack_written_net_http_chooses_the_go_pack_and_an_unknown_framework_none(framework, chosen):
    stack = SimpleNamespace(language="Go", framework=framework, frontend_framework="", database="SQLite",
                            testing_framework="go test", additional_tools=[], product_kind="http_api")

    pack = choose_pack(stack, "a notes api")

    assert (pack.name if pack else None) == chosen
