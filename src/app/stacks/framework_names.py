"""A framework's package in its registry, from the name a person writes for it.

A stage asks for a framework as people speak of it - `Slim`, `Slim Framework`, `Spring Boot`, `Ruby on Rails`, `Gin` -
while the registry its language installs from knows it by another name: `slim/slim`, `org.springframework.boot:
spring-boot-starter-parent`, `rails`, `github.com/gin-gonic/gin`. Measured: every PHP run's architect asked for its
documentation by the framework's name and was answered nothing, or an unrelated package of that name in another
registry.

What is known comes from the stack packs, never from a list kept here: a pack names its framework (`stack["framework"]`)
and the spellings it is chosen by (`frameworks`), and its manifest pins the framework's package. A name is read as a
pack's framework only when it is a spelling of that framework (one contains the other), so a library a pack merely
works with (`rack` beside Sinatra, `tokio` beside axum) is never taken for it.
"""

from __future__ import annotations

import re
from functools import lru_cache

#: Words that say what kind of thing a name is, not which one.
_KIND_WORDS = frozenset({"framework", "library", "lib", "package", "module", "sdk", "the", "official", "web", "docs",
                         "documentation"})
#: A release written after a name: `4`, `v4`, `4.x`, `5.2`.
_A_RELEASE = re.compile(r"^v?\d+(?:\.(?:\d+|x))*$")


def core(name: str) -> str:
    """`name` without what only says what kind of thing it is: lower case, its words joined by single spaces, with no
    trailing `js`, no kind word (`framework`, `library`) and no release number."""
    text = re.sub(r"[\s.]*js$", "", str(name or "").strip().lower())
    words = [w for w in re.split(r"[\s_]+", text) if w and w not in _KIND_WORDS and not _A_RELEASE.match(w)]
    return " ".join(words)


def _compact(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _spells(asked: str, framework: str, spellings: frozenset[str]) -> bool:
    """Whether `asked` (compacted) names `framework` (compacted): the same, or one of the pack's own spellings that
    holds it or is held in it (`spring` for `springboot`, `gingonic` for `gin`). `rack`, a spelling the Sinatra pack
    is chosen by but no spelling of Sinatra, is not."""
    return bool(asked) and (asked == framework or asked in spellings and (asked in framework or framework in asked))


def _the_framework_s_pin(names: list[str], pinned: list[str]) -> str:
    """Of the packages a pack pins, the one that is the framework spelled as one of `names` (compacted, the framework's
    own spelling first): the whole name spelled the same, else its last part (`gin-gonic/gin`), else a name starting
    with it (`laravel/framework`, `spring-boot-starter-parent`); "" for none."""
    def last(package: str) -> str:
        return _compact(re.split(r"[/:]", package)[-1])

    for name in names:
        for rule in (lambda p: _compact(p) == name, lambda p: last(p) == name,
                     lambda p: _compact(p).startswith(name) or last(p).startswith(name)):
            for package in pinned:
                if rule(package):
                    return package
    return ""


@lru_cache(maxsize=None)
def _frameworks() -> tuple[tuple[str, str, frozenset[str], str], ...]:
    """(ecosystem, the framework compacted, its spellings compacted, its package) for every pack whose manifest pins
    the package of the framework it names."""
    from app.analysis.manifests import pins
    from app.stacks.packs import ALL_PACKS
    from app.tools.package_registry import ecosystem_named

    found: list[tuple[str, str, frozenset[str], str]] = []
    for pack in ALL_PACKS:
        ecosystem = ecosystem_named(str(pack.language or "")) or ""
        framework = _compact(core(re.sub(r"\(.*?\)", " ", str((pack.stack or {}).get("framework") or ""))))
        if not ecosystem or not framework:
            continue
        spellings = frozenset(_compact(core(s)) for s in pack.frameworks) - {""}
        pinned = [package for _, which, package, _ in pins(dict(pack.files)) if which == ecosystem]
        # `Ruby on Rails` is pinned as `rails`, one of its spellings.
        names = [framework, *sorted((s for s in spellings if s != framework and _spells(s, framework, spellings)),
                                    key=len, reverse=True)]
        package = _the_framework_s_pin(names, pinned)
        if package:
            found.append((ecosystem, framework, spellings, package))
    return tuple(found)


def registry_name(ecosystem: str, name: str) -> str:
    """The package `ecosystem`'s registry knows the framework `name` by, when a stack pack of that registry's language
    is built on it (`Slim` -> `slim/slim`); "" when `name` is no such framework."""
    asked = _compact(core(name))
    for which, framework, spellings, package in _frameworks():
        if which == ecosystem and _spells(asked, framework, spellings):
            return package
    return ""
