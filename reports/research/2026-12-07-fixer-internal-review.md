# Internal review of "Fixer research and improvement plan" (uploads/fixer-research-and-improvement-plan.md)

Reviewed 2026-12-07 against HEAD `6fa78eb3` (deployed `967cdd06`), `data/kpi/ledger.csv` (681 rows now; 659 when the
report was written) and the per-run KPI files in `data/kpi/run-*.json`. Read-only: nothing in the repository was changed.

**Limit of this review.** The worker transcripts live in the Docker volume `appdata` (`/app/data/transcripts`), which
this review was told not to touch. Every claim the report takes from transcripts (writes per stage, commands per stage,
`fixer_localised` records, what `run-98e5fb8d`'s fixers did) is therefore marked CANNOT-CHECK. Call counts per stage
were recomputed from the per-run KPI files, which hold calls and tokens per stage name but not writes or commands.

## 1. The short answer

- The report's ledger numbers are right for the 100 rows it read. Its code reading is right where it quotes a line
  and wrong in four places where it describes what the harness lacks: three of the "missing" mechanisms exist.
- Its central target (fix yield from 30.8% to 50%) is the wrong target. In its own window 94 of 100 runs passed every
  hidden test with a 32% fix yield, and 22 of the 24 runs judged not deliverable or delivered with known defects had
  passed every hidden test. Most unfixed "defects" are not faults a hidden test sees.
- Fix yield has already moved from 30.8% to 46.5% over the 22 runs since the report with no change to any fixer file
  (the only commits touching the named files since 12-03 are LF.2040 and LF.2041). The suite-side fixes did it
  (LF.1997-2020, LF.2061-2073: locked tests no product can pass, false findings). Family mix differs between the two
  sets, so read this as direction, not size.
- Of the report's 13 proposals: 1 to turn on now, 1 to build behind a switch, 5 to measure first (each with a
  transcript count that needs no run), 6 to reject (already built, already measured worse, or on a path that fires in
  2 of 100 runs).

## 2. Claims

Window = ledger rows 560-659 (the last 100 when the report was written). "After" = the 22 rows since.

| # | Claim | Verdict | Evidence |
|---|---|---|---|
| C1 | 842 fix stages, 835 defects raised, 257 fixed (30.8%) | CONFIRMED, now stale | Recomputed exactly on rows 560-659. Last 100 rows today: 810 / 755 / 261 (34.6%). After: 159 / 127 / 59 (46.5%). |
| C2 | 142 (17.0%) closed without a fixer | CONFIRMED | `closed_without_a_fixer` 142. After: 11 of 127 (8.7%). |
| C3 | 74 reverts, 22.4% of applied edits | CONFIRMED | 74 / (257 + 74) = 22.4%. The report's section 5 table labels the same figure "reverted fixes per run", which it is not. Last 100 today: 64 (19.7%). After: 11 (15.7%). |
| C4 | 574 left open | CONFIRMED | `defects_left_open` 574. The column counts per round, so it is not raised minus fixed. |
| C5 | Fixing is about 30% of model time | CONFIRMED | Window: 27.6% of model calls, 30.1% of output tokens, 28.2% of uncached input. `reports/reviews/2026-12-02-agent-roles.md` line 89 says 30.0%. |
| C6 | 107 `defect_fix` stages, 1,544 calls, 14.4 a stage, 61 (57%) at the 16-call cap | PARTLY | Last 25 ledger rows of the window: 109 stage names, 1,561 calls, mean 14.3, 59 (54%) at 16 or more. But a stage name is `defect_fix_<round>_<index>` and `test_round` returns to 0 at each sprint and re-plan (`nodes/triage.py:809`, `delivery.py:418`), so one name sums several visits: 17 of the 59 hold 18-33 calls under a cap of 16. 42 (39%) hold exactly 16 or 17, the honest count of single capped visits. After: 42 of 69 (61%) at 16 or more, 38 at 16-17. |
| C7 | 31 of 107 (29%) ended with no write | CANNOT-CHECK | Needs transcripts. Plausible beside C6, but note C23: looking tools are already withheld from call 12. |
| C8 | 40 of 107 (37%) ran 5 or more shell commands | CANNOT-CHECK | Needs transcripts. |
| C9 | 5 of 9 `fixer_localised` records in `run-98e5fb8d` were `how='none'` | CANNOT-CHECK | Needs transcripts. The reading is wrong either way: see C10. |
| C10 | `how='none'` means the rewrite "exits immediately" into a 16-call loop | WRONG | Two different localisers. `localised_fix.where` (the record) returns `how=''` without asking whenever the defect names its own files (`localised_fix.py:222`), so "none" is not "unlocalised"; the record carries `named` to tell them apart. The rewrite path takes its files from `rewritten_fixes.files_to_fix` (defect's files, failure text, then the code graph, `:206`) and then one localisation call (`localisation.localised`, `rewritten_fixes.py:770`; `LOCALISE_FIRST` on, fired in 54 of 100 window runs). The agent-loop request also makes that call when nothing is named (`nodes/fixes.py:156-158`, `ask=first_visit`). |
| C11 | `fix_by_candidates` sends the same prompt to every candidate, differing only by seed, and only when stuck | CONFIRMED | `rewritten_fixes.py:985-999`: one `fix_request(...)` per file with `diagnostics=[]`; seed only when `seed_base` is given (`nodes/fixes.py:498` first try, `:525` stuck). Unseeded candidates still differ by sampling (the model's temperature is 0.6-0.7, `models/registry.py:51-55`). |
| C12 | Candidates get no compiler-repair pass; a refused write drops the candidate (`rewritten_fixes.py:1028`) | CONFIRMED | `:1026-1032`: refused, files put back, next candidate. Only a write the language service "is sure of" is refused; other compile errors reach `check()` and fail there. |
| C13 | The first candidate whose tests pass is kept, not the best of all | CONFIRMED | `:1041-1049`. A stuck or first-try candidate is also held to the whole suite (`holds`). "Smallest diff first" exists elsewhere: `kept_fix_candidates.replayed`. |
| C14 | Candidates are not deduplicated before tests run | PARTLY | A candidate byte-identical to a reply already measured failing is skipped (`:1022`, `repeated_rewrite_prompts.reply_failed_before`). Not covered: a candidate identical to one that passed its own tests and failed `holds` (not recorded at `:1034-1040`), so its twin runs the whole suite again. No whitespace-normalised comparison. |
| C15 | `fix_by_rewriting` loops on compiler diagnostics only and never runs the failing test (`fixes.py:580`) | CONFIRMED | `rewritten_fixes.py:797-886`; `diagnose` wired at `nodes/fixes.py:580`. |
| C16 | A rewrite that compiles and still fails is "reverted", counted failed and sent to the agent loop | PARTLY | It is reverted only when it breaks a test that passed (`engineering.after_a_fix`). One whose own tests still fail is left in place and settled "left open: its tests still fail" (`nodes/fixes.py:938`). The next attempt is candidates, then a rewrite again, unless the last rewrite changed nothing (`:773`) or was reverted twice for the same test (`:420`). |
| C17 | `run-98e5fb8d`: `defect_fix_1_1` 17 calls with no write, `defect_fix_2_6` 16 calls; 8-14 commands a visit on suite runs, `--grep` guesses, path probes and stale `dist/` | PARTLY | Call counts confirmed from `data/kpi/run-98e5fb8d-*.json`: all 8 agent-loop fix stages at 16-17 calls; 39 more calls on the rewrite path. Content of the calls CANNOT-CHECK. The family is `fullstack-bookmarks-py` (FastAPI serving a page), where a stale `dist/` bundle is doubtful. The run scored 10/10 hidden and shipped AC-2 and AC-10 "could not be made to pass": its fixers were working on locked tests a right product does not pass. |
| C18 | `verify_after_write.py:110` returns with no feedback when the defect's check is `None` | CONFIRMED | Line 110. `_the_defect_s_tests_pass` (`workflow.py:3794`) is `None` for a start defect (`:3824`), for a finding that names no criterion and did not come from failing unit tests (`:3839-3844`), and for probe findings other than the two `_settled_by_its_own_probe` knows (`:3769`). |
| C19 | `THIRD_ATTEMPT_NEEDS_SOMETHING_NEW` is off (`docker-compose.yml:81`) | CONFIRMED | Line 81; on in 0 of 122 rows. |
| C20 | Third and later attempts fixed 0 of 11 | CONFIRMED as recorded, stale | `third_attempt.py:4-6`, `docs/measuring.md` M-LF.1661: 23 of 63, 5 of 19, 0 of 11 over 13 runs, called "thin" there. Measured on qwen3.6 before 11-29; the baseline is qwen4 since 12-07. |
| C21 | `TESTS_REACHED_FIRST` is off | WRONG | Off in code (`tests_reached_first.py:38`), on in compose (`docker-compose.yml:128`) since commit `15aaf623` of 11-26. On in 122 of 122 rows; fired in 18 of the window's 100 and 2 of the 22 after. |
| C22 | `FIX_ORDER_CRITERIA_FIRST` is off (`docker-compose.yml:84`) | CONFIRMED | Line 84. Already measured: `docs/measuring.md:70` (2 runs on, 45 off: hidden 1.00 / 0.96, minutes 81 / 87) and `docs/improvement-plan.md:63` (three arms on, no cost seen). |
| C23 | The loop guard only catches 3 identical calls, so varied reading never trips it | WRONG | True of `agent_loop_fix_limits.repeat_notice` alone. `settled_answer.py` also has: looking tools withheld after 12 calls with no write (`CALLS_BEFORE_A_FIX_MUST_WRITE`, `:2043`, applied `:2815-2820`); 5 tool results with nothing new (`:989`); the same test failure 3 times with edits between (`:1576`); the last two calls kept for a write (`:2060`); a spent fixer that changed nothing asked what stops it (`:2077`, LF.1745); and that answer sent to the rewrite (`surrender_to_rewrite`). |
| C24 | `layer_edit_reindented` rescued 562 edits over 100 runs | PARTLY | 555 in the window, 538 in the last 100 today. |
| C25 | Candidate width comes from idle server slots, 2 to 3 | CONFIRMED | `candidate_fixes_when_stuck.py:78-86`. |
| C26 | Fixers carry 8-10 tools (about 17k characters of schema) and meet ambiguous container paths | CANNOT-CHECK | Needs transcripts. The fix brief does say "The workspace is rooted at '/'; all paths you use are relative to it" (`specialists.py:1310`). |
| C27 | The harness runs no build before its page and acceptance checks | PARTLY | `stacks/production_build.py` runs the pack's build once per version of the product and raises a defect when it fails; the suite starts the product the pack's own way. A fixer's own manual runs are not covered, which is what the report saw. |
| C28 | Attempts 2 and 3 "cold-start nearly identically" unless the third-attempt switch is on | WRONG | Every later attempt already carries: each earlier attempt as measured (`ledger.earlier_attempts`), what a revert broke with its diff (`what_a_revert_broke.told`, LF.1547), what was tried on the cause in earlier cycles (`cause_journal.tried_before`), a last-attempt section, a diagnosis before a third fix (fired in 16 of 100 runs), web tools after two failures (19 of 100), and candidates. The switch adds none of this; it withholds the fixer. |
| C29 | Baseline "rc-rc4 100% (5/5), batch 93% hidden / 89% edges" | CANNOT-CHECK | Not recomputed. |

Count: 14 CONFIRMED, 6 PARTLY, 4 WRONG, 5 CANNOT-CHECK.

## 3. Proposals

| # | Proposal | Verdict | What exists already | Functions to touch |
|---|---|---|---|---|
| 1.1a | Print the exact one-test command and the working directory in the fix request | MEASURE FIRST | The request shows the result of that very run (`first_failure.for_a_fixer`) and each write is answered with it again; the contract names the whole-suite command and its folder (`contract.describe:940-953`). The one-file command is not shown. | `first_failure.for_a_fixer` (one line built by `per_file._the_command_for` from the contract record) |
| 1.1b | Run the pack's build before a check after a write | REJECT | `production_build`; the suite starts the product the pack's way. | none; a pack that serves a built bundle says so in its own guide |
| 1.2 | A check after every write, also where the defect has no criterion tests | MEASURE FIRST | `_settled_by_its_own_probe` for two probe kinds; a third line for "could not say" (`says[2]`). | `workflow._settled_by_its_own_probe`, `workflow._the_defect_s_tests_pass` |
| 1.3 | Force a write at call 8 with none made; end the loop at call 11 | MEASURE FIRST (the threshold); REJECT (the early exit) | The same gate at 12 calls, the cap's last question, the surrender rewrite (C23). | `settled_answer.CALLS_BEFORE_A_FIX_MUST_WRITE` |
| 2.1 | Turn on `THIRD_ATTEMPT_NEEDS_SOMETHING_NEW` | MEASURE FIRST | Built (LF.1661), arm planned in M-LF.1661. | none; `SWITCHES_ON` per run |
| 2.2 | Turn on `TESTS_REACHED_FIRST` | REJECT | On since 11-26. | none |
| 2.3 | Turn on `FIX_ORDER_CRITERIA_FIRST` | BUILD NOW (switch on at a run boundary) | Built (LF.1201), measured, no cost seen. | `docker-compose.yml:84`, `docs/measuring.md`, `docs/STATE.md` |
| 3.1 | Ochiai-style ranking over the code graph when nothing is localised | REJECT for small briefs | Four localisation steps ending in a model call (C10). | none now |
| 3.2a | One compiler-repair pass for a refused candidate | REJECT | - | none |
| 3.2b | Run the defect's test between rewrite passes and feed the new failure to the next pass | BUILD BEHIND A SWITCH | The check and the failure text both exist. | `rewritten_fixes.fix_by_rewriting`, `nodes/fixes._fixed_by_rewriting` |
| 3.3 | Three differently framed candidates, deduplicated, smallest clean diff chosen | REJECT | Seeds, the regression hold, smallest-diff replay. | none (one small leftover below) |
| 3.4 | A 15-line reflection of the failed attempt for the next one | MEASURE FIRST | Mostly built (C28); one gap filed at `docs/improvement-plan.md:142`. | `workflow._with_the_attempt`, `ledger.earlier_attempts` if the gap is real |
| 3.5 | Line-window hints for `edit_artifact` | REJECT | `replace_lines` behind `LINE_EDITS`, off. | none |

Count: 1 BUILD NOW, 1 BUILD BEHIND A SWITCH, 5 MEASURE FIRST, 6 REJECT.

### Reasons

**1.1a One-test command (MEASURE FIRST).** It fits the rules: the command comes from the contract record, so it names
no stack, and it is a prompt line that needs the banned-words test. The doubt is direction. The harness already runs
that test after every write and reports the first failure, so telling the fixer how to run it may add manual runs
rather than remove them. The claim it rests on (8-14 commands a visit) is one run and could not be checked here. The
measurement needs no run: over the last 25 transcripts, count commands per fix visit and class them (whole suite, one
file, a filter that found no tests, a path probe). If whole-suite and failed-filter runs dominate, add the line always
on, with the sentence that the harness runs it after each write. Risk if built blind: small.

**1.1b Auto-build (REJECT).** The harness's own checks do not read a stale bundle: the suite starts the product as its
pack declares and the production build runs once per version of the product. What the report saw is a fixer's manual
run, and the run it cites is a Python service. A rule about rebuilding before a manual test is stack guidance, which
AGENTS.md puts in a pack or `seed.py`, and only for a pack that serves a built bundle.

**1.2 A check after every write (MEASURE FIRST, then always on for the kinds that count).** The gap is real (C18) and
it reaches further than the report says: a defect whose check is `None` also gets no candidates
(`rewritten_fixes.py:951-953`), no best checkpoint and no kept candidate. It is a quality fix, so no switch. But
`_the_defect_s_tests_pass` also closes defects at dispatch, and its comments record three past faults where the wrong
check closed a real defect. So each new kind needs its own re-check and its own test: a start defect by the start
probe, a probe's finding by that probe. First count, from the defect ledger, fix visits whose check was `None` by
defect kind; build the top one or two. Risk: a false close, which is worse than no feedback.

**1.3 Write gate (MEASURE FIRST; early exit REJECT).** The report proposes what exists, at 8 instead of 12, having
missed that it exists. The harness's own figure is that the median fix that works takes 12 calls
(`settled_answer.py:2347`), so a gate at 8 would take reading away from about half of the fixes that succeed: a
quality risk the owner's rule forbids without proof. Measure, over fixing visits, the call at which the first write
happens; put the gate at the call by which 90% have written. Ending at call 11 saves at most five calls on a path that
already ends at 16 and goes to the rewrite; not worth a second mechanism.

**2.1 Third attempt (MEASURE FIRST).** The best lever in the report, for a reason it does not give: a held criterion
defect goes to the QA lead's dispute, and the data says many stuck defects are locked tests a right product fails
(`run-98e5fb8d`: 10/10 hidden, two criteria never made to pass, 8 visits at the cap). Doubt remains: 0 of 11 is thin
and from the old model, and a held defect loses the diagnosis and the candidates that run inside the fix stage
(M-LF.1661 says so). So: first read attempt-indexed fix rates on qwen4 from the runs already made, then the planned
2 on / 2 off arm with `SWITCHES_ON` per run, no deploy. Keep if fix minutes fall with no criterion more left open.

**2.2 Tests reached first (REJECT).** Nothing to activate. What it lacks is a verdict: `docs/measuring.md:47` still
says "not measured". The revert share fell from 22.4% to 15.7%, but with the suite fixes in the same period that
proves nothing. It needs its off arm, or a read of its 20 firings (did the fixer repair the test it was told it broke).

**2.3 Fix order (BUILD NOW).** Three arms on with no cost and a small gain; the one condition left, an arm on :1234
"to separate the model", cannot be met since the two ports became one endpoint. It only reorders a round, so it cannot
lower quality, and the owner's rule is "switches on, off on a drastic change". Turn it on at the next run boundary and
record the verdict.

**3.1 SBFL (REJECT for small briefs).** Ochiai needs which code each test executes; the graph holds static edges at
route level and a small product has 10-30 tests, so the ranking would be coarse. A small product's files fit in the
fixer's memory whole, so localisation is not what stops it, and the last step is already a model call. By the
small-and-large rule this is a medium-brief item; reopen it there with a count of visits where all four steps found
nothing and the defect named no file.

**3.2a Candidate repair pass (REJECT).** Stuck candidates fired in 2 of 100 window runs and 0 of the 22 after; an
extra model call per refused candidate on that path has no measurable value.

**3.2b Test between rewrite passes (BUILD BEHIND A SWITCH).** The one new mechanism worth building. In fast delivery
(the compose default) the rewrite is the first fixer of every defect it can place: 1,021 calls in the window. Today a
rewrite that compiles and misses costs a whole-suite measurement and a full round before anyone learns it missed.
Running the defect's own files (seconds) and giving the new first failure to the next pass uses what exists
(`_the_defect_s_tests_pass`, `first_failure.after_a_write`). Doubtful, so behind a switch: a pass costs a model call,
and a rewrite steered by a test bends the product toward that test, which is wrong where the test is. Build: optional
`check` and `then` arguments on `fix_by_rewriting`; when a pass leaves no diagnostics and `check()` is `False`, the
next pass gets `then()` in place of the old failure, within `MOST_PASSES`; never for a defect whose check is `None`.
Fail-on-old test: a stub model whose second reply passes the check is asked twice only with the switch on. Measure on
fix minutes and rounds to green, hidden score held.

**3.3 Contrastive candidates (REJECT).** Same firing rate as 3.2a. Choosing the smallest of all passing candidates
means measuring every candidate against the whole suite instead of stopping at the first that holds: more wall-clock
for a tie-break. Leftover worth a row in the next bundle: a candidate identical to one that passed its tests and
failed `holds` in the same call should be skipped (C14); five lines in the loop at `rewritten_fixes.py:1018`.

**3.4 Reflection (MEASURE FIRST).** Four mechanisms already do this. The open question is the filed one: does a fixer
that ended at its cap with nothing changed pass on what it found? LF.1745 asks it for its blockers; check in one
transcript that they appear under "earlier attempts" in the next request. If not, it is a fault to fix always on in
`_with_the_attempt`, not a new module.

**3.5 Line hints (REJECT).** Built and measured worse: `replace_lines` failed 51 of 81 calls against 6 of 82 for
`edit_artifact` (`agent_toolkit.py:433`), because line numbers go stale after each edit. `edit_artifact` fails about
10.8% of calls a run today and its miss message already shows the near match line by line.

## 4. What the report misses, by expected effect

1. **Yield is not the outcome; what is raised is.** (Hidden score: none. Wall-clock and verdicts: large.) Window: 94
   runs at hidden 1.0 fixed 32% of their defects; 22 of 24 runs not delivered clean had hidden 1.0; they averaged 100
   active minutes against 93 for delivered runs, and the verdict was wrong. Each false or unpassable defect costs
   fixer visits that end at the cap (a failed visit is 4.8 model minutes against 1.5, `third_attempt.py:5`). The
   suite-side work since 12-04 raised yield to 46.5% and cut closed-without-a-fixer from 17% to 9% with no fixer
   change. Judge fixer work by fix minutes per run and false-alarm verdicts, not by yield.
2. **The numbers cannot be read per visit.** A stage name repeats across sprints and re-plans, so every per-stage
   count (cap hits, zero writes, calls) mixes visits: 72 of 371 names in the window hold more than 17 calls, up to 76.
   Key the KPI stage by sprint and attempt as well (KPI tooling only). Without it none of the report's success
   criteria can be measured.
3. **The rewrite path's cost is unmeasured.** 1,021 calls in the window wrote 4.64M output tokens: 31% of all fixer
   output and 9% of the run's, about 4,500 tokens a call, with 5% of input cached against 63% in the agent loops. An
   earlier count found 42% of rewrite replies returned the file unchanged (`rewritten_fixes.py:699`). There is no
   effects line for defects fixed per rewrite call. Add it before adding passes to this path (3.2b), and check why a
   request that puts its shared sections first (`STABLE_MEMORY_ORDER`) still misses the cache.
4. **Three fix mechanisms are silent.** Second-attempt candidates (three calls a file, every second attempt) write a
   record only when the defect is "stuck" (`nodes/fixes.py:518-528`); `SURRENDER_TO_REWRITE` and
   `KEPT_FIX_CANDIDATES` declare no firing signal and read "fired 0" in 122 rows. Their value cannot be judged.
5. **The new baseline model.** Every fixer number in the report and in the code comments is qwen3.6. Call caps, the
   12-call gate and the attempt rates should be re-read on qwen4 before any threshold moves.

## 5. Order of work

1. Stay on the raised side: read attempt-indexed fix rates on qwen4, then run the `THIRD_ATTEMPT_NEEDS_SOMETHING_NEW`
   arm (2 on / 2 off, per-run switch, no deploy). It sends repeat failures to the QA lead, where unpassable tests end.
2. Make the fixer measurable (bundle, tooling only): per-visit stage key; effects lines for rewrite yield per call,
   second-attempt candidates, visits with no write, and visits whose after-write check was `None`; firing signals
   for the two silent switches.
3. Turn `FIX_ORDER_CRITERIA_FIRST` on at the next run boundary and record its verdict.
4. Build the test-guided rewrite pass behind a switch (3.2b) and measure it on fix minutes.
5. Run the three transcript counts (commands per visit; first-write call in fixing visits; cap-hit blockers handed
   on), then build only what they support: the one-file command line, the start and probe re-checks after a write,
   the write-gate threshold.

Not to build: auto-build, SBFL on small briefs, candidate repair, contrastive candidates, a reflection module, line
hints, the early exit at call 11.
