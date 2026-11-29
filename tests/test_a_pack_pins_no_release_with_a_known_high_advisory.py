"""A pack's pins allow no shipped release below the one that fixed its high or critical advisories.

Measured on one Ruby run (hidden 9/9, every locked test passing): the Sinatra pack pinned `puma ~> 6.5`, which resolves to
6.6.1, carrying two high advisories fixed only in 7.2.1; the release check judged the product not deliverable, as it
would every product on the pack. Read the same way from OSV: the Gin pack's `gin v1.10.0` requires
`golang.org/x/crypto v0.23.0` (critical and high advisories, the last fixed in 0.52.0) and `golang.org/x/net v0.25.0`
(fixed through 0.62.0), both compiled into the service, and Go keeps the lowest version any module requires. The Java
pack's Spring Boot 3.4.5 parent packed Tomcat 10.1.40 and Spring Framework 6.2.6 (critical advisories); no Spring Boot 3
release is clean, as Spring Framework 6.2's last open release, 6.2.19, has two critical advisories with no fixed 6.2
release, while 4.0.10, 4.1.3 and 4.2.0 packed none (built in the Java sandbox image and read against OSV).

The floor is the lowest release a pin admits: a `~> 6.5` admits 6.5.0 and resolves to the newest 6.x; a go.mod require
is the version Go selects unless something needs a newer one.
"""
from __future__ import annotations

import re

import pytest

from app.stacks import pack_named


def _numbers(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", version)[:3])


def _gem_floor(gemfile: str, gem: str) -> tuple[int, ...]:
    """The lowest version a Gemfile's requirement on `gem` admits: the highest of its `~>` and `>=` bounds."""
    line = re.search(rf"""^\s*gem\s+["']{re.escape(gem)}["'](.*)$""", gemfile, re.M)
    assert line, f"the Gemfile declares no {gem}"
    bounds = re.findall(r"""["'](?:~>|>=|=)?\s*([\d.]+)["']""", line.group(1))
    assert bounds, f"{gem} is not pinned"
    return max(_numbers(bound) for bound in bounds)


def _go_floor(go_mod: str, module: str) -> tuple[int, ...]:
    """The version a go.mod requires of `module`, or () when it requires none."""
    found = re.search(rf"^\s*(?:require\s+)?{re.escape(module)}\s+v([\d.]+)", go_mod, re.M)
    return _numbers(found.group(1)) if found else ()


def _parent_floor(pom: str, parent: str) -> tuple[int, ...]:
    """The release a pom.xml's parent pins (its managed libraries come at exactly the releases it names)."""
    found = re.search(rf"<artifactId>{re.escape(parent)}</artifactId>\s*<version>([^<]+)</version>", pom)
    assert found, f"the pom has no {parent} parent"
    return _numbers(found.group(1))


@pytest.mark.parametrize(("pack", "file", "package", "fixed", "floor"), [
    ("ruby-sinatra-api", "Gemfile", "puma", (7, 2, 1), _gem_floor),
    ("ruby-rails-api", "Gemfile", "puma", (7, 2, 1), _gem_floor),
    ("go-gin-api", "go.mod", "golang.org/x/crypto", (0, 52, 0), _go_floor),
    ("go-gin-api", "go.mod", "golang.org/x/net", (0, 62, 0), _go_floor),
    ("java-spring-api", "pom.xml", "spring-boot-starter-parent", (4, 0, 10), _parent_floor),
])
def test_a_pack_s_pin_admits_no_release_below_the_one_that_fixed_its_advisories(pack, file, package, fixed, floor):
    files = pack_named(pack).files

    assert floor(files[file], package) >= fixed, f"{pack} {file} admits {package} below {'.'.join(map(str, fixed))}"
