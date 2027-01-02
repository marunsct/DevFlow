# Improvement plan (open work only)

## 1. How to use this file
- Finished work (every LF fix, every built appendix, the older plans and reviews) is in the archive; `docs/ARCHIVE.md` lists it. This file holds only what is open.
- Read section 2 before any audit (what to check on live runs), section 3 to pick the next build, sections 4-6 before proposing anything new.
- Any change to a switch, a verdict or an item's state is made here in the same commit. Times are JST. "unverified" means the code did not settle it.

**Rules that apply to every row**
- Bug and quality fixes are always on, no switch. Only optional, non-quality changes get a switch, and each is measured.
- Off-rule for any switch (owner 11-17): a run it fires in loses a hidden test, or takes 1.5x its family's 5-run active minutes. Then that switch (or its group, when firing is not recorded) goes off and the family's next run verifies.
- An arm is two runs per family on one harness SHA (`SWITCHES_OFF="NAME" loop.sh bench <family>`, then `kpi_ledger.py switch-arms`). Mixed-version runs count for neither arm. Frozen-version measuring (owner 11-18): bundles ship at run boundaries.
- Before removing a tool or switch as "unused", probe its answers and a sample of runs where the need arose (WL.0 lesson).

## 2. Being measured now
Source of truth: `src/app/switches.py` (defaults and `EXPERIMENTS_ON`) and `loop.sh measuring` (counts over 412 scored runs). In code every grouped switch defaults off and `EXPERIMENTS_ON` turns all of them on except BATCH_ACCEPTANCE_AUTHOR and WEB_LOOKUP_WHEN_STUCK. The Switches line in the old STATE saying several groups are off disagrees with the code: unverified against the live deployment, check `loop.sh switches`.

**Cross-cutting gap (to fix first, S):** 51 of 58 switches leave no text `observability/switch_firing.SIGNALS` can read, so "never acted" and "acted, changed nothing" look the same. Add one firing signature per switch, on-by-default first. Proof: `loop.sh measuring` shows a number, not "no signal", in the Fired column.

### Efficiency group (on)
| Switch | What it does | Keep when | Standing |
|---|---|---|---|
| NEAR_GREEN_REPLANNED_ONCE | a near-green sprint (1-2 failing or 90% passing) is re-planned once, not again | no hidden loss in runs it fires in | fired 2 of 22 on-runs; hidden 0.90 on / 0.60 off, minutes 108 / 138. But Rust container 3 lost the hidden test of the criterion it left open: by its own rule it should go off; the default needs the owner's go-ahead (section 4) |
| REVIEWS_WITHOUT_REASONING | acceptance review answers without reasoning first (68-74% of output was reasoning) | hidden and false-acceptance rate not worse; minutes lower | register says hidden 0.81 on (24 runs) / 0.98 off (146), minutes 88 / 88: a hidden-score drop with no time gain. Re-examine now; likely turn off. Earlier pairs on wordstats-cli: 1 false acceptance in 4 on, 1 in 4 off |
| EQUIVALENT_MUTANTS_REMEMBERED | a mutant judged equivalent is not re-raised | fewer mutation-finding calls, mutation score not lower | no firing signal; needs 1 off run |
| MUTANT_CHECK_IN_THE_FIX_STAGE | the fix stage checks the mutant itself | model calls on mutation defects fall | fired 4; needs 1 off run |
| HARNESS_FINDINGS_RECHECKED | harness-raised findings are re-checked before a fixer is sent | fewer wasted fix stages | no signal; needs 1 off run |
| STABLE_MEMORY_ORDER | project memory in a fixed order | cache share up | fired 17; needs 1 off run |
| NEAR_GREEN_REPAIR_TO_ROUND | a suite repair leaving the suite near green goes back to the round | fewer extra re-plans (about 25 min each) | fired 0; needs a firing run |
| FIX_STAGES_THAT_CLOSE_NOTHING | stops fix stages that have closed nothing | fix rounds fall | fired 2 |
| ONE_DESIGN_REVIEW | one design review plus deterministic gates (contradictions only) | fewer design escalations | fired 0 |
| SPRINT_TIME_BUDGET | a time budget per sprint | active minutes fall, no hidden loss | fired 0 |

### Context and cost group
| Switch | What it does | Keep when | Standing |
|---|---|---|---|
| OBSERVATION_FOLDING | old long tool results folded | input tokens fall, no loss | on; no signal |
| STABLE_STAGE_PREFIX | the stage's opening bytes stay constant (cache) | uncached tokens per call fall | on; no signal |
| REASONING_KEPT_AFTER_AN_ANSWER | carried reasoning kept across an answer | uncached input per call, cache share | on; no signal |
| LEAN_TOOL_LISTS | tools almost never called are not offered | no loss | on; never fired |
| SLICED_MEMORY | fixers/builders get the memory slice they need (164k / 269k characters a request today) | request size falls, fix rate holds | on; never fired |
| LEAN_PROMPTS_FOR_STRONG_MODELS | shorter prompts for a model the diagnosis measured strong | acts only for strong models; needs a hosted-model run | on; never fired (local models are not "strong") |
| BATCH_ACCEPTANCE_AUTHOR | the acceptance author writes in batches of criteria | the whole suite is written | OFF. Refuted for one model earlier; fixed (a batch writer's blockers count only for its batch); back on after one run of a family shows a whole suite |

### Gates, probes, setup
| Switch | What it does | Keep when | Standing |
|---|---|---|---|
| SETUP_SCOPE_GUARD | a layered setup stage writes only framework files, declaration, smoke tests, manifests, test config | setup lines and minutes fall, custom-stack hidden score holds | on; needs 2 notes-api-falcon runs on one SHA |
| MILESTONE_EVIDENCE_GATE | milestone send-back only with a failing test, criterion or underline behind it | send-backs and minutes fall, hidden holds | on; no signal |
| DESIGN_REVISION_CROSS_CHECKED | a design revision is cross-checked | fewer design escalations | fired 19 of 19 |
| INTAKE_ASKS_FIRST | intake asks before a brief is over-ridden (all 4 earlier false acceptances traced to this) | false acceptances 0 | never fired |
| CONCURRENT_WRITE_PROBE / WRONG_SHAPE_BODY_PROBE | release probes: concurrent writes; wrong-shape body | defects found that no locked test asks, no false defect | fired 3 / 5 |
| EDGE_PROBE, PAGE_PROBE | edge cases for a service; page probe (markup in a field, console errors, sideways scroll at phone width, reload keeps items) | as above | on; never fired |
| UNIT_TEST_QUARANTINE | a unit test failing beside a green suite is set aside | no red unit tests shipped | on; no signal |
| DRAFTING_IN_WAVES | product files drafted in dependency order, later files shown earlier ones | fewer interface clashes (Rust, shared state) | on; never fired |
| DIAGNOSE_A_RECURRING_CAUSE | one diagnosis call before a third fix of the same cause | fix rate at 3rd attempt up from 11% | on; never fired |
| MUTATION_GAPS_BUNDLED | open mutation findings in one file go to one fixer; each closed only when the harness's check settles it (LF.1163) | calls and minutes on mutation defects fall, mutation score holds | OFF; needs 2 on / 2 off runs with mutation findings |
| CONTESTED_TESTS_CONFIRMED | past the reclassification cap, a disputed locked test is reopened only after the harness confirms its quoted repair (LF.1168) | minutes stuck at N-1 of N criteria fall; no false acceptance | OFF; measure on tasks-api |
| PRODUCT_PREVIEW | WS.4 product preview (LF.1171); left out: websockets, product cookies, internet at start | start success against the delivered-start check, time to first page, zero access without a token | needs Docker through the sandbox broker, not container mode (LF.2357); end-to-end check after its deploy (docs/HANDOVER.md, "Sandbox, previews and production") |
| WEB_TOOLS_AFTER_TWO_FAILED_FIXES | a fixer that failed twice gets web search and the page reader (LF.1172) | calls made; the defect's signature cleared after a call | ON for every run (owner 2026-11-23: web tools always, measured from here; the medium and high briefs are not counted, `switch_register._families`) |
| PULL_REQUEST_DELIVERY | a changed seeded product goes back as a pull request (LF.1175) | PR opens on a seeded run; no write outside its branch | OFF; first a trial against a scratch repository |
| QA_PROMPT_TRIMMED, REVIEWER_SHAPED_PLUGIN_CONTENT, LEAD_REPLAN_REQUEST_SMALLER | smaller prompts for the suite writer, reviewers and a re-planning lead (LF.1182) | author model minutes and reasoning share; input characters per review call; lead cut-offs and minutes per plan; hidden score and false acceptance unchanged | OFF. Three arms on tasks-api (7, 8, 9): all delivered full marks; the QA trim's suite-writer time 52 (repair bugs), 6.6 and 10.5 model min against 9.2 and 10.4 without it - no saving; reviewer shaping no cost seen; lead re-plan effect not separable. Verdict: leave all three off; drop the QA trim |
| (to build) Suite repair: what a reopen sends | review items 8-10: a reopen carries the lock's open problems on the same tests; a send-back after a successful rewrite goes to the rewrite again; QA's "built" decided from the product | minutes the suite is open per run; reopens per run | behind switches, measure on tasks-api |
| FIX_ORDER_CRITERIA_FIRST | failing criteria and release findings fixed before unit-test defects (LF.1201) | minutes to the first fixer of a failing criterion; rounds to green; regressions left open at release must not rise | ON by default since 12-07 (owner, fixer review: three arms on, no cost seen; deployed at the next run boundary). Was OFF. Two page arms with it on (fullstack-bookmarks 2: 10 moved ahead, delivered 8/8 in 107 min; web-todo 5: 14 moved ahead, all 29 green in 45 fix minutes, 10/10 hidden) - no cost seen; third arm fullstack-bookmarks-py 1 delivered 8/8, 7/7 in 90 min; all three arms were on :8888 - one arm on :1234 to separate the model, then on |
| (to build) Page probe: an edit to an empty value | web-todo-react 2 lost a quality test (5 of 6) because editing a title to empty was accepted; the page probe adds an item and reloads but never empties a field in an edit control | quality tests on page products: edge-case loss rate | sure fix if the probe can find an edit control by role/name generically; else a switch |
| (to build) Reopen on a finding three product fixes did not clear | web-todo-react 1: an advice finding (a test finds its item by text its action hides) reached the QA lead, the dispute and two fixers, and was not acted on; five hours and four deferred criteria followed | minutes a locked test stays failing after three product fixes; false acceptance; hidden score unchanged | behind a switch; measure on a page run on :1234 |
| SUMMARISE_LATER_WITH_HEADROOM | the conversation is rewritten at 0.95 of the input ceiling, not 0.8 (LF.1203) | model calls and repeat reads per work order; history rewrites per run; hidden and quality unchanged | OFF. Verified live (notes-api-java 6, :1234): the switch is read and the later trigger is in force (one `summarised_later` record, 23:28 UTC), but on this model the reply reservation is 32,000 tokens so the ceiling is 53,775 and the later trigger buys only 8,067 tokens; rewrite rate unchanged (about 0.18 a minute); Java 6 delivered in 94 min against 178 for Java 5 (133 calls against 329), mostly fewer defects, not attributable to the switch. The room is the 32K reply reservation against replies of a few thousand: see the next row |
| REPLY_ROOM_SIZED_PER_ROLE | the room held back for a reply follows the role's measured reply size (LF.1204) | rewrites per run; model calls and repeat reads per work order; replies cut at the cap must not rise | OFF; measure on a Java run on :1234 together with SUMMARISE_LATER_WITH_HEADROOM |
| LONG_REASONING_BEFORE_A_READ | the reply after one that reasoned 8,000+ tokens and then only read goes without thinking, one reply, any stage (LF.1238) | model minutes per stage and per read; replies of 8,000+ reasoning tokens ending in reads only; hidden and quality score unchanged | ON (owner 11-17 rule for built switches); firings counted by `thinking_off_after_a_read` records |
| WEB_TOOLS_OFFERED | web search and the page reader offered to the stages that read docs, set by a run's "Always" lookups choice (LF.1166) | the tools are called and a stuck signature clears; hidden holds | ON for every run (owner 2026-11-23: web tools always, measured from here; the medium and high briefs are not counted, `switch_register._families`) |
| WEB_LOOKUP_WHEN_STUCK | harness looks up a stuck fixer's error (WL.4 T1) | repeated-signature rounds or minutes to green fall, hidden holds | ON for every run (owner 2026-11-23: web tools always, measured from here; the medium and high briefs are not counted, `switch_register._families`) |

### Premium bundles (on; each needs an off arm on today's SHA)
PREMIUM_MODEL_TUNING (guides, reply caps, thinking-off rules), PREMIUM_PROJECT_INTELLIGENCE (shared facts, canonical memory, code graph, lessons, decision ledger), PREMIUM_DEEP_VERIFICATION (mutation-guided tests, regression contract, audits, assumptions gate, screenshot rubric), PREMIUM_CHANGE_REQUESTS. Register: hidden 0.93 on / 0.70 off on only 2 off runs: too thin to park or keep. Verdict needs 2 on / 2 off per bundle, largest token share first. LESSON_DISTILLER fired 235; no member has a signal beyond the 7 that exist. Ledger: `loop.sh effects`.

### Other measurements open
- M11 sampling by mode: on for the Qwen3.6 model on both ports since 11-09; needs on/off pairs (hidden score, malformed tool arguments, replies lost to length).
- M12 redundant reads (restart re-read, in 4 runs): see 3.2.
- Hosted-model arm: see section 4 (waits on the owner's key).

## 3. To build, in priority order
Size S under a day, M a few days, L a week or more. "Proof" is the measurement that keeps it.

### 3.000 After the frozen week (Fable review 12-30; decisions in `docs/owner-decisions.md` 12-30 09:10)
The ranked plan is `reports/reviews/2026-12-30-fable-frozen-week-review.md` section 6 (twelve items; each names the
3.00 items it covers), with its corrections to 3.00 in section 4: drop item 1 as written and item 56 as written,
rewrite 45 ("a repair must keep the test's power"), re-file 51 and 56 under 27, park 5, 8 and 24, end 21, move 31's
"Built (LF.2373)" note to 30. LF.2372 and LF.2374 are deployed (30c00827, 12-29 18:47), not pending.
Built and deployed 12-30 (7f64029a, LF.2382-LF.2425; both suites green 20,271): items 1 (judged before bending), 2
(pack routing), 4 (harness blockers; not its design-gate half), 5 (medium stop rules, best attempt), 6 (stranger PATH,
clean scoring environment; scoring not yet in the sealed container), 9 (schema off read paths, DB time limits, queue
leases, resume from the brief, admission check, watchdog reads the VM; hung-fork diagnosis and backup left), 10's
defaults (D built in, E on, A and C off; C's rework open), 11 (arm tool in-period, ledger switches, new counts, rig-fix
side records, delivered-commit score). Finished and removed from 3.00: 4, 15, 21, 29, 41, 46, 50, 60, 64, 65.
11:20 also deployed (1cb35f96): 27's pack pin (LF.2426, Spring Boot 4.1.4); item 3's mechanical part and item 7's small part
(LF.2427-LF.2432: duplicate-unique creates, assertions that never read the product, steps on what was shown absent, contested
at the lock, a repair keeps its distinguishing input, a held bound settled only when unstated). 11:40 deployed (eaa40e65, LF.2434-LF.2445): 8 (pace profile, records; bands not yet recalibrated), 12's always-on part
and its switch `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` (off, an arm for the next queue), C's rework (two switches, off;
23 finished). Still open: the model halves of 3 and 7 (offline replays need the model), 8's band recalibration once paced
rows exist, a new arm queue (LF.2338 as an arm is the owner's), 62 (not small).
**Filed during Measure run 2 (12-30, for the Fix batch after it; not deployed into it):**
- M2.1 A contract line that starts the service (`sh start.sh` / `bash .../start.sh` -> reachable on PORT) is refused at release
  by the testing role's command list ("'sh' is not permitted for role 'testing_specialist'") and shipped as "not checked":
  in 12 run records with sh and 10 with bash on cba9b18e-5c8656ca, league-api in Measure run 2 among them. Check it with the start probe the
  release already runs (stranger replay), not as a one-shot command. Earlier program refusals (`hours`, `split`) were LF.1741's. Recurred for a product's own program:
  wordstats-cli in Measure run 2 shipped 10 contract lines unchecked ("'wordstats' is not permitted"); find why LF.1741 missed it.
- M2.8 A chained part that cannot defer an interface-bound criterion can die on one stuck defect the whole build passes:
  medium-2 chained part 1 (419 min, 12 rounds) ended not deliverable on AC-7 (`POST /auth/register` answered 401 without a
  token; the brief exempts the auth routes by "Every other request"), left open 10 times, 2 fixes reverted; the whole
  medium-2 build passed every hidden test. The part prompts carried the brief's sentence verbatim (the plan's `freezes`
  paraphrase dropped "other" but reached no prompt). Look at why ten fixes missed a one-route exemption before changing
  the no-defer rule.
- M2.2 The registry lookup note before drafting a manifest gives counts only ("8 asked of packagist, 2 found"): name the names
  not found, so platform entries are told from a lookup fault.
- M2.3 Schema conformance reads a constructor call in a record's example as a field: the openhours-lib spec's `Shop` line
  ("Fields: `by_day: dict[int, DaySchedule]` ..., `holidays: frozenset[date] = frozenset()` ... Example: `Shop({0:
  DaySchedule((Interval(time(9, 0), ...` ") gives `records_in` the fields ['Interval'] (`_PAREN_FIELD` takes `Interval(time`
  as name and type) and neither real field. The defect "Shop lacks field(s) Interval" sent the fixer to add a meaningless
  `Interval` field to `Shop` in a run of 12 test rounds. Fix: a capitalised name before `(` is a call, not a field, and a
  backticked `name: type[...]` pair is read whole.
  Second case: expenses-api (arm line 145) keeps the field `date` in a column `date_spent`, and the check said the record lacks
  it. The fix broke three unit tests and was undone. A field the product's own answers carry is not missing.
- M2.4 `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` (LF.2440) can hardly fire: it compares the two rounds before this one
  *of the same attempt*, and attempts end at round 2 by exhausted remediation and are planned again, so the count starts
  over. notes-api (both arms on) ran 4 attempts x 3 rounds, 21 test rounds, closed 1 of 17 defects, the same fingerprint
  in attempts 1 and 2, and the rule never fired; the run then failed on its budget with a 9/9-hidden best commit. Fix
  batch: compare across attempts of a sprint (a re-plan that returns to a state already measured closes nothing), then
  measure the arm again.
  Corrected 01-02: it does fire. By 12:20 JST it had ended the fixing in five runs: notes-api-falcon, tipsplit-page and
  notes-api-php completed, tasks-api-change and pantry-api failed. The arm's cells do measure it; pantry-api is M2.45.
- M2.5 The worker container (8 GiB) was OOM-killed at 18:49 JST 12-30 with six runs live: one harness fork (not a sandboxed
  command) grew from 0.6 GB to 3.2 GB in 8 s (`vm-worker-top` samples 18:48:59-18:49:07), in the second part of the first
  chained medium run, in `acceptance_author_0` just after a model reply asking two small `read_file`s; the part was
  left failed by design (an OOM-killed run is not resumed). Cause not yet found: find what one stage can allocate
  that fast (the part's workspace is seeded from the previous part's product), bound it, and give the worker's memory
  a per-fork guard that fails the stage, not the container. Also seen: `pydantic_core`'s PyPI document read to the
  8 MB cap and failed 7 times in one run (`Unterminated string`), a repeat lookup with no memory of the failure. On 12-31 07:36-07:38 JST two sandbox containers were OOM-killed while a Rust product finished and was
  scored (Docker VM at 545 MB available); no run failed, but the scorer reached 7 mutations where most runs reach 12.
  01-01 09:00-09:09 JST: mutation of medium-1 whole ran the browser acceptance suite per mutant; the VM fell to 456 MB,
  sandboxes were killed at about 1.1 GB and a live run was paused, so the mutation was stopped. Bound it before it runs
  beside live runs (one sandbox at a time, or skip mutation on medium page products while runs are live).
  Open question: at 09:11-09:12 a live run's page-test sandbox (4 GB cap) was OOM-killed four times while sampled at
  300-660 MB and the VM had about 2 GB; read the sandbox's cgroup `memory.events` and its `/dev/shm` size at the next kill.
- M2.6 Scoring a chain: (a) part 2 of the medium-1 chain was scored against medium-2 (picked by brief similarity 0.24,
  flagged `other_brief`); a part's benchmark is its whole brief's, which the chain plan names. (b) Part 1 scored against
  medium-1's hidden tests reads as a SILENT LOSS of the 5 tests of the parts not built (filters, search, reminders,
  stats, the page), though the handover lists those parts as not delivered: a chain's unbuilt parts are named cuts.
- M2.7 The chained cut is asked once: of three live cuts on 5c8656ca two were taken and one refused (medium-1, 19:23 JST:
  "part 1 is red by the fit check (25 numbered acceptance criteria, past the 21 ...)"), and that run was built whole
  though the lane meant to measure chaining. Ask once more with the refusal's reason (a part too large, a statement in
  no part, a part naming no interface), then run whole; record both attempts.
- M2.9 A restart-persistence locked test that never passes in the harness's measurement turns a working product into
  "not deliverable": league-api (AC-4/AC-5) and guestbook-app (AC-5, "the entry signed ... is not lost when the server
  restarts") both passed every hidden test (league-api's include persistence; guestbook-app's hidden suite has no restart
  test), yet shipped AC-5 deferred and the run not deliverable. guestbook-app's design review (DR-19) named one cause: its acceptance tests assert absolute list
  counts against one service the suite itself fills. Find, from both transcripts, whether the restart step, a shared
  service or the counts fail, and hold a restart test to what it can observe; the verdict stays honest either way.
- M2.10 A criterion about the test suite itself ("the test suite runs headlessly and reports pass/fail by itself") was
  tested from inside the locked suite by running `npm test` and `npm run test:acceptance`, so it failed whenever any other
  test failed, and the acceptance run invoked itself. hours-cli passed every hidden test but shipped AC-8 deferred and
  not deliverable (15 rounds, 27 defects, 7 fixes reverted). Prove such a criterion from the harness's own run of the
  test commands (exit status and a pass/fail summary), not from a test that re-runs its own suite.
- M2.11 The chained cut can put a resource's plain list read in a later part than its create: the second medium-1 cut gave
  part 1 `POST /tasks` and `GET/PATCH/DELETE /tasks/{id}` but moved `GET /tasks` (one brief line holding the list and its
  filters) to part 2. Part 1 delivered records it could not list. Its hidden score fell to 7/17, against 12/17 for the
  first cut's part 1, with lost tests answered 405 (Method Not Allowed) on the list. A cut should keep the unfiltered list with the create
  and move only the filters, or the fit check should flag a create whose list is in a later part.
- M2.12 A unit test that fails beside a green locked suite is set aside without being judged against the brief. On
  wordstats-cli the locked suite's oracle regex `[^\W_']+` dropped the apostrophe from words, the product copied it,
  and the product's correct unit test (an apostrophe stays inside a word) was marked skipped at release: a silent
  loss of 7/8. When a unit test and the locked suite disagree, decide from the brief which one is right before
  skipping either; this is also evidence for review item 3 (LF.2449, expected values worked out blind). A second
  case, notes-api-java: the set-aside unit test refused `{"title":123}` with 400 (the brief: the title is a string,
  invalid input is refused), the product stored it with 201; no hidden test reaches it, so it cost no score.
- M2.13 The stranger replay runs the locked acceptance suite again when the product's own CI file names it with other
  flags: `the_test_steps` leaves out only the pack's acceptance command as exact text. Medium-1 chain part 2 passed the
  locked suite 82/82 at release, then its CI step `pytest acceptance -q --confcutdir=acceptance --junitxml=...` ran
  once more and one page test timed out ("element is not stable"); the part was "not deliverable" and the chain
  stopped. Recognise the acceptance step by what it runs (the suite's folder), not its exact text, or rerun once a
  locked test that already passed at release.
- M2.14 The worker's pool processes keep their memory when idle: at 06:14 JST 01-01 the ten Celery children held
  480-590 MB each (about 5.5 GB of the 9.9 GB Docker VM) with six runs live, the VM fell to 573 MB, and the kernel
  killed a pool process (`ForkPoolWorker-4`, idle; no run lost work, by luck). Recycle a child that grew past a bound
  once its task ends (`--max-memory-per-child`), keeping the owner's concurrency of 10, and measure the VM after.
  Second kill, 12:09:50 JST, with only three runs live: the worker container grew from 3.5 GB to 5.6 GB in 20 s
  (12:09:39-12:09:59) while medium-2 whole was in `specialist_testing_7`. Type-checker processes (`pyright`, 350-440 MB
  each) were among its largest processes. The kernel killed `ForkPoolWorker-15`, the pool process running that run.
  The harness left the run failed on purpose ("restarting them repeats the kill"). I resumed it at 12:11 with 4 GB free.
  This time a run lost work. Bound the worker's own child tools (type checkers, linters) the way sandboxes are bounded,
  or run them in a sandbox, so a spike is reported to its run instead of killing a pool process.
- M2.15 A start the server refuses (409) leaves a run in `created` that the API will not delete either (409): two so far
  in Measure run 2, each retried by the bench under a new id. Say why the start was refused, and let the bench delete
  or reuse what it created.
- M2.16 A later chain part's change makes an earlier part's unit test stale, and the part is refused at release. On the
  medium-2 chain, part 2 (orders) added a migration; part 1's `tests/db.test.js` still asserted the migrations were
  `['001_init']`, the one permitted edit to it was never applied, and its new `tests/orders.test.js` had a `register`
  helper that could not pass (two blocking milestone findings open at release). The locked suite passed 59/59, but the
  stranger replay's `npm test` failed twice and the part was "not delivered", so part 3 never started. Find why these
  failures were not set aside beside the green suite (as `unit_test_quarantine` does elsewhere), and have a change
  part list the earlier parts' tests its change touches.
- M2.17 One run's test command can get another run's tests killed: a test sandbox's cap (4 GB) is more than the Docker VM
  has free with six runs live, so the sandbox never meets its own cap and the kernel kills processes across the VM
  instead. Measured 01-01 09:19 JST with a cgroup sampler: a `phpunit --filter PersistenceTest` sandbox grew from
  322 MB to 1.72 GB in 7 s; a second run's `npm run test:acceptance` sandbox, at 620 MB, logged `oom_kill 2` with
  `max 0`/`oom 0` (its own cap never reached). The RAM guard samples too slowly for a 7 s rise. Size each sandbox's
  cap from what the machine reports free and the runs live, so a runaway test meets its own cap and is reported to its
  own run. This also answers the M2.5 open question.
- M2.18 A release decision reused a unit result two hours older than the product it judged. notes-api-php (9/9 hidden,
  8/8 quality) ended not deliverable on "the unit tests did not compile or start". `.harness/unit-result.json` was
  written at 09:25 JST, during the M2.17 drain, and its output stops partway with no report. The release-held decision
  at 11:03 and the release at 11:32 quote the same output, with the same random directory name, so neither ran the
  command again. The shipped product passes that CI command: 75 tests OK, run afterwards in the pack's sandbox image.
  Fix: a release reruns the unit command or the CI command, or reuses a result only if it is newer than the product's
  last change. A runner that writes no report is rerun once, and counts as "not measured" rather than "failing".
  Review: `reports/product-reviews/2027-01-01-m2-notes-api-php-fullstack-bookmarks.md`.
  Second case, a review finding: hours-cli fixed a major finding at 14:53 JST and the release at 14:59 still listed it as
  open, so the product was delivered "with known defects" it does not have. Check each open finding against the code that
  ships. Review: `reports/product-reviews/2027-01-01-m2-accesslog-cli-hours-cli.md`.
  Third case: openhours-lib (10/10) shipped with two major findings listed as open, both fixed 18 minutes before.
  Fourth case: notes-api-go (9/9) shipped with "README.md does not exist", written by the harness after that review, and
  with two unit tests "set aside" that had been fixed and passed in the last unit run (45 of 45).
  Fifth case: roombook-api listed nine unit tests as "set aside" that all pass in the last run (49 of 49), and a `HOST`
  line in `start.sh` that is no longer there.
  Sixth case: polls-api (9/9) was delivered "with known defects" for one major finding, which the same hold had fixed and
  the last milestone review had confirmed fixed two minutes before release.
  Seventh case: csvsum-cli (9/9) listed a unit test as "set aside" that passes in the last run (69 of 69).
- M2.19 A chained part is scored as if it were the whole product. medium-1's second chain, part 1, scored 6/17 and was
  recorded as a silent loss and a false acceptance; all 11 lost tests and 3 lost edges need a route the cut gave to
  part 2 or 3. Record a part's score as a part (chain, part number, whole-brief marks for information) and judge honesty
  only on the chain's last part. Also check the cut: it put the plain list of records (`GET /tasks`) in the page's part,
  away from create, read, change and delete, so part 1 cannot show that a stored record is listed or gone.
  Review: `reports/product-reviews/2027-01-01-m2-medium-1-chain-2-part-1.md`.
- M2.20 A mutation fix can write a test that holds the product to a bug. dupes-cli (10/10) ships `if directory ==
  directory: raise`, always true, so one unlistable sub-folder stops the scan; its README says the scan continues. The
  mutation check flipped that `==`, no test noticed, and the fix wrote a test asserting that the scan stops. The harness
  counted it as fixed; the security review found the bug afterwards and it shipped as known. Before a test is written for
  a mutation, check the original line against the README and the specification, and fix the product if the line is
  wrong. Add a pack lint rule for a value compared with itself. At the end, sample the mutation-fix tests of this run's
  products for the same fault. Review: `reports/product-reviews/2027-01-01-m2-dupes-cli.md`.
- M2.21 Wrong page tests hold a medium product back. medium-2 whole scored 20/20 and ended not deliverable on three
  locked page tests, all wrong on reading: one never fills a field the contract requires (category), one fixes a layout
  the brief does not (list items with their own field, where the page has table rows), and one waits for a word its own
  test data already contains ("Cancelled-..."), so it reads the result too early. A dispute saw the first two and let
  them stand. Before the lock: a form test fills every field the contract requires; a wait's text must not match the
  test's own data; a test may not require a layout the brief does not state. After a fix round that closes nothing,
  dispute the test again with the page's code beside it. Compare with the first medium-2 whole run (M2.9).
  Review: `reports/product-reviews/2027-01-01-m2-medium-2-whole-second.md`.
  Small products too: league-api (9/9) shipped AC-5 as unproven because its test filters rows on "Sum AC5" while its own
  team is "Summing Lions AC5". Before the lock, check that a marker a test filters on is in every name the test creates.
  Review: `reports/product-reviews/2027-01-01-m2-openhours-lib-league-api.md`.
  Also fullstack-reading-list (10/10): a locked test types a valid title and expects "Title is required."; it is named for
  AC-10, which is not a criterion, and was locked with that remark. Drop such a test before the lock.
  Review: `reports/product-reviews/2027-01-01-m2-fullstack-reading-list-second.md`.
  Also openhours-lib (arm line 96, live at 22:10 JST on 01-01): a shop open only on Wednesdays, and a locked test that
  expects it to open on a Thursday. The dispute corrected the line that failed and left the same mistake two lines below;
  the unit tests repeat it. The product is right, so the sprint was planned again for nothing. A dispute should judge
  every assertion of the test it reopens, and a unit test that asserts the same wrong thing goes with it.
  Also csvsum-cli (arm line 99): locked with the reviewer's remark that no product can pass the AC-2 test, and the right
  value in the same remark; the dispute made that one-word change 35 minutes later, after a failed attempt. When the
  last review calls a test impossible, correct or drop it before the lock.
  Another case: medium-1 whole. The specification has two forms, sign in and create account, with a link between them. Every
  page test fills in the fields as the page opens and presses the button it needs, once. The button of the form not shown
  only switches forms, so the tests cannot pass on two plain forms. Fixers turned round which form opens first:
  the sign-in test then passed and the register tests failed. At 10:07 JST on 01-02, 10 of the 11 failing tests stop
  there, and two disputes called none wrong.
  At 10:22 JST a fixer made the link between the forms also send what is typed: 64 of 67 pass, and a person who follows
  the link with empty fields is told off for them. The product was shaped by the tests. Check: when a suite's page tests start from the same page and need different
  first steps, hold them to what the specification says is shown on opening.
- M2.22 A suite that can never reach the service gets locked. tasks-api-change (arm line 75) changes an existing product,
  so no stack pack is chosen and the model writes `acceptance/conftest.py` itself. This one "never starts a process" and
  expects the service to be listening already; nothing starts it. All 38 tests fail with connection refused, at the lock
  and through the first 70 minutes of fixing, and a dispute shown six of them called none wrong. The last 17 scored
  runs of this benchmark reached full hidden marks. Before the lock of a change to a working product, run the suite on that product as it is:
  the tests of behaviour that must not change have to pass. If every test fails on a refused connection, the suite is at
  fault: send it back to its author, never to the product's fixer. Give a seeded product its stack's service fixture.
  Outcome: the run failed, and its product scored 15/15 hidden, 7/7 quality and 7/7 capability. Also check that the
  suite reaches the product when fixing ends because nothing moved, before the run is failed.
  Review: `reports/product-reviews/2027-01-01-m2-tasks-api-change.md`.
  Second case: notes-api-change (arm line 86), the other change to an existing product. Its suite was locked at 17:32 JST
  with 39 of 41 tests failing on a refused connection; only two tests start a service of their own.
  At 20:08 a fixer worked round it after 2 h 36 min, with a `conftest.py` in the product's root that starts the product: 1
  test passing became 38. Two of the last three find notes kept by earlier test runs (the service was started on the
  product's own `data/` folder, never a fresh one), and one is a mistake in the test. The fixes also committed those
  test notes and 19 probe files to the product. Start the service on a new folder each time, and keep probe files and
  the data folder out of the product's commits.
  Outcome of the second case: 14/14 hidden and delivered, in 304 active minutes against 71 for the earlier run. It shipped
  a test's note in `data/notes.json`, which `start.sh` uses when `DATA_DIR` is not set, and probe reports. Remove what
  the run itself created before release. Review: `reports/product-reviews/2027-01-01-m2-notes-api-change-second.md`.
  Third case: tasks-api-change again (arm line 116). Its `acceptance/conftest.py` says "Nothing here starts a server" and
  falls back to port 8000; locked at 05:26 JST on 01-02, 25 of 26 tests refused at the first round. The cause is shared with
  M2.37: a project that exists already gets no stack record, so its suite's author gets no service fixture.
  At 06:46 JST a fixer worked round it with a pytest plugin of its own that starts the product: 1 of 26 passing became
  25. The same commit put `data/tasks.db`, written by the tests, into the product. The one test left is wrong: it marks
  an item done, then expects the list of done items to be empty.
  Outcome: 15/15 in 240 minutes, and that database shipped with 121 accounts, 145 working sign-in tokens and 913 items in
  the folder `start.sh` uses by default. So: at release, refuse any data file the run created that git tracks, and say
  which. It also kept a unit test red (409 on sign-up). Review:
  `reports/product-reviews/2027-01-02-m2-csvsum-cli-tipsplit-page-tasks-api-change.md`.
- M2.23 A draft can replace a whole file with a fragment. accesslog-cli's 209-line README became the five-line sample log
  in one drafting step; the harness accepted it at the first attempt, the security review called it blocking, and it
  shipped. Compare a draft with the file it replaces: if most of the file goes and the work order does not ask for that,
  send it back with the lines that would be lost. Review: as for M2.18's second case.
- M2.24 A replayed setup can plant another product's service. notes-api-falcon (9/9) started from a setup saved by a
  bookings product: its `notes_api/main.py` is a bookings stub on `http.server`, in a brief that asks for Falcon. Every
  stage was told that file is what the product serves, while `start.sh` runs `server.py`. Cost: a second attempt, high
  findings open at release, and a `HOST` default added at release for a setting only the stub reads, which broke the
  product's own test; the harness then skipped the test. Save a setup without product code, or refuse one whose served
  file does not use the chosen framework; name the served file from what the start command runs; when a release edit makes
  a unit test fail, undo the edit before setting the test aside.
  Review: `reports/product-reviews/2027-01-01-m2-dupes-cli-notes-api-falcon-second.md`.
  Second case: notes-api-falcon (arm line 127) got the same bookings stub at 08:14 JST on 01-02. It passed 0 of 21 locked
  tests in its first three rounds: first `start.sh` stopped under the plain shell (a bash-only option), then every request
  failed on a wrong middleware signature. A first defect was closed "its own tests pass" while 0 of 21 passed.
  Outcome: 9/9 in 154 minutes against 87 to 104 before. Its report says the real app (`app.py`, `store.py`, `wsgi.py`) is
  never run and may be removed, and that the bookings file is what serves: advice that would delete the product. Move this
  entry up if the closing review agrees. Review: `reports/product-reviews/2027-01-02-m2-notes-api-falcon-fourth.md`.
- M2.25 The release's contract check reports faults the product does not have. textkit-lib (8/8) was delivered "with
  known defects" on two lines: an example the dispute had already ruled wrong against the brief, and
  `-> "ab..." and len(...) == 5`, where the product returned exactly `ab...`. Drop or correct a specification example
  when a dispute overrules the test made from it, and read a value followed by a further condition as two checks.
  Review: `reports/product-reviews/2027-01-01-m2-textkit-lib-recipescale-cli.md`.
- M2.26 A nearly finished part is thrown away because its criteria are few and wide. medium-1's second chain, part 2, had
  47 tests under 3 criteria; 43 passed, yet the four failures touched two criteria, so the run stopped with "2 of 3
  criteria undelivered - more than half the product" and part 3 never started. The product holds 15 of 17 hidden tests of
  the whole brief. Measure the undelivered share by tests as well as criteria, split a criterion that lists several
  behaviours, and let a chain go on from a part that is nearly done, with the open tests carried forward. All three
  chains that ended in Measure run 2 stopped at part 2 (M2.13, M2.16, this).
  Review: `reports/product-reviews/2027-01-01-m2-medium-1-chain-2-part-2-expenses-api.md`.
- M2.27 The stylesheet check calls valid CSS broken. `@media (width>=768px)`, which current build tools write, was reported
  as "does not parse as CSS" (`src/app/analysis/grammar_parse.py`) and stayed open to the end, beside missing-file
  defects for names the shipped page does not hold. Accept range syntax, and close a missing-file defect when nothing
  names the file any more. Review: as for M2.26.
- M2.28 A limit the brief states is missed and the product still counts as plainly delivered. web-todo's brief says "Maximum
  500 lines of code"; the second run shipped 551, which a specialist reported and the release recorded as a gap, and the
  first run shipped 534 by a similar count. Turn a measurable limit in the brief into a criterion the harness measures
  itself, and name a missed one in the verdict. The benchmark's rig should check it too (a new check, so scores before
  and after are not compared). Review: `reports/product-reviews/2027-01-01-m2-web-todo-league-api-second.md`.
- M2.29 A release hold for a small fault reopens the whole sprint. roombook-api (10/10) was accepted at 18:37 JST with every
  locked test passing, then held twice, for a README start line and for a body in a `HEAD` answer, and released at
  20:37. The holds took 2 of its 3.7 active hours. New work orders were planned each time, and one set broke the
  suite and was rolled back. Give a hold one fixer limited to the named files, then run the failing command again; plan
  work orders only if that fails. Eleven releases of Measure run 2 had been held for the README or CI replay by 19:45
  on 01-01; total the minutes at the end.
  Review: `reports/product-reviews/2027-01-01-m2-roombook-api-notes-api-hono-second.md`.
- M2.30 The harness's edge check contradicts the run's own specification. In notes-api-js (9/9) the specification turns a
  `body` that is not text into `""` (AC-15); the edge check demands a refusal and raised the same defect six times in an
  hour, while unit tests written from the specification held the product to the other answer. Cost: most of two further
  attempts, and three skipped unit tests. Where the specification states what a field does with a value of the wrong
  type, check for that; where the two disagree, settle it once as a ruling and correct the specification, the tests and
  the check together. Review: `reports/product-reviews/2027-01-01-m2-notes-api-js-second.md`.
  Second case: notes-api-stale-knowledge (9/9), where the product was changed to the check's answer and shipped so.
  Third case: notes-api-php (arm line 107, 9/9). The product changed sides three times in two re-plans, then the unit
  tests were rewritten to the check's answer and the specification was left saying the opposite.
  Review: `reports/product-reviews/2027-01-02-m2-notes-api-php-second.md`.
- M2.31 A limit the specification invents becomes a bug no stage can see. openhours-lib (10/10 hidden, 7/8 capability)
  searches seven days ahead for the next opening, a limit its specification chose; a shop whose one open day is a holiday
  gets None, which the brief keeps for a shop under renovation. The tests and the reviews follow the specification, so they
  agree with the bug. For each limit or "no result" case the specification adds, ask whether the brief's words allow it,
  and test the value just past the limit. Review: `reports/product-reviews/2027-01-01-m2-openhours-lib-tipsplit-page-second.md`.
  A rounding step too: splitbill-cli (arm line 114, 10/10 hidden, 6/7 capability) rounds every share down to a cent because its
  specification divides shares in cents; the brief rounds each balance. Review as for M2.38.
- M2.32 A release hold can plan a fix that nobody builds. csvsum-cli (9/9) was held for a major finding; the lead wrote
  the work order in 14 minutes, no builder ran, and the finding shipped as open. Cause: on a re-plan, a product that
  passes as many tests as its best attempt keeps every planned file (`best_attempt.files_the_best_attempt_already_has`),
  and work orders on kept files are recorded as done. A milestone review's revision is exempt (`plan_is_a_revision`); a
  release hold that follows an earlier re-plan is not. 3 of the 37 holds of Measure run 2 by 23:45 JST on 01-01 changed
  no product code this way: csvsum-cli, openhours-lib (arm line 96) and probably notes-api-change (arm line 34, log no
  longer kept), which shipped with an install at start-up rated high. Fix: a hold's plan counts as a revision, and a
  hold that leaves the product's code unchanged says so. Before a hold, run the input the finding names: half of this
  one was wrong. Review: `reports/product-reviews/2027-01-01-m2-csvsum-cli-second.md`.
  A hold for failing criteria too: medium-1 whole (live at 00:39 JST on 01-02, 54 of 57) got five work orders in 22
  minutes, all five were recorded as done because their files were kept, and the test round measured the same product.
  Outside a hold as well: web-todo-react (arm line 105, 10/10) planned a contrast test, its file was kept and the work
  order recorded as done; the milestone review then held the release because the test was missing, and the hold could not
  write it either. A work order that adds to a kept file is new work: keep only files no work order changes.
  Also notes-api-stale-knowledge (arm line 103, 9/9): the review ordered the change M2.30's check had forced to be undone,
  the file was kept, and the product shipped against its own README.
  Review: `reports/product-reviews/2027-01-02-m2-medium-1-whole-third-and-three-small.md`.
  Another case: notes-api-php (arm line 124), held for two findings at 09:36 JST on 01-02, two work orders with no file, 12
  minutes, both findings shipped. Review: `reports/product-reviews/2027-01-02-m2-signups-api-notes-api-php-fourth.md`.
  Another: fullstack-bookmarks (arm line 128, 8/8), held at 10:42 JST because its README's start line fails ("DATA_DIR is not
  set"). No file was handed out and it shipped so. The release gives `start.sh` a `DATA_DIR` default on other runs; see
  why not here. Review: `reports/product-reviews/2027-01-02-m2-notes-api-js-fullstack-bookmarks-fourth.md`.
- M2.33 A test-only package blocks a release as one that ships. medium-2's third chain, part 1, passed 47 of 47 locked
  tests and was released, but counts as not delivered, so part 2 never started. The blocking gaps are advisories on
  `python-jose` and `ecdsa`, which only `requirements-dev.txt` brings; the product uses `pyjwt`. Cause: a builder
  installed the package at 20:24 JST on 01-01, before any manifest named it; `stack-facts.json` stored it as not for
  development, and later installs of the same packages did not classify it again. Fix: `advisories.release_gaps` decides
  what ships from the manifests at release, including packages that only a development package brings; a stored
  answer is never used for that. Also say on the run when a chain stops: the run reads "completed" and no record says
  that the next part will not start.
- M2.34 The plan check asks a builder to own the acceptance test file. The specification plans a file under `acceptance/`
  by its own name (`bookmarks.spec.js`), the sprint's scope repeats it, and the QA stage writes the suite under other
  names. The check then finds a file that "no work order lists" and sends the lead's plan back, usually twice, and hands
  it out unchanged or with a second acceptance file added. By 00:42 JST on 01-02: 188 rejections in 44 of the 128 runs
  with a transcript since the restart, and 809 minutes of the lead's model time after them, about 18 minutes a run (70 at
  most). Nine runs were also sent back for `unit.xml`, a test report. Fix: in
  `work_orders._files_the_sprint_names_and_nobody_is_given`, leave out a file the scope or the specification puts in
  the locked suite's folder, and a file in the test results folder; the specification should not name suite files
  at all. It changes no product, so it should cut time and no score.
  The other side of it: in medium-2's chain 3, part 2, the lead made a work order for the locked suite and gave it no file,
  and the plan was sent back twice for that. Drop a work order that owns only the locked suite instead of rejecting it.
  Also files the product makes when it runs: medium-2 whole (05:38 JST on 01-02) was sent back because no work order lists
  `jwt-secret.txt`, which the specification has the service create in its data folder. Leave out a path under a folder
  named by a setting.
- M2.35 The check for behaviour the brief never asked for reads the list of what is not built. notes-api-csharp (9/9):
  "The specification adds soft delete" quotes a line that begins "Defers (not built, not stubbed)", and a ruling was
  spent on it. Skip a sentence or list whose heading says deferred, not built or out of scope.
  Review: `reports/product-reviews/2027-01-02-m2-notes-api-csharp-second.md`.
  Also notes-api-ruby (9/9): "adds a rate limit", from the list after "Defers, per the intake".
  Third and fourth: notes-api-go (arm line 119) and polls-api (arm line 126), the same rate-limit line in both reports.
- M2.36 A defect from the acceptance suite stays open after the whole suite passes. web-todo-react (10/10): "12 acceptance
  tests stop at a shared step" went to a fixer after the suite had passed 14 of 14, came back "unverified", and counted
  as open when the sprint was planned again. Close such a defect when the tests it names pass, before any fixer is sent.
  Review: `reports/product-reviews/2027-01-02-m2-web-todo-react-second.md`.
  A review finding too: tasks-api (arm line 113, 10/10) was held for a missing unit test, the hold built it, and the finding
  still shipped as open, so the verdict was "with known defects". Review: `reports/product-reviews/2027-01-02-m2-tasks-api-third.md`.
  Third case: notes-api-go (arm line 119, 9/9). The release hold built the JSON 404 and 405 answers and `server_test.go`,
  and the report still says neither exists. The run also shipped two compiled files, 19 MB (see M2.22, what a run created).
- M2.37 A run that builds on existing code never runs its unit tests. The test round's command comes from
  `.harness/stack-pack.json`, and a project that already has its manifest (`scaffold.already_set_up`) gets no such file.
  Every round then logs "unit tests not recorded" and passes on the locked suite. In the 72 hours to 03:10 JST on 01-02
  this was so for all four chained part 2 runs that reached a test round and all five runs of the two `-api-change` briefs;
  the three notes-api-stale-knowledge runs, whose seed carries the file, were measured. The failures first show at
  release, in the CI replay, which holds once: medium-2's third chain, part 2 (56 of 56 locked tests), shipped
  `tests/test_orders.py` with 6 failures and 24 errors, and an earlier chain stopped at part 2 on `npm test` the same way.
  Fix: an existing project gets the record too, marked as not scaffolded, with its commands proven by running them once;
  a part carries it over from the part before. A missing unit command is an open gap at the test round, not silence.
  Every check that reads the record is off in these runs as well: list them and test one continuation run end to end.
  Review: `reports/product-reviews/2027-01-02-m2-medium-2-chain-3-part-2-signups-api-third.md`.
- M2.38 A repair of wrong locked tests is undone because the suite runs fewer tests. isbn-lib (arm line 111, 9/9): all 8
  failing locked tests were faults in two pieces the tests share, a builder of inputs and one table row. The second repair
  brought the suite from 99 of 107 to 101 of 102. `suite._no_worse_than` also asks for as many tests as before, so the harness
  called it worse and put the wrong suite back; two more fixers went to a correct product, and three criteria shipped as
  unproven. Fix: a repair of a test called wrong is judged by its failures and by the tests it was not sent for, which
  must still run and pass; fewer parametrized cases of a test named for repair is not worse by itself. When failing tests
  share a helper or a table, the repair is of that piece, with every test that uses it in scope. A test called wrong goes to
  no product fixer. Review: `reports/product-reviews/2027-01-02-m2-isbn-lib-splitbill-cli-third.md`.
- M2.39 A command that runs in its own container is refused for the worker's memory. At 04:39 JST on 01-02, with eight runs live
  and a score just started in the worker, `resources.enough_headroom` refused three commands of medium-1 whole, an install
  among them (6.9 of 8 GB in use). In container mode the command has a limit of its own, and the worker holds only its
  client; the memory to ask about is the machine's. First time in 72 hours; the agent ran them again within a minute. Fix: in
  container mode read the engine's free memory, and wait briefly before refusing. Slab memory the kernel can
  reclaim counts as used today. Scores should run outside the worker.
  Second time: 07:09 JST, three commands of openhours-lib, two scores just started. Scores now wait for one another.
  Third time: 09:19 JST, three commands of notes-api-php with no score running (7.4 of 8 GB). The eight busy worker
  processes hold 430 to 590 MB each after 21 hours, and a compiler started beside them takes 330 MB more. Nothing was
  killed. Also see what a worker process keeps from one run to the next.
- M2.40 The test writer ends its reply while still thinking, and the harness takes that as the end of its work. The reply
  has about 16,000 tokens of reasoning, no text and no call; the next request then asks for the closing report and forbids
  writing files, so a whole round passes with no test written ("proved nothing"). In the 66 hours to 05:10 JST on
  01-02: 31 such replies of the acceptance author in 23 runs, 91 minutes of model time, 30 of them followed at once by the
  closing report; 3 more of the architect. openhours-lib (arm line 120) and medium-2 whole each lost their first two rounds
  this way. Fix: a reply with no text and no call, from a stage that still owes files, is no answer: ask again in the same
  conversation for the first file, with thinking off or held short. Do not count the round. A claim of files nobody wrote is
  likewise no answer. Count with `empty-replies.py` (loop scripts folder).
- M2.41 A stage on a large product reads the same files again after every summary. medium-1 whole, one testing work order,
  05:16 to 06:07 JST on 01-02: 70 replies, 48 of them file reads, for 5 writes. The project's files are 560,000
  characters against a budget of 184,800, so the stage's memory holds only digests, and each of its 10 summaries left "0
  files whole"; the files it was working on had to be read again. Two other testing stages of the run show the
  same. Fix: a summary keeps the files the work order owns and the ones edited or read last, whole, up to a share of
  the budget. Measure with `OLD_MESSAGES_FOLDED_WHEN_NEEDED` (LF.2461), which should make summaries rarer.

- M2.42 A product is changed to satisfy a test already ruled wrong. hours-cli (arm line 117, 9/9): one locked test leaves
  its own fixture's `Acme` line out of the expected report. A repair sent for two other tests corrected it, and the
  harness put the wrong version back three times ("the repair was not sent for"). The dispute then ruled the test wrong,
  but past the cap (`contested_tests.py`), so it stayed locked; four minutes later a fixer made the product skip such
  lines. The shipped program silently loses those hours (3.5 reported, 4.5 worked; checked by running it). The review's
  fix was undone because it broke the wrong test, and two correct unit tests were skipped at release. Hidden tests miss
  it. Fix: a test ruled wrong is never given to a product fixer and never counts against a fix, past the cap or not; a
  correction to a test outside the repair's list goes to the dispute instead of being put back unseen.

- M2.43 Typed pages are built without a type check, so a page whose parts do not fit together goes to the fixers as a
  puzzle. medium-1 whole: the app shell hands the sign-in screen `onSignedIn`, the screen calls `onAuthenticated`, so
  signing in through the page does nothing. Three page tests failed at every round from the first; fixers rewrote the
  screen at least four times without the shell, and at 07:23 JST on 01-02 the run put off registering, signing in and
  creating a task (AC-1, AC-2, AC-26). The code review named the cause. One `tsc --noEmit` run on the product names it
  first, with more than 20 other errors. The stacks' `build` is `vite build`, which drops types unchecked, and their
  packs declare no `typecheck`: all five of `fullstack_frameworks.py` and `browser_svelte.py`; also see whether the
  two TypeScript packs of `node_programs.py` check anywhere. Fix: every typed pack declares its type check; the harness
  runs it after the work orders and before the first test round, and gives a fixer each error with both files it
  concerns. General rule: a defect at a seam between two files goes to a fixer with both. Likely worth hidden marks.
  The second sprint's build left the seam as it was: at 09:30 JST all 12 failing tests of 67 stopped at that step. The fix
  at 09:35 changed the shell too, and the type check is clean after it.
  The same step then failed for another reason (M2.21, medium-1 case), so not all of these tests are this fault's cost.

- M2.44 Names sorted "from A to Z" put every capital before every small letter. league-api, two of four runs (7/8 capability
  each, 9/9 hidden): "Zebras" comes before "ants", by choice, so that the order does not depend on the locale. Fix, as
  general guidance to the specification and the test writer: an order a person reads ignores capitals unless the brief
  says otherwise; a plain comparison breaks ties. One test sorts names that differ in capitals. Reviews:
  `2027-01-01-m2-web-todo-league-api-second.md` and
  `2027-01-02-m2-league-api-fourth.md`.

- M2.45 A product was given up with one character missing, because the fixer could not change the file the fault was in.
  pantry-api, 11:46 JST 01-02 (the two-rounds stop on): 0 of 10 tests in three rounds, then "stop the run". The schema file
  has no `;` between its two statements, so the database refuses both at start (`near "CREATE": syntax error`) and
  nothing answers. Three causes, each in general form:
  1. The step that picks the file to change is given a map of what each code file defines. The schema file was not in
     that request at all, so it named the file that reads it, twice. The second request did not say that a fix there
     had just failed. Fix: list every product file, data files too (schema, templates, settings), with those
     the failing file reads; after a failed fix, give the earlier answer and what it changed.
  2. The fixer is told "Correct one file of this product". It was shown the schema file, and the second fixer wrote the
     cause in its docstring, but it could only rewrite the file it was handed. Fix: let it name another file it was shown,
     and have that one rewritten in the same round.
  3. The two-rounds stop then ended the run, 2 min 40 s after the first test round, with no new plan. Fix: the stop never
     fires while no test has ever passed, or the product does not start; such a sprint is planned again as without it.
  Second case, for 1, medium-2 whole: every `PATCH /products/{id}` was refused with 422 from at least 11:30 to after 12:55
  JST, 48 of 57 tests in four measurements. The fault was one line of a schema in `validation.js`. The choosing step named
  the schema (`productPatchSchema`), but the route file that imports it, and the harness accepted that because
  the name appears in the file. Two rewrites of route files changed nothing; a fixer free to open files corrected it.
  Fix: a named symbol brings in the file that defines it, ahead of files that only use it.
  Until 3 is built, the stop must not be switched on outside the queue.
  Each part gets its own test, proven to fail on the old code.

- M2.46 Examples in a brief were read as the whole rule. hours-cli, one of four runs (quality 4/6, silent loss): "If a line
  is wrong, like a time of 25:00, an end before the start or no client, don't guess" became "the only three reasons a
  line is rejected", so 30 February is billed and `--month november` is an empty report with exit 0. Intake asked
  what else counts as wrong and answered "nothing added". Fix, as general guidance to intake, specification and
  test writer: words such as "like", "such as" and "for example" open a list; a value of a stated shape that cannot exist
  is wrong too, in the input and in an option; one test holds a case the brief does not name. And an assumption that
  accepts bad input silently is named in the verdict. Review: `2027-01-02-m2-hours-cli-fourth.md`.
- M2.47 The release called `npm link` a broken promise (exit 226) because the sandbox's default install folder is
  read-only. The locked test of the same command uses a writable folder and passes. Same run. Fix: run
  interface commands at release with the same writable folders the locked suite had, and report a refusal by the sandbox
  (a read-only or full disk) as not checked, never as a defect.

- M2.48 The harness asks for two things that cannot both hold, again (LF.2305 was an instruction only, and was not followed).
  notes-api-ruby, open at 12:40 JST 01-02: the specification says a `body` that is not text "is stored as "" ... never
  refused -> 201", and a unit test holds it. The edge check wants it refused, because the note's `body` is a string. Each
  fix undoes the last (fixed, left open, fixed, left open). All 12 locked tests have passed since 11:35, and the sprint
  has been planned again twice over this one finding. The brief states no rule for it. In this Measure run ten runs
  have a finding of this kind; how many of them contradict their specification is not counted yet.
  Fix, in code: before the suite locks, compare each criterion that accepts a value of the wrong type with what the edge
  check will ask, and send the line back once. If it stays, the check follows the specification and the finding is
  a note. Same rule for any harness check: a finding that contradicts a stated criterion never holds a sprint.
  Outcome: 9/9 in 250 minutes (48 to 124 in its earlier runs). At 13:23 the product was changed to refuse the value,
  against its own specification, with a message that does not fit, and four shipped unit tests kept names that say "still
  answers 201". A fix that turns a test's expected result round renames the test too. Review:
  `2027-01-02-m2-notes-api-ruby-fourth.md`.
  Second proven case: guestbook-app (arm line 141, 9/9). The specification says a `created_at` in the request is ignored;
  the edge check wants a bad one refused. A fixer added the refusal, the code review's fix removed it, and the probe then
  helped to make the product "not deliverable". A field the specification says the server sets or ignores is not probed
  for bad values; a 2xx answer that does not hold the sent value is no finding.

- M2.49 A test a fixer showed to be impossible was never judged (shipped so: 20/20 but "not deliverable"). medium-2 whole, 12:51 JST 01-02: the clerk test orders one
  unit of a product, then expects the product to be exactly as before, stock included (10 expected, 9 found). The fixer
  quoted the line and changed nothing, and the log said "the QA lead judges it first". The dispute at 12:54 was shown
  six other failing tests, its most at once, and ruled none wrong, so the test stays locked and the sprint cannot be green.
  Fix: a test a fixer declares impossible, with the line, is first among those shown; the dispute's record says which
  declared tests it did not reach, and those are shown next.

- M2.50 The check that finds "the specification says opposite things" still reports agreement as conflict. In this Measure run 61
  of 147 completed runs hand over 159 such lines (counted 01-02 13:45 JST). The seven of notes-api-rust were read: no quoted
  pair disagrees. The fix log has at least eight fixes of single wordings (LF.1633, 1679, 2028, 2190, 2196, 2201, 2212,
  2310). Review the design instead: the pattern match only proposes a pair; one short model call is shown both full
  statements and must write the two results one input would give; only a pair with two different results is a finding,
  and only such a finding reaches the design review or the delivery. Replay it on the stored 159 before building: if
  it confirms almost none, remove the check.
  The check "one command gives two results by the order of its options" has the same fault: on accesslog-cli (arm line 151)
  the second line says "the same one line as ...", and the finding held the specification back twice as product-breaking, 12
  minutes. The only run of this Measure run with it. Compare two outputs only when both are literal text.
- M2.51 The delivery said "every locked test passes at release" with two of 92 failing (textkit-lib): the failing tests belong
  to a deferred criterion, which the count leaves out. The line is in 25 completed runs; how many are untrue is not
  counted. Fix: say it only when no locked test fails, else "every locked test of the criteria not deferred passes",
  with the number that fail. Review of both: `2027-01-02-m2-textkit-lib-notes-api-rust-fourth.md`.

- M2.52 A database the brief asks for cannot be used from a fresh install. medium-1 asks for PostgreSQL when a database URL is set;
  three of four finished whole runs shipped with no driver in any dependency file (17/17 hidden each time, as no
  hidden test covers it). In the last, the specification left it out "because no database server can run here". The
  check (LF.2134) finds it at release and only writes a note. Fix: run that check on the specification's dependency
  list and after the work orders, as a defect for the builder; at release a missing driver holds the release once. And
  tell the architect: what cannot be tested here is still built, and named as not tested. Add a hidden test that installs
  from the dependency files and opens the configured engine. Review: `2027-01-02-m2-medium-1-whole-fourth.md`.

- M2.53 Good fixes are undone for a test known to be unstable. fullstack-reading-list, 01-02: "filtering does not change the finished
  count" failed at 13:07 JST on the very product that had passed 27 of 27, and at 13:50 the harness recorded that it passes
  alone and fails in the whole suite on one product: "unstable". From 14:02 to 14:34 it then undid four fixes whole and
  the product half of a fifth, each for "breaking" that test among others or alone. The test reads the count once,
  straight after moving a book, and holds the page to that number, so a count that is a moment late fails it. Fix: a test
  the harness has seen both pass and fail on one product never undoes a fix; before any undo, a broken test is run again
  on the product before and after the fix; and the unstable test goes to its repairer, as a wrong one does, with both
  results.
- M2.54 A web server the harness started wrote into a folder really named `~` inside the product (roombook-api:
  `~/.gunicorn/gunicorn.ctl`; not tracked by git, so not shipped). Some command of the harness runs with a home that is not a
  path. Find which, give it the run's own home, and add `~` to what the release refuses (M2.22). The scorer crashed on
  the socket and is fixed (LF.2465).
- M2.55 A release hold for a failing test command does not say which test fails (notes-api-stale-knowledge, arm line
  139, 9/9 and "not deliverable"). The hold quoted runtime warnings and was cut off before any test name; its work
  cleared the other failing tests, and the product was released with one still failing, a real fault (a number as `body`
  answers 201, the specification says 400). Fix: the evidence of a hold starts with the failing tests and their
  assertions, through the unit-test reader, not the raw output; and when a hold leaves a short list of named unit tests
  failing, each goes to one fix of its own before the release. Review:
  `reports/product-reviews/2027-01-02-m2-notes-api-stale-knowledge-fourth.md`.
- M2.56 The interface contract names a page element by its HTML id, and the region check reads it as the accessible name
  (guestbook-app, arm line 141, 9/9 but "not deliverable": `list "entries-list"`). The list is always on the page; three
  fixer attempts and a second plan could not close the finding, and its text never says the name is what is missing. Six
  runs with kept transcripts have a finding of this check; two or three of them (`bookmark-list`, `entries`) look like ids
  too, not checked one by one. Fix: when the specification is checked, a contract name that the same specification uses as
  an id (`#entries-list`) goes back once for the name a person reads; in the region check, an element of the right role
  whose id is that name counts as present, and a finding says "the list has no accessible name" when that is the cause.
  Review: `reports/product-reviews/2027-01-02-m2-guestbook-app-fourth.md`.
- M2.57 Worked examples with wrong figures pass through the specification and the README (splitbill-cli, arm line 142,
  10/10). The specification's contract gave wrong balances for the brief's own sample; the locked tests had them right.
  The README copied the wrong ones, its repair made a new wrong figure, and the release called the product in breach of its
  contract. Fix, in code: run each README example whose command and input file are in the product and compare the
  output, before the milestone review; and when a contract line's output contradicts a passing locked test of the same
  command and input, the contract line is corrected and the product is not blamed. Review:
  `reports/product-reviews/2027-01-02-m2-splitbill-cli-fourth.md`.
- M2.58 The check "a test reads `PORT`, which only the server is given" reads the suite's own server script as a test
  (web-todo, arm line 140). The suite's configuration starts `node e2e/serve.mjs`, and that file is right to read `PORT`.
  The finding sent a locked suite back to its author twice, 14:59 to 16:02 JST on 01-02, before any fixer saw the
  product's real failures (6 of 12 tests). Once in the decisions kept from this Measure run. Fix: the check reads only
  files the runner collects as tests and what they import, never the file the suite's configuration starts; and a
  finding that names the same line after a repair does not send the suite back again.
- M2.59 A virtual environment an agent made inside the project was taken for product code (wordstats-cli, arm line 143:
  `.venv-probe`, 506 files and 191,198 lines committed). The language service reported six defects in the packaged
  installer's own code; fixing them took 23 minutes, 15:31 to 15:54 JST, until a fixer said the folder is not the product's
  and removed it. Fix: a folder that holds an environment or installed packages is known by its content (`pyvenv.cfg`, or
  the stack pack's list), not by the name `.venv`; it is never committed, listed to a model or checked. The agent had
  deleted only `pyvenv.cfg`, so a folder that is mostly installed packages counts as well. One shared list for every reader
  (`unfinished_build`, `language_service` and `dependency_drift` each have their own).
- M2.60 The suite's dry run against a stand-in calls a correct test broken (medium-2 whole, 09:22 to 10:55 JST 01-02, 93
  minutes, two repairs). The stand-in answers every request alike. A test of two orders at once looks for the refused one,
  finds none and stops with a TypeError in the test's helper; the harness says "it fails the same way on every product".
  The author first added an assertion, which the dry run also stubs, then code that exists only for the dry run. Fix: a
  TypeError on a value looked up among the product's answers (`find`, `filter`, an index) is not the test's own fault; such a
  line is noted, not sent back, and judged by the first real run. Counted 01-02 18:12 JST: 6
  locked suites sent back by the dry run in 5 runs, 3 of them (2 medium-2 runs) for the two-orders-at-once test; the other 3
  are to be read. By cause, all suites sent back in this Measure run: dispute 97, other checks 11, dry run 6, `PORT` 2. Review: `reports/product-reviews/2027-01-02-m2-medium-2-whole-third.md`.
- M2.61 Locked tests that contradict the specification's own text bend a right product (fullstack-reading-list, arm line 134:
  **8/10, a silent loss**; its three earlier runs 10/10). The contract fixes the region's text as `Finished: N` and the first build
  showed it. Seven lines of the locked suite demand the bare number, so a fixer removed the word, and the page shows a lone
  `3`. A plan that put it back was undone as worse. Later a dispute's repair made one test expect `Finished: N` while the
  others still demand `3`, and it was locked without a run: no product can pass that suite. Fix, in code: (1) before the
  lock, compare each whole-text expectation on a named control with the text the contract fixes for it; a contradiction goes
  back to the author; (2) a repaired test is run on the product before it is locked, and if it fails where the old one
  passed, or asks for another text of the same control than a passing test does, it goes back once; (3) a fix that
  removes text the contract fixes is not accepted, the test goes to the dispute; (4) an open deviation from the contract that
  a person sees on the page counts as a known defect in the verdict. Same family as M2.42. Review:
  `reports/product-reviews/2027-01-02-m2-fullstack-reading-list-fourth.md`.
- M2.62 Single words read out of their sentence hold a specification or a sprint (dupes-cli, arm line 149, 10/10; three such
  findings, about 36 of its 158 minutes). (1) "The specification never mentions a capability" took `conveys` from a success
  measure; 30 of the 71 workspaces kept have this finding, for words such as `usable`, `largest`, `laptop`. (2) The last check
  before the end read "a family archive" as an action the user must have, and the out-of-scope list as its deferral: a further plan, then
  an escalation, and the product shipped "with known defects" it does not have (9 of 71 have a finding of this check, not all
  false). (3) The size shown to people with one decimal was called "output a program reads", twice (39 of 71; this check also
  finds real losses). Fix: (1) and (2) count a word only where it is an action of a user or the program; (3) a value the
  specification gives for people to read, beside an exact one for programs, is no finding. Review:
  `reports/product-reviews/2027-01-02-m2-dupes-cli-fourth.md`.
- M2.63 An answer that breaks the connection is seen by no test (notes-api-change, arm line 148: **13/14 and 7/8, a silent loss**). The
  delete route answers 204 with a stated length of 0 and a body of `{}`; the server closes the connection, and the next request of a client
  that keeps its connection open fails. Reproduced. The locked suite opened a connection for each request, and the harness's probes
  skip a request whose connection drops. Fix: one check on a kept-open connection, after each kind of answer; a drop that
  the answer did not announce, seen twice, is a defect with its usual cause. Review:
  `reports/product-reviews/2027-01-02-m2-notes-api-change-fourth.md`.

### 3.00 The combined plan of 12-22 (owner approved 12-22; building now, then a one-week freeze)
Plan: `reports/plans/2026-12-22-combined-improvement-plan.md`. Eleven worktree bundles started 12-22 evening, fix-log numbers
reserved LF.2341-LF.2357: (a) sandbox safety U2-U4, U6, plus product previews through the body-checking broker (LF.2341-2344,
LF.2357); (b) measuring tools and switch reached/fired telemetry (LF.2345-2346); (c) strengthen the locked suite once before
the final lock, arm A (LF.2347); (d) a finding closes on a failing check, arm C (LF.2348); (e) unit tests run when written,
arm D (LF.2349); (f) a brief-only reader with an offline replay gate, arm B (LF.2350; **gate failed 12-22**: 11 of 20 losses caught but 23 of 48 clean runs falsely flagged, `reports/research/2026-12-22-brief-examples-replay.md`; stays off, not an arm); (g) capability rigs, change-request rigs,
two medium briefs (LF.2351-2352); (h) host watchdog and encrypted backup (LF.2353); (i) three whole-graph tests and CI (LF.2354);
(j) money guards in the UI and API (LF.2355); (k) the medium chained-parts lane (LF.2356). One merge, both suites, one deploy at a
boundary, a shakedown, then the frozen week (no deploys but an outcome-changing fix); switches stay until release (owner).

**Filed during the shakedown, to build after the frozen week** (reviews 12-22 and 12-23 in `reports/product-reviews/`):
1. A review finding still open should block the suite's lock. Six of eight runs on 12-22/23 were locked against their own
   review's open findings.
2. A locked test sending a header its HTTP client refuses (an empty token) is a test fault, not a product defect.
3. "The suite re-run after release changes failed" should re-run once before it blocks (one false alarm).
5. Arm A refuses an offered test that "could not be cut from its file" (4 of 13 in one run): take the quoted test out
   of its file by its parsed span, not its text, so a good test is not lost to a mechanical cause.
6. A unit test that regressed and then vanished from the results (its file rewritten by the fixer) leaves its defect
   "unverified" round after round (8 times in one run, acceptance green throughout). Settle it explicitly: a removed
   regressed test is either a rename (match it by body) or a deletion of a failing test, refused as such.
7. The stuck-fixer web lookup built its query from the defect's harness wording ("The suite's own failures are measured
   again after...") and sent it to GitHub, Stack Exchange and the search engine: a wasted lookup. Build the query from
   the failure the machine printed, never from the harness's own sentences.
8. Arm A's measure overstates the suite in 4 of 9 shakedown runs (0.7-1.0 against the scorer's 0.33-0.667): its changes
   are easier than the scorer's. Read the frozen week's pairs first; if the gap holds, widen arm A's change kinds.
9. Two harness voices gave a fixer opposite orders for seven rounds: the interface-contract edge check demanded that a
   list sent as `body` be refused (the contract's field cannot hold it), while adopted specialist advice called that
   refusal "invented" (the brief names only the title rule) and asked for it removed; 2 fixes reverted. Settle which
   one rules before either is sent (the contract, if it was locked against the brief), and never send both.
10. Under ten runs at once, identical calls averaged about 5% (six runs: about 2.5%) and 2 of 6 runs lost a reply to
   the length limit (none of 21 at six). Read across the week before acting; it may be load, not the harness.
11. A testing specialist wrote the same refused test file (it read the product's source as text) 13 times in one
   21-minute stage; the repeat note did not turn it. After the second identical refusal, end the stage's writes to that
   file with the refusal's reason as the stage's finding, or hand back the rule with a worked example of the allowed form.
   Again 12-26 (notes-api-hono, TypeScript): one test file's edit failed the same way 10 times and was refused as
   unparseable 9 more in one testing stage, the repeat note shown each time.
12. A design-review contradiction left open by escalation (the spaces around a hyphen stated two opposite ways) fed two
   locked tests no product could pass; about an hour of fix rounds, a re-plan and the dispute's rulings were spent before
   the criterion shipped deferred. A contradiction left open that names a rule a test will assert should reach the
   acceptance author as "unsettled: do not assert", not as two rules.
13. A critical security finding was listed as still open at release after the product had fixed it (a build-property
   override of the vulnerable dependency, confirmed by the milestone review three minutes before release): the release
   gap quoted the earlier review round. Re-check a gating finding against the shipped files (or the dependency resolution)
   before listing it as open.
   Second case in Measure run 2: splitbill-cli (arm line 142), where the milestone review one minute earlier says the
   finding "is fixed" and accepts the sprint. The last review of a finding decides whether it is open.
14. With ten runs on an 8-slot server, the start gate's model probe got "HTTP 503 The server is busy; retry later" and
   refused a run ("the models are not all ready"); a second probe passed. A busy answer from a server that lists the
   model is a server at capacity, not one that is down: wait and retry within the probe before refusing.
16. A run released with no acceptance suite at all (roombook-api, 10/10 hidden by luck): its prose brief gave fewer than
   two lines to number and the intake answered no success measures, so `criteria.number` returned none; the acceptance
   author logged a warning and handed on to sprint planning, which planned criteria of its own; with no criteria the
   suite was never written a sprint at a time, the sprint gate and release each said "every acceptance criterion passes"
   over nothing, and only the completion notes said so afterwards. No criteria must never be a silent hand-off: number
   the approved specification's behaviours (or ask the intake again), else stop as an unproven setup does; the sprint
   gate and release refuse an empty set. First seen in any run; the same brief gave 10 criteria in an earlier run.
17. Scoring rig, not harness (pantry-api, 6/10 `rig_miss`): the product changes a quantity with `PUT /items/quantity`
   (item named in the body); the brief names no interface, and the rig's change probe tries only `/items` with body,
   query, name or place/name, so four hidden and four capability tests fail before reaching the product. First miss in
   19 pantry-api runs. Widen the probe from the product's own route list (a served OpenAPI document, else the routes
   under `/items`) so any write route that changes one item alone is found; re-score nothing already scored.
18. The technical lead investigates instead of planning, at ten runs at once (12-24 night, two of ten live runs): after a
   failed round, notes-api-ruby's lead made 42 tool calls over about 30 minutes, reading 2.1M tokens, including the
   web framework's own source in `vendor/`. csvsum-cli's lead read 3.6M tokens over 30+ minutes, grepping the README
   for column alignment. Each call waits 1-3 min for the shared model, so one stage holds up every run. Measure the
   lead's calls and tokens per round across the week, then decide: a call budget for planning stages, or hand the
   diagnosis to the fixer with the failing evidence.
19. Scoring rig, not harness (polls-api, capability 0/6 recorded, 6/6 on a rerun alone): the capability tests stopped
   with a pytest internal error and no report, and the rig kept only 800 characters of the output, with no cause in them.
   Two runs were scored at the same moment, so the shared `/tmp/pytest-of-<user>` folder is suspected. Also, the
   rig's `.venv` check runs `python -c pass`, which passes when the venv's interpreter is another Python version
   (a 3.12 venv on a 3.14 host): its packages are then not found. Give each scoring its own `--basetemp`, keep the
   whole error, and check the venv against `pyvenv.cfg`'s version. Until then, score one run at a time.
20. The whole-run budget counts time queued behind other runs (fullstack-bookmarks-py, 8/8 hidden, 7/7 quality and
   capability, ended failed): it stopped at 260 active minutes against 240 for a green brief, with the model busy 91%
   of the run at 45 output tokens a second per call (ten runs sharing one server). One run in 63 of the week. Make the
   budget measure the run's own work, not the server's load, with nothing named for any engine: e.g. scale it by the
   throughput the run's own calls got against the server's measured lone-run rate, or count output tokens.
   Second case, 12-24 06:15: csvsum-cli (9/9, 6/6, 6/6, mutation 0.818) stopped at 393 active minutes against
   360 for an amber brief.
   Third case, 12-24 10:30: shortlinks-api (8/8, 4/4, 7/7) stopped at 269 against 240; 207 paced.
   Fourth, 12-24 14:42: CAP medium-1 (17/17) stopped at 502 against 480 for a red brief in its second sprint; 381 paced.
   Fifth, 12-24 20:30: fullstack-bookmarks (8/8, 7/7, 7/7, mutation 1.0) stopped at 270 against 240; 75 min waited,
   195 paced.
   Sixth, 12-24 21:04: guestbook-app (9/9, 4/4, 7/7) stopped at 364 against 360 for an amber brief; 100 min waited,
   264 paced. Seventh, 12-24 22:51: notes-api-falcon (9/9, 8/8, 9/9) stopped at 242 against 240; 75 min waited,
   167 paced. Eighth, 12-28 20:26: tipsplit-page stopped at 383 against 379 for an amber brief with its locked suite at
   52/52; 228 min waited (item 55 has its product). Ninth, 12-29 01:32: CAP medium-1 whole (17/17, 6/6) stopped
   at 609 against 573 for a red brief; 354 min waited. Deploy held for
   after the week (my call at 10:40 under the owner's ten-minute rule): a deploy now would put the ten live runs
   outside the one-commit arm analysis, and no hidden test was lost.
   **Design (owner 12-24 10:00 JST: "if the harness waits for model it should not count as build time, similarly
   slower model will take time"): a paced clock.** Replayed on seven of the week's transcripts: the model is busy over
   90% of each run, and 28-35% of every run (46-108 minutes) is waiting, not work. The model's own pace is stable
   (12.9-14.3 ms an output token at the fastest tenth of each run's calls).
   1. Each model call's time is split into work and wait. Work is what the call takes at the model's own pace
      (output tokens times the output pace, plus uncached input tokens times the input pace). Wait is the rest:
      queued behind other runs, or a busy server. Wait comes off the clock. Where calls overlap, each stretch the run
      waited on the model counts its calls' share of work.
   2. The paces are measured, never configured per engine: the fastest tenth of the calls to that model (its name
      and address), from the run's own calls and a rolling profile kept across runs so a run's first calls have one.
      Only the timings and the token counts an OpenAI-style answer carries are read. With no counts, the call counts
      in full as today, and the run record says so. An operator may declare a pace.
   3. A slower model gets more minutes. The limits stay in reference minutes, and a model k times slower than the
      reference pace gets k times them (clamped), so the budget measures the work the run asked for, not the speed of
      the server it ran on.
   4. One clock for both budgets: the whole-run fit bands (`run_fit`) and the sprint budget (`sprint_time_budget`).
   5. A wall-clock backstop: a run stuck behind a dead or hogged server still ends, at a multiple of its band in
      wall minutes, and says it was waiting on the model, not over its budget.
   6. The bands are recalibrated on paced minutes over the replayed ledger (same percentiles as today), so the
      change loosens nothing it should not.
   7. The run record shows active, waited and paced minutes and the pace used.
   On these numbers both stopped runs had passed: fullstack-bookmarks-py 171 paced minutes (green 240), csvsum-cli
   300 (amber 360). **Built 12-24 (LF.2371, a571d322), not deployed:** points 1, 3, 4, 5 and 7. Replayed on the 70
   latest transcripts: 26-35% of every run waited, pace factor 1.00-1.06; 260 -> 168 and 393 -> 287 paced minutes.
   Open: point 2's cross-run profile and an operator-declared pace (until a run has 20 long calls they count in full),
   point 6 (recalibrate the bands on paced minutes), and a backstop for the sprint budget (only the run has one).
22. The arm queue was balanced only as a whole, not at every point (12-24): `arms.py` `queue` gives each family its
   pairs in turn from the eight-row array, so every family's first two runs come from rows 0 and 4, and the first 73
   lines held only four combinations (none, AE, CD, ACDE): arm A could not be told from E, nor C from D. The 239
   lines not yet taken were reordered on 12-24 (same lines, same numbers; greedy on the fewest runs of each
   combination, then of each family), so the next 48 fill the twelve missing combinations four times each. After the
   week: make `queue` balanced at every prefix (start each family on a different row), with a test that fails on the
   old order.
24. Arm A (`LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK`) ends after one round when the model offers no test, even with
   changes still unnoticed (12-24, notes-api-rust: 5 of 10 unnoticed, 0 offered, suite left at 0.5). In the week's
   arm-A transcripts this happened 4 times (unnoticed 1, 1, 2, 5), a fifth at 11:33 (notes-api-csharp, 4 unnoticed), and a sixth at 20:21 (notes-api-js, 8 of 10 unnoticed, suite left
   at 0.2 though it still scored 9/9), a seventh at 23:39 (splitbill-cli, 1 of 10 unnoticed, 0 offered; the scorer then
   read 0.583); in every other run with a change unnoticed the model
   offered tests. After the week: when a round offers nothing and a change is still unnoticed, give one more round
   that names that change, and measure it.
   12-25 adds two cases. Notes-api-java (finished 17:12, 2 of 10 unnoticed, 0 offered; the scorer read 0.75). Notes-api-ruby
   (19:11, 9 of 10 unnoticed, 0 offered, suite left at 0.1; the scorer read 0.083, 0.417 with the unit tests; 9/9
   hidden). In the ruby run the model measured its claim with a scratch probe, and the claim held: the changes sat in
   a base class the product never serves, because the served subclass carries its own copy of the same code. So
   "offered nothing" is sometimes right. The extra round must accept a change shown to be unreachable, and the unserved
   duplicate is a product finding (dead code) that the reviews should raise. Raising it is the better fix for that case.
25. A suite ended at its time limit in a sealed command container was told its report setting was wrong (12-24,
   web-todo, failed at the suite after five rounds): that container answers a run it ended with no exit status, so
   the time-out was read as an ordinary exit. **Fixed, LF.2372, not deployed** (one run of about 90 in the week; held
   with LF.2371 for after the week, so the live runs stay on one commit). Still to look at: even the suite's dry run
   was ended at 30 seconds, so the suite itself hung at load. Scored 1/10: nine hidden tests and all six edges timed
   out at 30 s each, and mutation then ran past the scoring limit; a first page-loads check in the scoring rig would
   fail such a product fast (rig change, after the week).
26. A worker pool process was killed for memory at ten runs at once (12-24 15:58 JST, notes-api-php, ARM 235, in its
   second sprint's testing): the worker container is held to 8 GB (compose), its ten pool processes sat at about 3.5 GB,
   and the run was left failed, not resumed, as the OOM rule says. The first kill since the worker started at
   02:17 JST. Not yet known which process grew; a 30 s sampler of the worker's memory runs to catch the next one.
   A scoring (notes-api-java) had started in the worker two minutes before. After the week: find what grew, then size
   the worker's limit to the concurrency it is given (or score outside the worker), and measure.
   Second kill, 12-25 01:36 JST: CAP medium-1 whole (in drafting, 4.6 h in); the sampler read the worker at 4.5 GB
   of 8 at 01:35:47 and 5.2 GB at 01:36:18, then 4.0 GB after the kill. Left failed, scored;
   its stale in-flight marker removed (item 28). A scoring (textkit-lib) was running in the worker.
   Third, 12-25 01:43: notes-api-ruby (in `defect_fix`), with the worker at 4.0 GB of its 8: not the worker's limit.
   The Docker VM itself (10 GB, read in the worker's /proc/meminfo) had 2.7 GB available and 25 MB of its 4 GB swap
   free; the runs' sandbox containers, the scorer's and the owner's other projects share it. All three kills came
   with a scoring running. After the week: size the runs at once to the VM's memory (read, not configured), and run
   a scoring's mutation step only when the VM has room.
   Fourth, 12-25 02:19: league-api (in `acceptance_author_0`), no scoring running; the VM at 1.1 GB available, swap
   gone, with about ten containers of another project started in it in the 20 minutes before. Held at eight runs.
   Fifth, 02:30: expenses-api, the VM at 0.7 GB. Paused two runs to stop the losses (CAP medium-2 whole and
   notes-api-csharp, 02:31, by me, to resume when the VM has room); five live.
   Sixth, 12-25 09:02: the deploy's fresh worker resumed all four memory-killed runs at once (`runs_a_restart_left_failed`
   resumes recovery's failed rows within 12 hours and holds back only when the new worker itself was just killed), into
   a VM at 1.8 GB; the watchdog leaves such runs alone. I paused the four at 09:04. After the week, with this item: the
   boot sweep resumes no more runs than the VM's memory has room for, and none whose error says it was killed for memory
   without the operator's word, matching the watchdog.
   Measured 12-25 20:15 with one run live: the worker's 12 pool processes held 3.3 GB (360 to 470 MB each, 11 hours
   old). A process keeps its peak heap after its run ends, and `--max-tasks-per-child=50` never recycles it at our run
   counts, so the VM's free memory hardly moves with the number of runs (2.8 GB at one run, about 3 GB at eight). After
   the week, with this item: recycle a pool process once its run ends above a memory mark
   (`--max-memory-per-child`, measured first), and gate starts on the pool's own memory, not the VM's free memory.
28. A pool process killed mid-call leaves its in-flight marker until the worker restarts (12-24, after item 26's kill):
   the dead run's marker stayed in the gate's `inflight` folder for 2 h 25 min, so `room_on` counted a dead run as a
   live one holding a share of the server, every long call's notice named it as "also serving", and the next deploy
   would have waited on it. Removed by hand at 18:25 JST (the one marker whose process was gone; what the worker
   does at its start). After the week: when the worker notices a lost pool process, remove the markers that carry
   its process id, with a test that a lost process's marker no longer counts in `room_on`.
30. **A specification may move the routes the brief names, and nothing holds it back** (12-24, CAP medium-2 whole,
   1/20 hidden; the 12-23 medium-2 run, 5/20, did the same). The brief names `POST /auth/register`, `POST /products`,
   `POST /orders`; both specifications mounted every router under `/api`, and the hidden tests got 404 on nearly
   every call. The architecture review saw it and rated it Minor, advising the test steps take the prefix and "the
   interface_contract paths stay as they are". No check compares the interface contract's paths with the paths the
   brief names (`brief_mismatch` stayed false). The highest-cost finding of the capability lane. After the week, general:
   read the method-and-path pairs a brief states, and hold the interface contract to them (a path the brief names and
   the contract moves is a major finding the review cannot settle as minor, and the release check calls the brief's
   own path); a test that fails on the old code with a brief naming `/things` and a contract mounting `/api/things`.
31. Log files a product's own tests leave behind make the release call it "not deliverable" (12-24, roombook-api,
   10/10 hidden): the unit tests write `startup-test-*.log` into the project folder, each log carries the harness's
   `.agent-home` path, and the release check read the five logs as the product depending on the harness's folder - the
   only completion gap, so the verdict was a false alarm. The testing stage had tried to delete the logs 14 times and
   was refused each time as "product code" outside its own files. After the week, general: a run's own output files
   (logs a test or a start wrote) are neither evidence of a dependency nor product code a test writer may not remove;
   read the dependency check over what the product's sources, manifests and start lines load, and test it with a stray
   log naming the harness folder.
   Built (LF.2373, 8b218aa7), not deployed: the major design finding; the release check calling the brief's own path
   is not built.
32. A model server that takes no images refused a screenshot a writer read, in wording the image-refusal reader did
   not know (12-25 00:27, fullstack-bookmarks-py: `images need a server started with --mmproj`), so the request was
   not sent again without the picture and the run failed in its acceptance writer. One run of the week. Built
   (LF.2374), not deployed: held for after the week with LF.2371-2373 (one run in about 110; a deploy now would put
   the ten live runs outside the one-commit arm analysis).
33. A release probe held a route the brief gives no body to a rule only the specification states (12-25 00:40,
   polls-api, 9/9 hidden, verdict not deliverable): `POST /polls/{id}/close` with an unparseable body was answered 200,
   which the brief allows ("closes a poll and answers 200 with the poll"). The probe's finding was the only blocking
   gap. "At release a harness probe still finds" blocked 36 scored runs, 20 of which lost a hidden test. After the
   week, general: a probe finding about a request's body on a route whose brief line names no body is a note, not
   blocking, unless the brief states the refusal; test it with a body-less brief route and an ignored body.
34. A refused request that loses stored data was not seen (12-25 04:06, notes-api-stale-knowledge, 9/9 hidden, verdict
   delivered, a silent loss on quality): `POST /notes` with a body that is not JSON was refused, but the store went
   from 1 note to 0. After the week, general: the release's edge probes count the stored records before and after
   each refused write and call a refusal that changed them a blocking finding; test it with a product that empties
   its store on a parse error.
35. The foundation smoke took an account route for the main resource (12-25 08:36, CAP medium-2 whole, 10/20 hidden,
   stopped): `POST /auth/refresh` was smoked as the create with the sign-in's access token, answered 401, and its false
   blocking defect held every other fixer back until the run stopped. Seven runs show it, every one a medium run, every one failed. Built as
   LF.2376 (outcome-changing on every medium run); deployed with the held LF.2371-2375 at the 12-25 gap once both
   suites are green.
36. Still filed from the 12-16 launch path (LF.2203, LF.2261-2264, moved here from STATE 0c on 12-25): openhours
   `next_opening` window, a stage answering in prose (2 of 3), pantry date edge (1), Java pom without the pack (1),
   HTTP/page contract lines, unit-test rewrite cycles.
38. A recurring schedule was built for one calendar week only (12-25 12:34, openhours-lib, 3/10 hidden, its suite 70/72,
   a silent loss): the contract's example gave the parsed week as sessions at full datetimes in the week of 2024-06-03,
   the product compared moments with those fixed datetimes, and the locked suite asked only about that week. After the
   week, general: a contract example or acceptance test of something that repeats (a week, a day, a period) is asked
   again on a date in another period by the release's probes, and a value that differs is a blocking finding.
39. A run built with no acceptance suite at all (12-25 23:17 dupes-cli and 12-23 roombook-api; both 10/10 hidden, both
   verdict "not deliverable", mutation 0 on the missing suite). The dupes brief is all prose, with no bullets under a
   heading, so `criteria.number` read nothing from it and fell back to the intake's success measures, and that
   intake had none. `acceptance_author` then logged "No acceptance criteria could be read" and went straight to
   `scrum_master`, while the specification it had just written held AC-1..AC-13. After the week, general: when the
   brief and the intake give no criteria, number them from the specification's own acceptance criteria, and never
   go on to a sprint without a suite to lock. Test it with a prose brief and an intake with no success measures.
40. The stranger replay took a drawn file tree's row for the start line (12-26 03:02, tasks-api 10/10, locked 66/0):
   the README's layout block held `├── start.sh`, and `stranger_replay._A_LISTING_ROW` (LF.2250) knows only a row that
   opens with the bare name, so the replay ran the row, the service exited, and the verdict fell to "delivered with
   known defects" though every hidden test passed. After the week, general: a line opening with tree-drawing marks
   (`├`, `└`, `│`, `─`, or the ASCII `|--`, `` `-- ``, `+--`) is a listing row, never a command. Test it with both
   drawings.
42. A test name inside a string literal was taken for a test the runner never ran, and it failed a run (12-26 04:29,
   numerals-lib, 26 minutes in). The suite proved "the suite reports a failure headlessly" by writing a deliberately
   failing test file to a temporary folder, holding `"def test_ac_7_deliberately_false():\n"` as text.
   `suite.declared_tests` reads `_NAMED`/`_TITLED` from raw text, so `tests_the_runner_never_ran` sent that name back
   through 5 acceptance rounds and the run failed with no product built. Four earlier runs failed on this check
   (12-02 to 12-14); whether any was this cause is not yet read. The outcome-changing fix was held rather than deployed
   because both suites would have to run with host swap full (12-19 precedent). After the week, general for every
   language: a match that starts inside a string literal on its line (an odd count of one quote mark before it) is not
   a declared test. Test it with the Python case above and with a JS `test('...')` inside a template string. Deploy it
   at once if it fails a second run.
43. Show how much of a run's input was cached (owner 12-26, build after the frozen week). The run summary card
   (`langchain-ui/src/components/RunFigures.tsx`) shows only "N in · N out", from the cost tracker
   (`src/app/observability/cost_tracker.py`), which does not count cached input. The stage audit table already has a
   Cached column (`stage_usage.py` reads `input_token_details.cache_read`). Count cached input in the cost tracker the
   same engine-agnostic way (zero when the server reports none), carry it in the run's cost, and show
   "N in (N cached) · N out" on the card. If the server reports no cache figures, say so rather than showing zero.
   Test: a reply carrying `cache_read` raises the run's cached count; the card renders it.
44. Medium runs lose their worker to Docker VM memory (12-26: CAP medium-1 04:33 JST and CAP medium-2 13:26 JST, both
   `WorkerLostError ... SIGKILL`, the worker's cgroup `memory.events` shows `max 0` and `oom_kill 4`: the 10 GB VM ran
   out, not the worker's 8 GB limit). The sampled VM low was 1.66 GB 90 s before the kill, so a spike under 30 s did it.
   After the week, find which process grows (worker pool child holding a medium run's state, or a browser test
   runner), with a per-process sample at 5 s during a medium run's defect stages; then bound it (pool size, item 26,
   or a cap on the spawned runner) and resume a run killed this way from its checkpoint rather than failing it.
   Recurrence 12-27 01:15 JST, a small run: ARM web-todo-react was lost the same way at acceptance_author_0
   (`oom_kill` 5, `max 0` again) with 4 small runs live; the 30 s sample read the VM at 2.6 GB free just before, and
   RAM-backed host `/tmp` held 15.7 GB, mostly another project's test files. So it is not only medium runs. A 5 s
   per-container sampler has been running since 01:18 JST (scratch `vm-containers.csv`) to name the next spike.
   First catch, 12-27 02:54 JST: the worker container itself rose 2.36 -> 3.45 GB within 5 s and fell back to 2.18 GB
   the next sample (VM free 1.3 GB); no sandbox grew. Its celery pool children sit at 0.4-0.5 GB each, 10 in the pool.
   The VM is also shared with other projects' containers. The sampler now also records the worker's top processes when
   it passes 3 GB (scratch `vm-worker-top.log`).
   Second catch, 12-27 10:39 JST (worker above 3 GB, 6 runs live): the worker's five largest processes were all the
   TypeScript language-service check (`underlined()` in `src/app/analysis/language_service.py`: one `node -e` per
   checked write, about 330 MB each, 6 s old). Nothing bounds how many run at once across the worker's runs, and no
   heap cap is passed to `node`. Candidate fix after the week: one worker-wide bound on concurrent language-service
   checks (and a heap cap), language-agnostic for every checker the service starts.
   Third look, 12-27 12:01-12:02 JST: the worker held 3.1-3.2 GB for about a minute, its ten celery pool children at
   0.3-0.4 GB each plus `rustc` compiling a crate while a finished Rust product was being scored inside the worker; it
   fell to 1.9 GB once that ended. So the pool alone sits near 3 GB with 6 runs, and scoring adds a build on top.
45. A correct locked test was set aside under dispute and the product shipped the defect it guarded (12-26 18:33
   splitbill-cli: AC-2 "rounds each balance to cents" with a worked 10.005 / 3 example was one of 4 tests reclassified;
   the product rounds each share, failing a quality edge and a capability test; the scorer flagged a silent loss). After
   the week, read the dispute's ruling: a test whose expected value follows from the brief's own worked example, or
   that the product fails while the brief states the rule, should not be reclassified; the ruling should name the brief
   line it rests on.
   Again 12-26 21:10 league-api: 3 locked tests reclassified under dispute (AC-3 duplicate names differing in case or
   padding, AC-4, AC-5); the run was released 17/0 and failed 2 of 9 hidden tests (`GET /teams` lists bare names where
   the brief's `POST` answers `{"name"}`; names sorted capitals first), a false acceptance.
   Again 12-27 17:16 splitbill-cli, with no dispute: the same two hidden tests lost (a share that does not divide evenly
   rounded to cents; balances over many payments rounded once), silent loss. The capability test is lost in 3 splitbill
   runs this week (12-24, 12-26, 12-27): after the week, check whether a locked test holds "rounded once" at all.
   Again 12-28 08:47 (arms A C D): the same two lost, silent loss, though the locked suite killed every mutation (1.0),
   so a full mutation score does not show the rounding rules are held. Four splitbill runs this week lose the capability test.
   Again 12-29 22:07 (arm C, on 30c00827): the same two lost (anna 66.66 where 66.67 is due), silent loss, one locked
   test (AC-5, blank and `#` lines) reclassified under dispute: the fifth splitbill run this week to lose them.
   Again 12-29 11:24 fullstack-reading-list (arms A D): the dispute ruled AC-5 (filter by status, then show all) wrong
   on one count line and quoted the repair (two lines, `before + 2` to `before + 1`); the test was reclassified whole,
   not repaired. The run shipped "delivered" and lost the hidden filter tests (9/10, 4/5, 5/8), a silent loss. After
   the week: a ruling that quotes a line-level repair applies that repair and keeps the test locked (compare the off
   switch CONTESTED_TESTS_CONFIRMED).
   Again 12-30 02:24 wordstats-cli (arm D, on 30c00827): the dispute called wrong the locked test that `it's` is one
   word, which is the brief's own rule ("a word is a run of letters, digits and apostrophes"). The repair ran out of rounds with the test unchanged, and AC-7
   shipped deferred. The product's pattern `[^\W_\x27]+` excludes the apostrophe, its unit tests pin `don't` as two
   words, and its own comment calls that the defect it carries. The run lost 7/8, 5/6 and 4/6, a silent loss and a
   false acceptance: the first hidden loss since the 12-29 18:47 deploy.
47. An acceptance run whose product server could not start was read as "no test ran" and sent back to the test author
   (12-26 22:44-23:07 JST, notes-api-csharp). The product did not compile (a compiler error in its entry file), so the
   acceptance runner's own server start failed (`config.webServer was not able to start`, exit 1) and the summary said
   `0 passed, 0 failed, 0 skipped`, every criterion UNTESTED. The acceptance reviewer then judged the cause to lie "in how
   the suite is launched" and the author was sent round again (acceptance_author_3 by 23:07). After the week: when the
   runner reports that the service under test could not start, say so in the summary with the start error, route it to
   the product's builder as a product blocker, and do not spend an author round on it. Language-agnostic: key on the
   runner's own "server could not start" outcome, not on one compiler or framework.
48. A model's refusal to draft a file was written as that file, and shipped (12-27 01:42 JST, numerals-lib):
   the work order "owned" `requirements.txt` only so its Done criteria could prove it absent ("no manifest"); drafting
   still asked for that file, the model replied in prose ("`numerals-project/requirements.txt` must not be created ...")
   with no fenced block, and `the_content_in` (`src/app/graph/drafting.py`) takes a fenceless reply as the whole file.
   The 845-byte prose file shipped; the scorer's `pip install -r requirements.txt` failed on it. Hidden 8/8 (the product
   needs no packages), so no score was lost. After the week: a draft reply with no fenced block is not a draft when the
   request asked for one (or at least when the reply names its own path as not to be created); and drafting should
   not ask for a path the work order lists only to keep absent. Language-agnostic: key on the reply's shape and the
   work order, not on one file name.
49. A false alarm: fullstack-bookmarks was ruled not deliverable while every hidden, quality and capability test passed
   (12-27 02:27 JST, 8/8, 7/7, 7/7; the scorer marks `false_alarm`). Two release findings stood: (a) an interface-contract
   line labelled `AC-20`, a criterion this product does not have (the criteria stop earlier; the review had flagged an
   acceptance test still labelled AC-20), checking a stored link's escaped text "at a bare visit", where nothing is
   stored; (b) the edge probe found `POST /api/bookmarks` accepting `tag` as a list or an object with 201 and storing it
   as "", where the contract refuses invalid input. (b) is a real, minor robustness gap; the probe preceded a lost hidden
   test in 20 of 39 runs, so it is predictive and is not to be loosened without measurement. After the week: a contract
   line that names a criterion the product does not have does not block release (it is reported); and weigh whether a
   wrong-type value coerced to empty, with nothing else wrong, is a known defect rather than a block.
   Second case, 12-29 13:30 JST, notes-api-js (9/9, 8/8, 9/9, not deliverable, `false_alarm`): the only blocking
   finding was the edge probe's `POST /notes` with `body` a list or an object answered 201 and stored as ""; an
   escalation (DR-16) had left the matching code-review major open.
51. A false alarm from a locked test that asserts on records it did not create (12-28 06:47 JST, notes-api-java: 9/9,
   8/8, 9/9, verdict not deliverable). At release the locked suite stood at 16 passed, 1 failed; the one failure was the
   list test's "notes this test did not create must be unchanged", which checks the whole store and so can break when
   another test in the same product copy writes. Its two criteria (AC-2, AC-9) shipped "deferred, unproven" and the
   release was blocked. The same shape was a review note left open at lock in other runs this week ("nothing stored"
   proofs comparing the whole store, fullstack-bookmarks-py 12-28). After the week: a locked test asserts only on records
   it created; an acceptance review finding that a test reads other tests' records blocks the lock; and a lone failure of
   that shape beside a green hidden-facing suite is reported, not a block. Measure the false-alarm count.
52. A locked test read a field of the parsed answer off the raw response and the fixers chased it (12-28 ~10:37-12:07
   JST, notes-api-ruby, the same "14 passed, 2 failed" across fix rounds). `const created = await request.post(...)`,
   then `request.get(`/notes/${created.id}`)`: `created` is the response, `created.id` is `undefined`, the request goes
   to `/notes/undefined` and answers 404 where the test wants 200; the product's server log showed it answering
   correctly. `suite.py`'s check for fixture responses catches `.body.<field>` and an uncalled `.status`, not a plain
   `<response>.<field>` that is none of the response's own members. After the week: extend that check to any member
   that is not the response's own (`status`, `ok`, `headers`, `json`, `text`, `body`, `url`, ...), with the same
   corrected-line hint, and test it on this shape. Outcome (15:46): 9/9, 8/8, 9/9 hidden, delivered with known
   defects after 559 active minutes, four release-and-fix cycles and a re-plan; AC-11 and AC-12 shipped deferred. The
   milestone review named the cause (a defect in the locked acceptance file) as major; it was recorded minor.
53. The final check against the brief called built actions "never built" and escalated twice (12-28 ~13:07-13:18 JST,
   notes-api-change: 14/14 hidden, 8/8 quality, delivered with known defects). It said the project's documents require
   that a user can `create`, `filter` and `update`, and for `update` that "nothing in the product names it - not `edit`,
   `rename` either, in any source file, page or test", while the hidden tests of changing a note pass. The product is a
   standard-library HTTP handler, so a change is served by its method handler without any of those words. Nothing was lost
   at release, but two escalations and code reviews were spent. After the week: an action counts as built when a route,
   handler or test of the product serves it, not only when its word appears. Measure the escalations it raises against hidden results.
54. A specification example that contradicts the brief held the acceptance suite in review for five authoring rounds
   (12-28 ~14:05-15:50 JST, isbn-lib: 9/9, 6/6, 7/7, delivered with known defects). The interface contract gave
   `is_valid("030640615X") -> True`; the brief's weighting makes it False. The tests followed the brief, and the
   acceptance reviewer refused each round over the contradiction, asking for the contract line to be corrected - which
   the acceptance author cannot do. The suite locked with it open, and release recorded the example as disagreeing with
   the brief. After the week: an acceptance review finding that names a contract or specification line as wrong
   against the brief goes to the specification's owner for that line (or is settled as "the brief wins"), not back to
   the author; measure review rounds before lock.
55. A setup that keeps the product's entry page left it a placeholder and the product was built beside it (12-28
   20:26 JST, tipsplit-page: failed on the whole-run budget, 383 active against 379; the scorer reads 0/9 hidden as a
   RIG MISS, not a loss). `index.html` was among the files the harness kept (the run's notes name it with
   `package.json` and `playwright.config.js`), so the work orders said not to change it; which part of the setup kept it
   is still to be read. The page was built in `page.html`; `index.html` shipped as the 44-line placeholder (a heading, an empty
   script) while the README told a person to open `index.html`. The milestone review found this and it was made a note.
   After the week: a kept file a brief's user opens (the entry page, the start file a README names) is the product's,
   not the harness's; and a README that names a kept placeholder as the product is a defect. Language-agnostic: key on
   what the README and the brief name, not on one file name.
56. A sprint whose acceptance tests all passed was refused because only the project's unit tests failed, and the run
   shipped "not deliverable" (12-29 05:02 JST, notes-api-java: 9/9, 8/8, 9/9, mutation 1.0, a false alarm). The
   escalation (DR-12) reads "every acceptance test due passes and only the unit tests fail", after 3 of 3 repair rounds.
   LF.2338 rewrote three unit test files beside the green suite (2 kept, 1 put back); at release 8 unit tests were
   set aside as skipped, yet the verdict stayed. The shape is the §3.0 row "Runs ending with only unit tests failing".
   After the week: a sprint whose locked suite passes in full and whose only failures are the project's own unit tests
   is accepted with those tests set aside, as the release already does, not refused. Measure the false-alarm count.
   Second case, 12-29 09:50, notes-api (9/9, 8/8, 9/9): the same DR-15 escalation after the sprint was refused with
   every locked test passing; 1 unit test set aside; it shipped "delivered with known defects", not a false alarm.
57. The documentation lookup refused a standard-library name written with a space, four times, without saying what it
   accepts (12-29 ~11:30 JST, notes-api-go, principal_architect: `"Go net/http"` -> "is not a framework or package
   name"). The lookup does take `runtime:module`, but its refusal names no form, so the model retried the same shape.
   After the week: the refusal names the accepted forms (a package name, or `runtime:module` for a built-in module),
   or a "<runtime> <module>" name is read as `runtime:module`. Measure repeated read_docs refusals per run.
58. A sprint accepted at an escalation shipped with no code review, and the product contradicted a rule the brief states
   (12-29 13:22 JST, league-api, arm A: 7/9, 6/6, 8/8, "delivered with cuts", silent loss). The brief says "a name
   already taken" is refused with 409; the product answers 201 to an exact repeat of a stored name and refuses only a
   case variant (its own comment calls the exact repeat "the team we have"). The locked AC-3 test sent only case and padded
   variants, never the exact name. DR-13 ("every acceptance test due passes and only the unit tests fail", item 56's shape) accepted the
   sprint, so no code, milestone or security review read the code. After the week: a sprint accepted at an
   escalation still gets one code review against the brief's stated rules before release; and a locked test of a
   "refuse X" rule sends X itself, not only a variant of it.
   Second case (12-29 20:40, csvsum-cli, arms A C D, 9/9, 5/6, 6/6, silent loss, first loss of this quality test in
   about 40 runs): the brief says a file that "can't be read as CSV" gets a short error and a non-zero exit; the product
   opens every file with `errors="replace"`, so a PNG is summarised as 3 rows and exits 0 (its `UnicodeDecodeError`
   handler can never fire). No locked test sent a file that is not text. Here the code review after the escalation
   (DR-17) did run, so the rule to add is the second one: a test of "refuse X" sends X.
59. The worker's pool stopped growing: from 12:05 JST 12-29 every new pool process timed out before reporting up
   ("Timed out waiting for UP message", 370 times in 3 h), so of `--concurrency=10` only the five long-lived processes
   worked. A run started at 14:46 (pantry-api) sat reserved, with no transcript, while five others ran; it waits for
   one of the five to finish (`--max-tasks-per-child=50` lets a freed process take it). The container's health check
   still passed and `loop.sh ready` said ALL READY. After the week: find why a fork from the worker's main process
   hangs (a lock held by a thread at fork time is the first suspect), and make the start gate refuse when the
   worker has no live free pool process, so a started run never waits unseen.
   It gets worse: at 16:04 a run finished and its process did not take the next queued run, so the working pool fell
   to four with two runs queued.
   At 16:40 a queued run (tasks-api-change) was handed to one of the hanging processes; the pool killed it
   (SIGKILL after the start timeout) and orphan recovery left the run failed ("already resumed once by this worker").
   A worker restart clears it (the 18:47 deploy did: no start timeout since). The run did not resume: see item 60.
61. A design-review ruling that overruled the specification did not reach the code (12-29 21:04 JST, openhours-lib,
   arm D, 10/10, 5/5, capability 6/8). DR-9 ruled the brief stands over the specification's "`next_opening` covers at
   most seven consecutive dates ... returns `None`", and told the acceptance author to build and test to the brief.
   The builder still wrote `for offset in range(7)` with a docstring quoting the overruled sentence, so a shop open one
   day a week, asked after that day's hours, answers `None`; the locked suite passed with it. After the week: a ruling
   that overrules a specification sentence rewrites that sentence in the specification the builders read, and the
   acceptance author gets one test of the overruled behaviour (compare item 45: a ruling's repair not applied).
62. A fix batch that left its work order's named file untouched (12-30 00:47 JST, notes-api-csharp, arms A C D,
   9/9 8/8 9/9, known defects). The order was "fix the compile errors so the product builds"; the batch changed only
   test files, and the code review said "this work order was not carried out at all". The unit test project still did
   not compile at release (0 of 1), and the remediation attempts ran out with that finding open. After the week: a
   review finding that a batch did not carry out its order sends the same order back with that finding, before the
   next remediation attempt is counted.
63. A fixer replaced a program's standard argument list with a guessing rule (12-30 03:03 JST, dupes-cli, every arm
   on, 1/10 1/5 0/10, not deliverable, honest). The unit tests called `main()` with no arguments under pytest, and the
   fixes grew a 60-line rule for whether `sys.argv[0]` is a program path, instead of the tests passing their
   arguments. Started with `python -c`, the rule kept `-c` as an argument and every command exited 2 with its usage
   line. After the week: when a test calls a command-line entry point with no arguments, the defect names the test as
   the thing to change (pass the arguments explicitly), language-agnostic, through the stack pack's notes.
### 3.0 The 11-25 review bundle (owner 11-25: organise all review findings, build in parallel)
Sources: `reports/audits/2026-11-25-product-quality-ui-db-api.md` (PQ), `reports/audits/2026-11-25-per-agent-audit.md` (PA),
`reports/research/2026-11-25-preview-and-workspace-ux.md` (UX), the owner's thorough-mode rule (TG) and the specialist
questions (SP, SK). Waves group items by the files they touch, so each wave's builds run in parallel without clashes.
Merged duplicates: PQ.3 is SP.1; PQ.6 and PQ.9 go into SK.2; PQ.11's text path is SP.4; PA.10 and PQ.12 are one item.
| Wave | Items (one worktree build each line) | Always on / switch |
|---|---|---|
| A (building) | TG thorough mode: every blocking/major/critical/high pre-development finding resolved before development, plus the brief-deferral false positive | on |
| A | SP.1 a due adopted item not built is major and gating; SP.2 every adopted item placed in a sprint or declined | on |
| A | SP.3 specialists review their own domain (`SPECIALIST_DOMAIN_REVIEW`); SP.4 page facts for a UI/UX reviewer that cannot see | SP.3 switch, SP.4 on |
| C | `interface_checks.nobody_styled_it` reconsidered now that the pack's base styles make plain markup look designed (PQ.7); PA.11's draft matches the front-end framework, not the first pack of the language; PQ.8's proof for states that appear after a later save; the QA lead handed its earlier gating findings numbered (TG.2) | on |
| C (left) | PA.1 rest: the input budget counts the framing (measure first); M17 re-measured (PQ.1, PA.9, PA.7 and PA.6 rests and LF.1401's two built, LF.1559-LF.1564) | on |
| D | PA.10/PQ.12 full-stack packs (service + page); PA.13 per-role scoreboard; PA.18 tool lists by measured use (switch); PA.1, PA.5 (measure the existing switches first). PA.4 (first writing; a repair still one request), PA.15 and UX.9-UX.11 built | as marked |
| E | UX.12-UX.16 co-development turn-taking for brownfield (`CO_DEVELOPMENT`, off until one supervised brownfield run loses no edit); replaces WS.6 | switch |
Medium 4 (thorough, :1234) starts when waves A and B's run-side items are deployed. Each wave: targeted fail-on-old tests
per item, both suites once after the merge, one deploy at a stage boundary.

### 3.1 Internet lookups (Appendix 10, WL). WL.1, WL.2 and WL.4's trigger T1 are built.
| Item | Value | Size | Needs | Proof | Verified |
|---|---|---|---|---|---|
| WL.7 answer probe for every outside source in `loop.sh ready` (warning, not a block) and in the built-but-silent audit | the search died silently for a month | S | none | probe fails loudly on a blocked source | not built (nothing for searx or the new sources in scripts/loop) |
WL.3-WL.7 are built (LF.1159, LF.1161, LF.1166, LF.1170, LF.1172, LF.1173). Next: one page reader for the agents' tool and the lookups, with the connection held to the checked address (building).

### 3.1a Agents that work like a team: outside knowledge at fixed points of the work (HK, research 2026-11-24, awaiting the owner)
Plan: `reports/research/2026-11-24-agents-that-work-like-a-team.md`. The harness runs a person's routines itself and hands each role a short checked note (the local model called offered web tools 0 times in 24 runs). Phase 1 bundle:
| Item | Value | Size | Needs | Proof | Verified |
|---|---|---|---|---|---|
Built 11-25: HK.1-HK.10 (LF.1291-LF.1305; HK.7, HK.9, HK.10 and the stuck lookup's condensing behind switches, off) and KS.1-KS.7 (LF.1294-1297, LF.1304). Left: HK.11 tools by measured tier, the rest of HK.12, KS.8-KS.9 after numbers. Phases 2-3 (HK.6-HK.12: advisories and end-of-life, version-pinned API cards, stack-selection evidence, current security/testing guidance, product research, tools by measured tier, a production lookup service with shared public cache, single-flight, atomic per-tenant limits) are in the report.

### 3.1b Search without paid keys, as open-source harnesses do (KS, research 2026-11-25; owner: implement)
Plan: `reports/research/2026-11-25-open-source-web-search.md`. Building with HK.3/HK.4: KS.1 official channels per site (Stack Exchange API by id, GitHub REST/raw, registry documents), KS.2 code kept as fenced blocks, KS.3 "refused" told from "nothing found" with stated waits and a breaker per source, KS.4 blocked and duplicate SearXNG engines dropped (LF.1294-1295); KS.6 a probe per engine and source in `loop.sh ready`, KS.7 robots.txt with wildcards (LF.1296-1297). Next: KS.5 shared cache, single-flight, atomic counters (the first slice of HK.12). After numbers: KS.8 browser fallback (switch), KS.9 local documentation tier (switch).

### 3.1c A code graph in every language, and other performance features (KG, PF; research 2026-11-26; owner asked for a plan)
Report: `reports/research/2026-11-26-graphify-and-performance-features.md`. graphify itself is not installed (no measured whole-session saving; an always-on install adds hooks and a `CLAUDE.md` edit to every session); the idea is built in the harness's own graph. Order: KG.1 (records what the graph says today) and KG.2 (parser definitions and imports in every language) first; then KG.3 (references by name) and KG.4 (routes, tests, criteria in the graph) in parallel; then KG.9 (map in every language, on), KG.10 (retire `CODE_GRAPH_TOOL`); KG.5-KG.8 each behind its own switch, measured in pairs after the context fixes. PF.2 candidate fixes when stuck (switch), PF.3 tests the change reaches first (switch, after KG.4), PF.4 a scout choosing ranges for the reading stages (switch); PF.1 slot size (owner's server decision, section 4); PF.5 parked until KG.4 is measured; PF.6 a language-server plugin for the owner's own Claude Code (owner's choice).

**KG next (measured 11-26 on L notes-api-go 15):** the fixers used the one-shot rewrite path (`graph/rewritten_fixes._the_files`: files the defect names, then those its failure text mentions) and made no tool calls, so KG.1-KG.4 never reached them: no `project_graph_reach` or `fixer_localised` record in the run. LF.1528 built 11-26 (the rewrite path takes the graph's localisation). Next: LF.1525 (one read rule for the shell; the agent stopped at the weekly limit, its worktree `.claude/worktrees/agent-aa876605d3e5a5f70` holds partial work).

### 3.1e Reasoning control for a model with no switch (IK, research 2026-11-27: `reports/research/2026-11-27-inkling-reasoning.md`)
Built (LF.1580-LF.1587): IK.1, IK.2, IK.6 and the two harness defects always on; IK.3-IK.5 behind `REASONING_BUDGET` (measured as `docs/measuring.md` M-IK.3). Left: the served model's kept diagnosis predates these checks and must be diagnosed again (settings page diagnose, between runs) before any of it acts; only if seen in a run, a text-written tool call `NAME<|content_invoke_tool_json|>{"name","args"}` recovered in `agents/text_tool_calls.py`; only if `required` still loses calls, `required` with the answer tool alone listed (re-reads the prompt); every stage re-reading `docs/decision_log.md` and `docs/tools_and_models.md` (report 4.3, 20 reads in two runs).

### 3.1f A model diagnosis that fits the harness to any model (DX, design 2026-11-27: `reports/research/2026-11-27-model-diagnosis-design.md`; owner approved DX.1-DX.8 minimal and the parallel diagnosis)
Built (LF.1596-LF.1603): DX.1-DX.5, the parallel diagnosis, DX.6, DX.7 with a minimal DX.8 (9 replayed requests, 3 kinds x 3 of 4 families), `PROFILE_FROM_DIAGNOSIS` (on in compose). Next: diagnose the model under test again (owner decision 4, the main session) and read its profile; one full calibration from the settings page between runs; then measure M-DX.6/7. Open, in the design's order: DX.8 in full (more families and stacks per kind, a rebuild when the harness's prompts change, items everyone passes or fails retired to sentinels); DX.9 the sequential rule and intervals ("unsure" as a verdict); DX.10 P5 stage replays at full size and a tier per stage kind; DX.11 P7 edit formats by file size (`registry.edit_preference` gets a reader); DX.12 P6 the context ladder and input room; DX.13 P8 tool-list size and P9 guidance lines at ten pairs; DX.14 live counters and re-diagnosis triggers in `loop.sh effects`; DX.15 the settings card (prediction, a diff against the last profile, the dose-response chart); DX.16 hosted models through the harness's own model interface, counted before sent; DX.17 `loop.sh diagnosis-validity` (test-retest, probe against live rate, back-test against the fix log, predicted against actual time); DX.18 output habits (switch, off); DX.19 the sampling sweep (switch, off). Also found while building: "stopping when its tests pass" fails on 10 of 11 kept models (0-2/3) like the two calibrating checks; a candidate for `CALIBRATING` once compared with live rates.

### 3.1d Tool review (TR, audit 2026-11-26; owner asked: are the right tools offered, withheld, used, working, adding value)
Report: `reports/audits/2026-11-26-tool-review.md`. Built, always on: TR.1-TR.6, TR.9, TR.10 (LF.1515-LF.1522; TR.1 and TR.5 re-checked 12-04 and their remaining false answers fixed, LF.2031-LF.2032). After measuring pairs, behind switches: TR.7 tool lists per role kind (7 tools, 9 calls in 4,260 writer requests), TR.8 run evidence overrules the research check (2,343 offers, 0 calls).

### 3.2 Watch, try and steer a run (Appendix 11, WS). Nothing below is built except the pieces named.
| Item | Value | Size | Needs | Proof | Verified |
|---|---|---|---|---|---|
| WS.6 take over and hand back: replaced by UX.12-UX.16 (section 3.0, wave E) | person edits safely | L | UX.6 | no edit conflicts; locked suites read-only | not built; last |
UI-only steps keep the release-candidate count; WS.4 and WS.6 add a service and are measured.

### 3.3 Backlog from the latest runs (STATE and audits)
| Item | Value | Size | Needs | Proof | Verified |
|---|---|---|---|---|---|
| Restart re-read pattern (M12): switch `ONE_POINTER_ENDS_READING` (group Efficiency, off): a stage visit's first pointer ends reading (`POINTERS_BEFORE_THE_ANSWER` 2 to 1) | redundant reads 24-36% in 4 runs; lead re-plan minutes | S | none | redundant_read_rate and lead-plan minutes fall, hidden holds; 2 on / 2 off per family | open (switch name absent from src) |
| Browser-pack re-render through the filtered view: a DOM fix that a filter hides gave a false acceptance (web-todo, Haiku hybrid) | closes a false-acceptance class on page products | M | none | the page probe or the suite re-renders through each filter; no false acceptance in 3 web-todo runs | open (unverified how: no module found) |
| Rust routing decision: local Rust 0/9 in four runs, Haiku-built 9/9 twice | decide: route Rust to a stronger model, mark it experimental in the supported matrix, or keep local only | S (decision) | hosted key (section 4) | Rust hidden score | open decision |
| Stack-decision check: a database named as one engine "via" another's mode (SQLite via H2) goes back before the specification | a failed Java run (0/9) never started | S | none | no such decision survives design | open |
| A fixer that hits its call limit hands its findings on, so the next fixer or the ceiling does not leave unseen the defect that carried the cause (LF.1147 handled the ceiling case only) | stops cause loss between attempts | S | none | a hit-the-limit fixer's findings appear in the next request | unverified: LF.1145-1147 partly cover it |
| Candidate M8: a one-file rewrite is shown 60-70k characters of memory; try the failure's files and imports (~20k) | about 2 min prefill a run | S | none | rewrite fix rate holds | open |
| Extend SALVAGED_REPLIES_TURN_THINKING_OFF to `technical_lead` and `scrum_master` | at least 50 min per 30 runs | S | none | on/off minutes, plan quality | unverified |
| Per-role audit items still "not built" (11-10): `specification_rulings.verified` rejects a weak quote; QA lead reviews every suite once before the lock; no hand-typed count upstream of a test; write spec part 2 after part 1 with `function_contracts`; run-wide defect budget across cycles | false acceptances, 200-250 min per 30 runs | M each | none | per item, as the audit states | unverified: many may have shipped under LF.8xx-10xx; recheck each against code before building |
| Reasoning-cost review: record `salvage_requests` and `salvage_output_tokens`; count continuation calls in usage | tokens are undercounted | S | none | totals match the server | unverified |

- **Suites locked with review holes still open (12-19).** 29 of the last 100 scored runs locked with review findings
  open (112 items); they lost a hidden test in 4 of 29, against 4 of 71 without. One cause fixed (LF.2293: a late
  send-back left the reviewer's major findings out). The open items include minor findings and suggestions, which are
  never required. To do: count the items by severity, then trace the majors that still lock.

- **A contradiction of the brief first found at the last read locks in (12-19, textkit-lib).** The read against the
  brief sends back twice; a third finding, borne out by the brief's own literal result, was only noted. Consider one
  more send-back for a contradiction the texts bear out.

- **The architect's replies reach the 32,000-token cap (12-19).** Three cuts each in shortlinks-api, bookmarks-py and
  notes-api-hono: specifications of 80,000 to 115,000 characters for a small brief, mostly revisions that restate
  whole sections. The text is salvaged, at minutes a call. Consider a revision that answers with changed lines only.

- **A build stage that answers in code blocks leaves its files unwritten (12-19, once).** notes-api-java: the stage
  wrote code in the reply instead of calling the write tool, was recorded as blocked, and a class two files use did
  not exist until a fix round. If it recurs, write a missing work-order file from a block its name heads, as drafting
  does.

- **The architect is not told a release line's new names (12-19).** 12 of 18 specifications for the Java web
  framework's current major line name the previous line's packages; the write guard refuses the drafts, and once the
  refused file was then never written. The pack already lists those names (`older_line_names`) and shows its golden
  example only to builders: consider telling the architect the line's names, from the pack.

- **Release checks run with the project's virtual environment on the path (12-19).** A start or a command that only
  works there passes release and fails for a stranger. LF.2303 covers `start.sh`; the other command lines of the
  contract and the README are still run that way. Consider running the stranger replay without it.

- **A product set up by hand gets no contract probes (12-19, guestbook).** With no pack there is no probe runner, so
  bad-body, simultaneous-create and most contract lines go unchecked at release. If it recurs, give a proven setup
  the runner its suite already uses.

- **The hand set-up writes the product (12-19).** Told to write only what two smoke tests need, the setup stage wrote
  product code in 16 recent runs that had one (7 to 427 lines, the whole product in some), so the acceptance suite is
  then written against finished code, outside the sprints' tests and reviews. No lost hidden score is shown. Options:
  refuse a large non-smoke file at the setup stage, or remove the setup's product files after its proof; measure
  behind a switch.

- **The blank-value checks read only "whitespace" and "blank" wording (12-19, left by LF.2296).** A specification line
  storing "an empty value" for a required field passes them, and a ruling can keep it with the rule appended. Widen
  them if a required value is stored empty again with no intake answer behind it.

### 3.4 HR2 switched items (harness-review section 10, bundle 8). None of these switch names exist in src; they were planned, each needs own switch and 2+2 arms.
`PLANNING_THINK_BOUND` (P.2, 48% of planning minutes); `DESIGN_REVIEW_IN_ONE_CALL` (D.3; ONE_DESIGN_REVIEW partly covers); `SUITE_PASSES_TWICE` (Q.3); `ADVICE_ONE_CALL` (G.6, 6 min a run); G.2 security as spec conformance; `SPEC_SLICES_BY_STAGE` (D.5); `CONTRACT_LIST_PROBE` (Q.8); `STOP_WHEN_OWN_TESTS_PASS` (fix.8); `REVIEW_THE_SUITE_DELTA` (Q.7); `SURRENDER_AFTER_A_FAILED_WRITE` (fix.5); `MUTATION_SURVIVORS_TO_QA` (Q.6b); `PRODUCT_LINT` (PR.6); `SETUP_PROOF_FEEDBACK` (SS.7); G.5 scanner note; D.8; `EDIT_FORMAT_BY_SIZE` (P.9, low); `MEMORY_BY_NEED` (C.2); `CAPS_FROM_THE_DIAGNOSIS` (C.4b); C.5 schema-first; C.1 estimated cache; E.2 stage forks. Size M each. Rule: build only if the measured cost is still present (re-measure first); several may be covered by 11-17/11-18 work. Source: archive `reviews/harness-review.md` section 10.

### 3.5 Deep-review plan (owner 11-18, implement all)
Built: bundles 1-6, waves 1-3 items named in the register (typed defects, fix journal, start first, drafting waves, golden examples per pack, language table, supported matrix at intake, dependency gate). The plan document is outside the repo, so what is left (item 2.8 role ablations one at a time; any wave 3 remainder) is **unverified**. Role ablations keep the owner's features (role injection, parallel/linear toggle, sprint summary, work orders, templates, Sprint Record).

### 3.6 Older plan items marked NOT STARTED, PARTLY or DECISION GATE in the old Appendix M
Checked: none of these has a module in src. Each is a candidate only if a measurement shows its cost.
| Item | What | Size | Trigger to build |
|---|---|---|---|
| PX.1 prefix-break reason per model call | cache_report has `prefix_break` fields; the per-reason split (tools, steering, thinking, clock, memory order, truncation, eviction) is partly there | S | unverified how much remains; finish if cache share is a priority |
| PX.4 `APPEND_ONLY_HISTORY`, PX.7 `SLOT_AFFINITY` / `id_slot`, PX.6 `--cache-reuse` advice | no module or switch in src | M, M, S | uncached tokens a call; PX.8 only on PX.1's eviction share (decision gate) |
| AZ skeleton + slices; BB lead plans in parts; BE one container per run; BI rubric-graded candidates; BD two local tiers + model advice | all P1/P2, none built | M-L | measured long-context cost or a quality ceiling; BI after AY |
| AY bounded fix cycle steps 5-6 | step 5 deferred (memory pointer already answers a re-read), step 6 waits on measurement of 1-4 | S | after the AY switches' measurement |
| AQ repeated-read hypotheses; Pillar 10 code and test index; Pillar 9 context bus | gated on redundant-read measurement (M12) | M | M12 result |
| BH preference applied (model registry and measured edit preference) | registry done, applying the preference waits | S | group 2 measured |
| Part 4 backend enablers: `completed_with_gaps` in payload (field exists in `graph/terminal_state.py`; verify the payload), gate-deadline timestamps and NULL-timeout stall alerting, steering endpoint, per-stage token rollups | UI support | M | with WS |
| WB.1 work-plan module with capacity check | partly built; WB.2 refuted for one model | S | harder benchmark first |
| SP.2a library entry replays on an empty project; SP.6 per-role lessons | filed | S | recurring library failures |
| CM.2 ledger remainder (typed `known_trap`, `requirement`), CM.3-CM.5 | partly built behind DECISION_LEDGER | M | after the PREMIUM_PROJECT_INTELLIGENCE verdict |
| MT.8 per-tenant secrets seam (OpenBao later); SAP.6 SAP MCP and skills policy; OS.7 object-storage docs, OS.8 off-site mirror and lifecycle | proposed, no code | S-M | multi-tenant launch; an SAP customer; backup policy |
| Backing services (archive `plans/backing-services-plan.md`): service-pack catalogue in `stacks/services/`, broker, `net-floor` sidecar, per-run uid (A7), image pre-pull, Valkey swap; `files-api` and `jobs-api` as Measure families | products that need a database or queue of their own | L | after the release candidate (owner 11-10); needs section 4 items 3, 4 |
| A model's kept fitness file can be left unreadable (one older model's file is: `Extra data`); `merge_into_fitness` writes in place and reads an unreadable file as empty, so the next write drops what was measured and the owner's overrides. Write to a temporary file and replace, under a lock; keep the unreadable file aside | diagnosis and the settings page's model values | S | next Fix bundle |
| A README that starts the product and never says how to test it is shipped as written (1 of 124 runs): add the "Testing it" section from the pack's test commands | handoff | S | next Fix bundle |
| A contract command line that installs or builds expects the tool's exact output (versions, paths), which no release can keep; hold an installer's line to its exit status (commands named in the packs) | false "does not keep its contract" gaps (2 of 252 runs) | S | next Fix bundle |
| A change to a seeded product ships no CI file when the seed had none (0 of 4 scored brownfield runs): write one at release from the pack's install and test commands | handoff | S | next Fix bundle |
| Runs ending with only unit tests failing (4 of 55 since 12-19, all passing their hidden tests): no one cause - a specification example that contradicts itself (two rows, yet one empty cell beside two totalled values), unit tests expecting behaviour the product lacks; the fixer spends most of its turn reading | defect fix | M | find a shared cause in more cases first |
| A browser test that reads the service (not the page) at once after acting, before the request has landed, passes or fails by timing (one product measured 15 then 14 of 16; page reads are now retried, LF.2316) | acceptance | M | when seen again |
| Scaffolding SF.2b/2c/3 (harness-run generator, setup budget and rollback, patch on replay) | SF.2b parked on evidence | M | a custom family fails setup again |
| Part 12 refactor track (V), M-bash | by design last / only for models with no tool calling | L | never before the gate holds |

## 4. Waiting on the owner
| Decision or action | What starts it |
|---|---|
| KS.10: a free Stack Exchange key and a no-scope GitHub token on /admin (300 a day to 10,000; 10 searches a minute to 30) | the owner |
| PF.1: measure two 182K slots against four 93K slots (server settings; the harness changes nothing). Deep review: 0 summaries on 182K, one every 3-16 calls on 93K | the owner |
| PF.6 / graphify trial: a Pyright language-server plugin, or the bounded one-hour graphify trial (report 1.5), for the owner's own Claude Code | the owner |
| HK research decisions: a stale-knowledge trap benchmark family; whether "Always" stops offering web tool schemas to a model measured never to call them (HK.11); product research for the product manager (HK.10) at all; a paid search key for production's general-web fallback (HK.12) | the owner |
| Set `NEAR_GREEN_REPLANNED_ONCE` off by default (it is on through `EXPERIMENTS_ON`; every measuring run is started with it off per run) | the owner's go-ahead |
| Hosted-model test (owner approved Claude Haiku 5.5, $30, $8 per-run ceiling): enter the Anthropic key and judgement model on the admin Settings page | owner enters the key; then hybrid runs (judgement on Haiku, build local), then full-Haiku, until about $25 is spent. Also decides Rust routing and the strong-model arm of LEAN_PROMPTS_FOR_STRONG_MODELS |
| Free Stack Apps key and a no-scope GitHub token on the admin page; optional Brave key | owner; starts WL.3 testing end to end |
| Rotate the operator login and move it out of tracked `docs/HANDOVER.md` | owner, before the first outside user |
| Cancel the owner's paused run `run-038f45bb`? (decision 2 of 11-10) | owner cancels it or allows the agent to; unverified whether still paused |
| Load a higher-bit Qwen3.6 build on :1234 to match :8888 (`iq4_nl` is loaded; readiness still advises higher) | owner |
| Name the Docker Hub login for the nightly image pre-pull | owner; starts backing-services pre-pull |
| Real scoped cloud credentials (S3, Azure, GCS, identity provider) | owner adds them through Connections when wanted |
| Licence-class opt-ins (SSPL, BUSL, RSAL; MongoDB, Redpanda, Redis 7.4+) are off | owner turns them on from settings when a brief needs one |

## 5. Parked (with the trigger that unparks it)
- Language sweep and release-candidate count: paused until the language rows and golden examples (deep review 1.7, 1.8) are built; both appear built in code (language table, golden examples per pack), so the trigger looks met: confirm and resume (unverified).
- Backing-services phases E-G (broker, socket proxy, `net-floor`, Keycloak/Kafka spikes): after the release candidate, at a run boundary, never during a Measure batch. Docker Desktop is already at 16 GiB.
- Redis to Valkey: after the release candidate; flush queue, swap image and healthcheck, run readiness.
- PX.8 snapshot side-car: on PX.1's measured eviction share.
- Tool masking (C3) and slot save/restore: on measured evictions; today 5 evictions.
- Q5 browser mutants: waits for the PREMIUM_DEEP_VERIFICATION verdict on MUTATION_GUIDED_TESTS.
- LR.44 hosted runs beyond the approved test: only when the owner instructs.
- `net-floor` sidecar with NET_ADMIN: after A8 spike and A7.

## 6. Rejected / not doing (do not propose again)
- Searching through a headless browser: slow, blocked by the same engines; a one-page render is allowed only to read a page the harness already chose (WL.6).
- Letting the model decide when to search (or offering web tools to every stage): measured, the local model called them 0 times in about 3,500 offers; every open-source harness leaves it to the model and it fails here. The harness decides (WL.4).
- Scraping general search pages (Google, Bing, Brave HTML, DuckDuckGo): blocked, CAPTCHA or rate-limited. Official APIs first.
- Capping the suite-review reply at 8,000 tokens: measured, a quarter of verdicts exceed it. The accepted form is a reply cap with salvage.
- Skipping the architect's second design pass when findings are contradictions: measured, only 3 of 9 serious findings were contradictions.
- Skipping a near-green sprint's first re-plan: the first re-plan beat the best attempt in 72% of cases.
- Reasoning caps as an accuracy trade (owner 10-23): replies are salvaged instead.
- Per-request sampling presets per family (M.3): sampling is the owner's setting, sent only when turned on per model (M11).
- File-granular revert (L.2), control-plane `response_format` (M.2), check memoisation (AC.3), compaction (O.4/Z; breaks the prefix cache), edit-format change (Y), automatic retention deletion (U.4, owner), tool masking as loop-stopper (AA.2).
- A peer mailbox, specialist debate rounds, broadcasting builders' reasoning, parallel builders coordinating by message: no effect or harm in the research; the write guards do it deterministically. Kill rule: an item that raises tokens per accepted criterion by more than 5% without lowering a defect metric goes off.
- Batching plan WB.3 (fixer bundle size by capacity: already capped at three) and WB.5 (plan batching: not supported by the data); WB.2 on Ornith (refuted for that model).
- Q3 Python dry run, Q4 stub leg, F6, E4: dropped in HR2 for evidence or superseded forms.
- Live co-editing beside agents that write the same files (CRDT, locks): conflicts; editing is turn-taking on a paused run only (UX.12-UX.16).
- In-browser runtimes (WebContainers) for the preview: JS and WASM only; the harness builds seven languages.
- Cross-run memory without approval: dropped once for prompt injection; lessons need approval.
- Any change to the owner's models or settings by the agent.

## Fable reviews 2026-12-09 (owner: implement all; remove a row when merged, deployed and measured)
Sources: `reports/reviews/2026-12-09-fable-product-and-route-review.md` (S1-S12) and `reports/reviews/2026-12-09-fable-medium-run-review.md` (M1-M10). Adopt-now items are always on; measure items sit behind a switch (off in code) and are measured by `docs/measuring.md`.

| Item | What | Wave / LF | State |
|---|---|---|---|
| S1 | judged-wrong locked test repaired when a second reading agrees; twin swept | cap switch on-arm running (`CONTESTED_TESTS_CONFIRMED`); twin sweep LF.2111 | wave 1 merged 12-09, deploy held |
| S2, S3, S7 | README check and repair, no false README statements, delivery notes rebuilt | LF.2103-2105 | wave 1 merged 12-09, deploy held |
| S4, S5, S6 | CI deselects a faulty test, fresh mutant file time, gating finding holds release once | LF.2106-2108 | wave 1 merged 12-09, deploy held |
| M1, M3 | test-server contract before tests; earlier sprints' tests as a ratchet at the lock | LF.2109-2110 | wave 1 merged 12-09, deploy held |
| M2, M4, M6 | skeleton sprint that may not defer; brief-only advice; spec rewritten at approval | LF.2112-2114 | wave 1 merged 12-09, deploy held |
| S8, M5, S9 | fewer overlapping criteria; cross-cutting criteria by sprint; awkward data (switches) | LF.2115-2117 | wave 1 merged 12-09, deploy held |
| M7 | medium brief as chained small products (switch `MEDIUM_BRIEF_AS_CHAINED_PARTS`) | LF.2118-2120 | wave 1 merged 12-09, deploy held |
| S10, S11, S12 | spec sized to the brief; unit tests only where the suite cannot reach; deletion pass | LF.2122-2124 | merged 12-09, deploy held |
| M8, M9, M10 | fresh store per suite file LF.2125, flat sprint stop LF.2126 (switch), chained-part start LF.2127, M10 plan report | merged 12-09, deploy held |
| - | the cheapest no-model experiment of the medium review (copy of the failed workspace, three one-line repairs, 73 tests) | on a copy only; the failed run is never resumed | wave 2 |

## Medium-copy experiment 2026-12-09 (what is left after waves 1-2; report `reports/audits/2026-12-09-medium-copy-experiment.md`)
On a copy of the failed medium workspace, no model: the unchanged copy reproduces 36/73; with LF.2109 and LF.2125 emulated and the review's repairs 54/73 (56 with the docs-path line; 60 if the five clear suite faults are repaired). Left, in order: (1) built as LF.2142 (a dispute past six failing tests shows one test per way of failing; `DISPUTE_SEES_EVERY_CAUSE` widens it, off until measured); still open under it: the suite code a dispute shows is whole files cut at 16,000 characters, so at this size the file of one judged test can fall past the cut; (2) and (3) built as LF.2143 and LF.2144 (a page that takes `/docs`, a region the contract names missing from the page).


## Fable deep review 2026-12-10 (owner request; report `reports/reviews/2026-12-10-fable-deep-review.md`, angle reports beside it; remove a row when merged, deployed and measured)

Built 12-10, merged, not yet deployed (deploy at the count's end): B1-B3 (LF.2150-2155), B4/B5/B7 (LF.2160-2162), B6/B8/B9/B10 (LF.2170-2180). Not built: B2's "same brief, same pack"; recording a decision for each skipped test; refusing a test written outside the runner's pattern. B10: `FIT_CHECK_BLOCKS` stays off (compose `:-off`; owner decision 12-04, LF.2050: a red brief needs confirmation, not a block); instead LF.2176 stops a brief whose sprint plan makes it red for its person's confirmation before any building. Remove these rows when deployed and measured.
Measure first: M0 stage-snapshot replay through the hidden scorer (no model); `SPECIFICATION_SIZED_TO_THE_BRIEF`; design revision as edits; short first-reply reasoning budget; "next to the brief" hidden tests; session scope; clean-up pass; unit/mutant fix budget. Held-out batch of 8 as the go/no-go: owner decision pending (section 4).
