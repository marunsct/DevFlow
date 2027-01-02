"""One row per language: what each mechanism of the harness needs to know about it.

A deep review (2026-11-18) found about twenty mechanisms that each covered only
some languages - the test totals read from a runner's output, the image a
command runs in, the version a runtime is pinned to, the registry docs are read
from - and at least twelve lists of "folders that are not the product's code",
each a little different. Each gap was found one run at a time, when a product
in a language nobody had listed went wrong.

So each language says here, once, what every mechanism needs: its source
suffixes, its manifests and lock files, the folders its package manager fills
and its build writes, its test file names, and which of the harness's checks,
runners, runtimes, registries and images cover it. A field a language has no
answer for is a `Gap` with the reason - never left out - so a missing answer is
visible in one place, and the completeness test holds every pack's language to
a full row.

Language-specific content belongs in a pack, `app.plugins.seed` or a table like
this one; the mechanisms read it from here.
"""

from __future__ import annotations

import fnmatch
import os
from pathlib import Path
import re
from dataclasses import dataclass, replace
from typing import Iterable, Mapping


@dataclass(frozen=True)
class Gap:
    """A field a language has no answer for yet, and why."""

    reason: str


@dataclass(frozen=True)
class TreeReading:
    """How the code graph reads a file of this language from its syntax tree (KG.2, `app.analysis.parsed_definitions`).

    Each pattern is a tree-sitter query over the bundled grammar. A definition pattern captures the definition with the
    kind it is (`@function`, `@class`, `@method`, ...) and its name with `@name`, and may capture `@owner`, the type a
    method belongs to when the method is written outside it. An import pattern captures the text its resolver reads
    with a name starting `@import` (`@import.relative`, `@import.module`, ...); a namespace pattern captures the
    package or namespace the file declares with `@namespace`. Captures starting with `_` only constrain a match.
    """

    #: The grammar of `tree_sitter_language_pack` each suffix is read with.
    grammars: Mapping[str, str]
    #: Patterns of what the file defines, most specific first: a node two patterns match takes the first one's kind.
    definitions: tuple[str, ...]
    #: Patterns of its import statements; () when `import_graph` names the family that follows its imports.
    imports: tuple[str, ...] = ()
    #: Patterns of the package or namespace it declares, which its resolver looks imports up by.
    namespaces: tuple[str, ...] = ()
    #: The resolver of `app.analysis.import_resolvers` that turns its imports into project files; "" when
    #: `import_graph` names the family that follows them.
    resolver: str = ""
    #: Patterns of the names a file uses (KG.3, `app.analysis.name_references`), a node two patterns capture taking
    #: the more specific capture (`none`, `self`, `other`, `member`, then a bare name): `@reference` a bare name, `@reference.self` a name after the object itself (`this`, `self`),
    #: `@reference.other` a name after another receiver, `@reference.member` a name after a receiver that may be
    #: either (a language with no word for the object itself), `@reference.none` a name that is never another
    #: definition (a variable's).
    references: tuple[str, ...] = ()
    #: Which files a file uses names of without importing them: "folder" (its package is its folder), "namespace"
    #: (the files declaring a package or namespace it declares), "required" (whatever the files it requires require,
    #: once loaded) or "" (only those it imports).
    sees: str = ""


@dataclass(frozen=True)
class KeyedLiteral:
    """How a keyed literal - a map, object, dictionary or associative array - is written, which an error response's
    body is read from (`app.analysis.product_quality`, LF.1592)."""

    #: The bracket it opens with, and the one it closes with.
    opens: str
    closes: str
    #: A pattern of one key as it follows the opening bracket or a comma, with a group `key`.
    key: str
    #: Whether a body is also passed as keyword arguments named by `=` (`HTTPException(detail="...")`); where it is
    #: not, `name = value` is an assignment (`$title = $body['title']`).
    keywords: bool = True


#: `{ key: value }`, `{"key": value}`, `{ key = value }`, `{ "key" => value }`.
BRACED = KeyedLiteral("{", "}", r"""["']?(?P<key>[A-Za-z_]\w*)["']?\s*[:=](?!=)""")


@dataclass(frozen=True)
class LanguageSupport:
    #: The name a pack's `language` uses.
    name: str
    #: Source files written in it.
    suffixes: tuple[str, ...]
    #: Its manifests and build files, as file-name globs: build configuration, not the product's behaviour.
    manifests: tuple[str, ...]
    #: Files its package manager writes to pin what it installed.
    lockfiles: tuple[str, ...]
    #: Folders a tool fills in any project in it, known by name alone: never the product's code.
    installed: tuple[str, ...]
    #: Folders a tool fills, known by a manifest beside them (file-name globs): `vendor` beside `composer.json`. The
    #: same name with no such manifest beside it is the project's own.
    installed_beside: Mapping[str, tuple[str, ...]]
    #: Folders its build writes, known by a manifest beside them: `target` beside `Cargo.toml`.
    build_output_beside: Mapping[str, tuple[str, ...]]
    #: Folders its build usually writes, skipped by name where the listings always skipped them (`dist`, `build`).
    build_output_by_name: tuple[str, ...]
    #: Patterns (regular expressions over a workspace-relative path) of a test file by its own convention.
    test_files: tuple[str, ...]
    #: What reports a name nothing defines before the tests run: a `compiler_check` checker's language, or the
    #: language service ("language_service" for TypeScript's, "pyright" for Python's).
    check: str | Gap
    #: The runners whose printed totals `sandbox` counts for it (`sandbox.RUNNERS_COUNTED`).
    test_totals: tuple[str, ...] | Gap
    #: The runtime `app.tools.runtimes` pins a project's version of (`runtimes.SUPPORTED`).
    runtime_version: str | Gap
    #: The registry `app.tools.docs` reads a package's README from.
    docs: str | Gap
    #: The toolchain whose sandbox image its commands run in when no pack names one, chosen by the command's
    #: executable: "node" for the Playwright image, else the folder under `deploy/sandbox-images/` (`image_of`).
    sandbox_toolchain: str | Gap
    #: The executables that choose `sandbox_toolchain` for a command of a project no pack set up.
    executables: tuple[str, ...]
    #: The family `app.analysis.reachability` follows imports with, which the code graph and the export checks read.
    import_graph: str | Gap
    #: The key of `app.plugins.seed.DEVELOPMENT_SERVERS` whose markers a release reads its sources for.
    development_server: str | Gap
    #: (the variable that names its package cache, that cache's folder under a home) when its toolchain keeps what
    #: an install restored under the user's home rather than in the project; () when it installs into the project.
    #: The product started as delivered, from a stranger's empty home, is pointed at the restored cache: measured on
    #: one C# run, `dotnet run` restored again from that home, with no network, failed NU1301 on a version range, and
    #: a product that started for the suite was reported as not starting in every round.
    package_cache: tuple[str, str] | Gap = Gap("not set for this language")
    #: Whether its usual start command restores the project's packages before it runs (`dotnet run`): a copy of the
    #: product started elsewhere restores again, and a version range is resolved against the package source, so the
    #: product started as delivered is given a network, as a stranger starting it has. Measured on one C# run: with
    #: none, NU1301 in every round on a product that started for the suite.
    restores_when_it_starts: bool | Gap = Gap("its usual start command runs what was built or installed")
    #: The reader of `app.analysis.resolved_packages` that lists what an install resolved (its lock file, the restore's
    #: assets or the installed packages) with the runtime each needs, for the toolchain-fit check (HK.2).
    resolved: str | Gap = Gap("no reader lists what its install resolved")
    #: The writer of `app.stacks.measured_versions` that makes the product's own install take the versions the tests
    #: ran with, where its install would otherwise resolve them afresh (LF.2074). A gap where its installer writes the
    #: lock file the product ships (`lockfiles`) or its manifests name exact versions.
    measured_versions: str | Gap = Gap("its installer writes the lock file the product ships, or its manifest names "
                                       "the exact versions it installs")
    #: Patterns (regular expressions over a test file's text) of a stand-in the test puts in place of a component - a
    #: mock, stub, fake or patched name - each with a group naming what it replaces (`name`, or a second spelling's
    #: own group) and an optional group `attr`, the member replaced on it (`app.analysis.stand_in_tests`, LF.1312).
    #: Measured: a controller test that replaced the service asserted the service's validation rule, and failed beside
    #: a product that kept the rule.
    stand_ins: tuple[str, ...] | Gap = Gap("no stand-in declarations are read in this language")
    #: Patterns over its runners' failure messages that say a test expected a refusal and got a success: a 4xx status
    #: expected where a 2xx or 3xx came (groups `expected` and `got`), or an error expected and none raised.
    refusal_not_given: tuple[str, ...] | Gap = Gap("no runner message is read for a refusal that did not come")
    #: Patterns over a test file's text of where one test begins, each with a group `name` (or `id`, a second
    #: spelling's): the test's name as its runner reports it (`app.analysis.shared_store_tests`, LF.1316). A file is read as the tests between them.
    test_starts: tuple[str, ...] | Gap = Gap("no test definitions are read in this language")
    #: Patterns over its runners' failure messages that say a count or a list came back larger than the test expected:
    #: a count's carry the groups `expected` and `got` (read as numbers, `got` the larger), a list's carry none.
    #: Measured (LF.1316): unit tests that shared one store file failed with "6 !== 1" and with six records where `[]`
    #: was expected, and five tests-only rewrites never gave each test an empty store.
    more_than_expected: tuple[str, ...] | Gap = Gap("no runner message is read for a count larger than expected")
    #: How a unit test in this language starts from an empty store of its own, in one sentence for a test's writer or
    #: fixer (LF.1316).
    fresh_store: str | Gap = Gap("no wording for an empty store per test in this language")
    #: How a test file's top-level names stay its own where every test file of one folder shares one namespace, in one
    #: sentence for the draft of each test file (LF.1742). Measured over 20 Go runs: in 5, test files drafted side by
    #: side declared the same top-level test twice in one package (2 more a helper), and the first build failed; the
    #: compiler's repair told each file only its own half of the clash. A gap where each file keeps its own names.
    names_shared_across_test_files: str | Gap = Gap("each test file, or each test class named after it, keeps its own names")
    #: Patterns over one line of a test file of a definition that a later one of the same name, at the same indent in
    #: the same enclosing definition, replaces without a word: group `name` (`app.acceptance.shadowed_definitions`,
    #: LF.2204). Measured on one run: a locked acceptance file held a second `class TestTruncate`, Python bound the name
    #: to the later, the earlier's test was never collected, and the run ended failed on a product its hidden tests
    #: passed whole. A gap where a second definition of one name is refused or kept beside the first.
    replaced_by_a_redefinition: tuple[str, ...] | Gap = Gap(
        "a second definition of one name is refused when built, or both are kept and run")
    #: Patterns over one line of a source file of a statement at the module's top level that reads an environment
    #: setting: run once, when the module is first loaded (`app.analysis.setting_read_at_load`, LF.1728). Measured: a
    #: store read `DATA_DIR` so, its unit tests set a fresh folder for each test, and 28 of them shipped failing. A
    #: language whose top-level reads sit inside a class (a static field) is a gap: an indented line says nothing.
    setting_read_at_load: tuple[str, ...] | Gap = Gap("no top-level read of a setting is told by a line's shape")
    #: The reader of `app.analysis.development_packages` that tells the packages its manifests declare for development
    #: only from those the product runs with, and the packages a source file imports (PQ.10).
    development_only: str | Gap = Gap("no reader tells its development-only packages apart")
    #: How the code graph reads its definitions and imports from the file's syntax tree (KG.2). Before it the graph
    #: followed imports in Python and JavaScript/TypeScript only, so a Go, Java, Kotlin, C#, Rust, Ruby or PHP fixer
    #: was told no file its handler imports, and a sliced memory held none of them.
    tree: TreeReading | Gap = Gap("no grammar reading is set for this language")
    #: Modules its interpreter runs by name (`-m`) that only check the code they are given and run none of it, so the
    #: sandbox runs them as it runs its test runners (TR.9, LF.1522). Measured over 26 runs: `-m py_compile` was
    #: refused three times as able to "execute arbitrary code".
    checking_modules: tuple[str, ...] | Gap = Gap("its interpreter runs no checking module by name")
    #: Patterns (regular expressions matched against the whole of the code its interpreter is handed on the command
    #: line, `python -c CODE`, `node -e CODE`) of code that only opens one file and prints it, or a slice of its lines:
    #: a group `path`, and optional groups `start` and `end`, the slice's bounds counted from 0 as the language counts
    #: them (`app.agents.shell_reads`, LF.1525). Such a command is a read, decided as `read_file` is. Measured on one
    #: medium run: with its reader withheld, a builder read a 593-line file five times by such code, once failing on
    #: the path, twice for the same lines.
    file_prints: tuple[str, ...] | Gap = Gap("no inline code is read as a file read in this language")
    #: Patterns over its runners' failure output that say a test's assertion was reached and failed - the test's own
    #: check, a stand-in's expectation, or a test's own failure report - as opposed to an error raised before any
    #: assertion (`app.analysis.unit_failure_side`, PA.15). Each row also matches `_ANY_ASSERTION`.
    assertion_failed: tuple[str, ...] | Gap = Gap("no runner message is read for an assertion in this language")
    #: Patterns over one line of a test file that make a check - an assertion, an expectation, a test's own failure
    #: report - in the spellings its test libraries use (`app.acceptance.suite.checks_a_repair_dropped`, LF.2010).
    #: Measured on one run: a repair of two locked page tests, sent on a ruling alone, deleted the check that the
    #: shown status changed; a count of half the checks kept let it through, and the hidden tests of that area failed.
    assertion_lines: tuple[str, ...] | Gap = Gap("no line of a test is read as a check in this language")
    #: Patterns (regular expressions over one line) of where a declaration of a type begins - a type alias, an
    #: interface, a struct, a record, an enum - whose lines to its end (its braces closed, or its indented block) say
    #: what a value may hold and never write a response (`app.analysis.product_quality`, LF.1591). Measured: a
    #: TypeScript union `| { ok: false; status: 400 | 422; error: string }` was read as an error response in a shape
    #: of its own, and a service answering every error as `{error}` lost "one error shape".
    type_declarations: tuple[str, ...] | Gap = Gap("no type declaration is read in this language")
    #: How its keyed literals are written, which an error response's body is read from (LF.1592). Measured: PHP's
    #: `['message' => 'Body is required']` was not read, and `$title = $body['title']` on a later line was read as a
    #: body `{title}`, so a service answering every error as the specification's `{message}` failed that check.
    keyed_literal: KeyedLiteral = BRACED
    #: (opening, closing) delimiters of a block of text that is not code and not a comment line - a Python
    #: docstring - whose lines are never a response written (LF.1592). Measured: "Status 404 with
    #: ``detail="Item not found"``" in a docstring was read as an error response and its shape.
    text_blocks: tuple[tuple[str, str], ...] | Gap = Gap("its documentation is written in comment lines, skipped")
    #: Patterns of a status named as a variant of an error value the code builds (`AppError::NotFound(id)`), not a
    #: response; the statuses they name are not read (LF.1592). Measured: `Err(DatabaseError::NotFound(id))` and
    #: `.map_err(|e| AppError::BadRequest(...))` were read as error responses in shapes of their own.
    error_values: tuple[str, ...] | Gap = Gap("no status is spelled as an error value's variant in this language")
    #: File names that make a folder a package, or run a package by its name, and hold no code of their own unless
    #: they define it there (`app.analysis.package_markers`, LF.1717). The harness's testing work order gives such a
    #: file no unit test of its own: measured, `tasks_api/__init__.py` (a docstring) was given
    #: `tests/test___init__.py`, drafted as a second copy of the route tests, failing all run.
    package_markers: tuple[str, ...] | Gap = Gap("no file of its own marks a package; every file is declared code")
    #: A program, run from the project with `{{package}}` and `{{calls}}` filled in, that calls functions of the
    #: product's package by name and prints each answer (launch plan L7, `app.acceptance.brief_checks`): `{{calls}}` is
    #: a JSON list of [name, positional arguments, keyword arguments]; it prints `BRIEF-CHECKS ` and a JSON list of
    #: {"value": the answer as JSON} | {"raised": [the error's type names, most specific first]} | {"other": its text}.
    #: The arguments arrive as data on the command line, never as code. Measured: a text library whose brief writes
    #: `slugify("Hello, World!")` is `"hello-world"` and turns every other character into a hyphen kept underscores.
    calls_a_function: tuple[str, ...] | Gap = Gap("no program calls a library's function by name in this language")
    #: Variables its toolchain reads a proxy from beyond `HTTP(S)_PROXY`, each with its value for `{host}` and `{port}`
    #: (`proxy_environment`): a command fetching through the sandbox's egress proxy, on a network whose only way out is
    #: that proxy, reaches no registry when its toolchain reads none of the variables it was given.
    through_a_proxy: Mapping[str, str] | Gap = Gap("its toolchain reads the HTTP_PROXY and HTTPS_PROXY variables")
    #: Hosts its toolchain fetches from beyond the package registries (`install_egress.ALLOWED_HOSTS`): where a package
    #: built from source fetches the runtime's own parts, where a registry sends the package files themselves, where
    #: its test runner fetches what it drives. One a line of the egress proxy's list, which is generated from these and
    #: the registries (`app.tools.egress_hosts`; `.example.org` holds every name under it). Measured on a guestbook
    #: service, 9 of 9 hidden tests: a native module's build fetched its runtime's headers from a host the list did not
    #: hold, the proxy refused it, and the release's fresh install failed on it.
    fetch_hosts: tuple[str, ...] | Gap = Gap("its toolchain fetches only from its package registries")


_NODE_INSTALLED = ("node_modules",)
_PYTHON_INSTALLED = ("__pycache__", ".venv", "venv", "site-packages", ".tox", ".mypy_cache", ".pytest_cache",
                     ".ruff_cache")
#: foo.test.ts, foo.spec.jsx, test-helpers.mjs, the underscore form Node's own runner collects (foo_test.mjs), and the
#: bare name: measured across stored workspaces, a `test.js` read as the application let the size budget count a suite
#: as product and the requirement checks read it as evidence a feature was built.
_JS_TESTS = (
    r"\.(test|spec)\.([cm]?[jt]s|[jt]sx)$",
    r"[-_](test|spec)\.([cm]?[jt]s|[jt]sx)$",
    r"(^|/)test[-_][^/]*\.([cm]?[jt]s|[jt]sx)$",
    r"(^|/)(test|spec|tests|specs)\.([cm]?[jt]s|[jt]sx)$",
)
_JVM_BESIDE = {"target": ("pom.xml",), "build": ("build.gradle", "build.gradle.kts")}
_JVM_MANIFESTS = ("pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts",
                  "gradle.properties")
_JVM_TESTS = (r"(^|/)src/test/", r"Test\.(java|kt|scala)$")
#: A JVM reads a proxy only from its system properties, which every JVM a command starts takes from this variable.
_JVM_PROXY = {"JAVA_TOOL_OPTIONS": "-Dhttp.proxyHost={host} -Dhttp.proxyPort={port} "
                                   "-Dhttps.proxyHost={host} -Dhttps.proxyPort={port}"}
_NO_RUNTIME_PIN = "runtimes pins node, go, java and python; the pack's sandbox image carries this toolchain's version"
_NO_IMPORT_GRAPH = ("unreached modules are found for Python and JavaScript/TypeScript only; the code graph follows its "
                    "imports through its `tree` resolver")
_INSTALLS_INTO_THE_PROJECT = "its packages are installed into the project, which the delivered copy carries"

#: A status the client is refused with, and one it is served with, as numbers (LF.1312).
_REFUSED = r"(?P<expected>4\d\d)"
_SERVED = r"(?P<got>[23]\d\d)"
#: "expected 400, got 201", "want 400 but got 201", "got 201, want 400": the wording many runners and assertion
#: libraries share, whatever the language.
_EXPECTED_GOT = (
    rf"(?i:expected|want(?:ed)?)\W{{0,4}}{_REFUSED}\b[^\n\d]{{0,20}}?(?i:but\s+)?(?i:got|was|received|actual)\W{{0,4}}{_SERVED}\b",
    rf"(?i:got|actual)\W{{0,4}}{_SERVED}\b[^\n\d]{{0,20}}?(?i:expected|want(?:ed)?)\W{{0,4}}{_REFUSED}\b",
)
_JVM_STAND_INS = (
    # `@MockitoBean private NoteService service;` - Spring's and Mockito's annotations on a field.
    r"@(?:MockBean|MockitoBean|SpyBean|MockitoSpyBean|Mock|Spy|MockkBean|MockK)\b(?:\s*\([^)]*\))?\s+"
    r"(?:(?:private|protected|public|final|static|lateinit|val|var)\s+)*(?:(?P<name>[A-Z]\w*)(?:<[^>;]*>)?\s+\w+\s*;"
    r"|\w+\s*:\s*(?P<kotlin>[A-Z]\w*))",
    r"\bmock\(\s*(?P<name>[A-Z]\w*)\.class",
    r"\bmockk<\s*(?P<name>[A-Z]\w*)",
)
_JVM_REFUSAL = (
    rf"(?:Status )?expected:\s*<{_REFUSED}> but was:\s*<{_SERVED}>",
    r"Expected [\w.$]+ to be thrown, but nothing was thrown",
    r"Expecting code to raise a throwable",
    *_EXPECTED_GOT,
)
_JS_STAND_INS = (
    r"\b(?:jest|vi)\.mock\(\s*['\"`](?P<name>[^'\"`]+)['\"`]",
    r"\b(?:jest|vi)\.spyOn\(\s*(?P<name>[\w.$]+)\s*,\s*['\"`](?P<attr>\w+)['\"`]",
    r"\bsinon\.(?:stub|replace)\(\s*(?P<name>[\w.$]+)\s*,\s*['\"`](?P<attr>\w+)['\"`]",
    r"\bmock\.method\(\s*(?P<name>[\w.$]+)\s*,\s*['\"`](?P<attr>\w+)['\"`]",
)
_JS_REFUSAL = (
    rf"Expected:?\s*{_REFUSED}\s+Received:?\s*{_SERVED}",
    rf"expected {_REFUSED} \"[^\"]*\", got {_SERVED}",
    rf"expected {_SERVED} to (?:equal|be|eql) {_REFUSED}",
    rf"{_SERVED} !== {_REFUSED}",
    r"Received function did not throw",
    r"Received promise resolved instead of rejected",
    r"Missing expected (?:exception|rejection)",
    *_EXPECTED_GOT,
)

#: "expected 1, actual 6", "expected 1 but got 6", "got 6, want 1": a count's wording many runners share (LF.1316).
_COUNT_EXPECTED_GOT = (
    r"(?i:expected|want(?:ed)?)\W{0,4}(?P<expected>\d+)\b[^\n\d]{0,20}?(?i:but\s+)?(?i:got|was|received|actual)\W{0,4}"
    r"(?P<got>\d+)\b",
    r"(?i:got|actual)\W{0,4}(?P<got>\d+)\b[^\n\d]{0,20}?(?i:expected|want(?:ed)?)\W{0,4}(?P<expected>\d+)\b",
)
#: `test('name', ...)`, `it("name", ...)`, `t.test(...)`: node:test, Jest, Vitest, Mocha.
_JS_TEST_STARTS = (r"(?m)^[ \t]*(?:await\s+)?(?:\w+\.)?(?:it|test)\s*\(\s*(?P<q>['\"`])(?P<name>(?:\\.|(?!(?P=q)).)*)(?P=q)",)
_JS_MORE_THAN_EXPECTED = (
    # node:assert's strictEqual: actual !== expected; its error's own fields.
    r"(?P<got>\d+) !== (?P<expected>\d+)",
    r"actual: (?P<got>\d+),\s*expected: (?P<expected>\d+)",
    # Jest and Vitest.
    r"Expected(?: length)?:\s*(?P<expected>\d+)\s+Received(?: length)?:\s*(?P<got>\d+)",
    # Chai.
    r"expected (?P<got>\d+) to (?:equal|be|eql) (?P<expected>\d+)",
    r"to have a length of (?P<expected>\d+) but got (?P<got>\d+)",
    r"to be empty",
    # node:assert's deepStrictEqual of a list: records added on the actual side, or an empty list expected.
    r"(?m)\+ actual - expected[\s\S]*^[ \t]*- \[\][ \t]*$",
    r"(?m)\+ actual - expected[\s\S]*^[ \t]*\+[ \t]+\{",
    r"expected: \[\]",
    r"Expected: \[\]\s+Received: \[",
    *_COUNT_EXPECTED_GOT,
)
#: LF.1728: measured, a file set `DATA_DIR` on a line above its static `import` - which ES modules load before any other
#: line runs - and the store, reading it as it loaded, never saw it.
_JS_FRESH_STORE = (
    "With `node:test`, Jest or Vitest, set a fresh folder in `beforeEach` (`process.env.DATA_DIR = "
    "fs.mkdtempSync(path.join(os.tmpdir(), 'data-'))`) before the test builds the app or calls the store, and remove "
    "it in `afterEach` (`fs.rmSync(dir, { recursive: true, force: true })`). That reaches a store that reads "
    "`DATA_DIR` when it opens its file; a store that reads it once, as its module loads, never sees it - an ES "
    "module's static `import` is loaded before any line above it runs - so such a store is the product's to change."
)
#: A statement at a JavaScript module's top level that reads an environment setting (LF.1728): `const dir =
#: process.env.DATA_DIR`, `let DATA_DIR = process.env.DATA_DIR || 'data'`, `export const path = join(process.env...)`.
_JS_READ_AT_LOAD = (r"^(?:export\s+)?(?:const|let|var)\b[^\n]*\b(?:process\.env|import\.meta\.env)\b",)
_JVM_TEST_STARTS = (
    r"@(?:Test|ParameterizedTest|RepeatedTest)\b(?:\s*\([^)]*\))?(?:\s*@\w+(?:\([^)]*\))?)*\s+"
    r"(?:(?:public|protected|private|static|final|suspend|internal)\s+)*(?:void\s+|fun\s+)?"
    r"(?:`(?P<name>[^`]+)`|(?P<id>\w+))\s*\(",
)
_JVM_MORE_THAN_EXPECTED = (
    # JUnit's assertEquals(1, list.size()).
    r"expected:\s*<(?P<expected>\d+)> but was:\s*<(?P<got>\d+)>",
    # AssertJ.
    r"Expected size:\s*<?(?P<expected>\d+)>? but was:\s*<?(?P<got>\d+)",
    r"Expecting (?:actual )?(?:to be )?empty but was",
    r"expected: <\[\]> but was: <\[",
    # Hamcrest.
    r"Expected: a collection with size <(?P<expected>\d+)>\s+but: collection size was <(?P<got>\d+)>",
    r"Expected: an empty collection\s+but:",
    *_COUNT_EXPECTED_GOT,
)
_JVM_FRESH_STORE = (
    "With JUnit 5, each test builds its store on its own folder from `@TempDir` in `@BeforeEach`; a Spring test that "
    "shares one application context points the store at a temporary folder and clears it in `@BeforeEach`, or marks "
    "the class `@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)`."
)

#: PA.15: what says an assertion was reached, whatever the runner: an assertion error by name, an assertion that
#: "failed", and "expected ... got/received/but was" (the wording many assertion libraries share).
_ANY_ASSERTION = (
    r"\bAssertion(?:Error|FailedError|Exception)\b",
    r"\bassertion\b[^\n]{0,80}?\bfailed\b",
    r"(?i)\bexpected\b[^\n]{0,120}?(?:\bgot\b|\breceived\b|\bbut was\b|\bactual\b|\bto (?:be|equal|eq|eql|have|contain"
    r"|match|include|raise|throw)\b)",
)
_JS_ASSERTION = (
    *_ANY_ASSERTION,
    r"\bERR_ASSERTION\b",
    r"Expected values to be (?:strictly |loosely )?(?:deep-?)?equal",
    r"\bexpect\((?:received|actual|\w+)?\)\.",
    r"(?m)^\s*(?:Expected|Received)(?: length| value)?:\s",
    r"Received (?:function did not throw|promise resolved instead of rejected)",
    r"Missing expected (?:exception|rejection)",
)
_PYTHON_ASSERTION = (
    *_ANY_ASSERTION,
    # pytest's `E   assert ...` and its short summary's `: assert ...`; not the `>` line, which only shows where the
    # test was when an error was raised, assertion or not.
    r"(?m)(?:^E\s+|: )assert\s",
    r"\bFailed: DID NOT RAISE\b",
    # unittest's assertEqual family.
    r"\b(?:Lists|Dicts|Tuples|Sets|Sequences) differ\b",
)
_GO_ASSERTION = (
    *_ANY_ASSERTION,
    # A test's own report through `t.Errorf` or `t.Fatalf`: `server_test.go:64: ...`.
    r"(?m)(?:^|\s)\w+_test\.go:\d+: ",
    # testify.
    r"\bError Trace:",
    r"\bError:\s+(?:Not equal|Should|Expected|Received unexpected|An error is expected)",
)
_RUST_ASSERTION = (
    *_ANY_ASSERTION,
    r"assertion `[^`\n]*` failed",
    r"(?m)^\s*left: [^\n]*\n\s*right: ",
)
_JVM_ASSERTION = (
    *_ANY_ASSERTION,
    r"expected:\s*<[^\n]*> but was:\s*<",
    r"\bExpecting\b",
    r"\bComparisonFailure\b",
    # Mockito's expectations of a stand-in.
    r"\bWanted but not invoked\b",
    r"\bArgument\(s\) are different!",
)
_CSHARP_ASSERTION = (
    *_ANY_ASSERTION,
    r"\bAssert\.\w+\(\) Failure\b",
    r"\bXunit\.Sdk\.\w+Exception\b",
    r"\bNUnit\.Framework\.\w*Exception\b",
    r"\bExpected [^\n]{0,120}? to (?:be|equal|contain|have|start|end)\b",
)
_RUBY_ASSERTION = (
    *_ANY_ASSERTION,
    r"(?m)^\s*expected:? [^\n]*\n\s*got:? ",
    r"\bexpected [^\n]{0,120}? to\b",
    r"\bRSpec::Expectations::ExpectationNotMetError\b",
    r"\bMinitest::Assertion\b",
)
_PHP_ASSERTION = (
    *_ANY_ASSERTION,
    r"\bFailed asserting\b",
    # A stand-in's expectation (`$this->createMock(...)->expects(...)`).
    r"\bdoes not match expected value\b",
    r"\bExpectation failed for method\b",
)


#: LF.2010: a line of a test that makes a check, per language (`LanguageSupport.assertion_lines`).
_JS_CHECKS = (
    r"\bexpect(?:\.\w+)?\s*\(",
    r"\bassert(?:\.\w+)*\s*\(",
    r"\.should\b",
    r"\bt\.(?:ok|notOk|is|not|equal|notEqual|deepEqual|same|match|throws\w*|rejects|assert\w*|true|false|like)\s*\(",
)
_PYTHON_CHECKS = (
    r"^\s*assert\b",
    r"\bself\.assert\w+\s*\(",
    r"\bpytest\.(?:raises|fail)\s*\(",
    r"\bexpect\s*\(",
)
_GO_CHECKS = (
    r"\bt\.(?:Error|Errorf|Fatal|Fatalf|Fail|FailNow)\s*\(",
    r"\b(?:assert|require)\.\w+\s*\(",
    r"\bExpect\s*\(",
)
_RUST_CHECKS = (r"\b(?:debug_)?assert(?:_eq|_ne|_matches)?!\s*[(\[{]", r"\bpanic!\s*\(")
_JVM_CHECKS = (
    r"\bassert[A-Z]\w*\s*\(",
    r"\bAssertions\.\w+\s*\(",
    r"\bverify\s*\(",
    r"\.andExpect\s*\(",
    r"\bshould[A-Z]\w*\b",
    r"\bfail\s*\(",
)
_CSHARP_CHECKS = (r"\bAssert\.\w+\s*\(", r"\.Should\w*\s*\(", r"\.Verify\s*\(")
_RUBY_CHECKS = (r"\bexpect\s*[({]", r"\bis_expected\b", r"\bassert\w*\b", r"\.should\b", r"\b(?:must|wont)_\w+")
_PHP_CHECKS = (r"(?:->|::)assert\w+\s*\(", r"\bexpect\s*\(", r"(?:->|::)fail\s*\(")


#: KG.2: the syntax-tree readings. Definitions only for the languages whose imports `app.analysis.reachability`
#: already follows; definitions, imports and the declared namespace for the rest.
#: Where a declaration of a type begins, per language (`LanguageSupport.type_declarations`, LF.1591).
_MODIFIERS = (r"(?:(?:public|private|protected|internal|static|final|abstract|sealed|non-sealed|readonly|partial|"
              r"export|declare|default)\s+)*")
_TYPESCRIPT_TYPES = (rf"^\s*{_MODIFIERS}(?:type\s+[A-Za-z_$][\w$]*\s*(?:<[^=]*>)?\s*=|interface\s+[A-Za-z_$][\w$]*)",)
_PYTHON_TYPES = (r"^\s*class\s+\w+\s*\([^)]*\b(?:TypedDict|Protocol|NamedTuple)\b[^)]*\)\s*:",)
_GO_TYPES = (r"^\s*type\s+\w+(?:\[[^\]]*\])?\s+(?:struct|interface)\s*\{", r"^\s*type\s*\($")
_RUST_TYPES = (r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:struct|enum|union|type)\s+\w+",)
_JVM_TYPES = (rf"^\s*{_MODIFIERS}(?:record|interface|@interface|enum)\s+\w+",)
_KOTLIN_TYPES = (rf"^\s*{_MODIFIERS}(?:data\s+class|enum\s+class|(?:sealed\s+|fun\s+)?interface|typealias)\s+\w+",)
_CSHARP_TYPES = (rf"^\s*{_MODIFIERS}(?:record(?:\s+struct|\s+class)?|interface|struct|enum)\s+\w+",)
_PHP_TYPES = (rf"^\s*{_MODIFIERS}(?:interface|enum)\s+\w+",)


_SCRIPT_DEFINITIONS = (
    "(function_declaration name: (_) @name) @function",
    "(generator_function_declaration name: (_) @name) @function",
    "(class_declaration name: (_) @name) @class",
    "(method_definition name: (_) @name) @method",
    "(variable_declarator name: (identifier) @name value: [(arrow_function) (function_expression)]) @function",
)
_SCRIPT_REFERENCES = (
    "(member_expression object: (this) property: (property_identifier) @reference.self)",
    "(member_expression property: (property_identifier) @reference.other)",
    "(identifier) @reference",
    "(shorthand_property_identifier) @reference",
)
_JAVASCRIPT_TREE = TreeReading(
    grammars={".js": "javascript", ".mjs": "javascript", ".cjs": "javascript", ".jsx": "javascript"},
    definitions=_SCRIPT_DEFINITIONS,
    references=_SCRIPT_REFERENCES,
)
_TYPESCRIPT_TREE = TreeReading(
    grammars={".ts": "typescript", ".mts": "typescript", ".cts": "typescript", ".tsx": "tsx"},
    definitions=(
        *_SCRIPT_DEFINITIONS,
        "(abstract_class_declaration name: (_) @name) @class",
        "(interface_declaration name: (_) @name) @interface",
        "(type_alias_declaration name: (_) @name) @type",
        "(enum_declaration name: (_) @name) @enum",
    ),
    references=(*_SCRIPT_REFERENCES, "(type_identifier) @reference"),
)
_PYTHON_TREE = TreeReading(
    grammars={".py": "python"},
    definitions=("(function_definition name: (_) @name) @function", "(class_definition name: (_) @name) @class"),
    references=(
        '(attribute object: (identifier) @_self (#eq? @_self "self") attribute: (identifier) @reference.self)',
        "(attribute attribute: (identifier) @reference.other)",
        "(identifier) @reference",
    ),
)
_GO_TREE = TreeReading(
    grammars={".go": "go"},
    definitions=(
        "(function_declaration name: (_) @name) @function",
        "(method_declaration receiver: (parameter_list (parameter_declaration type: [(type_identifier) @owner "
        "(pointer_type (type_identifier) @owner) (generic_type type: (type_identifier) @owner) "
        "(pointer_type (generic_type type: (type_identifier) @owner))])) name: (_) @name) @method",
        "(method_declaration name: (_) @name) @method",
        "(type_spec name: (_) @name type: (struct_type)) @struct",
        "(type_spec name: (_) @name type: (interface_type)) @interface",
        "(type_spec name: (_) @name) @type",
    ),
    imports=("(import_spec path: (_) @import)",),
    resolver="module_path",
    references=(
        "(selector_expression field: (field_identifier) @reference.member)",
        "(qualified_type name: (type_identifier) @reference.member)",
        "(identifier) @reference",
        "(type_identifier) @reference",
    ),
    sees="folder",
)
_RUST_TREE = TreeReading(
    grammars={".rs": "rust"},
    definitions=(
        "(function_item name: (_) @name) @function",
        "(function_signature_item name: (_) @name) @function",
        "(struct_item name: (_) @name) @struct",
        "(enum_item name: (_) @name) @enum",
        "(trait_item name: (_) @name) @trait",
        "(impl_item type: (_) @name) @impl",
        "(mod_item name: (_) @name) @module",
        "(type_item name: (_) @name) @type",
        "(macro_definition name: (_) @name) @macro",
    ),
    imports=(
        "(use_declaration argument: (_) @import)",
        "(mod_item !body name: (_) @import.module)",
        "(scoped_identifier) @import.path",
        "(scoped_type_identifier) @import.path",
    ),
    resolver="crate_modules",
    references=(
        "(field_expression value: (self) field: (field_identifier) @reference.self)",
        "(field_expression field: (field_identifier) @reference.other)",
        "(scoped_identifier name: (identifier) @reference.other)",
        "(identifier) @reference",
        "(type_identifier) @reference",
    ),
)
_JAVA_TREE = TreeReading(
    grammars={".java": "java"},
    definitions=(
        "(class_declaration name: (_) @name) @class",
        "(interface_declaration name: (_) @name) @interface",
        "(enum_declaration name: (_) @name) @enum",
        "(record_declaration name: (_) @name) @record",
        "(annotation_type_declaration name: (_) @name) @interface",
        "(method_declaration name: (_) @name) @method",
        "(constructor_declaration name: (_) @name) @constructor",
    ),
    imports=("(import_declaration) @import",),
    namespaces=("(package_declaration [(scoped_identifier) (identifier)] @namespace)",),
    resolver="declared_package",
    references=(
        "(method_invocation object: (this) name: (identifier) @reference.self)",
        "(field_access object: (this) field: (identifier) @reference.self)",
        "(method_invocation object: (_) name: (identifier) @reference.other)",
        "(field_access field: (identifier) @reference.other)",
        "(identifier) @reference",
        "(type_identifier) @reference",
    ),
    sees="namespace",
)
_KOTLIN_TREE = TreeReading(
    grammars={".kt": "kotlin", ".kts": "kotlin"},
    definitions=(
        "(class_declaration (type_identifier) @name) @class",
        "(object_declaration (type_identifier) @name) @object",
        "(function_declaration (simple_identifier) @name) @function",
        "(type_alias (type_identifier) @name) @type",
    ),
    imports=("(import_header) @import",),
    namespaces=("(package_header (identifier) @namespace)",),
    resolver="declared_package",
    references=(
        "(navigation_expression (this_expression) (navigation_suffix (simple_identifier) @reference.self))",
        "(navigation_suffix (simple_identifier) @reference.other)",
        "(simple_identifier) @reference",
        "(type_identifier) @reference",
    ),
    sees="namespace",
)
_CSHARP_TREE = TreeReading(
    grammars={".cs": "csharp"},
    definitions=(
        "(class_declaration name: (_) @name) @class",
        "(interface_declaration name: (_) @name) @interface",
        "(struct_declaration name: (_) @name) @struct",
        "(record_declaration name: (_) @name) @record",
        "(enum_declaration name: (_) @name) @enum",
        "(method_declaration name: (_) @name) @method",
        "(constructor_declaration name: (_) @name) @constructor",
        "(local_function_statement name: (_) @name) @function",
    ),
    imports=("(using_directive) @import",),
    namespaces=(
        "(namespace_declaration name: (_) @namespace)",
        "(file_scoped_namespace_declaration name: (_) @namespace)",
    ),
    resolver="declared_package",
    references=(
        '(member_access_expression expression: "this" name: (identifier) @reference.self)',
        "(member_access_expression name: (identifier) @reference.other)",
        "(identifier) @reference",
    ),
    sees="namespace",
)
_RUBY_TREE = TreeReading(
    grammars={".rb": "ruby"},
    definitions=(
        "(method name: (_) @name) @method",
        "(singleton_method name: (_) @name) @method",
        "(class name: (_) @name) @class",
        "(module name: (_) @name) @module",
    ),
    imports=(
        '(call method: (identifier) @_how (#eq? @_how "require_relative") '
        "arguments: (argument_list . (string (string_content) @import.relative)))",
        '(call method: (identifier) @_how (#eq? @_how "require") '
        "arguments: (argument_list . (string (string_content) @import)))",
    ),
    resolver="relative_require",
    references=(
        "(call receiver: (self) method: (identifier) @reference.self)",
        "(call receiver: (_) method: (identifier) @reference.other)",
        "(identifier) @reference",
        "(constant) @reference",
    ),
    sees="required",
)
_PHP_TREE = TreeReading(
    grammars={".php": "php"},
    definitions=(
        "(class_declaration name: (_) @name) @class",
        "(interface_declaration name: (_) @name) @interface",
        "(trait_declaration name: (_) @name) @trait",
        "(enum_declaration name: (_) @name) @enum",
        "(function_definition name: (_) @name) @function",
        "(method_declaration name: (_) @name) @method",
    ),
    imports=("(namespace_use_declaration) @import", "(qualified_name) @import.name"),
    namespaces=("(namespace_definition name: (_) @namespace)",),
    resolver="autoload_namespace",
    references=(
        '(member_call_expression object: (variable_name (name) @_self (#eq? @_self "this")) name: (name) @reference.self)',
        '(member_access_expression object: (variable_name (name) @_self (#eq? @_self "this")) name: (name) @reference.self)',
        "(member_call_expression name: (name) @reference.other)",
        "(member_access_expression name: (name) @reference.other)",
        "(scoped_call_expression name: (name) @reference.other)",
        "(variable_name (name) @reference.none)",
        "(name) @reference",
    ),
    sees="namespace",
)


#: A quoted path, and an `open` call's other arguments (a mode, an encoding).
_QUOTED_PATH = r"""(?P<q>['"])(?P<path>[^'"\n]+)(?P=q)"""
_OPEN = rf"open\(\s*{_QUOTED_PATH}(?:\s*,[^()]*)?\)"
#: `[100:250]`, `[:50]`, `[400:]`.
_PY_SLICE = r"\[\s*(?P<start>\d*)\s*:\s*(?P<end>\d*)\s*\]"
#: Python code that only prints a file or a slice of its lines. Captured on a medium run:
#: `with open('task_management_dashboard/routes.py') as f: lines=f.readlines(); print(''.join(lines[100:250]))`.
_PYTHON_FILE_PRINTS = (
    rf"""\s*with\s+{_OPEN}\s+as\s+(?P<f>\w+)\s*:\s*(?P<l>\w+)\s*=\s*(?P=f)\.readlines\(\)\s*;\s*"""
    rf"""print\(\s*(?P<j>['"])(?P=j)\.join\(\s*(?P=l){_PY_SLICE}\s*\)\s*(?:,\s*end\s*=\s*['"]['"]\s*)?\)\s*;?\s*""",
    rf"""\s*with\s+{_OPEN}\s+as\s+(?P<f>\w+)\s*:\s*print\(\s*(?P=f)\.read\(\)\s*(?:,\s*end\s*=\s*['"]['"]\s*)?\)\s*;?\s*""",
    rf"""\s*print\(\s*{_OPEN}\.read\(\)\s*(?:,\s*end\s*=\s*['"]['"]\s*)?\)\s*;?\s*""",
    rf"""\s*print\(\s*(?P<j>['"])(?P=j)\.join\(\s*{_OPEN}\.readlines\(\){_PY_SLICE}\s*\)\s*(?:,\s*end\s*=\s*['"]['"]\s*)?\)\s*;?\s*""",
)
#: The program `calls_a_function` runs in Python: the package imported, each function called, each answer printed.
_PYTHON_CALLS = (
    "import importlib, json, sys\n"
    "package = importlib.import_module(sys.argv[1])\n"
    "answers = []\n"
    "for name, args, kwargs in json.loads(sys.argv[2]):\n"
    "    try:\n"
    "        value = getattr(package, name)(*args, **kwargs)\n"
    "    except Exception as error:\n"
    "        answers.append({'raised': [kind.__name__ for kind in type(error).__mro__]})\n"
    "        continue\n"
    "    try:\n"
    "        answers.append({'value': json.loads(json.dumps(value))})\n"
    "    except (TypeError, ValueError):\n"
    "        answers.append({'other': repr(value)[:200]})\n"
    "print('BRIEF-CHECKS ' + json.dumps(answers))\n"
)
#: `require('fs').readFileSync('app.js', 'utf8')`, or `fs.` after a `require` of it.
_JS_READ = rf"""(?:require\(\s*['"](?:node:)?fs['"]\s*\)|fs)\.readFileSync\(\s*{_QUOTED_PATH}\s*(?:,\s*['"]utf-?8['"]\s*)?\)(?:\.toString\(\))?"""
_JS_REQUIRE = r"""(?:(?:const|let|var)\s+fs\s*=\s*require\(\s*['"](?:node:)?fs['"]\s*\)\s*;\s*)?"""
#: JavaScript code that only prints a file or a slice of its lines.
_JS_FILE_PRINTS = (
    rf"""\s*{_JS_REQUIRE}console\.log\(\s*{_JS_READ}\s*\)\s*;?\s*""",
    rf"""\s*{_JS_REQUIRE}console\.log\(\s*{_JS_READ}\.split\(\s*['"]\\n['"]\s*\)\.slice\(\s*(?P<start>\d+)\s*(?:,\s*(?P<end>\d+)\s*)?\)"""
    rf"""\.join\(\s*['"]\\n['"]\s*\)\s*\)\s*;?\s*""",
)


def file_prints(executable: str) -> tuple[str, ...]:
    """The patterns of inline code that only prints a file, of each language whose interpreter is `executable`."""
    return tuple(pattern for row in LANGUAGES if executable in row.executables
                 and not isinstance(row.file_prints, Gap) for pattern in row.file_prints)


def _rows() -> tuple[LanguageSupport, ...]:
    javascript = LanguageSupport(
        name="javascript",
        suffixes=(".js", ".mjs", ".cjs", ".jsx"),
        manifests=("package.json",),
        lockfiles=("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "pnpm-lock.yml"),
        installed=_NODE_INSTALLED,
        installed_beside={},
        build_output_beside={},
        build_output_by_name=("dist", "build", ".next", ".nuxt"),
        test_files=_JS_TESTS,
        check="language_service",
        test_totals=("tap", "jest", "vitest", "playwright"),
        runtime_version="node",
        docs="npm",
        sandbox_toolchain="node",
        executables=("npm", "npx", "node", "yarn", "pnpm"),
        import_graph="script",
        tree=_JAVASCRIPT_TREE,
        development_server="javascript",
        package_cache=Gap(_INSTALLS_INTO_THE_PROJECT),
        resolved="npm",
        development_only="npm",
        stand_ins=_JS_STAND_INS,
        refusal_not_given=_JS_REFUSAL,
        test_starts=_JS_TEST_STARTS,
        more_than_expected=_JS_MORE_THAN_EXPECTED,
        assertion_failed=_JS_ASSERTION,
        assertion_lines=_JS_CHECKS,
        fresh_store=_JS_FRESH_STORE,
        setting_read_at_load=_JS_READ_AT_LOAD,
        file_prints=_JS_FILE_PRINTS,
        type_declarations=Gap("its source declares no types"),
        package_markers=Gap("an `index` file is as often the product's code as a list of re-exports"),
        # A native module with no prebuilt binary is built by node-gyp, which fetches the running Node's headers from
        # the runtime's own host; the browser test runner fetches its browsers from its own hosts.
        fetch_hosts=("nodejs.org", "cdn.playwright.dev", "playwright.download.prss.microsoft.com"),
    )
    typescript = replace(
        javascript, name="typescript", suffixes=(".ts", ".tsx", ".mts", ".cts"),
        manifests=("package.json", "tsconfig.json"), executables=("tsc", "tsx"),
        development_server=Gap("its development servers are JavaScript's, read in the compiled .js"),
        tree=_TYPESCRIPT_TREE, type_declarations=_TYPESCRIPT_TYPES,
    )
    return (
        javascript,
        typescript,
        LanguageSupport(
            name="python",
            suffixes=(".py",),
            manifests=("pyproject.toml", "setup.cfg", "requirements*.txt", "Pipfile"),
            lockfiles=("poetry.lock",),
            installed=_PYTHON_INSTALLED,
            installed_beside={},
            build_output_beside={},
            build_output_by_name=("dist", "build"),
            test_files=(r"(^|/)test_[^/]*\.py$", r"_test\.py$"),
            check="pyright",
            test_totals=("pytest",),
            runtime_version="python",
            docs="pypi",
            sandbox_toolchain="python",
            executables=("python", "python3", "pip", "pip3", "pytest", "uv", "django-admin", "alembic"),
            import_graph="python",
            tree=_PYTHON_TREE,
            checking_modules=("py_compile",),
            file_prints=_PYTHON_FILE_PRINTS,
            calls_a_function=("python", "-c", _PYTHON_CALLS, "{{package}}", "{{calls}}"),
            development_server="python",
            package_cache=Gap(_INSTALLS_INTO_THE_PROJECT),
            resolved="python",
            measured_versions="requirements",
            development_only="python",
            stand_ins=(
                r"\bpatch\(\s*['\"](?P<name>[\w.]+)['\"]",
                r"\bpatch\.object\(\s*(?P<name>[A-Za-z_][\w.]*)\s*,\s*['\"](?P<attr>\w+)['\"]",
                r"\bsetattr\(\s*['\"](?P<name>[\w.]+)['\"]",
                r"\bsetattr\(\s*(?P<name>[A-Za-z_][\w.]*)\s*,\s*['\"](?P<attr>\w+)['\"]",
                r"\bdependency_overrides\[\s*(?P<name>[\w.]+)\s*\]",
            ),
            refusal_not_given=(
                rf"assert {_SERVED} == {_REFUSED}\b",
                rf"assert {_REFUSED} == {_SERVED}\b",
                r"DID NOT RAISE",
                *_EXPECTED_GOT,
            ),
            test_starts=(r"(?m)^[ \t]*(?:async\s+)?def\s+(?P<name>test\w*)\s*\(",),
            # A later `def` or `class` of one name rebinds it: only the later is collected.
            replaced_by_a_redefinition=(
                r"^[ \t]*(?:async[ \t]+)?def[ \t]+(?P<name>\w+)[ \t]*\(",
                r"^[ \t]*class[ \t]+(?P<name>\w+)\b",
            ),
            more_than_expected=(
                # pytest: `assert len(items) == 1`, `assert items == []`.
                r"assert (?P<got>\d+) == (?P<expected>\d+)\b",
                r"Left contains (?:\d+ )?more items?",
                r"assert \[[^\n]+\] == \[\]",
                # unittest: `assertEqual(len(items), 1)`, `assertEqual(items, [])`.
                r"AssertionError: (?P<got>\d+) != (?P<expected>\d+)\b",
                r"First list contains \d+ additional elements?",
                r"Lists differ: \[[^\n]+\] != \[\]",
                *_COUNT_EXPECTED_GOT,
            ),
            assertion_failed=_PYTHON_ASSERTION,
            assertion_lines=_PYTHON_CHECKS,
            type_declarations=_PYTHON_TYPES,
            text_blocks=(('"""', '"""'), ("'''", "'''")),
            package_markers=("__init__.py", "__main__.py"),
            fresh_store=(
                "With pytest, a fixture gives each test its own folder (`tmp_path`), sets the setting the store reads "
                "to it (`monkeypatch.setenv(\"DATA_DIR\", str(tmp_path))`, or the store's own path argument) and only "
                "then builds the store or the app, so no test reads another's records."
            ),
            setting_read_at_load=(
                r"^[A-Za-z_][\w.]*(?:\s*:\s*[^=\n]+)?\s*=(?!=)[^\n]*\bos\.(?:environ|getenv)\b",
            ),
        ),
        LanguageSupport(
            name="go",
            # The module proxy sends each module's archive from a storage host of its own.
            fetch_hosts=("storage.googleapis.com",),
            suffixes=(".go",),
            manifests=("go.mod",),
            lockfiles=("go.sum",),
            installed=(),
            installed_beside={"vendor": ("go.mod",)},
            build_output_beside={},
            build_output_by_name=(),
            test_files=(r"_test\.go$",),
            check="go",
            test_totals=("go", "gotestsum"),
            runtime_version="go",
            docs="go",
            sandbox_toolchain="go",
            executables=("go", "gotestsum", "gofmt"),
            import_graph=Gap(_NO_IMPORT_GRAPH),
            tree=_GO_TREE,
            development_server=Gap("Go's standard server is a production server; `go run` is read in no source"),
            package_cache=("GOMODCACHE", "go/pkg/mod"),
            resolved="go",
            stand_ins=(
                r"\btype\s+(?P<name>(?:[mM]ock|[fF]ake|[sS]tub)\w*)\s+struct\b",
                r"\bNewMock(?P<name>[A-Z]\w*)\(",
            ),
            refusal_not_given=_EXPECTED_GOT,
            test_starts=(
                r"(?m)^func\s+(?P<name>Test\w*)\s*\(",
                r"\bt\.Run\(\s*\"(?P<name>[^\"]*)\"",
            ),
            more_than_expected=(
                # testify: assert.Len, assert.Equal(t, 1, len(items)), assert.Empty.
                r"should have (?P<expected>\d+) item\(s\), but has (?P<got>\d+)",
                r"expected:\s*(?P<expected>\d+)\s+actual\s*:\s*(?P<got>\d+)\b",
                r"Should be empty, but was",
                *_COUNT_EXPECTED_GOT,
            ),
            assertion_failed=_GO_ASSERTION,
            assertion_lines=_GO_CHECKS,
            type_declarations=_GO_TYPES,
            fresh_store=(
                "In Go, each test makes its own folder with `t.TempDir()` and builds its store on it (or sets the "
                "setting the store reads with `t.Setenv(\"DATA_DIR\", dir)` before building it)."
            ),
            names_shared_across_test_files=(
                "In Go, every `_test.go` file of one folder is one package, and the other test files of this folder "
                "are written at the same time without seeing this one: a test function or helper declared in two of "
                "them stops the whole package from compiling. Begin the name of every top-level test function and "
                "helper of this file with its own file's name (`TestStoreCreate` and `newStoreForTest` in "
                "`store_test.go`, `TestServerCreate` in `server_test.go`) unless the specification gives that test "
                "its name for this file, and declare each name once."
            ),
            setting_read_at_load=(r"^var\s+\w+[^\n]*\bos\.(?:Getenv|LookupEnv)\b",),
        ),
        LanguageSupport(
            name="rust",
            # The toolchain's own components and releases.
            fetch_hosts=("static.rust-lang.org",),
            suffixes=(".rs",),
            manifests=("Cargo.toml",),
            lockfiles=("Cargo.lock",),
            installed=(),
            installed_beside={},
            build_output_beside={"target": ("Cargo.toml",)},
            build_output_by_name=("target",),
            test_files=(r"(^|/)benches/",),
            check="rust",
            test_totals=("cargo", "nextest"),
            runtime_version=Gap(_NO_RUNTIME_PIN),
            docs="crates",
            sandbox_toolchain="rust",
            executables=("cargo", "rustc", "cargo-nextest"),
            import_graph=Gap(_NO_IMPORT_GRAPH),
            tree=_RUST_TREE,
            development_server=Gap("Rust's servers are production servers; `cargo run` is read in no source"),
            package_cache=("CARGO_HOME", ".cargo"),
            resolved="cargo",
            stand_ins=(r"\b(?P<name>Mock[A-Z]\w*)::(?:new|default)\(",),
            refusal_not_given=(
                rf"left:\s*{_SERVED}\s+right:\s*{_REFUSED}\b",
                r"did not panic as expected",
                *_EXPECTED_GOT,
            ),
            test_starts=(r"#\[(?:[\w:]+::)?test\b[^\]]*\](?:\s*#\[[^\]]*\])*\s*(?:pub\s+)?(?:async\s+)?fn\s+(?P<name>\w+)",),
            more_than_expected=(
                # assert_eq!(items.len(), 1), assert_eq!(items, vec![]).
                r"left:\s*(?P<got>\d+)\s+right:\s*(?P<expected>\d+)\b",
                r"left:\s*\[[^\n]+\]\s+right:\s*\[\]",
                *_COUNT_EXPECTED_GOT,
            ),
            assertion_failed=_RUST_ASSERTION,
            assertion_lines=_RUST_CHECKS,
            type_declarations=_RUST_TYPES,
            error_values=(r"\b(?:[A-Z]\w*)?Error::[A-Z]\w*",),
            fresh_store=(
                "In Rust, each test builds its store on its own folder from `tempfile::tempdir()` (a dev-dependency), "
                "never on a fixed path that tests running side by side share."
            ),
        ),
        LanguageSupport(
            name="java",
            suffixes=(".java",),
            manifests=_JVM_MANIFESTS,
            lockfiles=("gradle.lockfile",),
            installed=(".gradle",),
            installed_beside={},
            build_output_beside=_JVM_BESIDE,
            build_output_by_name=("target",),
            test_files=_JVM_TESTS,
            check="java",
            test_totals=("maven", "gradle"),
            runtime_version="java",
            docs="maven",
            sandbox_toolchain="java",
            executables=("java", "javac", "mvn", "gradle"),
            import_graph=Gap(_NO_IMPORT_GRAPH),
            tree=_JAVA_TREE,
            development_server=Gap("`spring-boot:run` is a build command, read in no source"),
            package_cache=Gap("the Java pack fetches while it builds and tests, with a network (`fetches_while_building`)"),
            resolved="maven",
            stand_ins=_JVM_STAND_INS,
            refusal_not_given=_JVM_REFUSAL,
            test_starts=_JVM_TEST_STARTS,
            more_than_expected=_JVM_MORE_THAN_EXPECTED,
            assertion_failed=_JVM_ASSERTION,
            assertion_lines=_JVM_CHECKS,
            type_declarations=_JVM_TYPES,
            fresh_store=_JVM_FRESH_STORE,
            package_markers=("package-info.java", "module-info.java"),
            through_a_proxy=_JVM_PROXY,
        ),
        LanguageSupport(
            name="kotlin",
            suffixes=(".kt", ".kts"),
            manifests=_JVM_MANIFESTS,
            lockfiles=("gradle.lockfile",),
            installed=(".gradle",),
            installed_beside={},
            build_output_beside=_JVM_BESIDE,
            build_output_by_name=("target",),
            test_files=_JVM_TESTS,
            check="java",
            test_totals=("maven", "gradle"),
            runtime_version="java",
            docs="maven",
            sandbox_toolchain="java",
            executables=("kotlinc", "kotlin"),
            import_graph=Gap(_NO_IMPORT_GRAPH),
            tree=_KOTLIN_TREE,
            development_server=Gap("no pack is in Kotlin; its servers are production servers"),
            resolved="maven",
            stand_ins=_JVM_STAND_INS,
            refusal_not_given=_JVM_REFUSAL,
            test_starts=_JVM_TEST_STARTS,
            more_than_expected=_JVM_MORE_THAN_EXPECTED,
            assertion_failed=_JVM_ASSERTION,
            assertion_lines=_JVM_CHECKS,
            type_declarations=_KOTLIN_TYPES,
            fresh_store=_JVM_FRESH_STORE,
            through_a_proxy=_JVM_PROXY,
        ),
        LanguageSupport(
            name="csharp",
            suffixes=(".cs",),
            manifests=("*.csproj", "*.fsproj", "*.sln", "Directory.Build.props", "Directory.Packages.props",
                       "global.json", "NuGet.config"),
            lockfiles=("packages.lock.json",),
            installed=(),
            installed_beside={},
            build_output_beside={"bin": ("*.csproj", "*.fsproj"), "obj": ("*.csproj", "*.fsproj")},
            build_output_by_name=(),
            test_files=(r"Tests?\.cs$",),
            check="csharp",
            test_totals=("dotnet",),
            runtime_version=Gap(_NO_RUNTIME_PIN),
            docs="nuget",
            sandbox_toolchain="dotnet",
            executables=("dotnet",),
            import_graph=Gap(_NO_IMPORT_GRAPH),
            tree=_CSHARP_TREE,
            development_server=Gap("Kestrel is a production server; `dotnet watch` is read in no source"),
            package_cache=("NUGET_PACKAGES", ".nuget/packages"),
            resolved="nuget",
            restores_when_it_starts=True,
            stand_ins=(
                r"\bnew\s+Mock<\s*(?P<name>\w+)\s*>",
                r"\bSubstitute\.For<\s*(?P<name>\w+)\s*>",
                r"\bA\.Fake<\s*(?P<name>\w+)\s*>",
            ),
            refusal_not_given=(
                r"Expected:\s*(?P<expected>4\d\d|BadRequest|UnprocessableEntity|UnprocessableContent|Conflict|NotFound"
                r"|Unauthorized|Forbidden)\s+Actual:\s*(?P<got>[23]\d\d|OK|Created|NoContent|Accepted|Found|Redirect)\b",
                r"No exception was thrown",
                *_EXPECTED_GOT,
            ),
            test_starts=(
                r"\[(?:Fact|Theory|Test|TestMethod|TestCase)\b[^\]]*\](?:\s*\[[^\]]*\])*\s*public\s+"
                r"(?:async\s+)?(?:void|[A-Z][\w.]*(?:<[^>]*>)?)\s+(?P<name>\w+)\s*\(",
            ),
            more_than_expected=(
                # xUnit and MSTest: Assert.Equal(1, items.Count); NUnit: Assert.That(items.Count, Is.EqualTo(1)).
                r"Expected:\s*<?(?P<expected>\d+)>?\s+(?:Actual|But was):\s*<?(?P<got>\d+)>?",
                r"Assert\.(?:Single|Empty)\(\) Failure",
                r"Expected: <empty>\s+But was:",
                # FluentAssertions.
                r"to contain (?P<expected>\d+) item\(s\), but found (?P<got>\d+)",
                r"to be empty, but found",
                *_COUNT_EXPECTED_GOT,
            ),
            assertion_failed=_CSHARP_ASSERTION,
            assertion_lines=_CSHARP_CHECKS,
            type_declarations=_CSHARP_TYPES,
            fresh_store=(
                "With xUnit, the test class's constructor (run before each test) builds the store on a fresh folder "
                "under `Path.GetTempPath()` and `Dispose` deletes it; NUnit's `[SetUp]` and MSTest's "
                "`[TestInitialize]` do the same."
            ),
        ),
        LanguageSupport(
            name="ruby",
            suffixes=(".rb",),
            manifests=("Gemfile", "*.gemspec", "Rakefile", "config.ru", ".rspec"),
            lockfiles=("Gemfile.lock",),
            installed=(),
            installed_beside={"vendor": ("Gemfile",), ".bundle": ("Gemfile",)},
            build_output_beside={},
            build_output_by_name=(),
            test_files=(r"_spec\.rb$", r"_test\.rb$"),
            check=Gap("no checker finds an undefined name in Ruby without running it; its tests are the check"),
            test_totals=("rspec", "minitest"),
            runtime_version=Gap(_NO_RUNTIME_PIN),
            docs="rubygems",
            sandbox_toolchain="ruby",
            executables=("ruby", "bundle", "gem", "rake", "rails", "rspec"),
            import_graph=Gap(_NO_IMPORT_GRAPH),
            tree=_RUBY_TREE,
            development_server="ruby",
            package_cache=Gap("not measured: where bundler keeps its gems is set by the pack's install"),
            resolved="bundler",
            stand_ins=(
                r"\b(?:instance_double|class_double|object_double)\(\s*['\"]?(?P<name>[\w:]+)",
                r"\ballow(?:_any_instance_of)?\(\s*(?P<name>[\w:.@]+)\s*\)\.to\s+receive\(\s*:(?P<attr>\w+)",
                r"\b(?P<name>[A-Z][\w:]*)\.stubs?\(?\s*:(?P<attr>\w+)",
            ),
            refusal_not_given=(
                rf"status code\D{{0,40}}{_REFUSED}\D{{0,40}}but it was\D{{0,40}}{_SERVED}",
                rf"Expected response to be a <{_REFUSED}[^>]*>, but was a <{_SERVED}",
                rf"expected:\s*{_REFUSED}\s+got:\s*{_SERVED}\b",
                r"but nothing was raised",
                *_EXPECTED_GOT,
            ),
            test_starts=(
                r"(?m)^[ \t]*(?:it|specify|scenario|test)\s*\(?\s*(?P<q>['\"])(?P<name>.*?)(?P=q)",
                r"(?m)^[ \t]*def\s+(?P<id>test_\w+)",
            ),
            # A later `def` of one name in one class replaces the earlier (a class written twice is reopened, not
            # replaced, so it is not read here).
            replaced_by_a_redefinition=(r"^[ \t]*def[ \t]+(?:self\.)?(?P<name>\w+)(?![\w?!=])",),
            more_than_expected=(
                # RSpec's eq and minitest's assert_equal.
                r"expected:\s*(?P<expected>\d+)\s+got:\s*(?P<got>\d+)\b",
                r"Expected:\s*(?P<expected>\d+)\s+Actual:\s*(?P<got>\d+)\b",
                r"expected:\s*\[\]\s+got:\s*\[",
                r"(?i:expected) \[[^\n]*\] to be empty",
                r"expected collection contained:",
                *_COUNT_EXPECTED_GOT,
            ),
            assertion_failed=_RUBY_ASSERTION,
            assertion_lines=_RUBY_CHECKS,
            type_declarations=Gap("its source declares no types"),
            fresh_store=(
                "With RSpec or Minitest, `before` (or `setup`) makes a fresh folder with `Dir.mktmpdir` and points the "
                "store at it (`ENV[\"DATA_DIR\"]` set before the store is built), and `after` (or `teardown`) "
                "removes it."
            ),
            setting_read_at_load=(r"^[A-Za-z_]\w*\s*=(?!=)[^\n]*\bENV\b",),
        ),
        LanguageSupport(
            name="php",
            suffixes=(".php",),
            manifests=("composer.json", "phpunit.xml", "phpunit.xml.dist", "phpstan.neon"),
            lockfiles=("composer.lock",),
            installed=(),
            installed_beside={"vendor": ("composer.json",)},
            build_output_beside={},
            build_output_by_name=(),
            test_files=(r"Test\.php$",),
            check="php",
            test_totals=("phpunit",),
            runtime_version=Gap(_NO_RUNTIME_PIN),
            docs="packagist",
            sandbox_toolchain="php",
            executables=("php", "composer"),
            import_graph=Gap(_NO_IMPORT_GRAPH),
            tree=_PHP_TREE,
            development_server="php",
            package_cache=Gap("Composer installs into `vendor/` in the project, which the delivered copy carries"),
            resolved="composer",
            stand_ins=(
                r"\b(?:createMock|createStub|createPartialMock|getMockBuilder|mock|partialMock|spy)\(\s*\\?(?P<name>[\w\\]+)::class",
            ),
            refusal_not_given=(
                rf"Expected response status code \[{_REFUSED}\] but received {_SERVED}",
                rf"Failed asserting that {_SERVED} (?:is identical to|matches expected) {_REFUSED}\b",
                r"Failed asserting that exception of type \"[^\"]+\" is thrown",
                *_EXPECTED_GOT,
            ),
            test_starts=(
                r"function\s+(?P<name>test\w*)\s*\(",
                r"(?:#\[Test\]|@test\b)[\s\S]{0,200}?function\s+(?P<id>\w+)\s*\(",
                r"(?m)^[ \t]*(?:it|test)\(\s*(?P<q>['\"])(?P<name>.*?)(?P=q)",
            ),
            more_than_expected=(
                # PHPUnit's assertCount, assertSame and assertEmpty; Laravel's assertDatabaseCount.
                r"actual size (?P<got>\d+) matches expected size (?P<expected>\d+)",
                r"Failed asserting that (?P<got>\d+) (?:is identical to|matches expected) (?P<expected>\d+)\b",
                r"Failed asserting that an array is empty",
                r"expected entries count of (?P<expected>\d+)\. Entries found: (?P<got>\d+)",
                *_COUNT_EXPECTED_GOT,
            ),
            assertion_failed=_PHP_ASSERTION,
            assertion_lines=_PHP_CHECKS,
            type_declarations=_PHP_TYPES,
            keyed_literal=KeyedLiteral("[", "]", r"""(["'])(?P<key>[A-Za-z_]\w*)\1\s*=>""", keywords=False),
            fresh_store=(
                "With PHPUnit, `setUp()` builds the store on a fresh folder under `sys_get_temp_dir()` "
                "(`putenv(\"DATA_DIR=...\")` before it is built) and `tearDown()` removes it; with Laravel, the "
                "`RefreshDatabase` trait gives each test an empty database."
            ),
            setting_read_at_load=(
                r"^\$\w+\s*=(?!=)[^\n]*(?:\bgetenv\s*\(|\$_ENV\b|\$_SERVER\b)",
                r"^(?:define\s*\(|const\s+\w+\s*=)[^\n]*(?:\bgetenv\s*\(|\$_ENV\b|\$_SERVER\b)",
            ),
        ),
    )


LANGUAGES: tuple[LanguageSupport, ...] = _rows()


def language(name: str) -> LanguageSupport | None:
    """The row for a pack's `language`, or None."""
    return next((row for row in LANGUAGES if row.name == str(name or "").lower()), None)


#: Folders a tool fills that belong to no one language: version control, the sandbox's own caches (HOME points into
#: the workspace, see `sandbox._child_environment`) and infrastructure state.
#: `~` is a home that could not be worked out. Measured (M2.54), in six runs: a test started the product with nothing
#: but its own settings in the environment, no HOME and no user record to read one from, and the server made its home
#: folder, a socket in it, under that name inside the product.
TOOL_FOLDERS = frozenset({".git", ".hg", ".svn", ".agent-home", ".terraform", "~"})

#: Folders a package manager or interpreter fills, in any language, known by name alone: never written by hand.
INSTALLED = frozenset({name for row in LANGUAGES for name in row.installed})

#: The one shared set of folders that are never the product's code, whatever the language: every listing, check and
#: copy starts from it and adds only what its own job needs.
NOT_THE_PRODUCT = TOOL_FOLDERS | INSTALLED

#: What marks a folder as an environment or a place packages are installed into, whatever it is called: the file an
#: environment tool writes at its root, and the record an installer leaves beside each package.
_ENVIRONMENT_FILES = ("pyvenv.cfg", "conda-meta")
_PACKAGE_RECORD_SUFFIX = ".dist-info"
#: The file of that record naming every file the package put beside it.
_PACKAGE_FILES = "RECORD"
#: Where an environment keeps its packages, by the folder that leads there.
_PACKAGES_INSIDE = {"lib": "python*/site-packages", "lib64": "python*/site-packages", "Lib": "site-packages"}


def _mostly_packages(here: Path, names: list[str]) -> bool:
    """Whether installers put most of what `here` holds there, by the records they left; a record beside the
    product's own files (a package built in place) makes no folder of installs."""
    records = [name for name in names if name.endswith(_PACKAGE_RECORD_SUFFIX)]
    if not records:
        return False
    installed: set[str] = set()
    for record in records:
        try:
            lines = (here / record / _PACKAGE_FILES).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        installed.update(line.split("/", 1)[0].split(",", 1)[0] for line in lines)
    others = [name for name in names if name not in records]
    return bool(installed) and 2 * sum(name in installed for name in others) >= len(others)


def holds_installs(folder: str | Path) -> bool:
    """Whether `folder` is an environment or holds installed packages, by what is in it rather than by its name.

    Measured (M2.59): an agent made a second environment inside the project under a name no list held and deleted its
    marker file; 506 files of it were committed, and the type check raised six defects in the packaged installer's own
    code, which took 23 minutes. So the packages inside are looked for as well as the marker.
    """
    here = Path(folder)
    try:
        names = os.listdir(here)
    except OSError:
        return False
    if any(name in _ENVIRONMENT_FILES for name in names) or _mostly_packages(here, names):
        return True
    return any(any((here / name).glob(_PACKAGES_INSIDE[name])) for name in names if name in _PACKAGES_INSIDE)


def is_installed(parent: str | Path, name: str, siblings: Iterable[str] = ()) -> bool:
    """Whether the folder `name` under `parent`, beside the files `siblings`, is a tool's and not the product's: by its
    name, by the manifest beside it, or by what it holds. The one question every reader of a product asks."""
    return name in NOT_THE_PRODUCT or is_generated(name, siblings) or holds_installs(Path(parent, name))


def install_folders(root: str | Path) -> list[Path]:
    """Each folder under `root` that only its content shows to be an environment or installed packages."""
    found: list[Path] = []
    for directory, folders, files in os.walk(root, onerror=lambda _: None):
        kept = []
        for name in sorted(folders):
            if name in NOT_THE_PRODUCT or is_generated(name, files):
                continue
            if holds_installs(Path(directory, name)):
                found.append(Path(directory, name))
            else:
                kept.append(name)
        folders[:] = kept
    return found


#: Folders a build usually writes, skipped by name by the listings that always skipped them.
BUILT_BY_NAME = frozenset({name for row in LANGUAGES for name in row.build_output_by_name})


def _merged(*mappings: Mapping[str, tuple[str, ...]]) -> dict[str, tuple[str, ...]]:
    merged: dict[str, tuple[str, ...]] = {}
    for mapping in mappings:
        for folder, markers in mapping.items():
            merged[folder] = tuple(dict.fromkeys((*merged.get(folder, ()), *markers)))
    return merged


#: A folder a tool fills or a build writes, known by the manifest beside it (file-name globs).
GENERATED_BESIDE: dict[str, tuple[str, ...]] = _merged(
    *(row.installed_beside for row in LANGUAGES), *(row.build_output_beside for row in LANGUAGES))


def is_generated(name: str, siblings: Iterable[str]) -> bool:
    """Whether a folder called `name`, beside files called `siblings`, is a tool's or a build's, not the project's."""
    markers = GENERATED_BESIDE.get(name)
    return bool(markers) and any(fnmatch.fnmatchcase(sibling, marker) for sibling in siblings for marker in markers)


#: Every manifest and build file, as file-name globs.
MANIFESTS = tuple(dict.fromkeys(glob for row in LANGUAGES for glob in row.manifests))
#: Every lock file, by name.
LOCKFILES = tuple(dict.fromkeys(name for row in LANGUAGES for name in row.lockfiles))
#: Every language's test file conventions, as one alternation.
TEST_FILE_PATTERNS = tuple(dict.fromkeys(pattern for row in LANGUAGES for pattern in row.test_files))


def is_manifest(relative_path: str) -> bool:
    """Whether a path names a manifest or build file of some language."""
    name = str(relative_path or "").replace("\\", "/").rsplit("/", 1)[-1]
    return any(fnmatch.fnmatchcase(name, glob) for glob in MANIFESTS)


def checking_modules(executable: str) -> frozenset[str]:
    """The modules `executable` runs by name that only check code, from each language that runs it (`checking_modules`)."""
    return frozenset(module for row in LANGUAGES if executable in row.executables
                     and not isinstance(row.checking_modules, Gap) for module in row.checking_modules)


def image_of(row: LanguageSupport) -> str | None:
    """The sandbox image a row's toolchain is built into, or None for a gap."""
    if isinstance(row.sandbox_toolchain, Gap):
        return None
    from app.stacks.packs import _sandbox

    return _sandbox.PLAYWRIGHT_IMAGE if row.sandbox_toolchain == "node" else _sandbox.built_image(row.sandbox_toolchain)


def language_of_files(root: str | Path, most_files: int = 2000) -> LanguageSupport | None:
    """The row most of a workspace's own source files are written in, or None when it holds none.

    For a workspace with no pack record (a run started from an earlier product): chosen by its executable alone, its
    `sh start.sh` ran in a bare image with no toolchain. Hidden folders and installed or built ones are not counted.
    """
    counts: dict[str, int] = {}
    by_suffix = {suffix: row.name for row in LANGUAGES for suffix in row.suffixes}
    seen = 0
    for _folder, folders, files in os.walk(Path(root)):
        # Pruned before they are entered: an installed tree is the largest part of a workspace.
        folders[:] = [f for f in folders if not f.startswith(".") and f not in NOT_THE_PRODUCT and f not in BUILT_BY_NAME
                      and not holds_installs(Path(_folder, f))]
        for file in files:
            name = by_suffix.get(Path(file).suffix.lower())
            if name:
                counts[name] = counts.get(name, 0) + 1
                seen += 1
        if seen >= most_files:
            break
    if not counts:
        return None
    return language(max(sorted(counts), key=lambda name: counts[name]))


def image_for_executable(executable: str) -> str | None:
    """The image the table names for a command run by `executable`, or None when no row names that executable."""
    row = next((row for row in LANGUAGES if executable in row.executables), None)
    return image_of(row) if row is not None else None


def declared_image_variable(executable: str) -> str | None:
    """The variable an operator declares the image of `executable`'s toolchain by (`SANDBOX_<toolchain>_IMAGE`, as
    `SANDBOX_NODE_IMAGE`), or None when no row names that executable or its row's toolchain is a gap."""
    row = next((row for row in LANGUAGES if executable in row.executables), None)
    if row is None or isinstance(row.sandbox_toolchain, Gap):
        return None
    return f"SANDBOX_{row.sandbox_toolchain.upper()}_IMAGE"


def proxy_environment(host: str, port: str, environment: Mapping[str, str]) -> dict[str, str]:
    """The variables every toolchain reads a proxy at `host`:`port` from beyond `HTTP(S)_PROXY` (`through_a_proxy`),
    each added after what `environment` already holds in it, and once however many languages share it."""
    out: dict[str, str] = {}
    for row in LANGUAGES:
        if isinstance(row.through_a_proxy, Gap):
            continue
        for variable, options in row.through_a_proxy.items():
            value, held = options.format(host=host, port=port), out.get(variable, environment.get(variable, ""))
            if value not in held:
                out[variable] = f"{held} {value}".strip()
    return out


#: Every source suffix a language of the table is written in, in the table's order.
SOURCE_SUFFIXES = tuple(dict.fromkeys(suffix for row in LANGUAGES for suffix in row.suffixes))


def helper_readings_by_suffix() -> dict[str, object]:
    """Per test-file suffix, the pack module that reads a helper in that language (`HELPER_DEFINITIONS`,
    `HELPER_BODY`, `VALUES_MADE_EACH_CALL`)."""
    from app.stacks.packs import _javascript, _python

    readings: dict[str, object] = {".py": _python}
    readings.update({suffix: _javascript for suffix in (".js", ".mjs", ".cjs", ".ts", ".mts", ".tsx", ".jsx")})
    return readings


def readings_before_the_lock_by_suffix() -> dict[str, object]:
    """Per test-file suffix, the pack module that reads what a suite's tests expect, type and narrow by
    (`app.acceptance.read_before_the_lock`); a language with none is not read."""
    from app.stacks.packs import _javascript_before_the_lock

    return {suffix: _javascript_before_the_lock for suffix in (".js", ".mjs", ".cjs", ".ts", ".mts", ".tsx", ".jsx")}


#: How the table's languages write code inside a quoted literal, each pattern with a group `code` (LF.2427,
#: `app.acceptance.suite_against_itself`): `${...}` (JavaScript's templates, Kotlin, Swift's `\(...)` aside), `#{...}`
#: (Ruby, Elixir), and `{...}` in a literal opened with a prefix that formats it (`FORMATTING_PREFIX`: Python's `f`,
#: C#'s `$`). A literal holding none is the same value wherever it is written.
INTERPOLATIONS = (r"\$\{(?P<code>[^{}]*)\}", r"#\{(?P<code>[^{}]*)\}")
FORMATTED = r"\{(?P<code>[^{}]+)\}"
FORMATTING_PREFIX = re.compile(r"(?i)^(?:[rb]?f[rb]?|\$@?|@\$)$")
#: Letters that may open a literal without being a name: Python's `r`, `b`, `u`, `f` and pairs, C#'s `@` and `$`.
LITERAL_PREFIX = re.compile(r"(?i)^(?:[rbuf]|rb|br|rf|fr)$")
#: Words that are a value of their own or join values in the table's languages, never a name a test binds: the
#: literal words (`null`, `None`, `true`, ...) and the keywords an expression is written with.
VALUE_WORDS = frozenset({
    "true", "false", "True", "False", "TRUE", "FALSE", "null", "nil", "None", "undefined", "NaN", "Infinity",
    "not", "and", "or", "in", "is", "of", "typeof", "instanceof", "await", "async", "return", "yield", "if", "else",
    "elif", "then", "do", "unless", "var", "let", "const", "val", "def", "fn", "func", "function", "lambda",
    "new", "void", "pass", "assert", "mut", "as",
})


#: Any lock file's name, for a pattern over a path.
LOCKFILE_PATTERN = "|".join(re.escape(name) for name in LOCKFILES)

__all__ = [
    "holds_installs", "install_folders", "is_installed",
    "BUILT_BY_NAME", "GENERATED_BESIDE", "Gap", "INSTALLED", "LANGUAGES", "LOCKFILES", "LOCKFILE_PATTERN",
    "LanguageSupport", "MANIFESTS", "NOT_THE_PRODUCT", "TEST_FILE_PATTERNS", "TOOL_FOLDERS", "TreeReading",
    "helper_readings_by_suffix", "image_for_executable", "readings_before_the_lock_by_suffix",
    "image_of", "is_generated", "is_manifest", "language",
]
