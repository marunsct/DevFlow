# Two months of the loop: what is going wrong, and what to change (root-cause review, 2026-12-12)

Written for the owner. Read-only review: nothing in `src/`, `tests/`, `docs/`, the runs or the model servers was touched.
Every number below was computed for this review from `data/bench/*.json` (851 scored runs), `data/kpi/*.json`,
the transcripts' creation times in the worker, `git log`, the fix log and the source tree. Method and limits: section 2.

## 1. Executive summary

1. **The product has not been improving for about five weeks; the harness around it has been growing.** On the hidden tests, small-brief runs reached about 90% full marks in the week of 10-27 and have stayed at 87-97% since. In the same weeks `src/` grew from 105,000 to 249,000 lines and 1,900 numbered fixes were added.
2. **"Not mature" is mostly the harness's own verdict, not the product.** Of 99 runs judged `not_deliverable` since the verdict existed, 89 (90%) passed every hidden test. The share of plain `delivered` fell from 71% (week of 11-17) to 60% (week of 12-08) while full hidden marks rose from 87% to 97%.
3. **The verdict barely predicts failure.** It caught 10 of the 21 runs that lost a hidden test; 11 shipped as `delivered`. Stranger replay and the interface-contract probe fire at about the base rate of loss (19% and 31% against 18%); only the crash-class probes carry signal (57-100%).
4. **The loop is fix-per-failure on evidence of one run.** No harness version in December had more than 25 scored runs; nine release candidates were cut in three days; 215 December runs were spread over 46 harness versions (median 3 runs a version). An effect of the size being chased cannot be seen at that sample size, so fixes are never confirmed or removed. They only accumulate.
5. **The benchmark is saturated and narrow.** All 25 briefs are 212-397 words with 8-10 hidden tests; ten are the same notes brief. Medium briefs (0 delivered of 5), change requests (2 runs in two months) and the six non-Python/JavaScript languages (no run since 12-03) are where immaturity is, and they get almost no runs.
6. **The 12-10 review's main "stop" was not followed.** It said: no more point fixes in stranger replay, dispute, contract probe and contradiction check before a design review. Of LF.2181-2201, in the two days after, 11 are point fixes in exactly those four (and three more in the release probes).
7. **Language-agnosticism is a principle, not yet a measured property.** 23 of 38 packs have no scored run; 173 core files outside `stacks/` name stack tools (1,855 lines); `StackPack` has about 90 fields.
8. **Top changes:** make the gate default-allow with four measured blockers; build a no-model gate replay corpus from the roughly 740 stored workspaces; one frozen weekly batch with held-out briefs that never receive fixes; a two-week deletion period; move a third of run capacity to medium briefs, change requests and a brief-by-language matrix.

## 2. Method and limits

- **Run dates** are the creation time of each run's transcript in the worker (`/app/data/transcripts`), because the scored record has no start time and its file date moves when a run is rescored (77 files carry 11-04). Weeks start on Tuesday 10-20.
- **Verdicts** exist in the scored records only from about 11-10 (407 runs). Before that a run is only "completed" or "failed".
- **"Lost"** means a hidden test (or, where said, a hidden or quality test) failed as the record stands today. That includes rig faults later corrected only if the run was rescored. A run with full marks and `not_deliverable` is counted as a false alarm by score; a few of those had a real handover fault no hidden test sees (for example a README naming `npm start` with no such script, LF.2194). The 90% is therefore an upper bound on false alarms; the stricter count (all hidden and all quality tests passing) is 64 of 99 (65%).
- **Fix classes** are by keyword on the fix-log row, first match wins, over the 1,934 rows that have text (267 numbers in LF.1-2201 have no row in the two files). Keyword classes are indicative, not exact. I also classified LF.2128-2201 by reading each row.
- The week of 12-08 has five days. One model change falls inside December (Qwen 3.6 to `qwen4-35b-a3b` on 12-06), which confounds the last week.
- I did not query Postgres, open the admin pages, or rescore anything.

## 3. The two months in numbers

### 3.1 Per week

| Week from | Scored runs | Families | Full hidden marks | Mean hidden | Delivered | With cuts / known defects | Not deliverable (of them, full hidden marks) | Failed or cancelled | Median / p90 active min | Fix rows | Commits |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 10-20 | 55 | 8 | 58% | 0.72 | no verdict yet | | | 21 | 72 / 200 | 254 | 495 |
| 10-27 | 99 | 11 | 90% | 0.94 | no verdict yet | | | 4 | 66 / 154 | 184 | 416 |
| 11-03 | 104 | 8 | 86% | 0.96 | no verdict yet | | | 4 | 88 / 199 | 248 | 442 |
| 11-10 | 144 | 12 | 93% | 0.98 | 8 of 15 | 1 / 0 | 6 (5) | 0 | 68 / 154 | 186 | 394 |
| 11-17 | 125 | 14 | 87% | 0.90 | 79 of 112 (71%) | 10 / 0 | 23 (21) | 13 | 88 / 175 | 279 | 590 |
| 11-24 | 73 | 14 | 89% | 0.94 | 49 of 70 (70%) | 4 / 3 | 14 (13) | 3 | 94 / 207 | 482 | 479 |
| 12-01 | 103 | 20 | 90% | 0.96 | 64 of 100 (64%) | 2 / 7 | 27 (22) | 3 | 87 / 181 | 168 | 276 |
| 12-08 | 112 | 16 | 97% | 0.98 | 66 of 110 (60%) | 11 / 4 | 29 (28) | 2 | 77 / 147 | 97 | 309 |

Plain reading:

- **Hidden score: one step up in late October, flat since.** 58% to 90% full marks in one week (10-20 to 10-27), then 86-93% for five weeks. The 97% of the last week coincides with the model change: in December, Qwen 3.6 runs scored 90.2% full marks (n=92) and `qwen4-35b-a3b` runs 95.1% (n=123). The difference between 88% (11-17 to 11-30, n=198) and 93% (12-01 to 12-12, n=215) is about 1.7 standard errors with a changed family mix and a changed model. It is not evidence that the fixes of those weeks helped.
- **Delivered rate: falling.** 71%, 70%, 64%, 60%. Part of the fall is deliberate (LF.2153 stopped unit-test shortfalls shipping as plain `delivered`), part is new blocking checks.
- **Not-deliverable rate: rising**, 21%, 20%, 27%, 26%, and nine in ten of those runs passed every hidden test.
- **Run time: not improving, and worse on the long families.** Median active minutes by fortnight: 68, 69, 88, 81. `tasks-api`: 104, 123, 138, 152. `web-todo`: 71, 109, 89, 155. `notes-api-hono`: 56, 55, 47, 70.
- **About 28% of started runs were never scored**: 1,174 transcripts against 851 scored records.

### 3.2 The same families over time (full hidden marks; median minutes; delivered of runs with a verdict)

| Family | 10-20 to 11-02 | 11-03 to 11-16 | 11-17 to 11-30 | 12-01 to 12-12 |
|---|---|---|---|---|
| tasks-api | 75% (n=40); 104 min | 100% (34); 123 | 100% (22); 138; 16/22 | 100% (18); 152; 13/18 |
| notes-api-hono | 85% (79); 56 | 100% (27); 55 | 100% (3); 47; 3/3 | 100% (14); 70; 11/14 |
| web-todo | 50% (4); 71 | 88% (32); 109 | 70% (10); 89; 9/10 | 90% (10); 155; 4/9 |
| wordstats-cli | 33% (6); 34 | 76% (34); 52 | 70% (10); 46; 9/10 | 87% (15); 59; 12/15 |
| textkit-lib | 80% (5); 50 | 90% (21); 27 | 92% (12); 18; 10/11 | 95% (22); 30; 16/22 |
| notes-api | 80% (5); 56 | 93% (27); 62 | 100% (3); 70; 3/3 | 94% (17); 72; 11/17 |
| fullstack-bookmarks | 67% (3); 141 | 100% (11); 102 | 100% (15); 146; 10/15 | 78% (9); 105; 6/9 |
| fullstack-bookmarks-py | 50% (4); 142 | 79% (29); 130 | 100% (1); 90; 1/1 | 91% (11); 154; 9/11 |

Six of eight families were at or near their ceiling by mid-November. Since then the hidden score moved inside its noise, the delivered count went down, and time went up.

### 3.3 What the verdict is worth (407 runs with a verdict, 11-10 to 12-12)

| Verdict | Runs | Lost a hidden test | Lost a hidden or quality test |
|---|---|---|---|
| not_deliverable | 99 | 10 (10%) | 35 (35%) |
| delivered | 266 | 11 (4%) | 33 (12%) |
| delivered_with_cuts | 28 | 0 | 6 (21%) |
| delivered_with_known_defects | 14 | 0 | 0 |
| all | 407 | 21 (5%) | 74 (18%) |

Of the 21 runs that lost a hidden test, the gate stopped 10. Of the 99 it stopped, 10 had lost one. The harness's own calibration note in `src/app/completion_verdict.py` said the same on 11-18 ("a 'not deliverable' verdict lost no more often than 'delivered'": 39 of 181 against 53 of 246). Three weeks and several hundred fixes later the picture is the same.

**By blocking check** (runs it blocked, and how many of them lost a hidden or quality test; the base rate is 18%):

| Blocking check | Runs blocked | Lost a test | Reading |
|---|---|---|---|
| Probe: a write accepts a field the specification does not allow | 9 | 9 (100%) | signal |
| Probe: the server fails on a request | 5 | 5 (100%) | signal |
| Probe: writes at the same moment are lost | 6 | 5 (83%) | signal |
| Probe: requests at the edges of the input | 14 | 8 (57%) | signal |
| Interface contract not kept at release | 29 | 9 (31%) | weak |
| Stranger replay (README start line, CI command, no start line named) | 31 | 6 (19%) | none: the base rate |
| Probe: a record does not read back as written | 5 | 1 (20%) | none |
| A requirement the run "never built" | 4 | 1 | too few |
| Product changed at release; advisories; milestone risk | 9 | 0 | none so far |

Counts are small and the quality rigs test some of the same edges the probes do, so the top four rows partly agree by construction. Even so the split is clear: the checks that send the product a request and watch it fail are worth blocking on; the checks that read a document (README, the contract text, the specification) are not.

**The notes wall.** Since 12-01 no run of 210 finished with zero completion gaps; the median is 11, the maximum 34, and a plain `delivered` run carries a median of 10. The scored records hold about 290 distinct kinds of gap. A hidden-9/9 command-line tool scored today (run-cf74a8df) shipped 24 gaps, eight of them "the specification says opposite things", all eight false by the loop's own replay (LF.2201).

### 3.4 What the fixes were

Keyword class of the 1,934 fix rows with text (first match wins):

| Class | Rows | Share |
|---|---|---|
| Names a stack, tool or pack | 697 | 36% |
| UI, operations, loop tooling | 440 | 23% |
| The harness's own checks, verdict, findings, disputes | 394 | 20% |
| Other | 132 | 7% |
| Benchmark rigs and scoring | 111 | 6% |
| Containing model behaviour (cut replies, re-reads, loops, budgets) | 107 | 6% |
| Prompt wording | 53 | 3% |

Read by hand, the 63 rows of LF.2128-2201 (12-09 to 12-12):

| What the fix answered | Rows | Share |
|---|---|---|
| A false alarm or wrong finding of the harness's own checks on a right product | about 25 | 40% |
| Harness plumbing and review items (tool text, ledger, state file, sandbox) | about 13 | 21% |
| A harness accident that damaged the product (foreign scaffold, machine-written README, naming) | about 9 | 14% |
| A product fault the model made | about 7 | 11% |
| Medium-brief items | 6 | 10% |
| A benchmark rig that scored a right product low | 3 | 5% |

In the latest stretch roughly one fix in ten answers something the model got wrong. Four in ten repair the harness's own judgement of a product that was right, and another one in seven repairs damage the harness itself did.

Fix-on-fix in the release subsystems (rows naming each, all time / since 12-01): dispute and reclassified tests 103 / 20; interface contract and contract probe 65 / 24; contradiction check 58 / 14; stranger replay and README start 37 / 30; edge, long-value and concurrent probes 34 / 15; revert rule 110 / 6.

### 3.5 Size and cost of the harness itself

| Date | `src/` Python lines | `tests/` lines | Test files |
|---|---|---|---|
| 10-01 | 60,000 | 74,000 | 417 |
| 10-20 | 105,000 | 115,000 | 803 |
| 11-17 | 147,000 | 173,000 | 1,490 |
| 12-01 | 230,000 | 240,000 | 2,020 |
| 12-12 | 249,000 | 241,000 | 2,077 |

- Largest modules: `graph/workflow.py` 11,375 lines, `tools/repository.py` 8,613, `acceptance/suite.py` 7,644, `analysis/integration_checks.py` 7,503, `tools/sandbox.py` 6,294, `stacks/packs/_javascript.py` 4,378, `agents/settled_answer.py` 3,703, `graph/acceptance_nodes.py` 3,613, `acceptance/interface_contract.py` 3,188.
- 133 distinct switch names are declared in `src/app`; STATE counts 94 optional switches in 23 groups and 56 fixes built in. `docs/improvement-plan.md` section 2 lists most optional switches as "needs 1 off run", "fired 0" or "no signal".
- 3,333 commits since 10-20 (about 62 a day). 1,489 (45%) change only `docs/` or `reports/`; 1,617 (49%) touch `docs/STATE.md`.
- The products built are 48-777 lines of code (12-10 review). The harness is about 320 lines of its own code for every line of the largest product it delivers.

### 3.6 What is covered

- 24 families have runs. All briefs are 212-397 words. Hidden tests per family: 8-10 (15 for the one change-request family).
- Ten families are one brief (notes) in ten stacks. The six non-Python/JavaScript languages (Go, Rust, Java, C#, PHP, Ruby) have 132 runs (16%), all on that one brief and one kind (HTTP service). Their last runs were 12-01 to 12-03; about 180 fixes have shipped since with no run in any of them.
- The launch count's eight families are six Python and two JavaScript.
- Change requests: `tasks-api-change`, 2 runs, both on 11-02.
- Medium briefs: by the loop's own record 0 of 5 delivered (LF.2118); one ran 24 h 15 min and ended at 17 of 97 locked tests.
- "Held-out" in STATE includes `web-todo` (86 earlier runs) and `notes-api-hono` (127). The truly new families are shortlinks-api, csvsum-cli, expenses-api, fullstack-reading-list, pantry-api and hours-cli. On their first two runs each: 10 of 12 passed every hidden test, and 3 of 12 were `not_deliverable`, each with full hidden marks or a rig fault. fullstack-reading-list is the real exception (5 of 9 full marks).
- Every new family received fixes citing it within a day of its first run (LF.2181-2195 name the held-out expenses, pantry, hours and web-todo runs). After that it is a development family.

## 4. Root causes, ranked by impact

### 4.1 The release verdict is a second product, larger and less reliable than the first

`completion_verdict.py` decides the verdict by matching regular expressions against the free text of each gap, and its rule is "a gap of any other kind blocks, a new one included". So every new check, and every rewording of an old one, blocks releases until someone lists it as a note. With about 290 gap kinds and 66 modules in `src/app/acceptance/` that is a standing source of false alarms. The loop then answers each false alarm with a narrower exception (LF.2128, 2129, 2137, 2146, 2149, 2189, 2194, 2197 are eight successive repairs to how the stranger replay reads a README start line). The checks that read documents (README, contract lines, specification sections) depend on a 35B model's prose being regular, which it is not; each fix teaches the parser one more shape.

More checks are not making the product better. Section 3.3 shows which ones carry signal: four probes. The rest make the verdict noisier, add time (the release stage and its repair round), and produce the notes wall that makes a correct product read like a defect list.

### 4.2 The loop optimises on evidence of one run, on the briefs it is tuned on

The standing loop is: one run, audit, fix, test, deploy, next run. That shape has three consequences that the data shows.

- **No fix is ever confirmed.** The largest single-version samples in December are 25 runs (two versions); the median version got 3. A change that moves a 90% rate to 95% needs roughly 400 runs per arm to see; a change that halves a 27% not-deliverable rate needs about 60 per arm. Almost nothing the loop ships is measurable at the sample it gets, so nothing is ever shown not to work, and nothing is removed.
- **Every fix has a test that fails on the old code, which proves the fix does what it says, not that it helps.** 2,077 test files pin 2,200 behaviours in place; removing any of them is now expensive.
- **The measuring set is the development set.** About 2,200 fixes were derived from the same two dozen briefs they are scored on. The "held-out" families are fixed against on first contact. The 24-of-24 count is therefore a statement about tuning, as the 12-10 review also said.

The frozen-version rule of 11-18 is right, but it has not held: the 12-10 freeze was broken after nine runs, and STATE today lists two of the last three scored runs as mixed.

### 4.3 Complexity is now a cause of failures, not only a cost

The harness more than doubled in size in the seven weeks in which the hidden score did not move. That growth has measurable effects: runs on the long families got 45-100% slower; a class of faults exists only because of harness machinery (a library shipping another product's web service through a replayed setup, LF.2150; machine-written README sections worse than the code in 9 of 15, LF.2154; a report reader that kept the first 20 of 33 tests, LF.2186); and each new guard interacts with the old ones (the dispute cap, the reclassification cap, the revert rule and the near-green rule each have their own fix chains). With 133 switches, most never measured, nobody can say which half of the machinery is load-bearing.

### 4.4 The benchmark is saturated at small size and blind where users will be

Eight to ten hidden tests on a 250-word brief cannot tell a mature harness from an adequate one: the ceiling was reached in week two. What a real user brings is larger briefs, an existing codebase to change, another stack, deployment, and a second request a week later. Those have 5, 2, 132 (one brief) and 0 runs. The loop keeps running what it can score quickly, and that is no longer where the product is weak.

Rigs are a smaller, real issue: three rows in the last 63 (LF.2184, 2193, 2195) were rigs scoring a right product low because they assumed one spelling of an address or a field. Each such run also triggered an audit and a fix cycle.

### 4.5 The model: adequate for small briefs, the limit at medium size, and wasted on judgement

- Reasoning is about 63% of output tokens in every period; design and planning before code is about 35% of model time; about half of each run is second passes (12-10 review; the ledger's first-pass / second-pass medians are 38 and 36 minutes).
- The loss-of-reply problems are solved: replies lost to length fell from a mean of 0.38 a run to 0.03, salvaged replies from 8.8 to 3.1. That containment work paid off and is done.
- The false findings that drive section 4.1 come from judgement stages: design review, the contradiction check, dispute rulings, code-review severity. A 3B-active model is weakest exactly there, and the harness compensates with deterministic parsers of the model's prose, which is where the fix-on-fix chains are.
- What a different role split would change (analysis only; hosted models are the owner's decision): a stronger model on the four judgement stages alone is a few dozen calls a run, not the bulk of tokens. It would attack the false-finding class at its source instead of through parsers. One frozen arm of 16 runs with the judgement stages on a stronger model against 16 without would show whether the not-deliverable-with-full-marks rate falls; that is a measurable question at that size because the base rate is high (about 25%).
- For medium briefs the local model plus the current plan size is the binding limit (63% of calls only read files in the 24-hour run). No amount of small-brief tuning transfers there.

### 4.6 Process overhead

Half of all commits rewrite the state file; 45% change only documents. Ten-minute audit crons, per-run product reviews (258 files), a status board, a measuring register, a fix log and Appendix rows are each reasonable; together they are a second full-time job the loop does instead of running frozen batches. The documents are also how the whack-a-mole stays invisible: every row reads as progress.

### 4.7 Reviews feed the same loop

The two 12-09 reviews and the 12-10 review produced about 60 fix rows in three days (LF.2110-2180), built "all". Reviews are being consumed as bundles of point fixes, including their measure-first items built behind new switches. The one structural recommendation (stop point-fixing four subsystems, review their design) was the one not taken.

## 5. Language- and framework-agnostic development

### 5.1 How stacks are handled today

- `src/app/stacks/` (73 files, 27,400 lines): 38 packs in `stacks/packs/`, the per-language table `stacks/languages.py` (1,253 lines), the pack contract and enforcement `stacks/contract.py`, `custom_setup.py` (1,641 lines) for a brief no pack fits, plus known errors, release docs, pins and toolchain fit.
- `src/app/plugins/seed.py` for per-stack prompt guidance.
- `tools/sandbox.py` (6,294 lines) holds the install grammars, toolchains, role executables and one report reader per test runner.
- `scripts/loop/verify_packs.py` scaffolds, installs and smoke-tests each pack; four `tests/test_each_pack_*` / `test_every_pack_*` guards check pack-wide properties.
- The benchmark rigs are black-box: `runner: pytest` over HTTP or a process, or Playwright, for every language; six language families reuse the notes rig through `tests_from`. This part is properly agnostic and is the model to copy.

### 5.2 Where it is not agnostic in practice

- **Stack knowledge lives in core.** Outside `stacks/` and `plugins/`, 173 files name stack tools or manifests in 1,855 lines: `tools/sandbox.py` 320, `analysis/integration_checks.py` 259, `tools/repository.py` 83, `acceptance/interface_contract.py` 68, `acceptance/suite.py` 66, `analysis/manifests.py` 60. Explicit language conditionals are fewer (37), for example `graph/workflow.py:5727` and `:5842`, `graph/acceptance_nodes.py:302`, `acceptance/contract_calls.py:312`, `analysis/dependency_drift.py:436` (all `language == "python"`).
- **The fix history says the same.** 697 fix rows name a stack or tool, but only 340 of the 1,455 commits that touched `src/` since 10-20 touched `stacks/` or `seed.py`. Most stack-shaped fixes landed in shared code.
- **The pack "contract" is an accreted record, not an interface.** `StackPack` has about 90 fields; about 30 are callbacks about browser-test locators (`locators_nobody_sees`, `absences_a_longer_text_meets`, `storage_before_page_open` ...). A new pack author cannot tell which fields are required for a correct run.
- **Coverage.** `stacks/support_matrix.py` is kept by hand, dated 11-18, and lists evidence for 15 of 38 packs; 23 packs have never produced a scored run (Angular, Vue, Svelte, Django, Next, Gin, Nest, Laravel, Rails, the Go and Rust program packs among them). Kinds by language: Python and JavaScript each have four of the five kinds measured (no Python browser app, no JavaScript library); Go, Rust, Java, C#, PHP and Ruby have one (HTTP service) on one brief. TypeScript appears in two families (Hono, React).
- **Adding a language was not pack-only.** Rust needed LF.1276-1289 in one day, several in shared code, after four runs at 0/9; its record is still 12 of 21 full marks with 8 zeros.
- **Languages are not in the regular rotation.** No run in six languages since 12-03.

Per language (notes brief, all time): Go 22 of 23 full marks; C# 23 of 25; PHP 18 of 19; Ruby 15 of 15; Java 25 of 29; Rust 12 of 21. Once a pack scaffolds and builds, the model writes a small service in any of them. The risk is entirely in the pack and toolchain layer, which is what a conformance kit tests without a model.

### 5.3 The minimal clean architecture

Two axes, kept apart:

1. **A stack adapter per language and framework** (how the product is built and run). A small protocol with typed results, and nothing else visible to core:
   - `scaffold(workspace)`; `install()`; `build()`
   - `unit_test()` returning a normalised report (tests, passed, failed, each failure with file and line)
   - `start(env)` with `PORT` and `DATA_DIR`, returning a handle and a readiness probe; `stop()`
   - `diagnostics()` (compile, type and lint errors as file, line, message)
   - `package()` and `ci()` (the commands a stranger runs)
   - `facts()` (toolchain versions, source and test globs, manifest files, generated folders, known-error table)
   - `explain(output)` (turn a tool's raw output into a normalised cause)
2. **An acceptance driver per kind of product** (how a test reaches the product): HTTP, process, browser, import. The locked acceptance suite for a service, a command or a page is written against the driver in one harness-owned runner, whatever language the product is in, exactly as the benchmark rigs already are. Only a library needs tests in its own language. This removes the language-by-kind product of test-tool knowledge (the 30 locator callbacks become the browser driver's, not each pack's).

Core code imports the protocol and the normalised types only. `sandbox.py`'s per-tool tables, the report readers and the manifest readers move behind the adapters.

### 5.4 Adding a language without touching core, and proving it

- **Conformance kit (no model, minutes per adapter).** For each adapter and each kind it claims: scaffold a fixed hello-product, install, build, run a unit suite with one passing and one deliberately failing test and check the report names the failing one, plant one compile error and check `diagnostics()` names file and line, start on a given `PORT`, answer one request, stop, run `package()` and `ci()` in a clean container. `verify_packs.py` already does the passing direction; the failing direction is where false alarms come from and is missing.
- **A ratchet guard.** One test counts stack tokens outside `stacks/` (today 1,855 lines in 173 files) and fails if the count rises. It only goes down.
- **The acceptance test for agnosticism itself:** add one new language (one the harness has never seen, for example Kotlin or Elixir) and count the lines changed outside `stacks/packs/` and the sandbox image. The target is zero; the number is the metric.
- **A generated support matrix.** Replace the hand-kept `EVIDENCE` table with one written from the scored records: pack, kind, runs, full-mark rate, last run date, conformance pass. A pack with no run in 30 days shows as stale.

### 5.5 Testing agnosticism with runs

- **Brief-by-language matrix.** The newer briefs (expenses, pantry, hours, csvsum, shortlinks) are plain prose with black-box rigs. Append a one-line stack pin and the same rig scores the product in any language: 5 briefs by 8 languages is 40 cells from material that exists. The rigs must first find the product's start command and spellings from the product's own declaration (the LF.2193-2195 lesson), not assume `python -m`.
- **Rotation.** Each weekly frozen batch carries one run per language on a cell that language has not run before. Eight runs a week covers the matrix in five weeks and never repeats a cell before then.
- **Held-out by construction.** A cell's first run is its held-out result; it is recorded before any fix is written.

## 6. Plan

Effort is in days of the loop's own build work. "Measured by" names the number that must move; if it does not move in two frozen batches the change is reverted.

### 6.1 STOP

| # | Stop | Evidence | Expected effect | Effort | Measured by |
|---|---|---|---|---|---|
| S1 | Point fixes in stranger replay, contract probe, contradiction check and dispute. Demote all four to notes now (see C1). | up to 88 fix rows name them since 12-01 (a row can name two); 11 in the two days after the 12-10 review said stop; they fire at the base rate (3.3). | The not-deliverable-with-full-marks rate falls at once; a fix stream of about 40% of recent rows ends. | 0.5 | Not-deliverable runs with all hidden and quality tests passing: 40 of 56 in December, target under 5 per 50 runs. |
| S2 | Fix-on-one-run. A fault is fixed when it has occurred in two runs of two families, or stops a run, or is reproduced on stored workspaces. Everything else is filed. | 215 December runs over 46 versions, median 3 runs a version; 9 release candidates in 3 days; no version above 25 runs. | Fewer, larger, measurable bundles; versions with real samples. | 0 (a rule) | Runs per harness version: median 3 in December, target 36 or more. |
| S3 | Deploys into live runs, except for a harness crash. | Two of the last three scored runs are mixed; the 12-10 freeze lasted nine runs. | Every scored run belongs to one version. | 0 | Mixed runs per batch: 0. |
| S4 | New switches. Remove every optional switch that has no on/off result by 12-31. | 133 declared; plan section 2 shows most as "needs 1 off run" or "fired 0". | The configuration space shrinks to what was measured. | 2 | Optional switches: 94, target under 25. |
| S5 | Counting clean runs on development families as release evidence; calling web-todo and notes-api-hono held-out. | 86 and 127 prior runs; every new family fixed against within a day. | Honest launch evidence. | 0 | Launch decision cites held-out first-contact runs only. |
| S6 | Hand-keeping STATE, the support matrix and per-run reviews for runs with nothing new. | 49% of commits touch STATE.md; 45% are documents only. | A day or more a week returns to measurement. | 1 | Share of document-only commits: 45%, target under 15%. |
| S7 | Building every finding of every review. | About 60 fix rows from three reviews in three days. | Reviews change direction instead of adding rows. | 0 | At most 5 accepted items per review, each with a number to move. |

### 6.2 CHANGE

| # | Change | Evidence | Expected effect | Effort | Measured by |
|---|---|---|---|---|---|
| C1 | **The release gate: default-allow, four blockers, typed gaps.** Gaps become records (`check_id`, `severity`, `evidence`), not text matched by regex. Blocking only: (1) the product installs, builds and starts from a clean copy through the adapter's own commands, run by the harness; (2) the locked acceptance suite passes at release; (3) the crash-class probes: server fails on a request, unknown field accepted, edge of input, simultaneous writes; (4) a criterion with no passing test (a cut, stated, not a block). Everything else is a note, at most five shown, the rest in a file. | 3.3: verdict caught 10 of 21 hidden losses and was wrong on 89 of 99 blocks; `completion_verdict.py` blocks any unknown text. | Not-deliverable rate from about 26% to under 10% with no loss of recall. | 4 | Per batch: blocks, blocks with all tests passing, hidden losses shipped as delivered. |
| C2 | **A precision ledger per check, with automatic demotion.** Each check records when it fired and whether the run lost a hidden or quality test. After 15 firings a check below twice the base rate is a note; a note above it is proposed as a blocker. | The 11-18 calibration was done once by hand and written into a comment. | The gate tunes itself from data instead of from fix rows. | 2 | The table in 3.3, generated weekly. |
| C3 | **One frozen batch a week.** One version, no deploys: 16 development runs (8 families twice), 8 first-contact held-out cells (5.5), 8 language-rotation runs, 4 medium or change-request runs. About 36 runs is roughly a day and a half on two slots. The other days build the next bundle. | 4.2. | Each bundle gets a before and after at n=36 on the same protocol. | 1 (scripting) | The weekly scorecard (T2) with intervals. |
| C4 | **Held-out means never fixed against.** A held-out run's fault is reproduced on a development family or a stored workspace before a fix is written; if it cannot be, the brief moves to development and a new one replaces it. | 3.6. | A generalisation number that means something. | 0.5 a week for new briefs | First-contact full-mark and delivered rates, reported apart. |
| C5 | **A third of capacity on what users hit:** two fixed medium briefs with rigs, three change-request families on stored products (the scored workspaces are ready-made bases), the brief-by-language matrix. | 0 of 5 medium; 2 change-request runs; no language run since 12-03. | The loop starts measuring where the product is weak. | 5 (rigs) | Medium: locked tests passing at 6 hours. Change requests: regression tests kept and new tests passed. |
| C6 | **Rigs take the product's own spellings.** Each rig reads the start command, addresses and field names from what the product declares, and fails loudly as "rig could not find" instead of scoring zero. | LF.2184, 2193, 2195. | Rig faults stop costing runs and fix cycles. | 2 | Runs rescored upward after a rig fix: target 0. |
| C7 | **A smaller pipeline for small briefs, measured once.** One arm of the frozen batch with `SPECIFICATION_SIZED_TO_THE_BRIEF` and one design review, no revision unless a finding is product-breaking. | 35% of model time before code; specification of 10,800-27,300 words for 48-777 lines (12-10 review); tasks-api 104 to 152 minutes. | Median minutes from about 80 to about 50 at equal hidden score. | 0 (built) | Minutes and full marks, arm against arm, n=16 each. |
| C8 | **Analysis for the owner, not an action:** the four judgement stages on a stronger model, one arm of 16. | 4.5. | Tells whether false findings are a model-tier problem. | 0.5 | Not-deliverable-with-full-marks rate, arm against arm. |

### 6.3 START

| # | Start | Evidence | Expected effect | Effort | Measured by |
|---|---|---|---|---|---|
| T1 | **A gate replay corpus.** The roughly 740 stored workspaces with their scored records are a labelled set. A script runs the release checks (no model) on each and prints, per check: fired, right, wrong. Every gate change is replayed on it before it ships. | Each gate fix today is proven on one run and tried on the next live one. | Gate changes are judged in minutes on hundreds of products, not one. | 3 | Exists; used in every gate commit. |
| T2 | **A weekly scorecard written by a script** (`loop.sh scorecard`): the tables of 3.1, 3.3 and 3.5. Add `started_at`, `harness_sha` and `model` to every scored record so it needs no transcript dates. | This review had to reconstruct run dates from file creation times. | The owner sees flat or moving in one table. | 1 | Published every Tuesday. |
| T3 | **A two-week deletion period** after C1: no new mechanisms; remove demoted checks' repair paths, unfired switches, guards with zero firings in the last 200 runs; split `workflow.py`. A net-line budget afterwards: a bundle that adds lines names what it removes. | 105,000 to 249,000 lines at a flat score. | Faster runs, fewer harness accidents, a codebase a person can hold. | 10 | `src/` lines: 249,000, target under 180,000; full marks not lower on the next batch. |
| T4 | **The stack adapter protocol and conformance kit** (5.3, 5.4), starting with the failing-direction checks added to `verify_packs.py` and the ratchet guard. | 5.2. | New languages become pack-only work; pack faults are caught without a model. | 3 for kit and guard; 10-15 for moving core tables behind adapters, done pack family by pack family | Stack tokens outside `stacks/`: 1,855, falling; core lines changed to add a language: target 0. |
| T5 | **A generated support matrix** from scored records and conformance results. | Hand-kept, dated 11-18, 15 of 38 packs. | Users and the loop see what is really supported. | 1 | Matrix regenerated at each batch. |
| T6 | **A handover check a user would recognise:** in a clean container, follow the adapter's `package()` and `ci()` commands and the product's declared start, then run the black-box smoke. It replaces README parsing. | Stranger replay: 31 blocks, 6 with a loss. | The one real question (can someone else run it) is answered without reading prose. | 2 (part of C1) | Its precision in the ledger. |

### 6.4 Order

1. Week 1: S1-S3 and S5 (rules, no code), C1 with T6, T1, T2. Then one frozen batch.
2. Week 2: C2, C6, T4's kit and guard, T5. Second frozen batch; compare with the first.
3. Weeks 3-4: T3 (deletion), C5 rigs, C7 arm. Third and fourth batches.
4. After four batches: decide launch scope from first-contact and language-matrix numbers, not from the count.

## 7. Should the release gate be simplified?

Yes. Four blockers with a measured precision each, everything else a note, and a rule that a new check starts as a note and earns blocking from the ledger. The evidence is section 3.3: the document-reading checks block at the base rate, the verdict misses half of the real losses anyway, and 40% of recent fixes exist only to repair its false alarms. A simpler gate will sometimes pass a product with a handover flaw; the current one refuses a quarter of correct products and still passes half of the broken ones, which is worse on both sides.

## 8. How often to repeat this review

Not every four days. A review at that rhythm has nothing new to measure (one or two versions, under 30 runs each) and, as 4.7 shows, turns into another bundle of fixes. Recommended:

- **Weekly:** the scorecard (T2), no model, no prose.
- **Every four weeks, after four frozen batches:** a deep review that starts by scoring the last review's accepted items (did each named number move), accepts at most five new ones, and names what to delete.
- **Out of turn** only when the scorecard shows a fall outside its interval on a frozen version.

## 9. What I did not verify

- I did not rerun any release check on a stored workspace; the per-check table uses the gaps recorded at the time, classified by today's `completion_verdict.py`.
- The keyword fix classes over-count "names a stack" (words such as "pack" and "node" are common) and under-count prompt changes.
- I read the 12-10 review's cost figures (stage shares, specification sizes, product sizes) and did not recompute them from transcripts.
- The medium-brief figures are the loop's own (LF.2118 and `reports/audits/2026-11-24-why-medium-briefs-fail.md`).
- The December model change means the last week's 97% cannot be attributed to the harness or the model from this data.
