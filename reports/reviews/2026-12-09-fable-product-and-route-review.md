# Independent review: five delivered products and the route that built them

2026-12-09. Reviewer: Fable 5.2, read-only. Products: tasks-api-3, textkit-lib-3, notes-api-hono-8, web-todo-react-2, csvsum-cli-3.

## Summary (10 lines)

1. All five products do what their briefs ask; the product code is small, readable and mostly correct. I found no brief-level failure in the code itself.
2. Two of five ship with a red acceptance suite and a red CI pipeline, caused by a wrong test, not a wrong product (tasks-api: a helper called with the wrong number of arguments; textkit: a mistyped expected value). The harness knew, and each README then tells the customer not to rely on a feature that works.
3. Four of five READMEs are damaged: the top is missing (no title, no description), sections are empty, and the generated Configuration table has nonsense rows (`TOML`, `CFG`, `URL`).
4. Real product bugs found by running: csvsum prints `Total: 0.30000000000000004`, misreads a comma file whose text holds semicolons, loses precision on large integers; and, by reading, it crashes on Python 3.11, which it claims to support.
5. One reported "the suite did not notice a change" in textkit is false: that change fails 15 tests. Likely cause: stale Python bytecode between two same-size changes made within one second.
6. The route is heavy for these sizes: a 16,000 to 22,000 word specification for 45 to 425 lines of code; test code is 5 to 35 times the product code; 42 to 131 minutes a product.
7. Most of that weight is a sound guard for a small model (a locked suite written first, a real start over HTTP, restart tests, mutation checks). Keep those.
8. The waste is in three places: every brief bullet becomes a criterion, so behaviour is tested two or three times; unit tests repeat the acceptance matrix; a wrong locked test costs about an hour and still ships.
9. My route would produce the same products with roughly a third of the tests and a half-page design note, but it relies on fixing a wrong test in seconds, which a small builder cannot be trusted to do.
10. Top three changes: let a judged-wrong test be repaired when an independent check agrees and sweep its twin; check the README mechanically at release; derive fewer, non-overlapping criteria.

What is verified and what is judgement: I ran the Python products' unit and acceptance suites and the notes-api unit suite in throwaway copies, and probed csvsum, textkit and notes-api by hand. web-todo was read only (not run). Statements marked "judgement" are opinion.

Sizes used below (lines; product code / unit tests / acceptance tests / specification words / minutes from first decision to delivery):

| Product | Code | Unit tests | Acceptance | Spec words | Minutes | Reference in `benchmarks/` |
|---|---|---|---|---|---|---|
| textkit-lib-3 | 45 | 483 (76 tests) | 1,066 (94) | 16,229 | 117 | 24 |
| csvsum-cli-3 | 211 | 865 (58) | 325 (11) | 16,123 | 42 | 124 |
| notes-api-hono-8 | 293 | 974 (64) | 437 (10) | 16,240 | 62 | 65 |
| tasks-api-3 | 425 | 1,516 (131) | 2,093 (55) | 22,333 | 131 | 135 |
| web-todo-react-2 | 326 + 236 CSS | 564 | 593 (17) | 18,817 | 125 | 78 |

## Part 1 - The five products

### tasks-api-3 (Flask, SQLite, sign-in)

- **Meets the brief:** yes. Per-user isolation is enforced in SQL (`WHERE id = ? AND user_id = ?`), passwords use salted PBKDF2, tokens are stored only as hashes, and data survives a restart. Unit suite: 131 passed. Acceptance: 54 passed, 1 failed (verified).
- **The one failure is a test bug.** `acceptance/test_signin.py:100` calls `new_account(base_url, username, password)`; `acceptance/helpers.py:86` takes two arguments. It raises `TypeError` before any request. The run spent about an hour on it (`.harness/fix-journal.json`: `app.py` rewritten blind, then two fixers editing unit tests). LF.2101, deployed during this run, should stop a repeat; it did not rescue this run.
- **Consequence that matters:** `README.md` "Scope cuts" says AC-10 (sign-in) is not delivered and "do not rely on" it. Sign-in works. `.github/workflows/tasks-api.yml` runs the acceptance command, so CI is red on the first push.
- **README:** starts mid-document at the PATCH route. Title, overview, sign-up, sign-in and create-item sections are gone. "Running the tests" is an empty heading.
- **Stale delivery note:** `DELIVERY-NOTES.json` says a `time.sleep(0.01)` is still in the sign-up handler. It is not in `tasks_api/app.py`. The note describes a state the later fix pass removed.
- **Edge cases (judgement, all minor):** a password of spaces is refused (the brief says only "empty"); sign-in with a missing field answers 422, not 401; `start.sh` only works when `.venv/` exists in the project; `db.py` has two unused imports.
- **Tests:** behaviour-level and honest. `test_password_storage.py` reads the raw bytes under `DATA_DIR`, which is better than I would have written. But `tests/test_app.py` (93 functions, 1,198 lines, not parametrised) repeats the status matrix the acceptance suite already holds.
- **Open items:** the surviving change at `auth.py` line 31 is a branch the interface cannot reach (a malformed stored hash). Harmless. The six "specification says opposite things" notes are noise (for example two sections both using the words "server process").

### textkit-lib-3 (Python library)

- **Meets the brief:** yes, exactly. 45 lines, no imports. Unit: 76 passed. Acceptance: 93 passed, 1 failed (verified).
- **The failure is a mistyped expectation:** `acceptance/test_ac4_title_case.py:70` expects `title_case("a  b\t\nc") == "A  B\t\tC"`. The same wrong pair was in `test_ac9_title_case.py`; the repair fixed that copy and left this one. The README then says title case is not delivered.
- **False alarm (verified):** the delivery notes say changing line 13 `False` to `True` went unnoticed. Applied by hand, it fails 15 acceptance tests. The line 8 change is truly equivalent. While replaying both I hit the cause I suspect: after the line 13 run, the line 8 change (same file size, same second) reused the first one's compiled bytecode and reported its result. `acceptance/mutation.py` moves the file time forward on restore (`_restore_and_close_the_journal`) but not in `apply`. That the harness hit the same thing is my inference.
- **README:** top missing; says `"²"` is a separator, but `slugify("x²")` returns `"x²"` (verified; `"²".isdigit()` is true). The "Using it" block is garbled text from the contract lines.
- **Size:** 1,549 lines of tests and a 16,229-word specification for four functions. `tests/test_stdlib_only.py` is 139 lines proving that a file with no import statement imports nothing.

### notes-api-hono-8 (TypeScript, Hono)

- **Meets the brief:** yes. 64 unit tests passed (verified); acceptance needs Playwright, not run. Atomic write (temp file then rename), ids never reused, two runtime dependencies.
- **Edge cases (verified by probing):** `{"title":"t","body":5}` answers 201 and stores `body: ""`, silently dropping the value; an object body is refused with the misleading message "request body must be valid JSON"; a corrupt `notes.json` is renamed and the service starts empty with 200 (defensible, but it overwrites an earlier `.corrupt` file); `onError` answers 500 and logs nothing.
- **Structure (judgement):** `createInMemoryStore`, a test double, lives in `src/store.ts` and is imported unused by `src/app.ts`. `start.sh` runs `node src/main.ts`, which needs a recent Node; `package.json` has no `engines` field and the README does not say.
- **README:** a route table, an empty "Note shape" heading, and a "What it serves" table listing only `GET /unknown -> 404`.

### web-todo-react-2 (React, Vite) - read only

- **Meets the brief:** by reading, yes: every named control is present with the right label, filters and local storage work, 495 counted lines.
- **Bugs and gaps (by reading):** `parseStored` returns an empty list if any one stored record is malformed, and the `useEffect` in `App.tsx` then saves that empty list, so one bad record erases everything for good. The add form is a `div` with a button, so Enter does not add. Edit has no cancel. `crypto.randomUUID` throws on a plain-http origin that is not localhost.
- **Leftovers:** `src/App.css`, `src/styles.css` and `src/types.ts` are one-line stubs saying "scaffold leftover; left as is". The largest file in the project is the harness's own 924-line `playwright.setup.mjs`.
- **Tests:** Playwright specs find controls by role and label, the right way. `tests/stylesheet.test.tsx` (230 lines) asserts CSS class names, which mirrors the code.

### csvsum-cli-3 (Python CLI)

- **Meets the brief:** on ordinary files, yes. Unit 58 and acceptance 11 passed (verified).
- **Bugs (verified by running):**
  - `0.1` and `0.2` give `Total: 0.30000000000000004`; the average is rounded, the total is not.
  - A comma-separated file whose text column contains more semicolons than the file has commas is read as one column. The detector counts characters over the whole first 64 KB; the benchmark reference reads the header line only.
  - `12345678901234567890` prints as `12345678901234567168`; `1_000` and `" 12 "` count as numbers.
  - An unterminated quote, ragged rows and an empty file all exit 0, so "can't be read as CSV" almost never triggers.
  - By reading, not run: `format_number` calls `.is_integer()` on an `int`, which exists only from Python 3.12, while `pyproject.toml` says `>=3.11`. The harness found this itself, rated it major, and shipped it. It is serious: the brief's point is copying the tool to other machines.
- **README:** top missing; the venv install step is shown for a tool with no dependencies; "Using it" names fixture files that do not exist.
- **Tests:** 557 lines for the two formatters (about 20 lines of code); none of the bugs above has a test, because every test uses round numbers and tidy files.

## Part 2 - My route and the harness's route

### What I would do

For all five: no separate specification. The brief already states the interface, so I would write a half-page note of the decisions the brief leaves open, then work test-first in thin slices, each slice ending green.

- **textkit:** the brief's four examples as the first four failing tests, then about 20 table rows and five property checks from the brief's own sentences (result never longer than `limit`; whitespace characters unchanged in place; a slug contains only letters, digits and single inner hyphens; slugging twice changes nothing). About 80 lines of tests. Stop when the examples and properties hold.
- **csvsum:** a walking skeleton (the thinnest end-to-end path) first: one subprocess test that `python -m csvsum file` prints the row count. Then one slice per sentence of the brief, each led by one end-to-end test on a small file, with awkward data on purpose (decimals, a text column full of the other separator, a broken quote). About 15 end-to-end and 15 unit tests.
- **tasks-api, notes-api:** skeleton is `start.sh` plus `/health` over real HTTP. Then one slice per operation, then isolation and restart. One test layer over HTTP, parametrised (about 35 tests for tasks-api, 20 for notes), plus a few unit tests where logic is dense (password hashing, the store's corrupt-file path).
- **web-todo:** model functions test-first (10 tests), one component test per interaction the brief names (about 10), two browser tests.
- **Stopping rule:** every sentence of the brief has a test that fails without it, then a refactor pass to delete what nothing uses.

### Where the routes differ, and why

| Difference | Harness | Why it exists | Verdict |
|---|---|---|---|
| Specification | 16-22k words, reviewed in rounds, with function contracts | The small model builds each file from it without holding the whole design in mind | Guard, but not scaled to the brief. For textkit it is cost with no gain, and its length produces most of the "says opposite things" notes |
| Acceptance suite | Written before the code, locked, builder cannot edit | Stops a builder weakening tests to pass | Keep. It is real test-first, stricter than mine |
| Wrong test | Dispute, a cap of two rulings, deferral | The cap stops "reclassify to ship" | The guard is right; the price is wrong: about an hour, then a red suite and a false README |
| Criteria | One per brief bullet: features, interface lines and acceptance lines | Mechanical reading in `acceptance/criteria.py` | Accident. textkit has slugify under AC-1 and AC-6, title case under AC-4 and AC-9: two files each, and the mistyped value in both |
| Test layers | Full matrix in unit tests and again in acceptance | The builder writes unit tests for its own fast feedback and cannot see into the lock | Half guard, half waste. Unit tests should cover what the suite cannot reach |
| Slicing | One or two sprints; whole files drafted, then repaired | A local model is cheapest writing a file at a time | Fine at this size: tasks-api went 3, 25, 28 of 29 passing in 26 minutes. The first sprint is already a walking skeleton |
| Refactor | None | Reviews raise "Info" notes nobody acts on; stubbed scaffold files count as touched | Accident: dead files, unused imports, test double in product code |
| Test data | Tidy values from the specification's examples | Tests are derived from the spec, which copies the brief | Costs quality: csvsum's four bugs all sit outside the examples |
| Mutation checks, start probe, restart, raw-bytes password check | Present | Deliberate | Better than my route. Keep |

### Where the products differ

- **Size:** product code is about 2 to 4.5 times the benchmark reference. That is acceptable: the extra is error handling and structure. Test code is 5 to 35 times the product code; I would land near 1 to 2 times.
- **Dependencies:** minimal and pinned, with a licence list. Better than I would do unprompted.
- **Handoff:** the weakest part. The code is deliverable; the README, the delivery notes and CI say otherwise or say nothing.

## Part 3 - What to adopt (ranked)

### Adopt now

1. **A judged-wrong locked test is repaired when a second, independent reading agrees, and its twin is swept.**
   - Where: the dispute path and `most_reclassifications` in `src/app/graph/acceptance_nodes.py`; `graph/contested_tests.py` (switch `CONTESTED_TESTS_CONFIRMED`, off today).
   - What: past the cap, ask a fresh call that sees only the criterion text and the test's input, never the product, for the expected value. If it matches the product and not the test, the test counts as proven wrong, outside the cap. After any expectation repair, search the other locked files for the same input with the old expected value and repair those in the same pass.
   - Benefit: textkit-lib-3 would have shipped green about an hour sooner. Risk: two calls of one model agreeing on a wrong reading; the hidden score would show it.
   - Measure: runs that deliver with a deferred criterion, minutes at N-1 of N, false acceptances on hidden tests.

2. **Mechanical README check at release, and rebuild when it fails.**
   - Where: `complete_the_handoff` in `src/app/stacks/release_docs.py`.
   - What: the first non-blank line must be a `# ` title; no heading directly followed by another heading or by the end of the file; no line ending in a colon before a heading. On failure, rebuild the head from facts the harness holds (title, the brief's overview, the locked contract lines) instead of only appending.
   - Benefit: four of five READMEs here. Risk: low. I did not establish why the top goes missing; that needs a transcript.
   - Measure: handoff score, a new count of READMEs failing the check.

3. **Stop the generated README sections stating false things.**
   - Where: `_the_configuration` and the scope-cuts writer in `release_docs.py`.
   - What: a Configuration row only for a name the product's code or `start.sh` actually reads. When a criterion is deferred because its test is wrong, say "the test for this is faulty; the feature is built and covered by these passing tests", not "do not rely on it". Leave out "Using it" lines naming files that do not exist.
   - Benefit: removes customer-facing false statements in all five. Risk: low.

4. **Do not ship a CI file that is red on arrival.**
   - Where: the CI writer (`src/app/ci.py` and the pack release files are where I would look; not confirmed).
   - What: when a locked test is deferred as faulty, deselect it by name in the CI command with a comment giving the reason.
   - Benefit: two of five. Risk: hides a real failure if the deferral was wrong, so name it in the delivery notes.

5. **Give each mutant a fresh file time.**
   - Where: `apply` in `src/app/acceptance/mutation.py`.
   - What: after writing the change, set the file time past both the previous change and now, as the restore already does.
   - Benefit: removes a false "suite did not notice" note and any fix round spent on it. Risk: none.
   - Measure: false alarms in `loop.sh effects`; replay textkit line 13.

6. **A release-gating finding that the harness itself rated major holds the release once.**
   - What: csvsum's Python 3.11 crash was rated major, was mechanically checkable (declared version against the method used) and shipped. One bounded fix pass with the finding as the work order; the fix was one line.
   - Where: `src/app/graph/delivery.py`. Risk: minutes. Measure: gating findings open at release, quality tests.

7. **Clear two small false alarms.** The "no package.json so `npm test` fails" check fires on Python projects (tasks-api and csvsum milestone reviews); I did not locate the check; `src/app/analysis/test_discovery.py` is a candidate. Delivery notes should be rebuilt from the final product, so a fixed finding (the `time.sleep` note) is not reported as open.

### Needs measuring

8. **Fewer, non-overlapping criteria.**
   - Where: `from_brief` and `number` in `src/app/acceptance/criteria.py`.
   - What: when an interface line states the same behaviour as a feature bullet (same verb and object, or the feature's words contained in it), keep the interface line and record the feature as covered by it.
   - Benefit: roughly a third fewer acceptance tests, fewer places for one wrong value to hide, shorter authoring and review rounds. Risk: a feature with no matching interface line must stay.
   - Measure: hidden score unchanged, minutes, locked-test count, acceptance send-backs.

9. **Awkward data in the acceptance suite.**
   - Where: the acceptance author's request and the mechanical review (`src/app/acceptance/suite.py`); `edge_probe.py`.
   - What: for each criterion that computes or parses, one test whose input is not the brief's example: a non-round decimal, the other separator inside text, a value at a limit, a malformed record.
   - Benefit: catches all four csvsum bugs and the web-todo erase-on-bad-record. Risk: more wrong tests, so pair it with item 1.
   - Measure: quality and edge scores; reclassifications per run.

10. **Size the specification to the brief.**
    - Where: the architect's section list (`src/app/graph/nodes/specification.py`).
    - What: for a product whose brief states a complete interface and whose file plan is one module, drop function contracts, deployment, configuration and data-flow sections.
    - Benefit: fewer contradiction notes, fewer review rounds. Risk: the builder may need the contracts.
    - Measure: on textkit and csvsum, minutes to lock and hidden score.

11. **Unit tests only where the locked suite cannot reach.**
    - Where: the builder's and testing specialist's request.
    - What: show them the locked test names and ask for unit tests of internals only (store corruption, hash format, parsing helpers).
    - Benefit: tasks-api's 1,198-line file shrinks. Risk: fixers find faults more slowly. Measure: fix rounds per defect, minutes.

12. **One deletion pass before release.**
    - What: remove files nothing imports or loads, including scaffold files the builder only stubbed, and unused imports the language service reports; run both suites; revert if red.
    - Where: `src/app/graph/delivery.py`, beside the existing removal of untouched templates.
    - Measure: handoff score, files shipped that nothing references.

### Keep (better than my own route)

- The suite locked before the code, with the builder unable to edit it.
- Starting the product the way the brief says, over real HTTP, including a restart, in every acceptance run.
- Reading stored bytes to prove passwords are not kept as given.
- Mutation checks at release, and keeping the best attempt when a fix makes things worse.
- Pinned dependencies, the licence list, a container file and CI written from facts the harness holds.
- Recording every question the brief leaves open, and a delivery note that names what was not proven. Items 2, 3 and 7 make it accurate.
