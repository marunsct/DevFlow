"""Stack packs: everything specific to one kind of product in one language.

The harness has to build products of every kind in every language, and the
part of building one that differs between them is narrow: how a project is laid
out, how it installs, how its unit tests and its acceptance tests run, where the
runners write their reports, and how a test drives the product - a browser for a
page, HTTP for a service, a process for a command-line tool, an import for a
library. A pack holds exactly that, so the workflow around it knows no language.

Why a pack scaffolds instead of the model
-----------------------------------------
On 46 measured runs 63% of reported defects concerned tests and their setup:
mixed runners, module flags, pages opened from disk, ports, a runner installed
and never used. None of that is the product, and none of it needs judgement. A
pack writes a layout known to work, installs it and runs its own smoke tests
before any agent writes a line, so a run starts from a project whose tests
already run.

A product no pack fits is still built: the run continues without a scaffold, as
every run did before packs existed, and its acceptance suite declares its own
command (see `app.acceptance.suite`). Adding a kind of product is adding a pack.

Language- and framework-specific content belongs in a pack or in
`app.plugins.seed`, never in the workflow.
"""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

#: The kinds of product a pack can be for.
KINDS = ("browser_app", "http_api", "fullstack", "cli", "library")

#: What each kind means, for the stack selector's prompt and the pack chooser.
KIND_MEANINGS = {
    "browser_app": "a user interface that runs in a web browser, with no server of its own beyond serving its files",
    "http_api": "a service other programs call over HTTP",
    "fullstack": "a browser user interface backed by the product's own HTTP service",
    "cli": "a program a user runs from a terminal",
    "library": "code other programs import and call",
}


@dataclass(frozen=True)
class ReleaseLine:
    """What a pack writes differently on one release line of a framework it pins (`ReleaseFamily.lines`): files by
    path, replacing the pack's own (`files`, `smoke_files`, `golden_example`), and known errors added. Each file still
    holds the family's places, so the release chosen is written into it as into the pack's own."""

    files: Mapping[str, str] = field(default_factory=dict)
    smoke_files: Mapping[str, str] = field(default_factory=dict)
    golden_example: Mapping[str, str] = field(default_factory=dict)
    known_errors: Mapping[str, str] = field(default_factory=dict)
    #: This line's own names from another release line (`StackPack.older_line_names`): they replace the pack's, which
    #: are said of the pack's own line and are wrong on this one. Empty: none refused on this line.
    older_line_names: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class ReleaseFamily:
    """A framework or library whose release a pack pins, and the pins it keeps in step with it (LF.1311).

    The pack's own pin (the version its files hold) is the known-good default. A brief that states a release line of it
    ("Spring Boot 4.2", "NestJS 12") has that line written instead: the newest release on the line this toolchain runs,
    read from the registry, with every other package of `places` at its own newest release on the same line
    (`app.stacks.stated_releases`). Stack-specific: declared by the pack, never by the harness.
    """

    #: How a person names it, for reports: "Spring Boot".
    title: str
    #: How a brief names it, matched without case, a space also matching a hyphen or nothing: ("spring boot",).
    names: tuple[str, ...]
    #: The registry its releases are read from (`app.tools.release_fit`): "maven", "npm" ...
    ecosystem: str
    #: The package that leads the line, as its registry names it: the brief's line is read against its releases.
    package: str
    #: Where each pin is written: (package, file relative to the project, a pattern whose `version` group is the
    #: version). The leader's first place holds the pack's own pin; a package other than the leader is kept in step.
    places: tuple[tuple[str, str, str], ...]
    #: What differs on a line other than the pack's own, by the line's leading numbers ("4", or "4.2" for one minor).
    lines: Mapping[str, ReleaseLine] = field(default_factory=dict)


@dataclass(frozen=True)
class StackPack:
    """One kind of product in one language, ready to build on.

    `files` are written relative to the project directory, with `{{project}}`,
    `{{title}}` and `{{package}}` filled in. `install`, `unit_test` and
    `acceptance_test` are argv lists run in the project directory; the two test
    commands write JUnit XML to `unit_report` and `acceptance_report`.

    `kept_files` are runner configuration the harness puts back if a stage
    changes them, and `kept_scripts` the manifest scripts it puts back: the
    commands the harness itself runs must keep meaning what they meant.

    `smoke_files` prove the scaffold works - one unit test and one acceptance
    test - and are removed once they pass, so no product ships a test that
    asserts nothing about it.
    """

    name: str
    title: str
    kind: str
    language: str
    #: Words in the chosen framework that this pack implements. A stack whose
    #: framework names none of these (and is not one of `NO_FRAMEWORK`) is not
    #: this pack's.
    frameworks: tuple[str, ...]
    files: Mapping[str, str]
    install: tuple[tuple[str, ...], ...]
    unit_test: tuple[str, ...]
    acceptance_test: tuple[str, ...]
    unit_report: str
    acceptance_report: str
    unit_dir: str
    acceptance_dir: str
    #: Glob for acceptance test files inside `acceptance_dir`.
    acceptance_pattern: str
    #: Glob for unit test files inside `unit_dir`.
    unit_pattern: str
    kept_files: tuple[str, ...]
    kept_scripts: Mapping[str, str]
    smoke_files: Mapping[str, str]
    #: How tests are written for this pack. Shown to every stage that writes one.
    guide: str
    #: How an acceptance test drives this kind of product. Shown to the QA stage.
    acceptance_guide: str
    #: The technology stack this pack is, field by field.
    stack: Mapping[str, str]
    #: Families of cross-file checks that apply (see `integration_checks`).
    check_families: frozenset[str] = field(default_factory=frozenset)
    #: Every name a unit test file of this pack's runners takes, beyond
    #: `unit_pattern`: pytest collects `*_test.py` too, and a fullstack pack's
    #: one unit command runs the page's runner and the service's. Read by the
    #: check that unit tests name the served code (`scaffold`, Initiative AO.10).
    unit_test_names: tuple[str, ...] = ()
    #: Files a unit test reaches the code through without naming it in the
    #: test itself: pytest's `conftest.py` fixtures.
    test_helpers: tuple[str, ...] = ()
    #: Where screenshots and other evidence the acceptance run leaves are found.
    evidence_dir: str = ""
    #: The command that type-checks the project without writing anything, run in the project directory; () when
    #: there is none. Read when the product does not start (`compiler_errors`).
    typecheck: tuple[str, ...] = ()
    #: The type check's output -> its errors that are certain to fail when the code runs, each (file, line, code,
    #: message); None when the pack has no reader. The harness runs the check once every work order is done
    #: (`app.stacks.type_check`).
    type_errors: Callable[[str], Sequence[tuple[str, int, int, str]]] | None = None
    #: (project directory, file, line) -> (name, the product's file that defines it) for what that line uses of other
    #: files: the two sides of a part that does not fit go to one fixer.
    other_side: Callable[[Any, str, int], Sequence[tuple[str, str]]] | None = None
    #: The command that makes what would be shipped, run in the project directory, when the acceptance suite does not
    #: go through it (a suite on a development server); () when the suite's own start already proves it, or nothing
    #: is built. Run at each test round where the product changed and at release (`production_build`).
    production_build: tuple[str, ...] = ()
    #: The environment variable the product keeps its data under, when it has one: a test run gets a fresh directory
    #: in it. Measured on one run: unit tests posting megabyte bodies to the product's default data directory on
    #: every round grew its data file to 205 MB, the service parsed all of it per request, and the worker container
    #: was killed at its memory limit mid-stage.
    data_dir_env: str = ""
    #: The file the drafted service's routes or handlers live in, which the
    #: scaffold writes as a stub. While it is still byte-identical to that
    #: stub, nothing the run drafted is wired into the service the acceptance
    #: suite runs against - the dominant live failure, measured as 31 of 35
    #: locked tests failing against the stub (Initiative K.3; see
    #: `scaffold.entrypoint_is_still_the_stub`). "" when the pack's server is
    #: harness-owned or it serves nothing: there is no stub to outgrow.
    entrypoint: str = ""
    #: More files the scaffold writes as stubs that the drafted product must
    #: replace - a fullstack pack's page component and its service's app
    #: module. Measured on one run: the drafted app went into `frontend/` and
    #: `backend/app/`, the served page stayed the scaffold's `src/App.tsx`, and
    #: every page test failed its first control while 13 fixers chased criteria.
    entrypoints: tuple[str, ...] = ()
    #: Names an entry file of the scaffold must keep exporting, by file relative to the project: the pack's own
    #: smoke test and start file import them (`app.stacks.entry_exports`).
    required_exports: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    #: Whether the scaffold's own files call each required export with no arguments (`createApp()`), so one that
    #: needs an argument receives `undefined` (`app.stacks.entry_exports.what_the_start_file_cannot_call`).
    required_exports_called_bare: bool = False
    #: Declarations an entry file must keep, by file relative to the project: (a pattern the declaration matches, the
    #: declaration as written). The pack's start file and tests use the name as that type (`entry_exports`). Measured
    #: on five Rust runs: `app()` was declared `-> Router<AppState>` (and once `-> Router<Extension<AppState>>`), which
    #: `axum::serve` cannot serve, while the errors pointed at `main.rs` and fixers edited it.
    required_signatures: Mapping[str, tuple[tuple[str, str], ...]] = field(default_factory=dict)
    #: Lines the pack states to the stages that write and judge the specification, `{{package}}` filled: what its
    #: entry's shape must be, which a specification written without the guide can contradict. Measured on one Rust
    #: run: the specification gave `pub fn build_router() -> Router<AppState>`, which `axum::serve` cannot serve, and
    #: two sprint attempts built and re-planned to it while every builder's guide said a plain `Router`.
    design_facts: tuple[str, ...] = ()
    #: ".ts" for a pack whose TypeScript Node runs as it is: the harness adds the extension to a relative import that
    #: lacks it (`app.stacks.import_extensions`). "" for every other pack.
    relative_import_extension: str = ""
    #: Whether the product's code reaches its modules only through imports, so
    #: a source file under an entrypoint's folder that no import reaches is
    #: code the product never runs (`app.analysis.reachability`). Off for a
    #: framework that loads modules by where they sit or by name - file-system
    #: routes, autoloading, settings strings - where that would accuse code
    #: the framework runs.
    wired_by_imports: bool = False
    #: Where the product's data lives as the tests run it, said to the architect
    #: before the scaffold exists. Measured live: told the files and not the
    #: data, it planned a server's column types and search for a product every
    #: test runs on the file database. "" when the pack keeps no data.
    data_store: str = ""
    #: What a failure looks like when the test's own code broke, rather than
    #: the product being unbuilt or wrong - for this pack's runner. Before
    #: anything is built every test fails; only these failures are the test's.
    test_bugs: tuple[str, ...] = ()
    #: Where an acceptance run leaves a JSON list of what the product itself
    #: reported going wrong (a page's uncaught errors), relative to the
    #: project; "" when the pack records none.
    runtime_report: str = ""
    #: Patterns of locators that find a control by something no person sees (a
    #: placeholder, a test id). An acceptance suite using one is sent back.
    locators_nobody_sees: tuple[str, ...] = ()
    #: Patterns of locators that call methods the runner does not define (e.g. Testing Library
    #: methods like getByLabelText on Playwright). Sent back before locking and reopened once built.
    locators_that_do_not_exist: tuple[str, ...] = ()
    #: Patterns of actions on whichever of several matching controls comes
    #: first, which let a page showing one control twice pass. Sent back too.
    locators_that_pick_one: tuple[str, ...] = ()
    #: Patterns of a role found by a name it never takes from what it shows,
    #: which matches nothing on a right page. Sent back, and reopened once built.
    locators_by_a_missing_name: tuple[str, ...] = ()
    #: Patterns, with `{name}` for a regex-escaped name, of a test finding a
    #: control by that name. Every control the brief names must be found so.
    finds_by_name: tuple[str, ...] = ()
    #: A suite file's text -> (line, title, steps) for each page test, its steps in order as (line, kind, name, said):
    #: kind "press" (a control pressed or ticked), "expect" (an assertion), "empty" (a field emptied or given only
    #: blanks) or "other" (typing, a choice, a reload, a helper's call); the name of the control it acts on or asserts,
    #: "" when found by none (LF.2024); and for an assertion the texts its matcher holds the page to, else "" (LF.2063).
    page_steps: Callable[[str], Sequence[tuple[int, str, Sequence[tuple[int, str, str, str]]]]] | None = None
    #: How a user reaches the product when it has nothing to start, run from the project with `{{package}}` filled in:
    #: it exits 0 when what they asked for is there. A suite's runner can reach what they cannot.
    how_it_is_used: tuple[str, ...] = ()
    #: A suite file's text -> (line, locator, text) where a test finds something
    #: by a text and asserts that it does not show that text.
    contradicting_locators: Callable[[str], Sequence[tuple[int, str, str]]] | None = None
    #: A suite file's text -> (line, locator) where a test asserts a list of texts, in array form, on a locator that
    #: finds one element: it compares one entry with each element found, so it can never pass.
    lists_on_one_element: Callable[[str], Sequence[tuple[int, str]]] | None = None
    #: A suite file's text -> (line, text, longer text) where a test expects a locator found by a text that is not
    #: matched exactly to be absent while it expects one found by a longer text holding it, in any case, present.
    absences_a_longer_text_meets: Callable[[str], Sequence[tuple[int, str, str]]] | None = None
    #: A suite file's text -> (line, the pick, its field, the count asserted, how many it can keep, the values it
    #: misses, the test's own marker) where a test picks its own records out of a list by a piece of text that fewer of
    #: the values it made hold than the number it asserts.
    own_records_a_pick_misses: (
        Callable[[str], Sequence[tuple[int, str, str, int, int, Sequence[str], str]]] | None
    ) = None
    #: A suite file's text -> (line, the text a locator narrows by, another record's value holding it, the field) where
    #: a page test narrows by a loosely matched text that two records it made hold, and uses the locator where only one
    #: element may be found (LF.1614).
    own_records_a_text_filter_matches: Callable[[str], Sequence[tuple[int, str, str, str]]] | None = None
    #: (a failed test's message, the test's own code) -> (the text a locator was narrowed by, the texts of the test's
    #: own records the runner listed holding it) when the runner refused a use of that locator for matching several
    #: elements and two of them show different texts the test itself wrote (LF.1615); None otherwise.
    several_of_its_own_records_matched: Callable[[str, str], tuple[str, Sequence[str]] | None] | None = None
    #: (the suite's command, the criterion ids whose tests run - () for all, the suite's files relative to the project
    #: in the order to run them - () for the runner's own) -> the command that runs just those, or None when the runner
    #: cannot be asked. A sprint's run of the suite takes only its due tests through it (`app.acceptance.due_tests`);
    #: a pack without one runs the whole suite.
    acceptance_selection: (
        Callable[[Sequence[str], Sequence[str], Sequence[str]], "tuple[str, ...] | None"] | None
    ) = None
    #: (the suite's command, the names of tests to leave out) -> the command that runs every other test, or None when
    #: the runner cannot be asked. The CI file leaves out a locked test a dispute ruled wrong (`app.stacks.release`).
    acceptance_exclusion: Callable[[Sequence[str], Sequence[str]], "tuple[str, ...] | None"] | None = None
    #: (a suite file's text, the suite's other files' text[, {test name: failure} once locked]) -> (line, the test's
    #: title, the assertion, the number) where a page test asserts an exact number of every item of a list on the page,
    #: or of every record the page counts, while other tests make records; given failures, only where a failure shows
    #: other tests' records were counted. Read only for a suite that runs against one service shared by every test.
    counts_of_every_listed_record: Callable[..., Sequence[tuple[int, str, str, int]]] | None = None
    #: (a suite file's text, the suite's other files' text) -> (line, the test's title, the words) where a page test
    #: opens the page and expects what it shows with no records at all, while other tests make records. Read only for
    #: a suite that runs against one service shared by every test.
    waits_for_an_empty_store: Callable[[str, str], Sequence[tuple[int, str, str]]] | None = None
    #: A suite file's text -> (line, text) where a test acts inside an item it found by a text, then looks inside that
    #: item again by the same text, which the action may have taken off it. Advice, never a reason to reopen.
    found_again_after_an_action: Callable[[str], Sequence[tuple[int, str]]] | None = None
    #: A failed test's message -> (old text, new text) when it failed on a
    #: locator found by a text the page it failed on no longer shows.
    locator_left_behind: Callable[[str], tuple[str, str] | None] | None = None
    #: A suite file's text -> (line, title) of each test that acts on the page
    #: with nothing that opens it; it can never pass.
    opens_no_page: Callable[[str], Sequence[tuple[int, str]]] | None = None
    #: A suite file's text -> (line, storage_name, context) where storage is accessed
    #: before the page is opened; it throws a browser SecurityError on about:blank.
    storage_before_page_open: Callable[[str], Sequence[tuple[int, str, str]]] | None = None
    #: (project root, suite file, its text) -> (line, why) where the file uses a
    #: module system its runtime will not load it as; it fails before any test runs.
    module_system_mismatch: Callable[[Path, Path, str], Sequence[tuple[int, str]]] | None = None
    #: A suite file's text -> (line, helper) where one of its async helpers is
    #: used without being awaited.
    unawaited_helpers: Callable[[str], Sequence[tuple[int, str]]] | None = None
    #: A suite file's text -> lines that pass a locator an option it ignores, so
    #: it matches more than the test means.
    locators_with_an_ignored_option: Callable[[str], Sequence[int]] | None = None
    #: A suite file's text -> lines that give a locator a pattern as plain text
    #: (`hasText: '^B$'`), which it matches as those characters.
    locators_matching_a_pattern_as_text: Callable[[str], Sequence[int]] | None = None
    #: A suite file's text and the controls every record has -> lines asking the whole page for one of them.
    whole_page_lookups: Callable[[str, list[str]], Sequence[int]] | None = None
    #: A suite file's text -> (line, title, value) of each test that looks on
    #: the page for a value it made at run time and never gave the product.
    expects_what_it_never_gave: Callable[[str], Sequence[tuple[int, str, str]]] | None = None
    #: A suite file's text -> (line, title, positions) of each test that asserts
    #: what two or more places of a list show: an order.
    positions_it_asserts: Callable[[str], Sequence[tuple[int, str, Sequence[str]]]] | None = None
    #: A failed test's message -> the text it filtered by, when the page it
    #: failed on shows that text only as a field's value.
    filtered_by_a_field_value: Callable[[str], str | None] | None = None
    #: (project root, evidence dir) -> test name -> what the product showed
    #: when that test failed, read from the runner's own failure context.
    failure_pages: Callable[[Path, str], Mapping[str, str]] | None = None
    #: (failure message, the page it failed on) -> what on the page the failed
    #: locator nearly matched, or "".
    near_misses: Callable[[str, str], str] | None = None
    #: ([(test name, failure message, page it failed on)], the page as it first
    #: loads) -> test name -> why that locked test waits for something only data
    #: brings, having created none.
    needs_what_it_never_made: (
        Callable[[Sequence[tuple[str, str, str]], str], Mapping[str, str]] | None
    ) = None
    #: project root -> every assertion name the installed test runner defines;
    #: an acceptance test calling any other can never pass.
    assertion_names: Callable[[Path], frozenset[str]] | None = None
    #: Where the product's own code runs - "browser", "node" or "both" - which
    #: decides the globals the language service lets it use. See
    #: `app.analysis.language_service`.
    code_runs_in: str = "both"
    #: Where the unit tests' browser globals come from - a file or setting the
    #: harness keeps - or "" when unit tests run without a page. Where there is
    #: one, a test that builds its own DOM replaces it halfway and is told so.
    unit_dom: str = ""
    #: CI steps before the pack's install command (YAML list items): the
    #: language runtime. See `app.stacks.release`.
    ci_setup: tuple[str, ...] = ()
    #: Commands a CI runner needs after the install and before the tests, which
    #: the harness's own image already has (a browser build).
    ci_prepare: tuple[str, ...] = ()
    #: Files a release adds beside the product, relative to the project
    #: directory - for a service, how to run it in a container. Never written
    #: over a file the product already has.
    release_files: Mapping[str, str] = field(default_factory=dict)
    #: Words naming the component framework the pack's interface is built with
    #: (React, Vue ...), for a pack with a browser interface; empty for one in
    #: plain HTML, CSS and JavaScript. A stack naming a component framework
    #: fits only a pack built with that one: "Vue on Vite" fitted the React
    #: pack, which names Vite too.
    frontend_frameworks: tuple[str, ...] = ()
    #: The data limit each process of this toolchain needs, as the sandbox's
    #: SANDBOX_MEMORY_LIMIT is written ("2g"), or "" for what every pack gets.
    #: The limit counts what a runtime reserves, not only what it uses: the
    #: Angular CLI used 550 MB at most in one process and could not start a
    #: thread under 1.5 GB. The command's whole tree stays bounded by its real
    #: use (`sandbox._run_and_watch_the_tree`).
    process_memory: str = ""
    #: How long the pack's acceptance suite waits for the product's server to answer, in milliseconds; 0 when
    #: unknown. One acceptance file's run is given longer (`sandbox.timeout_for`), so the runner, not the
    #: sandbox's limit, is what says the server never came up.
    server_wait_ms: int = 0
    #: A command, run in the project, that prints the routes the application serves, one `METHOD /path` a line; empty
    #: when the pack has none. The start probe adds them when the readiness route is not served (a router mounted
    #: under its own path once served `/health/health`).
    list_routes: tuple[str, ...] = ()
    #: Paths the pack's framework serves by itself, by its default, for the service's documentation and its schema;
    #: () when it serves none. Where the product serves a page and its own documents or suite name one of them, the
    #: foundation smoke asks it and fails when the page answers it (LF.2143): measured on one medium run, a page served
    #: for every address ahead of the routes took the framework's documentation and schema, and the documented tests
    #: of them were answered with the page.
    generated_docs: tuple[str, ...] = ()
    #: How the product's own program is run from its project folder, `{{package}}` and `{{project}}` filled as the
    #: scaffold's files are - the way the pack's acceptance tests run it; empty for a pack that ships no program. A
    #: contract command line naming the program by its package or project name (`wordstats <file>`) is run through it
    #: at release, under the testing role's own allowed commands. Measured on one release: every command line of a
    #: command-line tool named the program so, and each was refused as a program that role may not run.
    program: tuple[str, ...] = ()
    #: The file `program` runs, from the project, by which a setup with no pack of its own is known to be run so too.
    program_file: str = ""
    #: An error a product on this stack is known to raise, by a phrase of its message, and what causes it; added to a
    #: defect whose text carries the phrase (`app.stacks.known_errors`).
    known_errors: Mapping[str, str] = field(default_factory=dict)
    #: Names that belong to another release line than the one this pack pins, each with its cause (normally one of
    #: `known_errors`' causes, so the two say the same): a product or test file whose write adds one is refused with
    #: the cause (`app.tools.older_line_names`), before the compiler meets it. A release line the brief chose replaces
    #: them with its own (`ReleaseLine.older_line_names`).
    older_line_names: tuple[tuple[str, str], ...] = ()
    #: The files that belong to this pack's framework, by path, with what each must do (SF.2). A stack of the same
    #: kind and language that no pack covers is set up on the rest of this pack - its install, runners, report flags
    #: and kept test configuration - and the agent writes only these files for its own framework.
    framework_files: Mapping[str, str] = field(default_factory=dict)
    #: A proven setup's own short product code as it was when it started and passed its smoke test - how it creates
    #: the application and how the server loads it - shown to every builder; empty for a code pack.
    proven_code: Mapping[str, str] = field(default_factory=dict)
    #: The one image every command of a product on this pack runs in when each command has a container of its own
    #: (`SANDBOX_EXECUTION_MODE=container`): its toolchain, its test runners, Node and the browsers together, since its
    #: acceptance suite's web server starts the product inside the suite's own container (LR.30,
    #: `app.stacks.packs._sandbox`). Empty for a pack that names none: the image is then chosen by executable.
    sandbox_image: str = ""
    #: Single entries this pack's own commands need in a manifest the builders own and may rewrite: (file, a pattern
    #: that finds the entry, the line to put back, a pattern the line goes before; appended when none matches).
    #: Measured on one run: a work order rewrote a C# test project without its JUnit logger package, the pack's unit
    #: command asks for that logger, and no unit test ran again - fix after fix (`contract.enforce`).
    kept_lines: tuple[tuple[str, str, str, str], ...] = ()
    #: Entries a manifest the builders own may come to hold in a form the pack's own build cannot compile, each mended
    #: in place and the rest of the manifest left as written: (file, a pattern that finds the broken part - matched
    #: across lines, `head` naming what is kept -, what was wrong and what was done, said in the repair). Measured on
    #: three C# runs (LF.1815): the drafted test project gave its test SDK an `<IncludeAssets>` list without `compile`,
    #: the build failed inside the SDK's own generated file, and every fixer misread it - one added MSTest, one a test
    #: platform package, one removed the test packages - for three to eleven fix stages (`contract.enforce`).
    mended_entries: tuple[tuple[str, str, str], ...] = ()
    #: Packages of the scaffold's manifests the pack's own setup uses though none of its files or commands names them -
    #: a test runner's plugin read from its configuration (`timeout = 90` is `pytest-timeout`'s), a library the
    #: framework finds by itself, a checker the harness runs: one a stage drops is put back (`scaffold_pins.needed`,
    #: LF.1877). Measured over the stored transcripts: drafts dropped `pytest-timeout` 16 times, `phpstan` 9, `slim/psr7`
    #: 5, and the axum test helpers 12.
    setup_packages: tuple[str, ...] = ()
    #: Dependency releases known to break a package this stack declares (`app.stacks.held_back.HeldBack`): each is
    #: held back in the requirements file that declares the package that brings it, at the scaffold and before every
    #: install, with its reason and removal condition written beside it (LF.2076). The entries of every pack apply to
    #: every project, so one named once covers each pack and proven setup that declares the package.
    held_back: tuple[Any, ...] = ()
    #: Commands run with the network once the tests exist, when tests themselves run without it (each command in a
    #: container of its own), whose failure is ignored: they fetch what a toolchain downloads only the first time a
    #: test runs, into the run's own caches. Measured on one run: Maven's test runner fetches its JUnit provider at
    #: the first test, not at the install, and the scaffold's smoke test failed offline twice, ending the run.
    warm_up: tuple[tuple[str, ...], ...] = ()
    #: (where the code lives, where its tests live) for a toolchain that compiles only the tests under a root of their
    #: own: a unit test's path mirrors its code's path below these. Measured on one Java run: the testing work order
    #: put every test straight in `src/test/`, Maven compiles only `src/test/java/`, and no unit test ever ran.
    unit_mirrors: tuple[str, str] | tuple[()] = ()
    #: Whether this toolchain fetches from its registry while it builds and tests, not only at its install: every
    #: command of a product on this pack is then given the network when each command has a container of its own
    #: (`sandbox._a_network_for`), as it has in every other mode. Measured on one Java run: a fixer changed the
    #: Spring Boot version, the reinstall stopped at a compile error before Maven reached its test plugin, and every
    #: later offline build and test failed on "Unknown host" - the start too, so no acceptance test reached the product.
    fetches_while_building: bool = False
    #: A small working product on this pack, by path relative to the project, with `{{package}}` filled as the
    #: scaffold's files are: in the framework version the pack pins, how shared state reaches a handler, one JSON body
    #: read and checked, a 404 and a 400, data kept in a file under `DATA_DIR`, and a unit test calling the service in
    #: memory. Shown to the stages that write and fix code as reference, never written into the product
    #: (`contract.reference_code`); `scripts/loop/verify_packs.py` compiles it and runs its test. Deep review
    #: 2026-11-18, item E4: the traps on a new stack were version skew - the model remembered an older API than the
    #: pinned one (`Router<AppState>`, `axum::test`, Slim's `getErrorMiddleware`, `Results.StatusCode(int, obj)`) -
    #: and a scaffold showing only a health route left the first thing the model had to invent to be the trap.
    golden_example: Mapping[str, str] = field(default_factory=dict)
    #: The frameworks and libraries whose release this pack pins, each with the pins kept in step with it: a release
    #: line the brief states wins over the pack's own pin (`app.stacks.stated_releases`, LF.1311).
    release_families: tuple[ReleaseFamily, ...] = ()
    #: The version written for each package of `release_families` when it is not the pack's own pin, by package: set
    #: only on a pack the brief's release was applied to, and recorded in the contract (`contract.write`), so every
    #: later reading of the scaffold's files renders what was written.
    releases: Mapping[str, str] = field(default_factory=dict)


    @property
    def probe_runner(self) -> str:
        """The runner the release's interface-contract checks go through ("playwright"), or "" for none.

        Declared by what the pack ships rather than named in the checks' own
        module, so a new kind of pack declares its runner here and the checks
        stay free of any one tool (Initiative AO.10, AU).
        """
        if "playwright.config.js" in self.files:
            return "playwright"
        # A suite run by pytest whose kept conftest starts the service and gives its address (the Python service
        # packs): measured, these were the only HTTP services whose contract was never probed.
        if "base_url" in str(self.files.get("acceptance/conftest.py") or ""):
            return "pytest"
        return ""

    @property
    def coverage(self) -> tuple[str, ...]:
        """What the harness checks for a product on this pack, from the pack's own data (Initiative AW).

        Derived, not written by hand: a pack that gains a runner, an entrypoint
        or a page report says so here without anyone remembering to.
        """
        found = [
            f"unit tests: `{self.unit_pattern}` in `{self.unit_dir}/`, run by the pack's command",
            f"acceptance tests: `{self.acceptance_pattern}` in `{self.acceptance_dir}/`, locked before building",
        ]
        if self.runtime_report:
            found.append("errors the page reports while it loads")
        if self.kind in {"browser_app", "fullstack"} and self.evidence_dir:
            found.append("the page in a browser, with screenshots kept as evidence")
        stubs = [e for e in (self.entrypoint, *self.entrypoints) if e]
        if stubs:
            found.append("that the served code is the run's own, not the scaffold's stub (" + ", ".join(f"`{e}`" for e in stubs) + ")")
        if self.language in {"javascript", "typescript", "python"}:
            found.append("imports against the packages the manifests declare")
        if self.probe_runner:
            found.append(f"the architect's interface contract, probed through {self.probe_runner}")
        return tuple(found)

    def render(self, project: str, title: str, package: str | None = None) -> dict[str, str]:
        """The scaffold's files with this project's names filled in."""
        return _filled(self.files, project, title, package)

    def render_release_files(self, project: str, title: str, package: str | None = None) -> dict[str, str]:
        """The release's files with this project's names filled in."""
        return _filled(self.release_files, project, title, package)

    def rendered_smoke_files(self, project: str, title: str, package: str | None = None) -> dict[str, str]:
        """The smoke tests with this project's names filled in."""
        return _filled(self.smoke_files, project, title, package)

    def filled_files(
        self, files: Mapping[str, str], project: str, title: str = "", package: str | None = None,
    ) -> dict[str, str]:
        """`files` (the golden example, say) with this project's names filled in, paths and contents."""
        return _filled(files, project, title, package)

    def filled(self, text: str, project: str, title: str = "", package: str | None = None) -> str:
        """`text` (a guide, say) with this project's names filled in."""
        return _filled({"": text}, project, title, package)[""]

    def commands(self, project: str, package: str | None = None) -> dict[str, Any]:
        """The commands as stored in the workspace, with the package name filled in."""
        package = package or python_package_name(project)

        def fill(argv: tuple[str, ...]) -> list[str]:
            return [part.replace("{{package}}", package) for part in argv]

        return {
            "install": [fill(argv) for argv in self.install],
            "unit_test": fill(self.unit_test),
            "acceptance_test": fill(self.acceptance_test),
            **({"warm_up": [fill(argv) for argv in self.warm_up]} if self.warm_up else {}),
        }


def a_title_safe_in_any_file(title: str) -> str:
    """The project's display name with nothing that ends a string literal, opens markup or starts a substitution.

    A pack pastes the title into source strings, markup and comments alike; a title holding a quote once left the
    scaffold's own application file unable to compile, so the run ended before anything was built. Its words stay.
    """
    kept = re.sub(r"[\"'`\\<>&{}$\r\n\t]", " ", title or "")
    return re.sub(r"\s+", " ", kept).strip()


def _filled(
    files: Mapping[str, str], project: str, title: str, package: str | None = None
) -> dict[str, str]:
    values = {"project": project, "title": a_title_safe_in_any_file(title) or project,
              "package": package or python_package_name(project)}

    def fill(text: str) -> str:
        return re.sub(r"\{\{(\w+)\}\}", lambda m: values.get(m.group(1), m.group(0)), text)

    return {fill(path): fill(content) for path, content in files.items()}


#: A framework field that says "nothing in particular".
NO_FRAMEWORK = frozenset({
    "", "none", "n/a", "na", "no framework", "vanilla", "plain", "native",
    "standard library", "stdlib", "built-in", "builtin",
})


def python_package_name(project: str) -> str:
    """A valid Python package name for a project directory name."""
    name = re.sub(r"[^0-9a-zA-Z]+", "_", project).strip("_").lower() or "app"
    if name[0].isdigit():
        name = f"app_{name}"
    return name


#: Folders at a project's top that are never a library's importable package.
_NOT_A_PACKAGE = frozenset({"tests", "test", "acceptance", "docs", "venv", "node_modules", "build", "dist", "data",
                            "test-results", "scripts", "examples"})


def package_on_disk(root: Any, project: str, named: str = "") -> str:
    """The Python package a library project actually holds, for `named` when that is what it holds.

    The record a scaffold keeps names the package from the project's directory; a setup that wrote the package the
    brief names (`import textkit` in a project directory `text-toolkit-library`) holds another one, and every check that
    imported the recorded name reported a working library as broken. So: `named` when its folder is there, else the
    one importable package folder the project has (at its top or under `src/`), else `named`. Never raises.
    """
    try:
        from pathlib import Path

        base = Path(root) / project if project else Path(root)
        places = [base, base / "src"]
        if named and any((place / named / "__init__.py").is_file() for place in places):
            return named
        found = sorted({child.name for place in places if place.is_dir() for child in place.iterdir()
                        if child.is_dir() and (child / "__init__.py").is_file() and child.name.isidentifier()
                        and not child.name.startswith((".", "_")) and child.name not in _NOT_A_PACKAGE})
        return found[0] if len(found) == 1 else named
    except Exception:  # noqa: BLE001 - the recorded name, as before
        return named


#: How a brief names the module a user runs or imports: `python -m wordstats`,
#: `import textkit`, "a package named `textkit`".
_A_STATED_MODULE = (
    re.compile(r"python3?\s+-m\s+([A-Za-z_][A-Za-z0-9_]*)"),
    re.compile(r"`import\s+([A-Za-z_][A-Za-z0-9_]*)`"),
    re.compile(r"(?:package|module)\s+(?:named|called)\s+`?([A-Za-z_][A-Za-z0-9_]*)`?", re.I),
    # "one small library called `name` that our programs can import": a library is named by what is imported, but
    # only in code quotes - "a library called for by ..." names nothing.
    re.compile(r"\blibrary\s+(?:named|called)\s+`([A-Za-z_][A-Za-z0-9_]*)`", re.I),
)


def stated_module(text: str) -> str | None:
    """The importable name the brief gives the product, when it gives one.

    A brief that says users run `python -m wordstats` has fixed the package's
    name, whatever the project directory is called; a scaffold named after the
    directory would ship a product its own brief cannot run.
    """
    for pattern in _A_STATED_MODULE:
        match = pattern.search(text or "")
        if match and match.group(1).isidentifier():
            return match.group(1)
    return None


def the_python_package(project: str, brief: str) -> str:
    """The package a Python product is built as: the one its brief names, else one named after its directory.

    One rule for the setup and for what the design stages are told it will write. Measured on one run: the stages were
    told `text_toolkit_library/__init__.py` (from the directory) while the setup wrote `textkit/` (from the brief's
    `import textkit`); the design review called the plan contradictory and two rulings sided with the path never made.
    """
    return stated_module(brief) or python_package_name(project)


#: Languages whose importable package is a folder found from the folder its user runs in, so a package that is the
#: project folder itself imports from nowhere, each with the file that makes a folder its package. The others name
#: their package in a manifest at the project's top, where the project folder taking the package's name is how it is
#: meant to be (a Node library's `package.json` name).
_PACKAGE_IS_A_FOLDER_INSIDE_THE_PROJECT: dict[str, str] = {"python": "__init__.py"}

#: What a project folder named like the package it holds is called instead.
_APART_FROM_ITS_PACKAGE = "{project}-project"


def a_project_folder_apart_from_its_package(project: str, stack: Any, brief: str) -> str:
    """`project`, or another name for it when the package the brief names would have the project folder's own name.

    Measured on one library run: the product was named "textkit — Text Toolkit Library", its folder became `textkit`,
    the brief asked for `import textkit`, and the specification decided that "the project directory `textkit/` doubles
    as the package". The locked suite put the workspace root on `sys.path` and passed 25 of 25; from the project folder,
    where every runner, probe and user starts, `import textkit` found nothing, and the hidden test failed. A project
    folder that is not the package's name leaves one place for the package: a folder inside the project.
    """
    module = stated_module(brief)
    if not project or not module or project.lower() != module.lower():
        return project
    if not (_languages(stack) & set(_PACKAGE_IS_A_FOLDER_INSIDE_THE_PROJECT)):
        return project
    return _APART_FROM_ITS_PACKAGE.format(project=project)


def the_project_folder_as_its_package(project_root: Any, stack: Any) -> str:
    """The file that makes the project folder itself a package, in a language whose package is a folder inside the
    project; "" when there is none. Never raises.

    Measured on one library run: the package's files sat at the project's top, mapped as the package by the manifest
    (`package-dir` "."), so only the project's own editable install imported it; every hidden test copied the tree,
    found no package folder in it, and failed at import, while the run's own suites passed.
    """
    try:
        from pathlib import Path

        for language in sorted(_languages(stack) & set(_PACKAGE_IS_A_FOLDER_INSIDE_THE_PROJECT)):
            marker = _PACKAGE_IS_A_FOLDER_INSIDE_THE_PROJECT[language]
            if (Path(project_root) / marker).is_file():
                return marker
    except Exception:  # noqa: BLE001 - nothing is found, as before
        return ""
    return ""


#: How a stack's language field names each language a pack can be in.
_LANGUAGE_NAMES = {
    "typescript": re.compile(r"typescript|(?<![a-z])ts(?![a-z])"),
    "javascript": re.compile(r"javascript|(?<![a-z])(?:js|node(?:\.js)?|html|css)(?![a-z])"),
    "python": re.compile(r"python"),
    "go": re.compile(r"(?<![a-z])(?:go|golang)(?![a-z])"),
    "java": re.compile(r"(?<![a-z])java(?![a-z])"),
    "kotlin": re.compile(r"kotlin"),
    "csharp": re.compile(r"c#|c sharp|csharp|\.net|dotnet"),
    "rust": re.compile(r"(?<![a-z])rust(?![a-z])"),
    "ruby": re.compile(r"(?<![a-z])ruby(?![a-z])"),
    "php": re.compile(r"(?<![a-z])php(?![a-z])"),
}

#: The languages a framework is written in, for a stack whose language field
#: names only one side of it: "Python", with React chosen for the interface.
_WRITTEN_IN = {
    ("react", "preact", "vue", "svelte", "solid", "lit", "express", "fastify", "koa", "hapi",
     "next", "nextjs", "nuxt", "sveltekit", "remix"): ("javascript", "typescript"),
    ("angular", "nest", "nestjs"): ("typescript",),
    ("fastapi", "flask", "django", "starlette"): ("python",),
    ("gin", "fiber", "chi"): ("go",),
    ("spring",): ("java", "kotlin"),
    ("ktor",): ("kotlin",),
    ("aspnet", "asp.net"): ("csharp",),
    ("actix", "axum", "rocket"): ("rust",),
    ("rails", "sinatra"): ("ruby",),
    ("laravel", "symfony", "slim"): ("php",),
}


def _languages(stack: Any) -> set[str]:
    """Every language the stack is written in: named in its language field, or by its frameworks.

    A full-stack product is written in two. Read as one - the first named,
    TypeScript before Python - a Python service with a React page matched no
    pack whose language was the service's.
    """
    text = str(getattr(stack, "language", "") or "").lower()
    found = {name for name, pattern in _LANGUAGE_NAMES.items() if pattern.search(text)}
    frameworks = _framework_text(stack)
    for words, languages in _WRITTEN_IN.items():
        if any(re.search(rf"(?<![a-z]){re.escape(word)}(?![a-z])", frameworks) for word in words):
            found.update(languages)
    return found


def _framework_text(stack: Any) -> str:
    parts = [
        str(getattr(stack, "framework", "") or ""),
        str(getattr(stack, "frontend_framework", "") or ""),
    ]
    return " ".join(parts).lower()


_BACKEND_FRAMEWORKS = re.compile(
    r"\b(?:express|fastify|koa|hapi|nest(?:js)?|adonis|fastapi|flask|django|starlette|tornado|"
    r"sinatra|rails|hanami|roda|grape|gin|echo|fiber|chi|beego|actix|axum|rocket|warp|"
    r"spring|quarkus|micronaut|javalin|dropwizard|vert\.?x|ktor|play|"
    r"laravel|symfony|slim|lumen|codeigniter|cakephp|yii|phoenix|aspnet|asp\.net)\b"
)
_FRONTEND_FRAMEWORKS = re.compile(
    r"\b(?:react|vue|svelte|angular|solid|preact|lit|vite|html|css|dom|browser|"
    r"vanilla js|vanilla javascript)\b"
)
#: Frameworks that are a page and its own service in one application.
_FULLSTACK_FRAMEWORKS = re.compile(r"\b(?:next(?:\.?js)?|nuxt(?:\.?js)?|svelte ?kit|remix)\b")
#: The component framework each of those builds its page with.
_BUILT_ON = {"next": "react", "nextjs": "react", "remix": "react", "nuxt": "vue", "sveltekit": "svelte", "svelte kit": "svelte"}

_CLI_FRAMEWORKS = re.compile(r"\b(?:click|typer|argparse|commander|yargs|oclif|cobra|clap)\b")

_SAYS_BROWSER = re.compile(
    r"\b(?:web ?page|web ?app(?:lication)?|website|single[- ]page|browser|front[- ]?end|"
    r"responsive|mobile and desktop|html)\b",
    re.I,
)
#: `REST` in capitals only: "lower-cases the rest" in a library's brief read as a service (LF.2150).
_SAYS_API = re.compile(
    r"\b(?:(?-i:REST)\b|restful\b|api\b|endpoints?\b|http service|web service|json over http|"
    r"micro-?service|backend service)",
    re.I,
)
_SAYS_CLI = re.compile(
    r"\b(?:command[- ]line|cli\b|terminal command|run from (?:a|the) terminal|shell command)",
    re.I,
)
_SAYS_LIBRARY = re.compile(
    r"\b(?:library|sdk\b|importable|package (?:that|which) (?:exposes|provides)|"
    r"public (?:api|functions?) (?:that|for))",
    re.I,
)


#: A kind field that opens with a kind and goes on to explain it: `library (code other programs import: ...)`.
_A_STATED_KIND = re.compile(r"^\W*(browser[ _-]?app|http[ _-]?api|full[ _-]?stack|cli|library)\b", re.I)


def _the_kind_stated(value: Any) -> str:
    """The kind a stack's `product_kind` field names, by its opening words; "" when it names none.

    Measured on one library run: the selector wrote "library (code other programs import: ...; no CLI, no HTTP
    service ...)", the whole field was compared with the kinds and matched none, the brief's words were read instead
    and called it a service, and a service's proven setup was replayed into the library (LF.2150).
    """
    found = _A_STATED_KIND.match(str(value or "").strip())
    if not found:
        return ""
    kind = re.sub(r"[ _-]", "", found.group(1).lower())
    return {"browserapp": "browser_app", "httpapi": "http_api", "fullstack": "fullstack"}.get(kind, kind)


def product_kind(stack: Any, text: str = "") -> str:
    """Which kind of product this is: one of `KINDS`, or "" when nothing says.

    The stack's own field wins when it names a kind. Otherwise the frameworks
    the stack chose decide - a backend framework is a service, a frontend one a
    page, both a full-stack product - and the brief's words decide only when the
    stack named neither.
    """
    stated = _the_kind_stated(getattr(stack, "product_kind", ""))
    if stated:
        return stated
    frameworks = _framework_text(stack)
    if _FULLSTACK_FRAMEWORKS.search(frameworks):
        return "fullstack"
    frontend = str(getattr(stack, "frontend_framework", "") or "").strip().lower()
    has_frontend = bool(_FRONTEND_FRAMEWORKS.search(frameworks)) or (
        frontend not in NO_FRAMEWORK and bool(frontend)
    )
    has_backend = bool(_BACKEND_FRAMEWORKS.search(frameworks))
    if has_backend and (has_frontend or _SAYS_BROWSER.search(text)):
        return "fullstack"
    if has_backend:
        return "http_api"
    if _CLI_FRAMEWORKS.search(frameworks):
        return "cli"
    if has_frontend:
        return "browser_app"
    says = {
        "browser_app": bool(_SAYS_BROWSER.search(text)),
        "http_api": bool(_SAYS_API.search(text)),
        "cli": bool(_SAYS_CLI.search(text)),
        "library": bool(_SAYS_LIBRARY.search(text)),
    }
    if says["browser_app"] and says["http_api"]:
        return "fullstack"
    for kind in ("browser_app", "http_api", "cli", "library"):
        if says[kind]:
            return kind
    return ""


#: Words in a framework field that name no framework: languages, runtimes,
#: versions and filler. `net` is the first half of Go's `net/http` once the field is split on its slash: measured on
#: one run, "net/http (stdlib)" read `net` as a framework no pack implements, the Go pack was not chosen, and the run
#: was set up by hand and spent an hour on a suite that could not start the product.
_NOT_A_FRAMEWORK = re.compile(
    r"(?:javascript|typescript|js|ts|node|node\.?js|nodejs|ecmascript|es\d*\+?|esm|commonjs|"
    r"html5?|css3?|python3?|cpython|go|golang|java|jdk|jvm|kotlin|c#|csharp|\.net|dotnet|rust|"
    r"ruby|php|v?\d+(?:\.\d+)*(?:\+|\.x)?|lts|latest|"
    r"none|n/a|na|no|vanilla|plain|native|pure|standard|library|stdlib|std|built-in|builtin|core|"
    r"runtime|only|framework|frameworks|with|and|on|the|its|own|of|for|a|an|third-party|external|dependency|dependencies|"
    r"http|https|net|net/http|server|web|api|rest|module|modules|package|packages|"
    r"[-+/.#]+)"
)


#: One name of a standard-library part, in any language's spelling: `datetime`, `net/http`, `java.util`, `std::fs`,
#: `node:fs`.
_A_LIBRARY_PART = r"(?:[a-z]+:)?[a-z_][a-z0-9_]*(?:(?:[./]|::)[a-z0-9_]+)*"

#: A list the field itself introduces as the standard library's parts: "standard library only: datetime, re",
#: "stdlib (os, sys)", "built-in modules: node:fs". Only single names count as the list, and the list must end the
#: field or its bracket: an item of several words ("served by Express") ends the match, so nothing is dropped.
_THE_STANDARD_LIBRARY_S_PARTS = re.compile(
    r"(standard\s+library|stdlib|built-?in\s+(?:modules?|packages?|library)|core\s+(?:modules?|packages?|library))"
    r"(?:\s+(?:only|modules?|packages?))*\s*[:(]\s*"
    rf"{_A_LIBRARY_PART}(?:\s*(?:,|\band\b|&)\s*{_A_LIBRARY_PART})*"
    r"(?=\s*(?:[);]|$))"
)


def _without_the_standard_library_s_parts(text: str) -> str:
    """The framework text with the parts of a declared standard library left out.

    A field that chose no framework and explains itself - "None (pure Python standard library only: datetime, re)" -
    names standard-library modules, not frameworks; read as frameworks they fitted no pack, and the run took the
    slow custom setup instead of the language's no-framework pack. Only a list the field itself calls the standard
    library is dropped; a framework named anywhere else ("None (served by Express)", "None beyond Hono 4") still
    counts.
    """
    # The phrase itself stays as written: it is filler to the word check below, and a pack that lists it keeps
    # matching exactly as it did.
    return _THE_STANDARD_LIBRARY_S_PARTS.sub(lambda found: f" {found.group(1)} ", text)


#: A word or phrase that chooses no framework, where it opens a framework field: "None - ...", "n/a", "no framework",
#: "standard library ...", "built-in ...", "vanilla ...". Followed by a separator or the end: "Nonesuch" is a name.
_CHOOSES_NO_FRAMEWORK = re.compile(
    r"(?<![a-z0-9])(?:none|n/a|not applicable|no(?:\s+[a-z-]+)?\s+frameworks?|standard[- ]library|std[- ]?lib|"
    r"built-?in|vanilla|plain|pure|native)(?![a-z0-9])"
)


def _no_framework_opening(text: str) -> int | None:
    """Where the explanation starts in a framework field (lower case) that opens by choosing no framework; else None.

    It opens so when only language, runtime or version words come before a no-framework word (`_CHOOSES_NO_FRAMEWORK`):
    "None - ...", "Python 3 standard library http.server ...", "Node.js built-in node:http ...".
    """
    opening = _CHOOSES_NO_FRAMEWORK.search(text)
    if opening is None or not all(_NOT_A_FRAMEWORK.fullmatch(word)
                                  for word in re.findall(r"[a-z0-9#+]+", text[:opening.start()])):
        return None
    return opening.end()


@functools.lru_cache(maxsize=1)
def _known_framework_names() -> tuple[str, ...]:
    """Every framework a pack is built on, by each name the pack knows it by: not a language, a runtime or filler.

    A pack that is itself built on no framework (the language's library, command-line or plain-page pack) fits any
    stack that chose none, so the tools it lists ("argparse", "click", "flag") are never read as a choice.
    """
    from app.stacks.packs import ALL_PACKS

    names = {
        name.lower() for pack in ALL_PACKS
        if _no_framework_opening(str((pack.stack or {}).get("framework", "") or "").lower()) is None
        for name in (*pack.frameworks, *pack.frontend_frameworks)
        if name.strip() and name.lower() not in NO_FRAMEWORK
        and not all(_NOT_A_FRAMEWORK.fullmatch(word) for word in re.findall(r"[a-z0-9#+]+", name.lower()))
    }
    return tuple(sorted(names))


@functools.lru_cache(maxsize=1)
def _every_pack_alias() -> frozenset[str]:
    """Every name any pack lists for what it is built with, a no-framework pack's tools ("click", "argparse") included."""
    from app.stacks.packs import ALL_PACKS

    return frozenset(name.lower() for pack in ALL_PACKS for name in (*pack.frameworks, *pack.frontend_frameworks))


#: A name the explanation says the product is built with: a connector, then a capitalised or package-like name
#: ("None beyond Falcon", "None, plus falcon-api", "None besides Falcon 3").
_CHOSEN_AFTER = re.compile(
    r"(?<![A-Za-z])(?i:beyond|besides|other\s+than|apart\s+from|except(?:\s+for)?|plus|with|using|on)\s+(?:(?i:the)\s+)?"
    r"([A-Z][\w.+#-]*(?:\s+v?\d[\w.]*)?|[a-z0-9_]*[-_./@:][\w.@/:-]*[a-z0-9]|[a-z]+\d[\w.]*)"
)
#: `_THE_STANDARD_LIBRARY_S_PARTS` in any case, for an explanation read as written.
_THE_STANDARD_LIBRARY_S_PARTS_ANY_CASE = re.compile(_THE_STANDARD_LIBRARY_S_PARTS.pattern, re.I)


def _what_the_field_chose(field: str) -> str:
    """The part of one framework field that names frameworks; "" when it chose none.

    A field that opens by choosing no framework (`_no_framework_opening`) chose none, and what follows is explanation:
    only a framework some pack is built on counts there (`_known_framework_names`), or a name the explanation says
    the product is built with (`_CHOSEN_AFTER`: "None beyond Falcon") that no pack lists, which fits no pack - not one
    the explanation rules out ("no Flask or Django"), lists as the standard library's parts, or a language, runtime or
    no-framework pack's tool ("on Node.js", "using Click"). Measured over a week: 37 of 300 small runs wrote "None -
    pure standard-library Python module (the brief mandates ...)" and the like, every word was read for a framework's
    name, "helpers", "mandates" and "router" fitted no pack, and those runs took the slow custom setup in families
    that have a pack (86% of their hidden tests against 99%). "None beyond Hono 4" still chose Hono, and a framework
    no pack knows still gets the custom setup on it. Any other field is read whole, as before.
    """
    start = _no_framework_opening(field.lower())
    if start is None:
        return field.lower()
    explanation = _RULED_OUT.sub(" ", _THE_STANDARD_LIBRARY_S_PARTS_ANY_CASE.sub(
        lambda found: f" {found.group(1)} ", field[start:]))
    lowered = explanation.lower()
    named = [name for name in _known_framework_names()
             if re.search(rf"(?<![a-z0-9-]){re.escape(name)}(?![a-z0-9-])", lowered)]
    for found in _CHOSEN_AFTER.finditer(explanation):
        name = found.group(1).lower().rstrip(".")
        words = re.findall(r"[a-z0-9#+]+", name)
        if all(_NOT_A_FRAMEWORK.fullmatch(word) for word in words):
            continue
        if any(re.search(rf"(?<![a-z0-9-]){re.escape(alias)}(?![a-z0-9-])", name) for alias in _every_pack_alias()):
            continue  # a framework pack's name is in `named`; a no-framework pack's tool chooses nothing
        named.append(name)
    return ", ".join(named)


def _framework_fits(pack: StackPack, stack: Any) -> bool:
    """Whether the frameworks the stack chose are ones this pack implements."""
    text = _without_the_standard_library_s_parts(" ".join(
        _what_the_field_chose(str(getattr(stack, field, "") or "")) for field in ("framework", "frontend_framework")
    ))
    named = [
        part.strip()
        for part in re.split(r"[,;/+]| and | with ", text)
        if part.strip() and part.strip() not in NO_FRAMEWORK
    ]
    if not named:
        return True
    # A scoped package names its framework by its scope: "@hono/node-server"
    # is Hono's, and the "node" in it is not the pack's "node".
    text = re.sub(r"@([a-z0-9._-]+)/[a-z0-9._-]+", r"\1", text)
    words = set(re.findall(r"[a-z0-9.#+-]+", text))
    # Only a name of the pack's own counts as the stack choosing it. A
    # runtime or language the pack lists ("node", "http", "go") is shared by
    # every framework on it: measured on one run, "Hono 4 served by
    # @hono/node-server" fitted the Express pack because "node" was found
    # inside it, and the run was set up on Express against a brief that
    # required Hono.
    if any(
        re.search(rf"(?<![a-z0-9-]){re.escape(name)}(?![a-z0-9-])", text)
        for name in pack.frameworks
        if not _NOT_A_FRAMEWORK.fullmatch(name)
    ):
        return True
    # The stack chose the language and nothing on top only when every word
    # left is a language, a runtime or filler ("javascript", "html5",
    # "node.js built-in http module"). A word that is none of those names a
    # framework - one this harness may never have heard of: Hono read as "no
    # framework" and was given the Nest pack, because only frameworks on a
    # list were recognised as frameworks.
    return all(_NOT_A_FRAMEWORK.fullmatch(word) for word in words)


def choose_pack(stack: Any, text: str = "", rationale: str = "") -> StackPack | None:
    """The pack for this stack and brief (see `_pack_that_fits`), or its measured arm when that arm is switched on."""
    pack = _pack_that_fits(stack, text, rationale)
    if pack is not None and pack.name == "node-hono-api":
        from app.stacks.packs.node_hono_native_api import enabled

        # A measured arm (owner 2026-10-25): Hono run by Node itself, with node:test, for weaker models.
        if enabled():
            return pack_named("node-hono-native-api") or pack
    return pack


def _pack_that_fits(stack: Any, text: str = "", rationale: str = "") -> StackPack | None:
    """The pack for this stack and brief, or None when no pack fits.

    A pack fits when it is for this kind of product, in the stack's language,
    and implements the framework the stack chose (or the stack chose none).

    `rationale` is the stack selector's own reasoning. Where the stack's
    fields fit no pack and the rationale names exactly one offered pack by its
    title - of this kind and language, implementing what the stack did name -
    that pack is the one chosen: the field left out was an omission, not a
    choice. Measured on one run: the rationale chose "Browser app in React
    with its own HTTP service in FastAPI" and the frontend field read "not
    stated", so no pack fitted and the agents set the project up themselves.
    """
    from app.stacks.packs import ALL_PACKS

    kind = product_kind(stack, text)
    if not kind:
        return None
    languages = _languages(stack)
    for pack in ALL_PACKS:
        if pack.kind != kind:
            continue
        if pack.language not in languages:
            continue
        if _framework_fits(pack, stack) and _frontend_fits(pack, stack):
            return pack
    named = [
        pack for pack in ALL_PACKS
        if rationale and pack.title.lower() in rationale.lower()
        and pack.kind == kind
        and pack.language in languages
        and _framework_fits(pack, stack)
        and (not pack.frontend_frameworks or _frontend_fits(pack, stack) or not _names_a_frontend(stack))
    ]
    if len(named) == 1:
        return named[0]
    # A page left unstated that nothing anywhere builds with a component framework is plain HTML and JavaScript:
    # the selector writes it as an empty field. Measured on one run: "no stack pack fits" for exactly that stack.
    said = f"{rationale} {text}"
    if not named and not _states_its_page(stack) and _a_plain_page_in(said) and not _a_framework_in(said):
        plain = [
            pack for pack in ALL_PACKS
            if pack.kind == kind and pack.language in languages and _framework_fits(pack, stack)
            and "HTML and JavaScript" in str((pack.stack or {}).get("frontend_framework", ""))
        ]
        if len(plain) == 1:
            return plain[0]
    return None


def _a_plain_page_in(words: str) -> bool:
    """Whether some writing says the page is plain HTML and JavaScript."""
    return bool(re.search(r"\bhtml\b[^.\n]{0,40}\b(?:javascript|js)\b|\b(?:vanilla|plain)\s+(?:javascript|js|html)\b", words, re.I))


#: A phrase ruling something out, to the end of its clause: "No React, Vue, Svelte, Angular, or Vite is needed".
_RULED_OUT = re.compile(r"\b(?:no|not|without|never|nor|neither|instead of|rather than)\b[^.;:\n]*", re.I)


def _a_framework_in(words: str) -> bool:
    """Whether some writing names a component framework a page could be built with, other than to rule it out.

    Measured on one run: a rationale saying "No React, Vue, Svelte, Angular, or Vite is needed" for a plain page was
    read as naming five frameworks, no pack fitted, and the agents set the stack up by hand.
    """
    words = _RULED_OUT.sub(" ", words)
    words = re.sub(rf"(?<![a-z])({'|'.join(_COMPONENT_FRAMEWORKS)})\.?js(?![a-z])", r"\1", words.lower())
    return any(re.search(rf"(?<![a-z]){word}(?![a-z])", words) for word in _COMPONENT_FRAMEWORKS)


def _names_a_frontend(stack: Any) -> bool:
    """Whether the stack names any component framework at all."""
    frontend = re.sub(r"\.?js\b", "", _framework_text(stack))
    return any(re.search(rf"(?<![a-z]){word}(?![a-z])", frontend) for word in _COMPONENT_FRAMEWORKS) or any(
        re.search(rf"(?<![a-z]){re.escape(framework)}(?![a-z])", frontend) for framework in _BUILT_ON
    )


#: Component frameworks an interface is built with. A stack names at most one.
_COMPONENT_FRAMEWORKS = ("react", "preact", "vue", "svelte", "angular", "solid", "lit")


def _frontend_fits(pack: StackPack, stack: Any) -> bool:
    """Whether the pack's interface is built with the component framework the stack chose.

    Only for a pack with a browser interface. A stack that names a component
    framework fits only a pack built with that one; a stack that names none
    fits only a pack in plain HTML, CSS and JavaScript.
    """
    if pack.kind not in {"browser_app", "fullstack"}:
        return True
    frontend = " ".join([
        str(getattr(stack, "frontend_framework", "") or ""),
        str(getattr(stack, "framework", "") or ""),
    ]).lower()
    # "React.js", "Vue.js", "AngularJS" name the framework too.
    frontend = re.sub(rf"(?<![a-z])({'|'.join(_COMPONENT_FRAMEWORKS)})\.?js(?![a-z])", r"\1", frontend)
    named = {word for word in _COMPONENT_FRAMEWORKS if re.search(rf"(?<![a-z]){word}(?![a-z])", frontend)}
    named.update(
        built_on for framework, built_on in _BUILT_ON.items()
        if re.search(rf"(?<![a-z]){re.escape(framework)}(?![a-z])", frontend.replace(".js", ""))
    )
    if not pack.frontend_frameworks:
        # A full-stack pack in plain HTML and JavaScript fits a stack that says what its page is built with and names
        # no framework; one that leaves its page unstated is not taken for plain (its rationale may name the pack).
        if "HTML and JavaScript" in str((pack.stack or {}).get("frontend_framework", "")) and not _states_its_page(stack):
            return False
        return not named
    return bool(named) and any(word in pack.frontend_frameworks for word in named)


_UNSTATED = re.compile(r"^\s*(?:|not stated|unstated|none|n/?a|unknown|tbd|-)\s*$", re.I)


def _states_its_page(stack: Any) -> bool:
    """Whether the stack says what its page is built with (plain HTML and JavaScript counts)."""
    return not _UNSTATED.match(str(getattr(stack, "frontend_framework", "") or ""))


#: What a run on a stack can promise, by whether a pack fits it. Stated in the
#: run's stack decision so the handoff is read for what it is: a pack's
#: scaffold, commands and release files are known and tested; a stack no pack
#: fits is set up and tested by the agents' own commands, with nothing packaged.
PACK_SUPPORTED = "pack-supported"
CUSTOM_STACK = "custom stack"


def support_tier(pack: StackPack | None) -> str:
    """The support tier, with what it means, for a run on `pack` (None: no pack fits)."""
    if pack is not None and pack.name == "proven-setup":
        return (
            "Support tier: proven setup - no pack fits, so a setup stage set the project up and the harness proved "
            "its install and both smoke tests through the commands it declared; the harness's checks run on those "
            "commands as on a pack's, and the release carries no packaged CI or container files."
        )
    if pack is not None:
        return (
            f"Support tier: {PACK_SUPPORTED} - the {pack.name} pack's scaffold, install and "
            "test commands, and release files (CI pipeline, and a container definition for "
            "a service). What the harness checks on it: " + "; ".join(pack.coverage) + "."
        )
    return (
        f"Support tier: {CUSTOM_STACK} - no pack fits, so a setup stage creates the project "
        "with the framework's own generator and declares its test commands; the harness "
        "proves them with a smoke test of each before building starts (or, if they cannot "
        "be proven, leaves the setup to the agents), and the release carries no packaged CI "
        "or container files."
    )


def pack_named(name: str | None) -> StackPack | None:
    from app.stacks.packs import ALL_PACKS

    for pack in ALL_PACKS:
        if pack.name == name:
            return pack
    return None


def supported_stacks_note() -> str:
    """The stacks a pack exists for, for the stack selector to prefer."""
    from app.stacks.packs import ALL_PACKS

    lines = [
        f"- {pack.title}: language {pack.stack.get('language')}, framework "
        f"{pack.stack.get('framework')}"
        + (f", frontend {pack.stack['frontend_framework']}" if pack.stack.get("frontend_framework") else "")
        + f", testing {pack.stack.get('testing_framework')}"
        for pack in ALL_PACKS
    ]
    return (
        "--- Stacks this environment scaffolds, with tests that already run ---\n"
        "Choose one of these unless the brief requires something else; a stack not on "
        "this list is still built, but its project setup and test runners are left to "
        "the agents, which is slower and less reliable:\n"
        + "\n".join(lines)
        + "\nSet `product_kind` to one of: "
        + ", ".join(f"{kind} ({KIND_MEANINGS[kind]})" for kind in KINDS)
        + ".\n\n"
    )


def aligned_stack(stack: Any, pack: StackPack) -> Any:
    """The stack with the fields the pack decides set to the pack's values.

    The pack is what will be built and tested, so the stack document must say
    the same thing - otherwise reviews read one stack and the workspace holds
    another. Language and database stay the stack's: a pack does not choose
    the database.
    """
    updates = {
        key: value
        for key, value in pack.stack.items()
        if key in {"framework", "frontend_framework", "testing_framework"} and hasattr(stack, key)
    }
    if hasattr(stack, "product_kind"):
        updates["product_kind"] = pack.kind
    try:
        return stack.model_copy(update=updates)
    except AttributeError:
        return stack
