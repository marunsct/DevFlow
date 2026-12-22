# How other agent harnesses solve our problems: landscape research, 2026-12-22

Written for the owner. Web research only; nothing in the harness, the runs or the model server was touched. It
complements the plateau review of the same day (`reports/reviews/2026-12-22-fable-quality-plateau-review.md`) and
uses its problem list:

1. Locked acceptance tests stay weak (mutation score about 0.64).
2. One model writes specification, tests and code, so a misreading of the brief passes every internal check.
3. Reviews find real defects; about 42% get fixed.
4. Product unit tests are drafted and not run until late.
5. The loop cannot measure effects; the benchmark is at its ceiling.
6. The harness is large (about 250k lines, about 100 switches, many prompt rules) at a flat score.
7. Long wall times, reverted fixes, local-model limits.
8. Medium briefs fail where small ones pass.

**How to read the sources.** "Read" means the page was fetched and read through a summarising tool; "search" means
it was seen only in search results and its numbers are unverified. Five of the most load-bearing sources were
fetched a second time and matched (Factory, Cursor Bugbot, Jules, arXiv 2607.05139, arXiv 2612.02313). Most papers
were read at abstract level. **Nearly every vendor result below used frontier hosted models; none is direct evidence
for one local model of about 35B.** Each technique therefore still needs its own two-arm test here.

## 1. The most relevant findings

### F1. Correctness is defined before the work and judged by someone who did not build it (problems 1, 2, 3)

- **Factory "Missions"** (read, 2026-04-10, <https://factory.com/news/missions-architecture>). A validation contract
  of numbered behavioural assertions is written before features are planned, so the implementation cannot shape it.
  Workers do not judge correctness; fresh-context validators do (one reads the code, one uses the product as a
  black box). Every actionable finding becomes a tracked fix feature and the milestone is validated again until it
  passes. One published run: 16.5 hours, 37% of it validation, 81 issues found, 21 of 61 implementation features
  were fixes.
- **Anthropic's planner / generator / evaluator** (read, 2026-03-24,
  <https://www.anthropic.com/engineering/harness-design-long-running-apps>). Builder and evaluator agree a "sprint
  contract" of testable criteria with hard thresholds before coding; the evaluator drives the running product. The
  named failure: the evaluator "would talk itself into deciding they weren't a big deal and approve the work
  anyway"; it was tuned against cases where it disagreed with a human. Cost: a solo run took 20 minutes and $9 with
  a broken core feature; the full harness 6 hours and $200 with a working product.
- **Mapping.** Our contract (the locked suite) already comes first. What differs: their validators are independent
  of the builder's reading, and findings are tracked to closure by re-validation, which is items 3 and 4 of the
  plateau plan.

### F2. Independence of information is better supported than independence of model (problem 2)

- Tests generated after faulty code detect 14% of faults; tests generated independently of the code detect 25%
  (read, 2026-07-06, <https://arxiv.org/abs/2607.05139>). The effect compounds across multi-step workflows.
- Different models make the same mistakes: across 350+ models, two models that are both wrong agree about 60% of the
  time (search, ICML 2025, <https://arxiv.org/abs/2506.07962>). Panels of model reviewers have errors 2-4 times as
  correlated as human reviewers, and model diversity did not restore independence (read, abstract, 2026-12,
  <https://arxiv.org/abs/2612.05742>; the field is paper review, not code).
- Cognition's reviewer starts with a clean context and sees only the diff; a stronger "smart friend" model helps a
  weaker one only so far: "the quality ceiling was set by the primary" (read, 2026-04-22,
  <https://cognition.com/blog/multi-agents-working>).
- **Mapping.** This supports plateau item 3 as designed: a reader shown only the brief, never the specification. It
  says a second model alone is a weak remedy. It also warns that the brief-only reader will share some blind spots,
  which is why the offline replay on stored losing products comes first. No published study measures
  brief-to-specification faithfulness in an agent pipeline; this is our own ground to measure.

### F3. A second agent criticising the plan before any code, with a measured effect (problems 2, 8)

- **Google Jules "Planning Critic"**: a second agent reviews every plan before execution; "a 9.5% reduction in task
  failure rates" (read, 2026-01-26, <https://jules.google/docs/changelog/2026-01-26-1>; how it was measured is not
  stated).
- **Disagreement as an ambiguity detector**: generate several implementations and see whether they behave
  differently on generated inputs; where they disagree, the requirement is unclear (ClarifyGPT, search,
  <https://arxiv.org/abs/2310.10996>). This runs unattended.
- **Mapping.** The cheapest place to catch a brief rule changed in the specification is at the specification, by a
  check that compares it with the brief sentence by sentence and has no stake in it.

### F4. Mutation-guided strengthening works on local models, with one condition (problem 1)

- **Meta ACH** (read, abstract, 2025-01, <https://arxiv.org/abs/2501.12862>): a model writes deliberate faults and
  then tests that catch them; engineers accepted 73% of the tests. About half added no line coverage (search), so
  coverage would have thrown them away.
- **MutGen** (read, v6 2026-02, <https://arxiv.org/html/2506.02954v6>) ran on a **local 70B open model**: feeding
  surviving faults back into the test-writing prompt gave mutation scores of 89% against 70-78% for plain prompting.
  It converged in about four rounds at roughly 1,000-1,600 tokens per subject. Limit: about 74% of the tests it
  could not repair had a wrong expected value.
- **The condition.** Every mutation loop treats the current code as the truth. **SWE-ABS** (read, 2026-02,
  <https://arxiv.org/html/2603.00520v1>) strengthened benchmark tests this way and rejected 20% of patches that had
  "passed", but 10.6% of its strengthened tests over-fitted and needed manual correction.
- **Mapping.** Plateau item 2 (strengthen once after the first green build, add-only, each test must quote the brief
  or interface line it holds) is the published method plus the right guard. Budget four rounds, not one.

### F5. Properties from the requirement, not examples from the code (problems 1, 2)

- **Kiro** restates each suitable requirement as a "for any..." property and generates a property-based test linked
  back to the requirement; on failure a person chooses whether code, specification or test is wrong (read,
  2025-11-17, <https://kiro.dev/blog/property-based-testing/>). No defect numbers are published; Kiro itself says
  weak properties still pass.
- **Agentic property-based testing** (search, 2025-10, <https://arxiv.org/abs/2510.09907>): 56% of its bug reports
  across 100 packages were valid, 86% among the top-ranked; frontier model.
- **A critique of specification-driven tools** (read, 2025-10-15,
  <https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html>): "I frequently saw the agent ultimately
  not follow all the instructions"; long specifications are not self-enforcing.
- **Mapping.** A property written from a brief sentence is a natural form for the brief-only reader's examples in
  libraries and command-line tools (rounding, whitespace, empty input: the classes we actually lose on).

### F6. Make "findings fixed" the number that is optimised, and close findings by execution (problem 3)

- **Cursor Bugbot** optimises one number, the resolution rate: the share of flagged bugs actually fixed by merge.
  Over 40 major experiments, many of which made things worse, it rose from 52% to over 70% (read, 2026-01-15,
  <https://cursor.com/blog/building-bugbot>).
- **Finding as a failing test.** Google's reproduction-test agent produced a plausible failing test for 28% of
  production bugs, and giving it to the repair agent fixed 30% more bugs (search, 2025,
  <https://arxiv.org/abs/2502.01821>).
- **Part of a low fix rate is invalid findings.** Only 36% of an agentic reviewer's comments were accepted in the
  wild (search, 2026-07, <https://arxiv.org/abs/2607.03316>). Cognition filters findings against the user's
  instructions before the coder acts.
- **OpenAI Codex**: "stop-and-fix rule: if validation fails, repair before moving on" (read,
  <https://developers.openai.com/blog/run-long-horizon-tasks-with-codex>).
- **Mapping.** Plateau item 4 is the industry pattern. The addition from this research: a finding that cannot be
  given a failing check, or that contradicts the brief, should be dropped, not carried as a "known defect".

### F7. Repair has sharply falling returns; restart or sample in parallel instead (problems 3, 7)

- Repair effectiveness decays roughly exponentially with attempts across 18 mostly small local models; clearing the
  history and restarting from the problem statement within the same budget raised accuracy by 8-10 points on
  several (read, 2025-07, <https://arxiv.org/html/2506.18403v2>; toy problems, mixed for some models).
- Under an equal budget, "best-of-N parallel sampling outperforms every iterative-feedback method in hard problems"
  (read, abstract, 2026-12-01, <https://arxiv.org/abs/2612.02313>). The most useful feedback on hard problems was
  failures on generated tests (+20%).
- Self-repair gains are modest once cost is counted; the bottleneck is feedback quality (search, ICLR 2024,
  <https://arxiv.org/abs/2306.09896>).
- Open 32B models gain from several attempts plus selection: 55.0 to 68.2 at 8 candidates (search,
  <https://arxiv.org/pdf/2602.03419>). OpenHands' small trained critic chose best-of-8 at 73.8% against 57.9% for
  random choice (read, 2026-03-05, <https://openhands.dev/blog/20260305-learning-to-verify-ai-generated-code>); a
  critic trained only on benchmark data was worse than random.
- **Mapping.** We spend about 5,300 fix minutes for 14% ending in a fix, with 167 reverts. The evidence says: cap a
  fix at two or three attempts, then rebuild the unit from a clean context; and for a hard unit, write two or three
  candidates in parallel and let the locked suite choose.

### F8. More tests do not help; verified tests do (problem 4)

- Telling agents to write more or fewer tests changed how many they wrote but left 83% of outcomes unchanged while
  moving token cost by up to 49%; agents mostly use tests as print statements. The authors conclude better expected
  values matter more than more tests (read, 2026-04, <https://arxiv.org/html/2602.07900v2>).
- Every long-running design runs its checks continuously: Anthropic's coding agent starts each session by running a
  basic end-to-end test (read, 2025-11-26,
  <https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents>); Codex validates per
  milestone.
- **Mapping.** Supports plateau item 5 (run a unit test when it is written). It also suggests asking for fewer unit
  tests: a drafted, unrun test is cost without value. No study compares continuous with end-only running directly.

### F9. A saturated benchmark becomes a regression suite; public benchmarks of our exact shape have headroom (problem 5)

- Anthropic: "Eval saturation occurs when an agent passes all of the solvable tasks"; capability evaluations should
  start at a low pass rate; "20-50 simple tasks drawn from real failures is a great start" (read, 2026-01-09,
  <https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents>).
- Benchmarks that build a whole project from a written specification and score by hidden tests:
  - **E2E-SWE**: 186 tasks, 11 languages; frontier models 12-68% (read, abstract, 2026-09-29,
    <https://arxiv.org/abs/2609.38335>).
  - **Spec2Repo**: 150 tasks, 5 languages; the best model passes 73% of capabilities but fully solves only 8.7% of
    problems (read, abstract, 2026-12-08, <https://arxiv.org/abs/2612.13254>).
  - **NL2Repo-Bench**: requirements document to a Python library; best agents under 40% (read, abstract,
    <https://arxiv.org/abs/2512.12730>).
- SWE-bench Verified is no longer reported by OpenAI: 59% of its often-failed problems were flawed (read,
  2026-02-23, <https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/>).
- **Mapping.** Plateau item 6. A sample of 20-30 tasks from one of these, converted to briefs, would give a
  ready-made capability set with rigs and headroom, and Spec2Repo's "most capabilities, few whole problems" is our
  small-versus-medium gap in public form.

### F10. Measure with paired runs, power, and constant load (problem 5)

- Use paired differences on the same tasks, report intervals, and size the test before running it (read,
  2024-11-19, <https://www.anthropic.com/research/statistical-approach-to-model-evals>).
- Single-run pass rates vary by 2-6 points even at temperature 0 (read, abstract, 2026-03,
  <https://arxiv.org/abs/2602.07150>). Resource settings alone moved one benchmark 6 points; "differences below 3
  percentage points deserve skepticism" (read, 2026-02-05,
  <https://www.anthropic.com/engineering/infrastructure-noise>). LangChain treats under about 5 points as noise
  (read, <https://docs.langchain.com/oss/python/deepagents/benchmarks.md>).
- A full on/off study of five harness components found **all-on was consistently worse than the best subset**, and
  adding components one by one was an unreliable way to find it (read, abstract, 2026-05-07,
  <https://arxiv.org/abs/2605.05716>; small models, question answering, not coding).
- Cursor runs every harness change as an offline benchmark plus an online A/B on one outcome metric (read,
  2026-04-30, <https://cursor.com/blog/continually-improving-agent-harness>). LangChain's recipe: evaluations tagged
  by behaviour, a held-out set, one targeted change per iteration (read, 2026-04-08,
  <https://www.langchain.com/blog/better-harness-a-recipe-for-harness-hill-climbing-with-evals>).
- **Mapping.** The plateau review's "freeze and randomise" is standard practice. Two additions: pair arms on the
  same brief, and hold the number of simultaneous runs equal across arms, because server load is a confound.

### F11. The leading teams are deleting harness, one component at a time (problem 6)

- Anthropic: "Every component in a harness encodes an assumption about what the model can't do on its own"; they
  removed one component at a time and dropped the sprint structure once it stopped earning its cost (source in F1).
- Cursor: "Many of our improvements came from removing complexity rather than adding it"; integrator and then judge
  roles were removed; old guardrails are "mostly long gone" (read, 2026-01-14,
  <https://cursor.com/blog/scaling-agents>; 2026-02-05, <https://cursor.com/blog/self-driving-codebases>).
- LangChain Deep Agents 0.7, the framework we build on, removed its base system prompt and cut tool descriptions
  43%; input tokens fell about 65% with reward statistically flat, and the to-do middleware became opt-in (read,
  2026-07-29, <https://www.langchain.com/blog/deep-agents-v0-7>).
- A December study of eight models in three production harnesses: for a fixed model the harness barely moves success
  but moves cost a lot; turning on subagents in one harness cost 3.0 times as much with no gain (read, abstract,
  2026-12-03, <https://arxiv.org/abs/2612.05657>).
- **Counter-evidence.** Structure can help weaker models: in one 432-run study a large open reasoning model did best
  under the strictest harness while a chat model lost 29-38 points under wordier ones (read, abstract, 2026-05-26,
  <https://arxiv.org/abs/2605.26731>). The honest reading: structure (stages, checks) may still pay for a 35B model;
  volume of rule text probably does not. It has to be measured on this model.

### F12. Long rule lists are not followed, and they cost (problem 6)

- At 100 simultaneous instructions a 235B Qwen-family model followed about 78%; at 250, 36%. Smaller models decay
  faster (read, 2025-07, <https://arxiv.org/html/2507.11538v1>; a proxy task, not coding rules).
- Repository instruction files do not generally improve success and raise cost over 20% (read, abstract, 2026-02,
  <https://arxiv.org/abs/2602.11988>).
- Reliability falls as input grows even on trivial tasks (read, 2025-07-14,
  <https://www.trychroma.com/research/context-rot>). A 180k-token slot is capacity, not a working budget.
- What replaces rules:
  - **Mechanical checks whose error message carries the fix instruction** (OpenAI, read, 2026-02-11,
    <https://openai.com/index/harness-engineering/>; their instruction file is about 100 lines, "a map, not a
    1,000-page instruction manual").
  - **Guidance at the point of need.** In LangChain's tuning of an open model, a rule in a tool description had no
    effect, the same rule in the tool's returned output worked, and messages injected mid-conversation were followed
    better than the same text in the system prompt (read, 2026-07-08,
    <https://langchain.com/blog/tuning-the-harness-not-the-model-a-nemotron-3-ultra-playbook>).
  - Cursor: "constraints beat instructions"; a checklist makes the model neglect everything not on it.
- **Mapping.** Each new specification rule (nine since LF.2205) is probably diluted by the rules before it. No
  published study ablates a long coding-rule list on a small model; we would be the first to measure our own.

### F13. For this class of model, a few plain choices matter most (problems 6, 7)

- The vendor's best published score for our model class comes from a scaffold with two tools, bash and file edit
  (read, 2026-04, <https://huggingface.co/Qwen/Qwen3.6-35B-A3B>). Scores for open models swing 10 points or more
  with the harness (search, <https://arxiv.org/pdf/2604.00362>).
- Whole-file writes beat diff edits for a 30B coder model in one practitioner's test, and a pre-made project
  skeleton mattered as much (read, 2026-06-03,
  <https://lostechies.com/erichexter/2026/06/03/local-llm-bench-part-4-harness-optimization/>; toy tasks).
- Spend reasoning on planning and verifying, less on building: all-maximum reasoning scored 53.9% (timeouts), the
  "sandwich" 66.5%, in a harness-only improvement from 52.8% to 66.5% (read, 2026-02-17,
  <https://www.langchain.com/blog/improving-deep-agents-with-harness-engineering>; frontier model). The same post's
  middleware (a forced verification pass before finishing, loop detection by per-file edit counts, time-budget
  warnings) is available to us in Deep Agents.
- Cache layout: stable prefix, append-only context, no timestamps, deterministic serialisation, tools masked rather
  than added and removed (read, 2025-07-18,
  <https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus>). No authoritative
  throughput-per-slot benchmark for local servers was found.
- Stopping doomed runs early from past-run experience cut cost 19-55% at almost no loss (search,
  <https://arxiv.org/abs/2601.05777>).

### F14. Bigger builds: one feature at a time, a regression gate, one writer (problem 8)

- Anthropic's recipe: a feature list of end-to-end behaviours all failing at the start, where the agent may only
  flip the pass flag; one feature per session; a progress file and commits; each session begins by re-running an
  end-to-end check. Named failures: building everything in one go, and declaring done on unit tests alone (source
  in F8).
- The C-compiler build (16 agents, about 2,000 sessions): "the task verifier is nearly perfect, otherwise Claude
  will solve the wrong problem"; a regression gate became necessary once new work broke old features; test output
  kept to a few lines; a fast random sample of tests for the inner loop (read, 2026-02-05,
  <https://www.anthropic.com/engineering/building-c-compiler>).
- Multi-agent evidence: gains of up to +81% on work that splits cleanly and losses of up to -70% on sequential
  planning; designs without central verification spread errors (read, abstract,
  <https://arxiv.org/abs/2512.08296>). Cognition: writes stay single-threaded. Cursor: requiring 100% correctness
  before every commit serialised the work; they accept a small error rate and run a fix-up pass at the end.
- **Mapping.** Medium briefs should be a longer sequence of small-brief-sized features with a growing regression
  gate, not a larger single pass.

## 2. Problem to best-supported solutions

| Problem | Best-supported solutions | Strength of evidence |
|---|---|---|
| 1 Weak locked suite | Strengthen after first green build with a capped mutation loop (about four rounds), add-only, every new test tied to a brief line (F4); properties for stated rules (F5) | Strong for the method, including on a local 70B model; the brief-line guard is our inference from SWE-ABS's 10.6% over-fit |
| 2 Shared misreading | Brief-only verifier with an information barrier (F1, F2); a critic comparing specification with brief before code (F3); disagreement between independent samples as an ambiguity alarm (F3) | Good that information barriers beat model diversity; no published measurement of brief-to-specification faithfulness |
| 3 Findings not fixed | Finding must carry a failing check and closes when it passes (F6); findings filtered for validity first (F6); every finding a tracked item, re-validated (F1); fix rate as the optimised number (F6); two or three attempts then a clean rebuild (F7) | Strong industry convergence (Factory, Cursor, Codex, Google); no closure-rate study for autonomous pipelines |
| 4 Unit tests unrun | Run on write, stop-and-fix per milestone (F6, F8); ask for fewer tests (F8) | Moderate; consistent practice, no direct comparison |
| 5 Cannot measure | Keep today's set as regression; capability set that starts low, from real failures and from a public specification-to-project benchmark (F9); paired arms, sized in advance, constant load (F10); one outcome metric per change (F6, F10) | Strong |
| 6 Size and rules | Remove one component at a time and keep only what a test shows is load-bearing (F11); replace rules with mechanical checks and point-of-need messages (F12); move to the leaner Deep Agents 0.7 defaults (F11) | Strong on direction; mixed on how much structure a 35B model still needs |
| 7 Time | Cap repairs and rebuild clean, or sample in parallel and select by the suite (F7); reasoning budget by stage (F13); early stop of doomed runs (F13); sampled fast tests and terse output (F14); cache-stable prompts (F13) | Moderate; little of it measured on local servers |
| 8 Medium briefs | Feature list with pass flags, one feature per session, regression gate, single writer, final fix-up pass (F14); milestone validation contracts (F1) | Good for frontier models; untested at 35B |

## 3. What others do that this harness does not do at all

As far as the internal reviews show:

1. **A verifier that never sees the specification** and tests the running product from the brief alone (Factory,
   Anthropic, Replit's testing subagent: read, 2025-12-15, <https://frontier.replit.com/automated-self-testing/>).
2. **A finding that is an executable failing check**, closed by execution and tracked until it passes.
3. **One optimised outcome number with a standing A/B method** (Cursor's resolution rate and keep rate). We record
   the fix rate; nothing is tuned against it.
4. **Strengthening the acceptance contract after code exists.** Ours is locked first and never improved.
5. **Property-based tests generated from requirement sentences** (Kiro).
6. **Several candidates in parallel, chosen by tests**, in place of sequential repair. We have idle-slot capacity
   and a locked suite to choose with.
7. **A capability benchmark that starts low**, and use of public specification-to-project benchmarks.
8. **Removal by ablation as routine**: a component stays only if switching it off costs a measured number.
9. **Rules enforced as lint-style checks whose error text tells the agent the fix**, with a short map file in place
   of long rule lists.
10. **Fresh-context restart as a repair strategy** after a small fixed number of failed attempts.
11. **A small trained critic** that scores a run from its trace and stops or ranks attempts (OpenHands). It needs
    real outcome data, and our 1,100+ scored runs are that data.

## 4. What the evidence says not to do

- **Do not add another prompt rule for each loss.** Compliance falls with rule count, context files raise cost
  without raising success, and the leading teams are removing prompt text (F11, F12).
- **Do not rely on a second model as the independent check.** Models share errors; change what the checker sees
  (F2).
- **Do not run a mutation loop without tying each new test to the brief.** It hardens whatever the code does,
  including a misreading (F4).
- **Do not keep repairing.** Returns fall quickly after two or three attempts; restart clean or sample in parallel
  (F7).
- **Do not ask for more unit tests.** Quantity does not change outcomes; unrun tests are pure cost (F8).
- **Do not judge a change on a saturated benchmark or on a handful of runs.** Differences under 3-5 points are
  noise; "two runs per family" detects nothing (F9, F10).
- **Do not assume all switches on is best.** In the one full on/off study the all-on agent lost to a subset (F10).
- **Do not add parallel writers or more roles for medium briefs.** Coordination loses on sequential work; keep one
  writer and add intelligence around it (F14). Subagents cost up to three times as much for no gain in one
  measured harness (F11).
- **Do not run an automated harness optimiser on ten saturated briefs.** It will over-fit; it needs the held-out
  capability set first (LangChain's own warning, F10).
- **Do not treat mini-agent results as proof that our stages are unnecessary.** Those results are frontier models
  fixing issues, not a 35B model building from nothing; the evidence for weaker models is mixed (F11).
- **Do not train or tune a critic on benchmark outcomes alone**; it scored worse than random (F7).

## 5. Limits

- Sources after mid-2026 were read through a summarising fetch tool, mostly at abstract level; figures marked
  "search" were not opened. Check a number at its link before quoting it outside this report.
- Not found: a measured study of brief-to-specification faithfulness; closure rates of review findings in
  autonomous pipelines; continuous versus end-only test running; a per-rule ablation of a long rule list on a small
  model; thinking on versus off for this model in agent loops; slot throughput on local servers; a greenfield
  benchmark reporting models of about 30B. Each is something our own runs could answer.
- Not covered from primary sources: Bolt, v0, Goose, OpenCode, Qwen Code, Augment and Copilot's coding agent
  (vendor or third-party pages only).
