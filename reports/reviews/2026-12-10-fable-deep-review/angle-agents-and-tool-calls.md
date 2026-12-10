# Agent optimality and tool-call optimisation (Fable deep review, 2026-12-10)

Scope: the 15 scored runs on harness 15fb1e8 in the pack (8 families, local qwen4-35b-a3b, FRONTIER=false, fast
delivery, linear mode). Source: the 15 run transcripts copied from `langchain-worker-1:/app/data/transcripts/`
(2,122 model calls, 1,799 tool calls), `ledger-15fb1e8.csv`, the delivered workspaces, `src/app/tools/agent_toolkit.py`.
Baseline for comparison: `reports/reviews/2026-12-02-agent-roles.md` (26 runs).

## 0. Summary

All 15 runs passed every hidden test, so nothing here is about lost score: it is about what the roles cost.
A run takes 84 model minutes, 141 model calls, 5.3M input and 0.40M output tokens on average, for 1,300 to 68,000
characters of product code.

1. **Writing the product is 5% of model time; design before code is 35%.** The architect alone is 22.5%
   (286 of 1,270 model minutes), up from 9.6% in the 12-02 review. 56% of the architect's time (159 min) is the
   revision after the design review: whole sections regenerated to change a few statements.
2. **17% of model time is spent reasoning before a reply that only looks.** 217 replies reasoned for more than
   about 1,000 tokens and then only called `read_file` / `ls` / `grep` (215 min, 1.06M output tokens). 125 of them
   are the first reply of a stage visit (137 min). `LONG_REASONING_BEFORE_A_READ` reacts after the cost is paid
   (44 firings).
3. **The suite author is the largest stage (24%) and 14 of its 51 visits wrote nothing (47 min).** One
   run sent it back 7 times (40 min, nothing written) for a product import error the harness labelled "an error in
   the test's own code"; two CLI families get a "tests share one service" finding although each test runs in its
   own directory; the QA lead's praise lines are forwarded as findings.
4. **Tool calls rarely fail (18 of 1,799), but the harness over-feeds them.** 150 ranged reads were widened from
   8,870 lines asked to 40,056 given (about 3.1M surplus characters); a 25-line read of the specification returned
   77,828 characters. Widening barely reduces follow-up reads (0.89 per read against 1.06 without).
5. **Tool descriptions and lists mislead in small ways that add calls**: `run_validation` says pytest "is not
   installed" (it is); the suite author is not given the toolchain lines fixers get (77 discovery commands);
   `module_exports` was offered 919 times and never called; `read_docs` answered Python standard-library questions
   from npm packages of the same name.
6. **Four roles still return almost nothing on a small brief**: scrum master (3.8%; 23 of 31 plans are one
   sprint, and it is sent back in every run by a word-match coverage check), advice reviews (2.5%; 12 of 17
   answered "not built: 0"), security review (1.5%; one high finding in 21 reviews), tools-and-models (0.8%; every
   brief names its stack).

Ranked proposals are in section 4. The six with the largest measured cost: B1 (suite send-back routing), B2
(bounded read widening), B3 (toolchain facts and the `run_validation` text), M1 (design revision as edits),
M2 (`SPECIFICATION_SIZED_TO_THE_BRIEF`, built, never run), M3 (short reasoning on a visit's first look).

## 1. Method and limits

- Minutes are request-to-response wall time per model call, summed per stage. Total 1,270 min against 1,267 wall
  minutes in the ledger. Reasoning tokens are estimated from `reasoning_chars` / 4.
- Measured server speed over these runs: prefill about 2,460 tokens/s (79 calls with no cache hit and a short
  answer), generation about 105 tokens/s (115 long answers). So 100K uncached input tokens cost about 41 s, and
  1,000 output tokens about 9.5 s. Output, mostly reasoning, is what the time is made of.
- 63% of all output characters are reasoning (15.05M of 23.9M); the ledger's estimate is 45-67% per run.
- Limits: one day, one model, one harness version, no off-arms. Every run scored 1.0, so this set cannot show
  whether a cut loses quality; every proposal that removes model work is tagged measure-first for that reason.
  I did not replay any change.

## 2. Per-agent findings

Shares are of the 1,270 model minutes over 15 runs. "Reasoning" is the share of the stage's output characters.

| Stage | Runs | Calls | Min | Share | Input M | Output K | Cached | Reasoning | Tool calls |
|---|---|---|---|---|---|---|---|---|---|
| Suite author (`acceptance_author_*`) | 15 | 579 | 305 | 24.0% | 27.0 | 1,561 | 71% | 77% | 673 |
| Principal architect | 15 | 267 | 286 | 22.5% | 4.2 | 1,442 | 12% | 46% | 43 |
| Fixers (`defect_fix*`, both paths) | 15 | 290 | 208 | 16.4% | 9.7 | 993 | 66% | 53-89% | 301 |
| Technical lead | 10 | 80 | 83 | 6.5% | 4.1 | 406 | 50% | 65% | 84 |
| Architecture review | 15 | 41 | 59 | 4.6% | 2.3 | 270 | 35% | 79% | 42 |
| Milestone review | 14 | 60 | 56 | 4.4% | 3.8 | 256 | 48% | 84% | 83 |
| Scrum master | 15 | 57 | 48 | 3.8% | 3.0 | 215 | 45% | 60% | 60 |
| QA lead (`acceptance_review_*`) | 15 | 146 | 43 | 3.4% | 7.1 | 111 | 72% | 0% | 158 |
| Drafting | 15 | 155 | 39 | 3.1% | 2.3 | 217 | 1% | 0% | 0 |
| Advice reviews | 10 | 42 | 32 | 2.5% | 2.1 | 147 | 38% | 87-90% | 45 |
| Advisors (`consult_*`) | 13 | 98 | 32 | 2.5% | 1.1 | 153 | 60% | 60-74% | 63 |
| Builders and unit-test writer (`specialist_*`) | 5 | 153 | 29 | 2.3% | 10.0 | 39 | 80% | 0% | 167 |
| Security review | 14 | 26 | 19 | 1.5% | 1.2 | 73 | 15% | 74% | 9 |
| Tools and models | 15 | 34 | 10 | 0.8% | 0.3 | 58 | 49% | 21% | 33 |
| Product manager, stack selector, escalation, dispute, research brief, others | 15 | 94 | 23 | 1.8% | 1.6 | 105 | - | - | 38 |

By kind: design and planning before code 35% (42% with the lead), acceptance suite 27%, fixing 16%, reviews after
the build 8%, writing the product 5%.

### 2.1 Principal architect (22.5%, 19 min a run)

- Specifications are 81,000 to 187,000 characters (369-766 lines) for briefs of 1,200-2,300 characters. textkit-lib
  (run-d7b97c1f): a 81,373-character specification for 1,301 characters of product; the architect took 16 of the
  run's 37 minutes.
- Time by kind of call: core specification in the tool loop 61 min; sections written in parts 55 min (no
  reasoning, efficient); **revision after the design review 159 min** (49 section-rewrite calls 130 min, 14
  "bring the unchanged sections into agreement" calls 19 min, 16 "name every section to rewrite" calls 10 min).
- The revision regenerates sections whole. run-d3d1e8d5: three findings (one major, two minor) produced
  54,000 output tokens in four calls, about 10 minutes.
- The "name every section" call spends about 9,000 reasoning tokens (316K reasoning characters over 16 calls) to
  return a short list of section names.
- 45% of the core answer is ADRs (`decisions`: 19,744 of 43,848 characters on average).
- Outcome of the loop: 11 of 15 first reviews asked for changes; 9 of 15 runs still ended the design stage at an
  escalation with "says opposite things" findings open. All 15 passed every hidden test, including the four
  approved at the first review.
- 10 first replies reasoned at length, then only read `docs/decision_log.md` or listed the empty project (15 min).
- Lookups: 7 `read_docs`, 3 `research`, 1 `look_up_package` in 15 runs; none returned anything usable (2.9).

### 2.2 Architecture review (4.6%)

- 41 calls, 79% reasoning. 13 replies reasoned and then only read (18 min of its 59).
- It reads `docs/technical_specification.md` 19 times and `docs/decision_log.md` 11 times although its request is
  221,540 characters on average and already carries a specification block.
- Value on this set cannot be shown (no failing run). Its cost is its own 59 min plus the 159 min of revision.

### 2.3 Suite author (24%, 51 visits)

- First writing: 18 visits, 178 min. Send-backs and repairs: 33 visits, 120 min.
- Before its first write a visit spends 2.0 calls, 1.9 min and 9,541 output tokens (28% of the visit).
- Environment discovery: 77 commands (`pytest --version` 15, `ls -a` 16, `python3 --version` 7, `pip list` 4,
  `--collect-only` 8) and `python3 -m venv .venv` 7 times on a virtualenv the scaffold already made. 0 of 26 first
  requests carry the `Toolchain here:` / `Versions here:` lines fixers get. Two texts invite it: the seed's
  "`.venv`, made with `python3 -m venv .venv`" and `run_validation`'s "pytest is allowed but is not installed".
- It ran the whole suite 85 times (840K characters of output into context); 42 of those in the first visit,
  mostly before the product exists, where every test fails by construction and only collection errors inform.
- **14 visits wrote nothing (47 min).** Causes:
  - run-8af827d4 (tasks-api 1, the 174-minute run): 7 visits, 40 min. The harness finding read "fails because of
    an error in the test's own code ... NameError: name 'auth_owner' is not defined". The NameError was in the
    product (`tasks_api/main.py` line 141, a bare annotation), shown in the service log. Every visit answered with
    that diagnosis in `blockers`; nothing read it. The suite was locked with the finding open, reopened ("QA repairs
    those tests"), and sent four more times. The test was later ruled out by a dispute and AC-17/AC-20 were cut:
    the run's `delivered_with_cuts` comes from this misattribution. The run's own review
    (`reports/product-reviews/2026-12-10-rc-rc10-tasks-api-1.md`) attributes it to the test.
  - run-bd277390 and run-d7b97c1f (textkit-lib): 7 visits, 6 min. "AC-7 speaks of whitespace, and its tests use
    only spaces" was sent three times after the author showed the tab and line-break cases were there (the check
    does not read escapes inside parametrised values). The library was also scaffolded with a service pack's files
    (`tasks_api/main.py`, `start.sh`, a `conftest.py` that starts a service) and the author's request tells it to
    "take the `base_url` fixture".
- 9 of 34 send-backs repeated only findings already sent the visit before; all 9 wrote nothing (29 min).
- CLI families: the finding "makes its record with 'notes.txt', which N other tests make theirs with too ... the
  suite runs against one service" was raised about 19 times on wordstats-cli and csvsum-cli, whose `conftest.py`
  runs each test "in the test's own empty directory". csvsum-cli has the highest tokens per accepted criterion in
  the ledger (59,755 and 84,934 against a median near 24,000).

### 2.4 QA lead (3.4%)

- Thinking off: 146 calls at 18 s each, the cheapest judge. Input 49K tokens a call, 72% cached.
- 17 failed `read_file` calls, all the same refusal: it tried to read product code (correctly refused).
- 29 reads answered with "is in the project memory"; in 17 of them the same file was read again within six reads,
  usually with an `offset`/`limit` that the guard lets through and the widening then returns whole. The pointer
  costs a round trip and the file ends up in context twice.
- 10 streaks of three or more single look-only replies (45 calls): it looks one item a reply.
- One review (shortlinks-api) returned per-criterion assessments as `findings`, including "This properly tests
  that visit counts persist across restarts." They were forwarded to the author as findings to fix.
- `docs/measuring.md` M9 records `REVIEWS_WITHOUT_REASONING` as hidden 0.89 on / 0.98 off across eras. This set
  cannot confirm or refute it.

### 2.5 Fixers (16.4%)

- 43 defects raised, 24 fixed, 6 fixes reverted, 81 fix visits (14 without a write).
- Sources: test round 18 (unit tests failing 8, edge probes 9, one import failure), mutation testing 12,
  acceptance suite 9, other 4.
- Two defects recur and are caused upstream:
  - An id far beyond storage range answered 500 (`OverflowError`) in 4 runs (run-82aa4dcd, run-8af827d4,
    run-bd5103fe, run-ec357203), each fixed by a rewrite and followed by a mutation finding on the new line.
  - A list sent as `body` accepted with 201, in 3 notes-api runs. 5 of the set's 6 reverts are fixes of this
    defect. In run-d3d1e8d5 (2 reverts) the tests it "broke" assert the opposite of the probe
    (`test_non_string_body_stored_as_str`), and in run-f9c9a801 one unit test did; in run-20f93f1c (2 reverts) the
    fix itself broke 47-48 tests. The unit-test writer and the edge probe hold contradictory expectations; the
    sprint was planned again in run-d3d1e8d5 and run-20f93f1c with this defect left open.
- Agent-loop fixers reason for 89% of their output; 44% of a visit (3.6 calls, 2.0 min, 12,413 output tokens)
  passes before the first write. 14 of their reads were of files the request already held.
- Web tools appeared in 12 fixer requests and were never called; an appearance changes the tool list mid-stage
  (ledger, all causes: 14 `tools_changed` prefix breaks, 586K uncached tokens, in 6 runs).

### 2.6 Technical lead (6.5%, 10 runs)

- 28 plans, 17,366 characters each (`delegated_tasks` 10,714). One re-plan in run-d3d1e8d5 took 10 min for one
  open defect: four replies, three of them reasoning 2,000-6,500 tokens before only reading.
- 16 first replies reasoned then only looked (19 min). The 12-02 review's proposal (re-plan as a delta) still
  applies; the 71-89-call loops it reported did not occur here (80 calls for 28 plans).

### 2.7 Scrum master (3.8%)

- 23 of 31 plans hold one sprint. The stage was sent back in every run (16 times in 15 runs): 12 times by "no
  sprint delivers: <one word>" (for example "matches", "exist") on a plan whose one sprint holds every criterion,
  3 times for unplaced advice ids, once for sprint size.
- The send-back is a new request with the note placed before the specification and memory, so the second call
  re-reads about 37,000 tokens uncached (4,143 of 41,719 cached in run-18ec691d).
- 17 first replies reasoned, then read the specification (15 reads) or `start.sh`, `pytest.ini` and `conftest.py`
  (14 min): small files of 4-31 lines that its 205,762-character request does not hold.

### 2.8 Other roles

- **Advice reviews** (2.5%): 17 answers, 12 "not built: 0", 5 with one item; answers are 133-451 characters after
  87-90% reasoning.
- **Advisors** (2.5%): each reads `docs/decision_log.md` and `docs/tools_and_models.md` first; neither is in its
  request (only the intake and the stack are).
- **Security review** (1.5%): 21 reviews; 6 passed, 13 info/low only, one with two medium, one with one high.
- **Milestone review** (4.4%): 17 accepted, 4 changes required; 24 replies reasoned then only looked (27 min of 56).
- **Tools and models** (0.8%): a 12,444-character comparison (latency, cost, licensing per option) for briefs that
  state language and storage.
- **Builders** (`specialist_*`, 2.3%): no reasoning at all, 11 s a call, 80% cached. I did not find where their
  thinking is turned off; the contrast with the suite author (31 s a call, 77% reasoning) and the fixers (43 s)
  is the largest unexplained difference between writing roles.
- **Drafting** (3.1%): 155 single-file calls, no tools, no reasoning: still the cheapest productive stage.

### 2.9 Tool calls across roles

| Finding | Evidence |
|---|---|
| Failures are rare | 18 of 1,799 results not `success` (17 are the QA lead's refused product reads). Unknown tool names 0, invalid calls 0. |
| Reasoning before a look | 217 replies, 215 min, 1.06M output tokens. By stage: suite author 61, fixers 42, lead 29, milestone review 24, scrum master 18, architecture review 13, architect 10. |
| Widened reads | 150 of 860 reads widened: 8,870 lines asked, 40,056 given, 3.86M of the 9.92M characters all reads returned. The ten largest are 25-200 line reads of the specification answered with 71,000-78,500 characters. Later reads of the same file in the stage: 0.89 per widened read, 1.06 per ranged read not widened; 37 later reads asked for lines the widened answer had already given. Two ranged reads of one file in one reply are each widened to the end of the file (run-d3d1e8d5, lines 41-323 and 191-323). |
| Workflow documents fetched by a call | `docs/decision_log.md` read 83 times in 8 stages (15 of 15 tools-and-models stages, 13 architect, 11 stack selector, 11 architecture review, 33 advisors); `.gitignore` 18 times. 75 replies did nothing else (12 min). The file is 27-34 lines and is listed in "The workspace as it stands" but not quoted. |
| One call a reply | 1,041 replies carried one tool call, 515 carried more. `read_command_output` takes one `search`; run-d3d1e8d5's author made six consecutive searches of one log, although a `|` between terms already works. |
| Identical repeats | 64 within a visit, 47 of them commands, nearly all test runs after an edit (legitimate). Not a problem on this set. |
| Tools never used | `module_exports` offered in 919 requests, called 0. `changed_since_sprint` 49 / 0. `search_the_web` and `read_web_page` 12 / 0. `look_up_package` 41 / 1. `glob` 1,317 / 22. |
| Two tools for one job | `run_validation` and `run_terminal_command` both ran the same pytest command (39 and 368 calls); their defaults differ (project directory against workspace root). Interpreter forms used for pytest: `.venv/bin/python` 125, `python` 11, `python3` 9, `<project>/.venv/bin/python` with the working directory also set 7 (fails "not found"), bare `pytest` 3. |
| Descriptions that mislead | `run_validation`: "A Python project needs `["pip", "install", "pytest"]` with category "install" first - `pytest` is allowed but is not installed" (false here; the tool has no `category`; its examples are npm/vitest). `run_terminal_command`: "Requires human approval before it runs" (not in these runs); examples name jest and `playwright.config.ts`. A refused `mv` told a builder to use `move_artifact`, which its list had left out (run-ec357203). `python -m ruff` and `ruff` were refused while an earlier stage's "Available commands" listed `ruff`. |
| Lookups that answer wrongly | `read_docs("argparse")` and `read_docs("python", ...)` in Python runs were answered from npm packages of those names (run-18ec691d, run-f43ad96b); `json`, `collections.Counter`, `pytest` answered "nothing found". All 3 `research` calls were framed as "The error this project's build or tests give: <the design question>" and answered "none of it applies". |
| Cache (cross-cutting) | 59% of input cached. Avoidable uncached input: opening changed 5.43M tokens, evicted 6.04M, history rewritten 2.27M, tools changed 0.59M = 14.3M of 80.0M, about 97 min of prefill at the measured speed. |

## 3. Duplicated responsibilities and roles that add little

- **Three stages hold the brief-to-criteria mapping**: product manager (success measures), architect (acceptance
  criteria), scrum master (coverage of measures by sprints). The scrum master's send-back check re-proves by word
  match what the single sprint holds by construction.
- **Two tools and two checks decide "is this the test's fault"**: the harness's classifier before the lock and
  the dispute after it. In run-8af827d4 they disagreed with the author seven times and nothing arbitrated.
- **Unit-test writer against the edge probes**: both define behaviour at the contract's edges, neither sees the
  other's expectations (2.5).
- **Advice review, security review, tools-and-models**: 4.8% of model time together; on this set their output
  changed nothing measurable. The 12-02 review's ablations A1, A2 and A4 are still unmeasured.

## 4. Ranked proposals

All are stack- and product-agnostic unless marked "seed/pack". Estimated gain is model minutes over these 15 runs
(1,270 total), an upper bound taken from the evidence above.

### Build now (defects or copy; no quality trade)

| # | Change | Evidence | Gain |
|---|---|---|---|
| B1 | **A suite send-back that cannot be the suite's is routed, not repeated.** (a) The "error in the test's own code" classifier does not fire when the error's frame or the service log places it in a product file. (b) A send-back visit that changes no file and names a product file in `blockers` raises a product defect for the fixer and withdraws the finding. (c) The same finding is never sent a second time with no file change between; it goes to the dispute. | 2.3: 14 no-write visits, 47 min; run-8af827d4 lost 40 min and two criteria. | 47 min, and one `delivered_with_cuts` |
| B2 | **Read widening bounded by characters and by what was asked**: at most about three times the lines asked and a character ceiling (for example 12,000); the specification widened to the enclosing section only; two ranges of one file in one reply answered as one merged range. | 2.9: 3.1M surplus characters; 25 lines asked, 77,828 characters given; follow-up reads 0.89 against 1.06. | about 780K input tokens directly, more as carried context |
| B3 | **The suite author, builders and unit-test writer get the toolchain lines fixers get**, plus one line stating the environment is set up (interpreter environment made, test runner installed and proven by the scaffold's own run, the exact suite command). Correct `run_validation`'s description (remove "pytest is not installed", the `category` mention and the stack examples; state its default directory). Seed/pack: the Python row says the scaffold has made `.venv`. | 2.3: 77 discovery commands, 7 venv re-creations, 0 of 26 requests with toolchain lines. | part of the 69 min before first writes |
| B4 | **The shared-record finding applies only where the suite's setup shares one store.** The harness owns `conftest.py` and knows whether each test gets its own directory. | 2.3: about 19 false lines on the two CLI families. | part of 120 min of send-backs |
| B5 | **A QA finding must carry an ask.** Schema: test, what a wrong product would pass, change asked; an entry with no change asked is kept as a note and not sent to the author. | 2.4: praise lines forwarded as findings. | small; removes noise |
| B6 | **`docs/decision_log.md` quoted in the requests of the stages before the specification** (it is 27-34 lines), `docs/tools_and_models.md` in the advisors' project memory, and `.gitignore` dropped from the listing of an empty workspace or shown inline. | 2.9: 83 reads, 75 replies that did nothing else. | 12 min, 75 calls |
| B7 | **Scrum master coverage check is not run on a plan whose one sprint holds every criterion**; any scrum send-back is appended to the conversation instead of placed before the specification. | 2.7: 12 of 16 send-backs; 37,000 uncached tokens each. | about 20 min |
| B8 | **`read_docs` and `look_up_package` answer a standard-library module or the language's own name as such** (per-language table) and never fall back to another ecosystem's registry; `research` asked from a design stage is framed as a question, not as an error. | 2.9: 5 of 7 `read_docs` answers wrong or empty; 3 of 3 `research` answers empty. | correctness of what the architect reads |
| B9 | **Refusals name only tools the stage is offered** (`move_artifact`); "Available commands" lists only what the role's allowlist will run; remove "Requires human approval" when approval is automatic. | 2.9. | small |
| B10 | **`read_command_output.search` documented as several terms separated by `|`.** | 2.9: six sequential searches of one log. | small |
| B11 | **Thinking off for the "name every section to rewrite" call**, or compute it: the sections holding the names a finding quotes. | 2.1: 16 calls, 10 min, 71K output tokens for a list. | 10 min |

### Measure first (they remove model work; two runs a family, hidden and quality scores must hold)

| # | Change | Evidence | Gain |
|---|---|---|---|
| M1 | **Design revision as edits, not section rewrites**: for each gating finding the architect returns old statement and new statement; the harness applies them and re-runs its contradiction checks. Minor and informational findings become notes with no revision. | 2.1: 159 min of revision, 54,000 output tokens for three findings; 9 of 15 runs still escalate. | up to 130 min (10%) |
| M2 | **Run the arm for `SPECIFICATION_SIZED_TO_THE_BRIEF`** (built 12-09, off, zero runs). Add: ADRs kept out of the core answer for a brief inside the envelope (one line a decision). | 2.1: 81K-187K-character specifications; ADRs 45% of the core; the specification is 16-28% of every later request (ledger `prompt_block_share_specification`). | architect first draft 116 min, plus every stage's input |
| M3 | **A short reasoning budget on a visit's first reply while it has looking tools and no tool result yet** (for example 1,500 tokens), full budget from the first reply that follows a result. Applies to every stage; pairs with B3 and B6, which remove the need to look at all. | 2.9: 125 first replies, 137 min; all positions 215 min. | up to 137 min (11%) |
| M4 | **Scrum master skipped where the brief allows one sprint**: the harness writes the plan (12-02 review A2). | 2.7: 23 of 31 plans one sprint; 48 min. | 48 min (3.8%) |
| M5 | **The suite author does not run the whole suite before the product exists**: the harness runs collection after each write and returns only collection errors; full runs start once drafting is done. | 2.3: 42 first-visit runs, 400K characters of all-failing output. | part of 178 min |
| M6 | **The edge probes' list is given to the drafter and the unit-test writer** (generated from the probe module, so it stays agnostic), and a fix of a probe defect that breaks only unit tests asserting the probed behaviour takes those tests into the fix instead of being reverted. | 2.5: two recurring defects in 7 runs; 5 of 6 reverts. | the fix stages of 7 runs and 2 re-plans |
| M7 | **Advice reviews and security review as one call with thinking off on a brief inside the envelope** (12-02 review A1/A4), or the advice review replaced by the harness's own "adopted item has a test" check. | 2.8: 51 min, 5 "not built" items and one high finding in 15 runs. | about 35 min |
| M8 | **One suite command tool with no arguments** (`run_validation` takes the contract's command; `run_terminal_command` keeps everything else). | 2.9: five interpreter forms, 7 path failures, two defaults. | small; fewer wrong-form calls |
| M9 | **Reasoning for the suite author and agent-loop fixers held to the builders' profile on steps after the first write** (builders run with none and are 80% cached at 11 s a call). | Table in 2: 77% and 89% reasoning against 0%. | large if quality holds; unknown risk |

### Drop

| # | What | Evidence |
|---|---|---|
| D1 | `module_exports` from every default tool list (keep it in refusals that already quote exports). | 0 calls in 919 offers. |
| D2 | `WEB_TOOLS_AFTER_TWO_FAILED_FIXES` (web tools added to a fixer mid-stage). | 0 calls in 12 offers; it is one cause of the 14 tool-list prefix breaks (586K uncached tokens). `docs/STATE.md` already records "the model made no web call in the batch". |
| D3 | `changed_since_sprint` from review tool lists on a single-sprint run. | 0 calls in 49 offers. |
| D4 | Tools-and-models stage where the brief states language and storage: the stack selector reads the brief directly. | 2.8: 12,444 characters a run, read by nobody but advisors fetching it. Measure with M4 if the owner wants it proven. |

## 5. Not verified

- Why builders run with no reasoning while the suite author and fixers reason on every step.
- Whether the scrum master's second request drops its system message or only moves the note (the transcript shows
  no system message on 16 of 16 second requests, and 4,143 cached tokens in the one I opened).
- Whether B2's bound increases follow-up reads; the 0.89 against 1.06 comparison is across different files and
  stages, not a controlled arm.
- Quality effect of `REVIEWS_WITHOUT_REASONING` on the QA lead (2.4); the register's 0.89 / 0.98 is across eras.
- The textkit-lib scaffold carrying a service pack's files (2.3) was seen in the author's request only; I did not
  trace the stack selection.
- The fullstack family has one run in this set of transcripts (run-ec357203); nothing here is specific to it.
