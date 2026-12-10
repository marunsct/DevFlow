# Product quality versus an expert-built version (harness 15fb1e8)

Date: 2026-12-10. Method: one delivered product per family read in full (code, unit tests, README, start script, page, DELIVERY-NOTES, ledger row). Three products were also run by hand on a few inputs next to the brief's (csvsum, wordstats). No reference was built; "expert" means what a Fable-class engineer would hand over from the same brief. Paths are under `/tmp/claude-1000/s/287417583506/scratchpad/fable-pack/products/`.

## Summary

All 15 runs pass every hidden test, and the core code is mostly sound: SQL is parameterised, passwords and tokens are hashed properly, the page escapes its output. The gap to an expert is not in the tested behaviour. It is in five places:

1. **The README** is worse than the code in 9 of 15 products, mostly because of text the harness appends at release.
2. **What ships around the code**: test-rig files, a foreign service in a library, harness-internal prose.
3. **Behaviour next to the brief's stated cases**: tracebacks, unvalidated inputs, unreadable common files.
4. **Known gating findings ship under the verdict "delivered"**.
5. **Tests are large but not strong**: unit tests are 1.3 to 6.4 times the source, yet the locked suite's mutation score is 0.42 to 0.82 on the service families.

| Family | Run read | Verdict | Code | Tests | README / handoff |
|---|---|---|---|---|---|
| fullstack-bookmarks-py | run-ec357203 | Below | Slightly below | Below (page tests never run) | Below |
| tasks-api | run-8af827d4 | Below (code on par) | On par, security above average | Volume high, one flaky test skipped | Well below |
| notes-api | run-82aa4dcd | On par | On par | On par, oversized | Slightly below |
| notes-api-js | run-20f93f1c | Slightly below | Slightly below (duplication, ignored parameter) | 4 tests skipped at release | Below |
| shortlinks-api | run-30d45507 | Below | Below (unvalidated chosen code) | On par | Below |
| csvsum-cli | run-616d4d3b | Below on real files | Readable but clumsy | Oversized, coupled to layout | Above the other products, over-specified |
| wordstats-cli | run-18ec691d | Below | On par for the stated cases | On par | Well below |
| textkit-lib | run-bd277390 | Below (library itself on par) | On par | On par | Well below (ships a foreign web service) |

No family is above an expert version. The sibling textkit run (run-d7b97c1f) is on par in every respect, so the textkit gap is a harness accident, not a model limit.

## Per-family evidence

### fullstack-bookmarks-py (run-ec357203): below

- **Page unit tests never run.** `bookmarks/tests/test_page.test.js` sits outside the pattern in `vite.config.ts` (`tests/client/**`), and `npm test` uses `--passWithNoTests`. `test-results/unit-page.xml` records `tests="0"`. The milestone review raised it twice as major and the security review raised it again; the run still shipped as "delivered".
- **The README states the opposite.** It says the page tests live in `tests/client/`, which does not exist. It also has two `## Configuration` sections, the second cut mid-word ("does not re"), and refers to "the harness's launcher".
- **Starting a Python service needs Node.** `start.sh` runs `node scripts/serve-acceptance.mjs`, which runs a Vite build and then uvicorn. An expert would serve a static page and `exec uvicorn`. The Dockerfile does this correctly, so the product has two different start paths.
- **Rig files in the product**: `playwright.setup.mjs` (924 lines), `scripts/suite-server.mjs` (206), `scripts/unit-tests.mjs` (76), against 777 lines of product source.
- **Dead and duplicated code**:
  - `normalizeFilterTag` returns its argument.
  - `storage.db_path` is unused; `AsyncIterator` is an unused import.
  - `_supports_returning` keeps a fallback for SQLite older than 3.35.
  - `/static` duplicates the `/src` mount.
  - `styles.css` defines `--space-1..3` twice with different values (0.25rem, then 8px) and keeps two colour token sets.
  - `main.js` mixes `var` and `const`.
- **Page behaviour**:
  - A failed list load or delete shows nothing.
  - A server 422 always says "Enter a title".
  - Focus jumps to the filter field after a delete.
  - "Bookmark saved" is never cleared.
- **Good**: the layout is clean (`test-results/page-desktop.png`), labels and live regions are present, text is set with `textContent`, SQL is parameterised.

### tasks-api (run-8af827d4): code on par, handoff well below

- **Code is good on security**: PBKDF2 at 600,000 rounds with a per-account salt, constant-time compare, tokens stored as SHA-256, equal work for unknown usernames, ownership enforced in SQL.
- **Code weaknesses**:
  - The same validator is copied three times in `main.py`.
  - `get_conn` and `auth_owner` are never used.
  - `Response` is imported under two names.
  - Passwords are stripped of surrounding whitespace.
  - Tokens never expire (the brief is silent).
  - Schema-version handling is more than the product needs.
- **README** (`tasks-api/README.md`, 69 lines):
  - The configuration table has an empty meaning column.
  - "What it serves" is 19 rows of method, path and status with no description.
  - "Scope cuts" is 16 near-identical lines of harness-internal text, several cut mid-word. It tells the reader AC-5, AC-6, AC-19 and others are "not delivered", while the code implements them and the hidden suite passes 10 of 10.
- **The model's own, better README** sits unlinked at `tasks_api/README.md`. It opens with "A single-user task tracker", which is wrong for a multi-user product.
- **Tests**: 1,900 lines of unit tests for 586 lines of source. A 303-line timing test failed three times at release and was marked `skip`.

### notes-api (run-82aa4dcd): on par

- Three small modules, one validator, a correct 404 for a non-integer id, and a guard for ids beyond 64 bits.
- An expert would hold one connection helper instead of opening a connection and setting three pragmas on every call, and would use a row factory. These are small.
- README: says `DATA_DIR` is required while `start.sh` gives it a default. Its appended Configuration row reads "127.0.0.1 when unset, per the harness script | , read by the harness's start.sh only".
- DELIVERY-NOTES list praise as open problems, for example "The suite was locked with this still open: AC-13 ... This is comprehensive and well-designed."

### notes-api-js (run-20f93f1c): slightly below

- `createApp(dataDir)` is called with the directory but ignores it and reads `process.env.DATA_DIR` (`src/app.js` line 15). The design review noted the contradiction and left it open.
- About 20 lines of body validation are duplicated between POST and PUT.
- The store is changed in memory before the file write. A failed write answers 500 but leaves the note in memory.
- Four unit tests about non-object bodies were skipped at release ("set aside"). Nobody decided whether the product or the tests were wrong.
- README configuration rows are garbled: "| `PORT` | . Must be set to a positive integer port number | , required, no |". The route table lists probe paths such as `/notes/999999` and `/unknown`.
- A 206-line `suite-server.mjs`, a Playwright configuration and a Playwright dependency ship with a JSON service.

### shortlinks-api (run-30d45507): below

- **A chosen code is not validated at all** (`LinkCreate.code: Optional[str]`, no validator). By reading, an empty code, a code containing `/` or a very long code is stored and listed but can never be followed or deleted. An expert would restrict the code to a short set of URL-safe characters. The brief is silent and the intake answered "as the brief states it, nothing added".
- The service has two construction paths: `lifespan` for the real service and `create_app` for the unit tests. The unit tests therefore do not exercise the production start path.
- The insert code is written twice. The redirect does an update and then a select where one statement would do.
- README configuration cells are cut mid-word: "none - the application raises a RuntimeError and uvicorn exi".

### csvsum-cli (run-616d4d3b): below on real files

Run by hand:

- **A cell with a leading space makes a numeric column text.** `Milk, 3` turns `price` into a text column with "distinct: 3".
- **A short row's missing cell is not counted as empty.**
- **Float noise is shown to a person**: `total: 0.30000000000000004, average: 0.15000000000000002`. The specification and README insist it "never rounds".
- **A Latin-1 file is refused** with "cannot read". Such files are common in shop and supplier exports.

Structure: `detect_delimiter` lives in `summarize.py` but is used by `reader.py`, with a `TYPE_CHECKING` workaround for the cycle. There are unused imports, an `OrderedDict` import inside a function, and comments carrying specification step numbers and ids ("Step 1, 3, 4, 5, 6, 8", "ERR-10").

README: complete and accurate, the best of the eight, but it reads as a specification. Its appended "Using it" section shows only four failing invocations.

Tests: 1,581 unit lines for 374 source lines. Many assert JSON key order and exact line positions.

### wordstats-cli (run-18ec691d): below

- **Tracebacks on inputs next to the stated one.** `python -m wordstats .` raises `IsADirectoryError`; undecodable bytes on standard input raise `UnicodeDecodeError`. The code documents this as intended: "Other OSError subclasses ... propagate uncaught per ADR-04".
- `--top -3` prints nothing and exits 0. An expert would refuse it as a usage error.
- Docstrings narrate the build history: 20 lines in `main` on why `print` must not be used.
- README (40 lines) never shows a normal run or its output. "Using it" lists six commands, five of them error cases. "Faulty tests" is harness dispute text cut mid-sentence. It asks for a virtual environment and pytest to "run" a standard-library tool.

### textkit-lib (run-bd277390): library on par, delivery below

- `textkit.py` (118 lines) is correct and clear. It has no type hints and long docstrings.
- **The product ships another product.** The directory contains a `tasks_api/` package with an `http.server` service, a `start.sh` that launches it, a `requirements.txt` pinning `bcrypt==4.3.0` for a "standard library only" library, an empty `text_toolkit_library/` package and a `textkit.egg-info/` folder.
- **The README does not describe the library.** It tells the reader to "start it; it stays running" and documents `DATA_DIR`. None of the four functions is named.
- **Cause**: the setup stage replayed a proven setup of kind `http_api` (`.harness/stack-pack.json`: `"pack": "proven-setup"`, `"kind": "http_api"`).
- **Every later stage saw it and let it pass.** The sprint plan says "leftovers from a different product ... not touched", and the milestone review says "which the harness owns". The release notes complain that "the product serves through a development server". One of the three mutation probes was spent on the stub.
- The kind guard for replays (LF.2121) is present in 15fb1e8 and did not prevent this.

## Harness-level causes, ranked by quality cost

### 1. The release step appends machine-made README sections (build-now)

`src/app/stacks/release_docs.py` (`complete_the_handoff`, `_the_configuration`, `_the_using_section`, `name_the_scope_cuts`) adds text to the README by pattern-matching the specification and the contract probes.

Evidence:
- Garbled or cut configuration rows in 5 of 15 READMEs (run-20f93f1c, run-30d45507, run-82aa4dcd, run-ec357203, run-bd277390). The cause is fixed cuts at 60 and 160 characters and a leading ", " left after a token is removed.
- Status-only route tables with duplicates and probe paths (run-8af827d4, run-20f93f1c).
- "Using it" made of error-case probes (run-18ec691d, run-616d4d3b).
- A second `## Configuration` heading (run-ec357203).
- "Scope cuts" and "Faulty tests" filled with dispute text cut mid-word (run-8af827d4, run-18ec691d).
- The word "harness" in three product READMEs.

Proposed change:
- Stop appending. At release, one writing call produces the README from the final code and the locked contract, to a fixed outline: what it is, how to run it, one real example with its output, the interface with a meaning for each entry, configuration, how to test.
- The existing checks become verify-only: commands exist, every route, command or function is named, variables match what the code reads. A failure is a finding sent back to the writer, not a patch.
- Never cut text at a character count; drop the row instead.
- Cuts and faulty tests go to DELIVERY-NOTES only. The README carries at most one plain line per undelivered criterion.
- Add a test that a README never contains the word "harness" or a table cell that starts with a comma or a full stop.

### 2. A setup replayed from another product, and nobody may remove it (build-now)

Evidence: run-bd277390 (textkit) as above.

The proven-setup library on the worker holds `http_api` entries whose names differ from the library entries only in wording: "framework-none-standard-library-http-server-testing-pytest" against "framework-none-plain-python-3-package-on-the-standard-library". `canonical_key_of` (`src/app/stacks/custom_setup.py`) maps "standard library" to the framework `stdlib` for both. `_of_this_kind` returns every entry when the kind is unknown, and `product_kind` tests `http_api` before `library`. I did not trace which of these let the entry through; that needs a reproduction with this run's stack record.

Proposed change:
- Reproduce with the run's stack record and fix the key or kind path. A replay with an unknown kind should be refused, not allowed.
- A release check, agnostic to stack: every top-level package and every manifest dependency must be imported by the product or its tests, or named in the specification's file plan. Otherwise it is removed, or the release is held.
- When a stage writes that the workspace holds another product's files, that is a harness finding that stops the sprint, not a note.
- The mutation probe only changes files the specification's file plan names.

### 3. "As the brief states it, nothing added" removes ordinary engineering defaults (measure-first)

`ASKING_RULE` and `LITERAL` in `src/app/agents/assumptions.py` (the `INTAKE_ASKS_FIRST` switch, with `BRIEF_OVER_SPEC_ADDITIONS`) answer every silent point with the brief's literal words. The specification then turns silence into a decision not to handle the case.

Evidence:
- wordstats: "propagate uncaught per ADR-04", giving tracebacks (run-18ec691d).
- shortlinks: a chosen code is unrestricted (run-30d45507).
- csvsum: whitespace cells, short rows, non-UTF-8 files and unrounded floats (run-616d4d3b).
- wordstats: `--top` with a negative number.

None of these would contradict the brief if handled.

Proposed change:
- Keep the literal rule for behaviour the brief states. Add one always-on class of default for what it does not state: a failure never shows a stack trace or an unhandled server error; a value outside the stated form is refused, not stored; output meant for a person is formatted for reading while machine output stays exact.
- Extend the existing edge probe to send inputs next to the stated ones (a directory, undecodable bytes, an empty or oversized value) and raise a finding on any crash.
- Measure it with a small second set of hidden "next to the brief" tests per family. The current hidden tests cannot see this gap. The rule was introduced to stop false acceptances, so confirm that rate does not rise.

### 4. Known gating findings and skipped tests ship as "delivered" (build-now)

Evidence:
- run-ec357203: the page suite collected 0 tests. It was raised as major by the milestone review twice, then "filtered below its severity" to minor, and the verdict is "delivered".
- Unit tests failing at release are marked `skip` and shipped: run-8af827d4 (1 test), run-20f93f1c (4 tests).

Proposed change:
- A unit runner that collects zero tests while test files exist is a blocking finding.
- Prevent it at the write: when a test file is written outside the pattern the runner collects (the harness owns that pattern), refuse the write and name the right folder.
- Remove `--passWithNoTests` once any test file exists.
- Any test skipped at release makes the verdict "delivered with cuts". Each skip records a decision, product wrong or test wrong, in the same way the locked-suite dispute already does.

### 5. Test rig and process residue inside the product tree (build-now for the start path, measure-first for the rest)

Evidence:
- run-ec357203: `start.sh` runs `serve-acceptance.mjs`, so the acceptance server is the production start.
- `playwright.setup.mjs` (924 lines), `suite-server.mjs` (206 lines) and Playwright as a dependency of JSON services (run-20f93f1c).
- "Kept by the harness" headers in product files.
- Specification ids in product comments: "ERR-10", "ADR-04", "Step 4".
- `egg-info` and `test-results` folders shipped.

Proposed change:
- Build now: a release check that the documented start command runs without any rig file present. Rig files move under one clearly named folder that the start script may not reference. Build output and test output are excluded from the handoff.
- Measure first: extend `remove_thinking_aloud` to strip specification and decision ids from product comments and docstrings. Measure with a count of such ids per release.

### 6. No clean-up pass, so duplication and dead code ship (measure-first)

Evidence:
- Triplicated validators (run-8af827d4).
- Duplicated validation and an ignored parameter (run-20f93f1c).
- Duplicated insert code (run-30d45507).
- Identity function, unused helpers, conflicting CSS tokens (run-ec357203).
- Unused imports (run-616d4d3b, run-ec357203).

The security review listed the dead import as "Info" and nothing acted on it.

Proposed change:
- Build now, through each stack pack's own linter table: unused imports and unused definitions are fixed automatically at release where the tool can do it safely.
- Measure first: one "simplify" stage after acceptance is green, limited to removing duplication and dead code. It is kept only if the locked suite and the unit tests stay green, and reverted otherwise. Measure source lines and duplicate blocks against the time added.

### 7. Unit tests are large and coupled to the implementation (measure-first)

Evidence:
- The ratio of unit-test lines to source lines has a median near 3.2 and a maximum of 6.4 (run-f43ad96b).
- Tests assert key order, trailing newlines and helper functions (`tests/test_render.py` in run-616d4d3b).
- A 303-line timing test proved flaky and was skipped (run-8af827d4).
- Locked-suite mutation scores on the service families are 0.42 to 0.82 (ledger `mutation_score`). Surviving changes are listed in the notes instead of being closed.

An expert writes about one line of test per line of source, through the public interface.

Proposed change:
- Guidance to test through the product's public interface, with no test of wall-clock time.
- Each surviving mutation in the product's own files gets one targeted test before release, or is recorded as equivalent.
- Measure mutation score, test lines, and the token and time cost of the test stages. Runs take 55 to 174 minutes and 3 to 11 million input tokens for products of 150 to 780 lines; test writing and repair are a large part of that.

### 8. DELIVERY-NOTES carry noise that hides the real cuts (build-now)

Evidence:
- run-82aa4dcd lists five reviewer compliments as "locked with this still open".
- run-8af827d4 has 13 "specification says opposite things" lines, mostly about files the harness owns, and the same deferral sentence 14 times.
- run-ec357203's real gating finding is the third of eleven notes.

Proposed change: record a suite-review note only when it names a required change. Remove duplicate notes. Order by severity. Exclude contradictions about harness-owned files.

### 9. Pages fail silently (measure-first)

Evidence: run-ec357203 `src/main.js` has no failure path on load or delete, and its 422 message is wrong. The page probe already captures a "requests fail" snapshot in `playwright.setup.mjs`.

Proposed change: when the failed-state snapshot shows no message beyond the normal state, raise a finding. Measure on the two page families.

### Drop

- The appended "What it serves" status table, the "Using it" list built from probes, and the "Scope cuts" and "Faulty tests" README sections. Cause 1 replaces them.
- Replaying a proven setup into a product whose kind is unknown.
- `--passWithNoTests` in the kept unit-test script once test files exist.

## What an expert-built version would do differently

- **README**: one page written from the finished code, with a real example and its output and no process text.
- **Product tree**: only the product and its tests. The start script runs the product directly.
- **Silent cases**: handle the neighbours of every stated case. No tracebacks, validated identifiers, tolerant input reading, rounded output for people.
- **Size**: roughly half the source for the page product and a third of the unit tests, with each test tied to behaviour through the public interface.
- **Structure**: one validation helper per rule, one construction path for the service, no dead fallbacks.
