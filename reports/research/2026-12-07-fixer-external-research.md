# Fixer research: external check and extension

Date: 2026-12-07. Subject: `uploads/fixer-research-and-improvement-plan.md` (the "report").
Method: web search and primary-page reads only; no project details were sent to any service.
Evidence labels used below: **primary** (paper, repo or vendor page read in this pass),
**secondary** (search summary or third-party page only), **abstract-only** (paper found, body not read).

Contents: 1. Verification of the report's citations. 2. What the report missed. 3. Techniques worth
adopting, ranked. 4. Where the report's own plan should change. 5. Not checked.

---

## 1. Verification of the report's cited numbers and architectures

Verdicts: 7 CONFIRMED, 7 PARTLY, 0 wholly WRONG, across the 14 systems asked about. No invented benchmark
figure was found. The problems are (a) wrong or overstated mechanism descriptions, (b) headline figures
quoted without the configuration that produced them, and (c) two "principles" attributed to systems that
do not use them.

| # | System | Verdict | What holds | What does not | Source |
|---|---|---|---|---|---|
| 1 | Agentless | CONFIRMED | 27.33% / $0.34 (v1) and 32.00% (96/300) / $0.70 (v2) on Lite; 50.8% Verified with Claude 3.5 Sonnet; AST-normalised patches, majority vote, regression and reproduction tests | "Multi-temperature" is one greedy plus samples at T=0.8, 40 patches per issue. The report omits the ablation that matters: voting alone 77, + regression tests 81, + reproduction tests 96. Reproduction tests give most of the selection gain; normalisation/dedup gives none by itself | https://arxiv.org/html/2407.01489v2 , https://arxiv.org/abs/2407.01489 |
| 2 | AutoCodeRover | PARTLY | 19% (latest paper) and 22.33% (v1) on Lite; 37.3% Lite and 46.2% Verified from the repo README; cost $0.43 in the paper, "< $0.7" in the README | "22.6%" not found (22.33%). "$0.50-$0.70" is not a quoted range. SBFL is optional, method-level, and only steers which search calls the model makes; the paper names Tarantula and Ochiai as examples. Measured effect is small (ACR-sbfl 22.00%; "16% to 20%" in one version). "Sharply ranking candidate files before patch generation" overstates it | https://arxiv.org/html/2404.05427v3 , https://github.com/nus-apr/auto-code-rover |
| 3 | Trae Agent | PARTLY | 75.20% is the paper's stated leaderboard figure; generation, pruning (dedup + regression tests), selection | The paper's controlled results top out at 66.40% (Claude 3.7, N=3) and 65.67% (mixture); the 75.20% configuration is not described. The selector is a tool-using agent run N times with majority vote and early stop, not an "o1-class LLM-as-a-Selector" (o1 not confirmed). Trae does not select the smallest diff | https://arxiv.org/html/2507.23370v1 |
| 4 | CodeMonkeys | CONFIRMED | 57.4% Verified; 66.2% with selection over an ensemble; test and edit state machines with execution feedback (8 iterations, 10 pairs); selection state machine that writes discriminating tests | 66.2% is selection over other teams' leaderboard submissions, not its own solver. Qwen2.5-Coder-32B only scans files for relevance. Cost about $2,300 for 500 issues (about $4.6 per issue) is omitted. File names not checked | https://arxiv.org/html/2501.14723v1 |
| 5 | DARS | PARTLY | 47% pass@1 (with DeepSeek R1 as reviewer, "up to") and 55% pass@k on Lite, Claude 3.5 Sonnet V2 | It branches at edit, append, create and submit actions, not "at failure nodes"; selection is an LLM reviewer over final patches. Cost $12.24 per instance for the 47% figure is omitted (GPT-4o: $7.92) | https://arxiv.org/html/2503.14269v1 |
| 6 | SWE-Search | CONFIRMED | 23% relative improvement across five models; value agent and discriminator debate; ICLR 2025 | Relative, not points. DARS reports its cost factor as 14x a single rollout | https://arxiv.org/abs/2410.20285 |
| 7 | RepairAgent | PARTLY | 186 plausible, 164 correct on Defects4J (835 bugs); FSM-guided tools; ICSE 2025 | States are "Understand the bug", "Collect information to fix the bug", "Try to fix the bug", "Done", not the four in the report. The paper says the agent can move between states at any time, so "guaranteeing" the move from diagnosis to mutation is an overstatement. The comparison was against earlier repair tools, not "unconstrained baselines". Model: GPT-3.5, 40-cycle budget, about 14 cents per bug; unfixed bugs used about 315k tokens against 21k for fixed ones | https://arxiv.org/html/2403.17134v2 |
| 8 | SWE-agent | CONFIRMED | flake8 gate on the edit command; a failing edit is reverted and the error shown | The measured value is worth quoting: 18.0% with the linter, 15.0% without, 10.3% with no edit command (GPT-4 Turbo, Lite). Also 100-line viewer 18.0% against full file 12.7%; last-5-observations 18.0% against full history 15.0% | https://arxiv.org/html/2405.15793v3 |
| 9 | mini-swe-agent | CONFIRMED | about 100 lines, bash only, no tool-calling interface, ">74%" Verified | That score is for frontier hosted models. It is evidence about strong models, not about a mid-size local one | https://github.com/SWE-agent/mini-swe-agent |
| 10 | Live-SWE-agent | CONFIRMED | 75.4% (paper), 77.4% (Gemini 3 Pro), 79.2% (Claude Opus 4.5) on Verified | Same caveat: frontier models only | https://arxiv.org/html/2511.13646v3 , https://live-swe-agent.github.io |
| 11 | OpenHands StuckDetector | CONFIRMED | Five patterns: same action and observation 4+, same action and error 3+, monologue 3+, alternating pair 6+, repeated context-window errors | No published measurement that it raises solve rate; it halts. Exception name not on the docs page | https://docs.openhands.dev/sdk/guides/agent-stuck-detector |
| 12 | Aider | PARTLY | Tree-sitter tags, file graph, personalised PageRank; whole / diff / udiff formats benchmarked; flexible patching matters (9x more edit errors without it, for udiff on GPT-4 Turbo) | "Highest token efficiency and Polyglot edit reliability" is not a measurable claim. Missed: aider defaults unknown and weaker models to the **whole-file** format because it is the easiest to produce | https://aider.chat/docs/unified-diffs.html , https://aider.chat/docs/more/edit-formats.html |
| 13 | Codex `apply_patch` | PARTLY | The API tool has `create_file`, `update_file`, `delete_file` with V4A diffs and returns `apply_patch_call_output` | The Codex CLI uses the `*** Begin Patch` envelope, a different surface; the report merges them. "High surgical edit accuracy" does not generalise: in the one cross-model test found, the patch format was the worst format for nearly every non-OpenAI model (see 2.5) | https://developers.openai.com/api/docs/guides/tools-apply-patch |
| 14 | Anthropic long-running harness article | PARTLY | Initializer agent and coding agent, `init.sh`, `claude-progress.txt`, feature list with a `passes` field, browser-automation testing | **There is no separate fresh-context evaluator in that article**; the coding agent verifies its own work, and test agents are listed as future work. The evaluator belongs to the later post "Harness design for long-running application development" (planner, generator, evaluator). The two are merged in the report | https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents , https://www.anthropic.com/engineering/harness-design-long-running-apps |
| - | Claude Code (extra) | PARTLY | `--worktree`, `/batch`, `/compact` exist; "after two failed corrections, clear and restart" is in best-practice guidance | `/debug` not checked | https://code.claude.com/docs/en/best-practices |

Claims in the report's own plan that the cited systems do not support:

- **"Select the smallest clean diff (Trae / Agentless principle)."** Neither system does this. Agentless takes the
  most frequent normalised patch among those that pass the tests; Trae takes a majority vote of a selector agent.
  No source found shows smallest-diff selection improving correctness, and section 2.3 gives a reason it can hurt.
- **"DARS's feedback-conditioned branching" as support for a reflection note.** DARS re-samples actions; it does not
  write a reflection. The evidence on reflection for smaller models points the other way (2.2).
- **RepairAgent as support for "force an edit at half budget".** RepairAgent forces a stated hypothesis before a fix,
  not a write. Trajectory studies link early patching to failure (2.4).

---

## 2. What the report missed

### 2.1 When the tests already exist, the repair problem changes shape

- **TDFlow** (2510.23761, primary). A fixed workflow, not an open loop: propose a whole patch from a clean tree,
  run the tests, give each failing test to its own read-only "debug one" step that must write a root-cause report,
  feed the reports to the next proposal. With human-written tests: 88.8% on Lite (GPT-4.1, $1.51 per issue) and
  94.3% on Verified ($1.01). Without the per-test debug step: 87.2%. With generated tests: 68.0%; where every
  generated test was valid: 93.3%. Authors' conclusion: the bottleneck "lies within writing tests rather than
  solving them". Seven test-hacking cases in 800 runs, held down by forbidding edits to test code.
  https://arxiv.org/html/2510.23761
- Relevance: this harness's fixer already works in the tests-given regime (acceptance tests are written before
  the fix). The SWE-bench systems the report leans on spend most of their design on a problem this harness does
  not have (no tests), and the closest published design to its situation is not in the report.

### 2.2 Repeated repair in one context decays; smaller models anchor on their own failed attempt

- **Debugging Decay Index** (2506.18403, primary; HumanEval only, 18 models including 7B-24B open ones). Fitted
  exponential decay of repair effectiveness per attempt; a fresh start (history cleared, original statement only)
  at the computed point raised accuracy for 7 of 9 models tabled, by up to +9.8 points (llama3.1:8b 72.6 to 82.3),
  with two small losses (-0.6). https://arxiv.org/html/2506.18403v2
- **"Try Again, Don't Look Back"** (2607.26117, abstract-only, single author, MBPP+, 1.5B-7B models). Matched-budget
  comparison: blind resampling was the best condition below 7B and tied at 7B, at 2.5-5.5x fewer tokens. Showing
  the model its failed attempt made it reproduce a near-identical program in 33-68% of retries (2-14% when
  resampling blind). Execution feedback added nothing over a content-free "it failed" notice. Verbal reflection
  was the only thing that weakened the anchor, and it cost more than it returned. https://arxiv.org/abs/2607.26117
- **"The Illusion of Diminishing Returns"** (2509.09677, ICLR 2026, secondary). Models make more mistakes when
  their context holds their own earlier mistakes; this does not shrink with model size; thinking models are much
  less affected. https://arxiv.org/abs/2509.09677
- **"Is Self-Repair a Silver Bullet?"** (2306.09896, ICLR 2024). Self-repair gains are small once its cost is
  counted; it is limited by the model's ability to explain its own failure; budget is better spent on diverse
  first attempts than on long repair. https://arxiv.org/abs/2306.09896
- **Code Reffix** (ACL Findings 2026, secondary): weak reflection in small models is "a major bottleneck" for
  repair. https://aclanthology.org/2026.findings-acl.762/
- Caveats: these are function-level benchmarks and mostly models smaller than a 35B-A3B; the direction is
  consistent across four independent sources, the size of the effect on this model is unknown.

### 2.3 Tests used to steer or select a patch can make it overfit

- **Investigating Test Overfitting on SWE-bench** (2511.16858, primary). Of patches that passed generated tests,
  21.8% (Claude 3.7) and 33.0% (GPT-4o) failed the hidden tests. Test-guided refinement was applied to 220 failing
  patches: 22 then passed, and **14 of those 22 failed the hidden tests**; net gain 5 issues. Overfitted patches
  covered fewer of the changed lines. Hiding the test text did not remove the effect.
  https://arxiv.org/html/2511.16858v2
- **PatchDiff** (2503.15223, ICSE 2026): 29.6% of test-passing patches behave differently from the reference patch;
  7.8% pass the benchmark's check while failing the developers' suite. https://arxiv.org/abs/2503.15223
- **UTBoost** (2506.09289): 15.7% of "passing" patches on Verified were wrong once tests were strengthened.
  https://arxiv.org/abs/2506.09289
- **Failure taxonomy** (2509.13941): "specific case overfitting" and "evasive repair" are named repair-phase
  failure classes. https://arxiv.org/html/2509.13941v1
- Relevance: the report's test-guided multi-pass rewrite and smallest-diff selection both push toward the shortest
  change that turns one test green. That is the shape of an overfitted patch. The harness can measure this
  directly because it has hidden tests the fixer never sees.

### 2.4 Trajectory failure analyses (why agents loop, do not write, or regress)

- **"Failure as a Process"** (2607.09510, primary summary page; 1,794 Terminal-Bench trajectories, 7 models, 3
  scaffolds). Decisive error at median step 7, unrecoverable by step 12, first visible sign at step 16; 28% never
  show a sign. Root causes: false premise 30.7%, specification neglect 14.9%, knowledge gap 24.0%, environment
  blocker 8.8%. After the point of no return, 82% of failed runs keep going: repairing the wrong problem (24% of
  failures, 39% of wasted steps), repeating the same approach (15%, 29%), checks that cannot change the outcome
  (28%, 15%), fabricated success (26% of failed runs). Successful recoveries take a median of 5 steps, failed
  ones 12. 92% of successful runs respond to at least one error signal, 37% of failed ones. An LLM monitor reached
  82% precision but flagged only 3.7-8.7% of failures before they were unrecoverable.
  https://www.alphaxiv.org/abs/2607.09510
- **9,374 trajectories, 19 agents** (2604.02547, primary). Delaying the first edit correlates with success
  (rho +0.68); patching in the first ten steps correlates with failure (rho -0.78); validation share correlates
  with success (rho +0.50; strong agents spend 35-37% of steps validating, weak ones 12-19%). Length alone is not
  a failure signal. The scaffold matters most for weaker models: about 19 points between frameworks for an older
  model, under 1 point for the newest. https://arxiv.org/html/2604.02547v1
- **150 failed issues, manual** (2509.13941, primary). Pipeline tools fail on localisation (51.3% of Agentless
  failures); agents fail in iteration and validation (49-52%), rising from 27% on easy issues to 64% on hard ones.
  80% of successes come within 19-25 rounds; failures from flawed reasoning use 3.5x the steps. A second "expert"
  agent consulted at stagnation solved 22.2% of 108 previously failed issues (same strong model).
- **Success vs failure trajectories** (2511.00197, primary). Failed runs still find the right file 59-81% of the
  time; right function 14-27%. Failures are 13-83% longer. https://arxiv.org/html/2511.00197v1
- **TRAJEVAL** (2603.24631, secondary). Recall, not precision, of what the agent read predicts success; Qwen-32B
  specifically "struggles with file discovery" while GPT-5 finds the code and edits the wrong target. Stage-level
  feedback gave +2.2-4.6 points and 20-31% lower cost.
- **SWE-bench Pro failure table** (2509.16941, primary). **Qwen3 32B**: 52.7% of failed runs never submitted; of
  those, 78.8% were tool-use errors and 19.8% stuck in a loop. Of failed runs that did submit, **48.7% were syntax
  errors**, 25.0% wrong solution, 19.7% wrong file. For frontier models the top class is wrong solution.
  https://arxiv.org/html/2509.16941v2
- Reading for a mid-size local model: the dominant losses are mechanical (malformed calls, edits that do not parse,
  wrong file) and looping, before reasoning quality is even tested. This matches the harness's own 29% zero-write
  and 57% cap-hit figures.

### 2.5 Edit-format reliability for weaker models

- **"The Harness Problem"** (blog benchmark, primary but unreviewed; 16 models, 180 tasks x 3 runs, only the edit
  tool changed). Patch-style diffs were the worst format for nearly every model (failure rates up to 50.7%).
  Line-hash-anchored edits beat exact-text replacement by a few points on most models (+11.3 Haiku 4.5, +10
  MiniMax, +8.3 GLM-4.7; -8.3 DeepSeek V3.2; near zero on several), and cut output tokens 17-61%. A three-model
  outside replication did not reproduce an advantage at that scale. https://stencil.so/blog/the-harness-problem ,
  https://dev.to/nwyin/hashline-vs-replace-does-the-edit-format-matter-15n2
- **Diff-XYZ** (2510.12487, NeurIPS 2025 datasets, secondary): search/replace is best for strong models; for
  smaller open models performance "remains limited regardless of format". https://arxiv.org/abs/2510.12487
- **Cascaded Code Editing** (2604.19201, secondary): whole-file and search/replace are level on accuracy and tokens.
- **SWE-agent ablation** (above): a syntax gate on edits is worth 3 points; a windowed viewer 5 points over full file.
- Reading: for this model class, whole-file output for small files and exact-text replacement with a syntax gate
  are the supported choices; unified/patch formats are contraindicated; line-anchored edits are promising but
  rest on one unreviewed benchmark.

### 2.6 Test-time compute scaling measured on 32B-class open models

- **R2E-Gym** (2504.07164, NeurIPS 2025, primary). Qwen2.5-Coder-32B (fine-tuned): 34.4% single attempt; best of 26
  rollouts with a hybrid verifier 51.0%; best of 16, 49.4%. Regression tests alone as the selector: 47.4%.
  Test-based and model-based verifiers each plateau near 43%. Under 20% of generated tests discriminate between
  candidates; up to 10% are "toxic" (pass wrong patches, fail right ones). Extra test rollouts are cheaper per
  point than extra edit rollouts. https://arxiv.org/html/2504.07164v1
- **"Thinking Longer, Not Larger"** (2503.23803, ASE 2025, secondary). A trained 32B model reaches 37.6-46% on
  Verified with search guided by execution checks. https://arxiv.org/abs/2503.23803
- **Trae ablation** (primary): at N=3 candidates, removing pruning costs 5.6 points, removing dedup 3.7, removing
  regression filtering 3.4; dedup removes 28.9% of candidates. LLM-chosen regression tests had 33% false positives.
- **CodeMonkeys** (primary): random pick 45.8%, oracle 69.8%, achieved 57.4%: selection closes about half the gap.
- Reading: parallel candidates plus execution-based selection is the one test-time technique with direct evidence
  on this model class, and regression tests are the strongest cheap selector. The gains quoted need 16-26
  rollouts; with four slots, expect a fraction. The harness's selector is better placed than any of these because
  its tests are real, not generated.

### 2.7 Localisation without coverage data

- Agentless file-level hit rate: LLM ranking over a repo skeleton 78.7%, embeddings 70.3%, both 81.7%; merged
  multi-sample edit locations 56.3% against greedy 50.7% (primary, above).
- **TestPrune** (2510.18270, FSE 2026, secondary): a minimal set of existing tests that touch the suspect code
  improves reproduction and selection (9.4-12.9% relative in Agentless); irrelevant tests mislead.
  https://arxiv.org/abs/2510.18270
- **AutoFL** (2308.05487): LLM navigation from a single failing test beat SBFL that had only failing tests by a
  wide margin. **LLMAO** (ICSE 2024) notes Ochiai is misled when few tests trigger the fault.
  https://arxiv.org/abs/2308.05487
- **Multi-SWE-bench** (2504.02605, NeurIPS 2025): resolve rates in TypeScript and JavaScript are a fraction of
  Python's with the same model and scaffold, and fall sharply on cross-file issues. Python-only localisation
  tricks do not transfer. https://arxiv.org/abs/2504.02605

### 2.8 Environment contract and tool surface

- Anthropic's SWE-bench post: models broke relative paths after changing directory; the fix was a tool that accepts
  only absolute paths, and the team spent more time on tools than on the prompt.
  https://www.anthropic.com/engineering/swe-bench-sonnet
- **Evaluating AGENTS.md** (2602.11988, includes Qwen3-30B-Coder). Generated context files did not raise success
  and raised cost by over 20%; the recommendation is to give only minimal requirements such as the specific
  commands to use. https://arxiv.org/abs/2602.11988
- Tool count: accuracy falls as the tool list grows from under 10 to 20, more for smaller models (Tool-DC,
  2603.11495; LongFuncEval, 2505.10570; secondary). https://arxiv.org/abs/2603.11495
- "Failure as a Process": false premise about the environment is the single largest trigger (30.7%).

### 2.9 Cost per fix, for scale

RepairAgent $0.14 (GPT-3.5); AutoCodeRover $0.43; Agentless $0.70; PatchPilot $0.99 (53.6% Verified, fixed
workflow with refinement, https://arxiv.org/abs/2502.02747); TDFlow $1.01-1.51 with tests given, $4.12 when it
must write them; CodeMonkeys about $4.6; DARS $7.92-12.24. Fixed workflows sit at the cheap end and open loops
with search at the expensive end, at similar or better solve rates when tests exist. For a local model the
currency is slot-minutes, and the same ordering applies.

---

## 3. Techniques worth adopting, ranked by expected value for this harness

Setting assumed: one mid-size local model, four parallel slots, small briefs, acceptance tests written before the
fix, hidden tests for scoring, stack-agnostic rules, quality never lowered.

### 1. Independent fresh attempts in place of long repair in one context

- **What:** after a failed attempt, start the next from a clean context that holds the defect evidence and the
  current code, not the transcript and not the failed patch. Spend the fix budget on several short independent
  attempts across idle slots instead of one 16-call loop.
- **Evidence:** 2.2. Direct small-model evidence (1.5B-24B), four independent sources agree on direction;
  function-level benchmarks only.
- **Weaker models:** this is where the effect is strongest.
- **Cost:** neutral or lower (2.5-5.5x fewer tokens in the matched-budget study).
- **Mapping:** the one-shot rewrite path and candidates-when-stuck already have this shape. Make it the default
  second attempt rather than the fallback after two failures, and shorten the agent loop it replaces.
- **Doubt:** low risk to quality (every attempt still faces the same tests). Conflicts with the report's reflection
  note, see section 4.

### 2. A written diagnosis per failing test before any patch

- **What:** a read-only step per failing test that receives the test source, the failure output and the suspect
  files, and must return a short root-cause statement; the patch request then receives the statements. A patch is
  proposed whole from a clean tree each round.
- **Evidence:** TDFlow, 87.2% to 94.3% from this step alone, in the tests-given regime; RepairAgent's hypothesis
  state; trajectory data that context before the first edit predicts success (rho +0.68) and that "repairing the
  wrong problem" is the largest waste class (39% of wasted steps).
- **Weaker models:** unproven (TDFlow used frontier models). A fixed workflow asks less of the model than an open
  loop, which is the direction that helps weaker models; the self-repair work warns that a weak model's own
  diagnosis is the limiting factor. Expect a smaller gain than TDFlow's.
- **Cost:** one short call per failing test; they parallelise over the four slots.
- **Mapping:** between localisation and the rewrite request. It also gives the zero-write stages something useful
  to produce: a diagnosis that the next attempt consumes.
- **Doubt:** medium; measure behind a switch.

### 3. Select among candidates by execution, in this order: regression filter, tests passed, agreement

- **What:** dedup normalised diffs first; discard any candidate that breaks a previously passing test; rank the
  rest by defect tests passed; break ties by how many independent candidates agree; use size only as the last
  tie-break.
- **Evidence:** Agentless 77 to 81 to 96; Trae -3.4 without regression filtering, -3.7 without dedup; R2E-Gym
  34.4% to 47.4% on a 32B model with regression tests as the only selector; CodeMonkeys closing half the
  random-to-oracle gap.
- **Weaker models:** the R2E-Gym result is on this class. The harness's tests are real, which removes the
  toxic-test problem those papers fight.
- **Cost:** candidates are the cost; selection is test runs. Dedup saves about 29% of the runs.
- **Mapping:** replaces "first candidate that passes" and replaces the report's "smallest clean diff".
- **Doubt:** low. Normalisation must be language-neutral (whitespace and blank lines); comment stripping is
  per-language and belongs in the packs.

### 4. Make edits hard to get wrong for this model class

- **What:** (a) whole-file output for small files, exact-text replacement for large ones, no patch/diff format;
  (b) a parse or language-service gate that rejects a broken edit and returns the error with the attempted text;
  (c) paths the tool resolves itself and rejects with the canonical form when wrong; (d) a smaller tool list in
  the fix stage; (e) optionally, line-anchored edits.
- **Evidence:** Qwen3 32B on SWE-bench Pro: 48.7% of submitted failures were syntax errors and 78.8% of
  non-submitted ones tool-use errors; SWE-agent's 3 points for the gate; the edit-format results in 2.5;
  Anthropic's absolute-path fix; tool-count studies.
- **Weaker models:** this is where the measured losses of this model class are.
- **Cost:** none at run time.
- **Mapping:** (a), (b) exist in part (rewrite path, language-service diagnostics). New: give each candidate one
  repair pass on a gate rejection (the report's item, supported); reject non-canonical paths in the tool rather
  than warn in the prompt; trim the fix-stage tool list. (e) is the evidence-backed form of the report's
  "line-window hints".
- **Doubt:** (a)-(d) low. (e) rests on one unreviewed benchmark with a failed small replication: behind a switch.

### 5. Treat a stuck fix as unrecoverable early, and exit to a new diagnosis, not to a forced write

- **What:** deterministic counters, not an LLM monitor: no write and no new file read in N calls; the same command
  family repeated with small variations; the same failure output after an edit. On trigger, require a one-line
  hypothesis and next action, and if the next few calls change nothing, end the visit and hand the evidence to a
  fresh attempt (technique 1).
- **Evidence:** 82% of failed runs continue after recovery is impossible; successful recoveries take 5 steps
  against 12; 80% of successes come within 19-25 rounds; Qwen3 32B stuck-in-loop 19.8%; unfixed RepairAgent bugs
  used 15x the tokens of fixed ones; an LLM monitor caught under 9% of failures in time.
- **Weaker models:** failed runs are longest for the weakest agents (+112% for a 32B model in 2604.02547).
- **Cost:** saves calls.
- **Mapping:** the report's phase gate, with two changes: match near-duplicate commands, and replace "force an
  edit" (early patching predicts failure, rho -0.78) with "state the cause or stop".
- **Doubt:** low for quality, since a stopped visit goes to another attempt, never to a pass.

### 6. Localise by model ranking plus contrast tests, tuned for recall; keep Ochiai out

- **What:** when route, stack and selector matching return nothing, ask the model to rank files from a compact
  skeleton of the project (small briefs fit easily), merge two or three samples, and pass the top few files
  together with the nearest passing test next to the failing one.
- **Evidence:** Agentless 78.7% file hit by prompting, 56.3% for merged samples against 50.7% greedy; TRAJEVAL
  (recall predicts success; Qwen-32B's weakness is file discovery); TestPrune; AutoFL.
- **Weaker models:** file discovery is the named weakness of this class.
- **Cost:** one or two short calls.
- **Mapping:** the fallback branch of localisation; the project graph supplies the skeleton and the test links.
- **Doubt:** low. Ochiai over graph edges is the doubtful part: with 11-21 tests and import edges instead of line
  coverage, scores tie across most files, and the only measured SBFL gain in the cited system is 2-4 points with
  real coverage on large suites.

### Lower-ranked or doubtful

| Technique | Evidence | Why lower |
|---|---|---|
| Guard on test-guided refinement (never edit tests; full regression run; compare visible-test gains with hidden-test gains per arm) | 2.3 | Not a gain by itself; it is the condition under which techniques 1-3 and the report's multi-pass rewrite are safe. Required, not optional |
| Reflection note between attempts | SWE-Exp, ExpeRepair (frontier); negative for small models (2.2) | Only as facts ruled out (files, hypotheses, commands that do not exist), never the failed code; measure against a blind fresh attempt |
| Second "expert" consult at stagnation | 22.2% of previously failed issues (Claude) | With the same local model the adviser shares the executor's blind spots; needs a stronger model, which is the owner's call |
| Discriminating tests written at selection time | CodeMonkeys | Generated tests on a 32B model: under 20% discriminate, up to 10% toxic; the harness already has real tests |
| Tree search over actions (DARS, SWE-Search) | +9-15 points on frontier models at 7.6-14x cost | Cost; no small-model evidence; technique 1 gets the diversity without the search |
| Cross-run experience memory | MemGovern +4.65 (frontier) | Risk of carrying product-specific habits between briefs in a product-agnostic harness |
| Architect and editor as separate calls | aider: small or no gain over a strong single model | Latency for little return |
| Line-coverage SBFL | AutoCodeRover +2-4 points | Needs per-stack coverage tooling; small suites |

---

## 4. Where the report's own plan should change

1. **Phase 1.3 (gate at call 8).** Keep the gate; change the demand from "apply your best edit" to "state the
   cause and the file, or stop"; route a stop to a fresh attempt. Add near-duplicate command matching.
2. **Phase 3.2 (test-guided multi-pass rewrite).** Supported for the compile-repair pass. For the run-the-test
   pass, the published result is 14 of 22 refined patches overfitted. Ship it only with the full regression run
   and with hidden-score tracking per arm; cap at one test-guided pass.
3. **Phase 3.3 (contrastive candidates, smallest diff).** Keep diversity and dedup. Drop smallest-diff as the
   criterion; use regression filter, tests passed, agreement, then size.
4. **Phase 3.4 (15-line reflection).** The small-model evidence favours a clean restart. If built, carry negative
   facts only, and measure against a blind fresh attempt at equal budget.
5. **Phase 3.1 (Ochiai).** Replace with model ranking over a skeleton plus contrast tests; pass several files.
6. **Phase 1.1 (reproducer and working directory).** Supported (false premises about the environment are the top
   failure trigger; "how to run it" is a named failure in Anthropic's article). Keep the injected text to the
   command and the directory: longer context files cost 20% more and did not raise success. Enforce the path in
   the tool.
7. **Phase 1.2 (verify after every write) and Phase 2 (third attempt needs something new).** Both supported:
   validation share predicts success, and repeated attempts on unchanged evidence are the "repeats the same
   approach" class (29% of wasted steps).
8. **Targets in section 5 of the report** (fix rate 30.8% to 50% or more, calls 14.4 to 7-9). No external result
   supports a specific figure for a model of this size; treat them as hopes, not forecasts.

---

## 5. Not checked, or weakly sourced

- Trae's `ckg_tools`, `sequential_thinking`, LakeView; CodeMonkeys file names; Claude Code `/debug`;
  `AgentStuckInLoopError`; the Codex CLI matching order: not opened in this pass.
- 2607.26117 (blind resampling): abstract only, single author, preprint.
- 2603.24631 (TRAJEVAL), 2510.18270 (TestPrune), 2503.23803, Diff-XYZ, tool-count studies: search summaries only.
- "The Harness Problem": author's own benchmark, unreviewed, one small failed replication.
- No study was found that measures any of these techniques on a 35B-A3B mixture-of-experts model or on
  brief-to-product builds; every mapping in section 3 is an inference from SWE-bench-style or function-level work.
