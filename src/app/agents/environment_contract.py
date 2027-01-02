"""The environment every stage runs in, told to every stage.

Only the stack selector was told the truth about the sandbox:
`describe_execution_environment()` reached no one else. Measured on one run,
the consequences arrived in three stages at once - a specification demanded a
PostgreSQL server and startup migrations on a machine with no database (its
own sandbox logged the readiness probe refused), an acceptance suite was
written against services that cannot start, and a fixer burned thirty calls on
install/list loops because a bare install landed in a user site the
acceptance server's interpreter never reads.

One contract, derived from the allowlist so it cannot drift from what the
sandbox permits, delivered to every role agent as the same append-at-end,
byte-stable block the workspace digest uses (Initiative K.1). The selector
keeps the fuller text with its selection-specific paragraphs; every stage
gets the facts and the substitution rule.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def _describe_the_network() -> str:
    """What the network is, by where commands run (`sandbox.execution_mode`).

    Both texts said "no network except during dependency installation", true only where each command gets its own
    container. In this deployment commands run in the worker itself and share its network, so the line was false;
    what holds in both is that a product and its tests must not depend on reaching anything.
    """
    from app.tools.sandbox import IN_CONTAINER_MODE, execution_mode

    if execution_mode() == IN_CONTAINER_MODE:
        return (
            "- Commands share this machine's network, but nothing a product may depend on is reachable on it: a\n"
            "  product and its tests reach no service and no address outside the workspace, and installs fetch\n"
            "  only from the public package registries.\n"
        )
    return "- There is no network except during dependency installation.\n"


#: Where a product's data and settings come from, the same for every stage: the suites start it with these alone.
_STARTS_ALONE = (
    "- A PRODUCT THAT STORES DATA RUNS ON AN EMBEDDED DATABASE by default: a file under `DATA_DIR`,\n"
    "  with no server. A server the brief names is the production target, behind one connection setting.\n"
    "- IT STARTS FROM `PORT` AND `DATA_DIR` ALONE: a secret it needs has a development default or is\n"
    "  generated at its first start and kept under `DATA_DIR`; a setting required with no default stops it.\n"
)


def _describe_the_browser(runnable: list[str]) -> str:
    """What this environment can and cannot do with a browser, derived.

    This paragraph used to assert "There is NO browser and no display", which
    was true when it was written and became false on 2026-09-17: the
    `TESTABILITY_RULE` now makes Playwright mandatory for frontend UI code and
    the Dockerfile installs Chromium's system libraries for it.

    Nothing told this stage. So the stack selector was choosing a testing
    approach against a statement that a browser could not exist, while the
    specialist downstream was ordered to use one - and `_must_be_runnable`
    rejected the phrase "headless browser testing with Playwright" because
    Playwright was on no allowlist. Three copies of one fact, and a capability
    added to one of them.

    Derived from the allowlist rather than asserted, so the next capability
    change cannot leave a prompt lying. The half that is still true is stated
    separately: there is no display and no human, so a *manual* or *visual*
    check remains impossible however good the browser is.
    """
    automated = "playwright" in runnable
    if not automated:
        return (
            "- There is NO browser and no display. Nothing can open a page, use its\n"
            "  controls, or read DevTools. 'Manual browser testing' cannot be carried\n"
            "  out here by anyone: no human sees this workspace either.\n"
        )
    return (
        "- A HEADLESS browser is available, through Playwright, and it is the\n"
        "  required way to test frontend UI code here. It installs as a test-only\n"
        "  dependency of the project, so a brief that forbids\n"
        "  external dependencies does not rule it out: a test-scoped package\n"
        "  ships to nobody and is not part of the product.\n"
        "- A PRODUCT WITH A USER INTERFACE NEEDS BOTH RUNNERS, AND NAMING BOTH\n"
        "  IS THE RIGHT ANSWER. They test different things and neither can do\n"
        "  the other's job: the built-in runner tests logic you can import and\n"
        "  call, and nothing built into a language runtime can open a page,\n"
        "  use its controls or read what the DOM now says. So write both into\n"
        "  `testing_framework` - for example '<the language's built-in runner>\n"
        "  for the logic, Playwright for the page' - rather than choosing one and\n"
        "  leaving the\n"
        "  other to be discovered later.\n"
        # Evidence, kept out of the prompt (X.4): 14 stored specifications
        # named Playwright and only 2 of their stacks agreed; the reviewer
        # then reported the two documents as a contradiction, a revision
        # round each time.
        "- There is still NO display and NO human. Nothing watches the screen, so\n"
        "  'manual browser testing', 'visual inspection' and 'check it in DevTools'\n"
        "  remain impossible - not because a browser is missing, but because\n"
        "  nobody is there to look. Every check must report a pass or a fail by\n"
        "  itself.\n"
    )


def describe_execution_environment() -> str:
    """What the sandbox can actually run, derived from the allowlist itself.

    The stack selector used to choose testing approaches the pipeline cannot
    perform. Measured on one run: it selected "Manual (browser DevTools)"
    for a client-side app, the technical lead faithfully delegated "execute all
    Sprint 1 test cases manually in a browser", and the testing specialist found
    no browser - none is installed and none is on any role's allowlist. Unable
    to do the work and told not to substitute, it began improvising an
    automated harness with npm instead.

    A testing approach nothing can execute is not a testing approach: every
    later stage that asks "did the tests pass?" gets no answer, and the
    milestone reviewer treats an absent test run as a blocking finding.

    Derived rather than written out, so the list cannot drift away from what the
    sandbox actually permits.
    """
    from app.tools.sandbox import allowed_executables

    runnable = sorted(allowed_executables("testing_specialist"))
    return (
        "The execution environment - what a specialist can actually run:\n"
        f"- Available commands: {', '.join(runnable)}.\n"
        + _describe_the_browser(runnable)
        + _describe_the_network()
        + "- NOTHING IS RUNNING except the command you start. There is no database\n"
        "  server, no message broker, no cache and no application server waiting\n"
        "  to be connected to, and no way to start one that outlives a single\n"
        "  command. A brief may still *require* PostgreSQL, and you should still\n"
        "  choose it - but the design has to be verifiable without a live one:\n"
        "  data access behind an adapter the tests can substitute, migrations\n"
        "  written and reviewed rather than applied, and the logic that matters\n"
        "  tested against plain objects. A stack whose tests need a running\n"
        "  server produces no evidence here, and every later stage is asked\n"
        "  'did this work?'.\n"
        + _STARTS_ALONE
        + "- Container and deployment files can be WRITTEN but not BUILT. There is\n"
        "  no `docker` on any role's allowlist, because the daemon socket is\n"
        "  root on the host. A Dockerfile or a compose file is delivered and\n"
        "  reviewed as text, and 'the image was not built' is not a defect in\n"
        "  the work - it is a property of this environment. Do not plan work\n"
        "  whose acceptance depends on building or running one.\n"
        "- Choose a testing approach from the list above, one that runs headless\n"
        "  and reports a pass or fail. If the product's constraints rule out every\n"
        "  such option, say so in your rationale and choose the lightest one that\n"
        "  still runs - a test nothing can execute leaves every later stage unable\n"
        "  to answer 'did this work?'.\n- Prefer a runner the runtime already provides over one that must be\n"
        "  installed - for the part of the product it can actually reach. See\n"
        "  the browser paragraph above: this preference is about which runner\n"
        "  tests your LOGIC, and it does not remove the need for a browser\n"
        "  runner if the product has a page.\n"
        "  A runner that ships with the language's runtime costs nothing to\n"
        "  add; a third-party runner and its peers can pull in tens of\n"
        "  thousands of files. Observed: choosing an installed runner\n"
        "  over the runtime's built-in one for a small app took the workspace\n"
        "  from 46 MB to 221 MB, against a brief reading \"no external\n"
        "  dependencies\". Reach for\n"
        "  an installed framework when the product's size or risk earns it.\n"
        "- THAT IS AN ARGUMENT FOR THE BUILT-IN RUNNER, NOT AGAINST TESTING. A\n"
        "  built-in runner installs nothing, adds no dependency and costs no\n"
        "  lines of product code, so no size or dependency limit can rule it out.\n"
        "  'None' and 'manual testing' are the same answer and both are refused:\n"
        "  they mean nothing will ever answer 'did this work?', and every later\n"
        "  stage has to.\n"
        "  Observed: a selection that read the paragraph above still chose\n"
        "  'Testing Framework: None - manual browser testing via DevTools is\n"
        "  adequate for a 500-line app; installing a test runner would consume the\n"
        "  entire code budget'. There was nothing to install and no budget to\n"
        "  consume; the run shipped a checklist for a human who does not exist.\n"
        ""
    )


def _describe_the_browser_for_a_stage(runnable: list[str]) -> str:
    """The browser facts without the selector's selection-specific guidance.

    Worded without the product words the prompts are tested against: the
    contract reaches every stage of every run, whatever the product turns out
    to be, so it presupposes no interface vocabulary of its own.
    """
    if "playwright" in runnable:
        return (
            "- A HEADLESS browser is available, through Playwright, and it is the\n"
            "  required way to test frontend UI code here. It installs as a\n"
            "  test-only dependency of the project.\n"
            "- There is still NO display and NO human: nothing watches a screen,\n"
            "  so every check must report a pass or a fail by itself.\n"
        )
    return (
        "- There is NO browser and no display: nothing can open a page here, and\n"
        "  no human sees this workspace. Every check must report a pass or a\n"
        "  fail by itself.\n"
    )


def the_commands_a_run_is_told(repo_root: str | Path | None = None) -> list[str]:
    """The commands the contract names for this workspace, sorted.

    Unpinned, every command the testing role may run. Once a stack is pinned, the commands of that stack's
    toolchains (the sandbox's per-language table) and the ones every role has. The role's base list carries other
    languages' runners, so a run pinned to a language outside it was told `cargo` and `go` and never the toolchain
    of its own language, which the sandbox allows it.
    """
    from app.tools.sandbox import COMMON_EXECUTABLES, TOOLCHAINS, allowed_executables, project_stack

    permitted = allowed_executables("testing_specialist", repo_root)
    pinned = project_stack(repo_root)
    if not pinned:
        return sorted(permitted)
    # The browser runner the contract names below, and how it is started, whatever the stack: the acceptance suites
    # run on it in every language.
    of_the_stack = set(COMMON_EXECUTABLES) | {"playwright", "npx"}
    for key in pinned:
        of_the_stack |= TOOLCHAINS.get(key, frozenset())
    return sorted(command for command in permitted if command in of_the_stack)


def _the_available_commands(repo_root: str | Path | None, runnable: list[str]) -> str:
    """The commands line: those the image the commands run in has, and apart the allowed ones it does not.

    Measured on a Python pack run: "Available" listed the role's whole allowlist - pnpm, poetry, ruff and uv among
    them - and none of the four was in the image the commands ran in (`image_programs`, deep review 2026-11-25).
    Until the image has been asked, the allowlist as before.
    """
    from app.tools import image_programs

    split = image_programs.split(repo_root, runnable, with_the_virtualenv=False) if repo_root else None
    if split is None:
        return f"- Available commands: {', '.join(runnable)}.\n"
    present, absent = split
    return (f"- Available commands: {', '.join(present) or '(none)'}.\n"
            + (f"- Allowed, but not in the image commands run in (an install into the project or `npx <tool>` "
               f"provides one): {', '.join(absent)}.\n" if absent else ""))


def the_environment_contract(repo_root: str | Path | None = None) -> str:
    """The facts every stage needs about the sandbox, in stable bytes.

    Derived from the same allowlist the sandbox enforces for this workspace, so
    a capability added or removed cannot leave the contract lying. A pure
    function of the pinned stack, so every call after the stack is pinned
    carries identical bytes; `environment_contract_text` keeps the result per
    workspace and stack.
    """
    from app.tools.sandbox import allowed_executables

    runnable = the_commands_a_run_is_told(repo_root)
    # The browser by everything the role may run: a runner outside the pinned stack still runs.
    browser = sorted(allowed_executables("testing_specialist", repo_root))
    return (
        "The execution environment, stated once for every stage - reference, not a request:\n"
        + _the_available_commands(repo_root, runnable)
        + _describe_the_browser_for_a_stage(browser)
        + _describe_the_network()
        + "- NOTHING IS RUNNING except the command you start. There is no database\n"
        "  server, no message broker, no cache and no application server waiting\n"
        "  to be connected to, and no way to start one that outlives a single\n"
        "  command. Anything a design needs that this environment does not\n"
        "  provide must sit behind an adapter its tests can substitute, with\n"
        "  migrations written and reviewed rather than applied and the logic\n"
        "  that matters testable against plain objects.\n"
        + _STARTS_ALONE
        + "- Container and deployment files can be WRITTEN but not BUILT: there is\n"
        "  no `docker` on any role's allowlist. 'The image was not built' is a\n"
        "  property of this environment, not a defect in the work.\n"
        "- An install must land in the interpreter environment the product's own\n"
        "  commands use: a package installed where those commands cannot see it\n"
        "  is not installed.\n"
    )


def _a_browser_is_installed() -> bool:
    """Whether the browser build Playwright drives is already in this image's cache (`sandbox` points commands at it)."""
    return os.path.isdir(os.path.expanduser("~/.cache/ms-playwright"))


def the_setup_facts(repo_root: str | Path | None = None) -> str:
    """What the stage setting up a stack no pack covers must know of the sandbox before its first command (plan PA.11).

    Measured on one medium run: the custom setup took 96 minutes and 193 calls and proved nothing - three of its
    commands installed a browser, which needs root, and twenty were `python3 -c` probes. The facts the harness already
    has, derived like the rest of this contract: whether the browser is installed, that nothing runs as root, and that
    a command is one program with its arguments.
    """
    from app.stacks.packs._javascript import PLAYWRIGHT
    from app.tools.sandbox import allowed_executables

    browser = ""
    if "playwright" in allowed_executables("testing_specialist", repo_root):
        browser = (
            f"- The headless browser Playwright drives is already installed in this sandbox, for Playwright "
            f"{PLAYWRIGHT}: pin `@playwright/test` to {PLAYWRIGHT} and never install a browser or its system "
            "libraries (`playwright install`, `--with-deps`).\n"
            if _a_browser_is_installed() else
            "- No browser build is installed yet: `npx playwright install chromium` installs one into the "
            "workspace; never add `--with-deps`, which installs system libraries as root.\n"
        )
    return (
        "--- What this sandbox already is ---\n"
        + browser
        + "- Nothing runs as root: no `sudo`, no system package manager, no install into the system's own\n"
        "  interpreter. Every install lands inside the project (its `node_modules`, its `.venv`).\n"
        "- A command is one program and its arguments, run without a shell: no `&&`, `|`, `;`, `>` or `cd`.\n"
        "  Two steps are two commands; a command for a folder of the project passes that folder as\n"
        "  `working_directory`.\n"
    )


#: The contract by workspace and pinned stack, computed on first use. Not at
#: import: `app.tools.sandbox` resolves its output budget through `app.agents`,
#: so a module-level call back into the sandbox allowlist would import a
#: half-built `sandbox`. Keyed by the pinned stack as well as the workspace,
#: because the stack is pinned after a run's first stages: the text changes at
#: that stage boundary and never between two calls of one stage.
_cached_contracts: dict[tuple[str, frozenset[str]], str] = {}

#: How many contracts one process keeps; past this the oldest goes. A worker
#: runs a few runs at a time, each with one or two pinned stacks.
_MOST_CONTRACTS_KEPT = 64


def environment_contract_text(repo_root: str | Path | None = None) -> str:
    """The contract's bytes for this workspace, computed once per workspace, pinned stack and place commands run in."""
    from app.tools.sandbox import execution_mode, project_stack

    key = (str(repo_root or ""), project_stack(repo_root), execution_mode())
    text = _cached_contracts.get(key)
    if text is None:
        text = the_environment_contract(repo_root)
        while len(_cached_contracts) >= _MOST_CONTRACTS_KEPT:
            _cached_contracts.pop(next(iter(_cached_contracts)))
        _cached_contracts[key] = text
    return text


def environment_contracts_made() -> list[str]:
    """Every contract text this process has sent, so a request's characters can be attributed to it."""
    return list(_cached_contracts.values())


def build_environment_contract_middleware(repo_root: str | Path | None = None) -> Any:
    """Put the environment contract in every call's system prompt (or, with none, after the conversation).

    Built as middleware rather than added to each request builder for the
    reason the workspace digest was: there are thirteen of those, and reaching
    twelve of thirteen is the specific mistake this codebase has made four
    times. Placed outside the digest middleware, so the appended tail reads
    stable bytes first and the listing that changes last - the prefix cache
    breaks no earlier than it did before.

    Never raises into a call: a contract that cannot be attached costs the
    stage nothing but the hint.
    """
    from langchain.agents.middleware import AgentMiddleware

    class EnvironmentContractMiddleware(AgentMiddleware):
        """Append the contract to the request, not to stored history."""

        name = "EnvironmentContractMiddleware"

        def wrap_model_call(self, request: Any, handler: Callable[[Any], Any]) -> Any:
            messages = getattr(request, "messages", None)
            if not isinstance(messages, list):
                return handler(request)
            if os.environ.get("ENVIRONMENT_CONTRACT", "1").lower() in ("0", "false", "off"):
                return handler(request)
            try:
                # In the system prompt when there is one: the same bytes every
                # call, so they belong in the cached prefix. Appended after the
                # history they were re-prefilled on every call (Initiative AA).
                system = getattr(request, "system_message", None)
                if system is not None and isinstance(getattr(system, "content", None), str):
                    from langchain_core.messages import SystemMessage

                    request = request.override(
                        system_message=SystemMessage(
                            content=f"{system.content}\n\n{environment_contract_text(repo_root)}"
                        )
                    )
                else:
                    request = request.override(
                        messages=[*messages, {"role": "user", "content": environment_contract_text(repo_root)}]
                    )
            except Exception:  # noqa: BLE001 - never fail a call over a hint
                return handler(request)
            return handler(request)

    return EnvironmentContractMiddleware()


__all__ = [
    "build_environment_contract_middleware",
    "describe_execution_environment",
    "environment_contract_text",
    "environment_contracts_made",
    "the_commands_a_run_is_told",
    "the_environment_contract",
    "the_setup_facts",
]
