# Is our approach getting us to launch? Review, research and the fastest safe path (2026-12-16)

Written for the owner. Reviewer: Fable 5.2, read-only (nothing in `src/`, `tests/`, `docs/`, the runs, the model
servers or the settings was touched; no hosted-model money spent). Subject, as the owner corrected it: **the method we
use to make the product launch ready**, not the product. Product facts appear only as evidence about the method.
Numbers were computed for this review from `data/bench/run-*.json` (955 records; 104 carry `started_at` and
`harness_sha`, 12-12 to 12-16), the batch log, the fix log and `src/app/completion_verdict.py`. What I verified and
what I infer is marked; computations and sources are in the appendices. Times are JST.

## Executive summary

**Verdict.** The direction is right and the last four days are real progress, but the method is still not the one
the owner approved on 12-13, and it cannot by itself tell us when to launch. We are closer to launch than the loop's
own records make it look: the remaining obstacle is mostly our release gate and our stop rule, not the builds.

**The five findings that matter**

1. **The improvement is real in direction and unproven in size.** Delivered runs went from 18 of 25 (batch 1) to 13
   of 14 (batch 9). The 95% intervals are 52-86% and 69-99%; the difference is not statistically significant
   (Fisher p = 0.22). Failed runs are mostly not in the scored data: counting them, batch 9 is 13 of 15 starts.
2. **The release gate is the main thing between us and "launch ready", and the evidence-backed fix for it was built
   and never merged.** Of the 22 runs held `not_deliverable` since 12-13, 20 lost nothing. 20 of the 22 holds came
   from three checks that read documents (contract text 14, README start line 3, final brief wording 3). LF.2203,
   which demotes the first two to known defects, was built on 12-13 after the owner's "evidence first" answer and its
   replay supported it. It is still on a branch. Twelve narrower pattern fixes were written instead.
3. **The gate does not do the job a gate exists for.** Of the 13 runs since 12-13 that lost a hidden or quality test
   (as stored), the gate held 2. It stops right products and passes wrong ones.
4. **The "frozen weekly batch" lasted one batch.** Since 12-13: 11 harness versions in 4.5 days; batches 4 to 8 had
   3, 2, 2, 11 and 3 runs. Most fixes again answer one run, through the "or stops a run" exception. A re-run of the
   same family after its own fix is a regression check, not a measurement.
5. **There is no stop rule.** "Launch ready" is defined as a clean count that a long tail of one-off gate causes
   will always break. Comparable teams ship to a small invited group at this point and let real use become the
   instrument.

**Recommended path.** Stop gate point fixes today. Merge the demotion (LF.2203 and the final brief check), make an
unknown gap a note rather than a block, and count failed runs. Then one qualification batch of 40 runs on one
frozen version (supported Python and JavaScript small briefs, a third of them briefs never run before), judged by
the written pass rule in section 3.1. One fix bundle and one repeat are allowed, no more.

**Date.** Qualification batch 12-18 to 12-19; go/no-go 12-20; first two or three invited users Tuesday 12-22;
widen to 5-10 on 12-29 if the beta numbers hold. The medium run goes ahead as an exploration beside this, not as a
launch condition.

---

## 1. Review of the approach

### 1.1 The measurement: honest in intent, too thin and too bent to carry a launch decision alone

**What is sound (verified).** Black-box hidden tests per brief, never shown to the build; a second "quality" set of
edges; `verdict_honesty` comparing what the release said with what the tests found; every record now stamped with
`started_at`, `harness_sha` and `model`; first-contact briefs added on 12-13 (signups-api, dupes-cli, openhours-lib,
countdown-page). These are the right instruments and several were added in the last week.

**Where it misleads.**

| Issue | Evidence (verified unless marked) | What it does to decisions |
|---|---|---|
| Small samples read as results | Batch 9: n=14. "93% delivered" has a 95% interval of 69-99%; "72%" (batch 1, 18 of 25) has 52-86%. Fisher p = 0.22. False holds 1 of 14 against 6 of 25: p = 0.39. Pooled batches 4-9 against 1-3 (4 of 35 against 15 of 67): p = 0.28. | The trend is probably real (it is in the direction every targeted fix predicts) but its size is unknown. "13 of 14" cannot be told apart from 80%. |
| Failed runs leave the data | `data/bench` holds only scored runs. In batches 6-9 four starts failed (acceptance author gave prose; product manager gave prose; planned-files loop; Java build). | The delivered rate is over a filtered denominator. By starts, batch 9 is 13 of 15 (87%), batches 4-9 pooled 31 of 39 (79%, interval 64-89%). |
| "The fix held" from one or two runs | `2026-12-16-batches4-7-fix-and-confirm.md` lists seven fixes, each with one or two runs as "evidence it held". The batch log itself says of LF.2257: "neither confirmed nor refuted by a single run, since textkit-lib 4 also held it before the fix". | A cause that fired in 1 of 5 runs of a family will be absent from the next run about 80% of the time with no fix at all. One clean re-run confirms almost nothing. |
| Confirmation runs chosen by the fix | Batches 4-8 started with "the families that were falsely held". | Those runs are regression checks. Pooled into the delivered rate they flatter it, because the one cause known to fire there has just been removed. |
| Ceiling | 14 of 14 full hidden marks in batch 9; 94 of 104 since 12-13. 8-10 hidden tests per brief. | Hidden marks can no longer show improvement, only regression. Every recent real loss was found by a quality edge or by reading, not by the hidden tests. |
| Rigs are audited in one direction | At least seven rig-miss events since 12-13, all found from a low score and corrected upward (expenses-api 6, openhours-lib 1 and 3, countdown-page 1 and 2, pantry-api 8, signups-api 4). A low score triggers a rig inspection; a full score never does. | The instrument drifts toward passing. Nobody has checked whether a rig is too loose (the mirror fault; OpenAI's audit of SWE-bench Pro found humans flag low-coverage tests more than twice as often as an automated pass, see 2.2). The stored records are also a mix of original and rescored values. |
| Development set as evidence | Every family receives fixes within a day of its first run; the four 12-13 briefs each have fixes citing them (LF.2213, 2216, 2240, 2251-2256, 2260). | There is no longer any held-out brief. The first-contact result of a brief is the only held-out number we ever get from it, and it is not reported apart. |
| Coverage against the launch definition | Launch scope (owner 11-18, 12-02): small briefs, Python and JavaScript. All briefs are at most 397 words and spell out their interface. Change requests: 2 runs in batch 1. Medium: no scored rig (`tests/brief_medium.md` is audited by hand). | For the scope as defined, coverage is adequate. For anything beyond it there is no instrument, so there can be no readiness claim, only a stated limit. |

**Run-to-run variance is not measured.** Families get one or two runs a version. The quantity a user feels is
"does the same brief work every time", which is pass^k, not pass@1 (2.1). hours-cli scored 9/9, then 6/9, then 9/9
three times; dupes-cli was held, delivered, held, held, delivered, delivered. We have never reported per-brief
consistency.

### 1.2 The release gate as a decision method: accreting, and the wrong shape

**Count (verified in `src/app/completion_verdict.py`).** The verdict is computed by matching the free text of each
gap. 53 regular-expression alternatives list the gaps that are notes; one pattern marks cuts; three mark known
defects; four mark unit shortfalls. **Every other text blocks, "a new one included".** So the gate is default-deny
over prose: any new check, or any rewording of an old one, blocks releases until a pattern is added.

**What actually blocked (verified: today's rules replayed on each stored run's gaps).** 22 runs were
`not_deliverable` between 12-12 and 12-16:

| Blocking check | Kind | Runs | Of them lost a test |
|---|---|---|---|
| Interface contract "not kept" (a command's printed text or exit compared with a line of the specification) | reads a document, then runs a command | 14 | 1 (an unrelated edge) |
| Stranger replay: README start line | reads a document, then runs a command | 3 | 0 (one a real small handover fault: a file mode) |
| Final brief check: "a requirement this run never built" | reads documents, matches words | 3 | 0 |
| Edge probe | sends the product requests | 1 | 0 |
| Milestone review finding marked blocking | a model's judgement, backed by a failing behaviour | 1 | 1 |

- **Precision:** 2 of 22 holds were on a run that lost anything (9%); the base rate of loss is 13 of 104 (12.5%).
  The gate is no better than chance at naming a bad product.
- **Recall:** of 13 runs that lost a hidden or quality test, 2 were held (15%). (Some of the 13 are rig misses still
  stored unrescored; the direction does not change.)
- **20 of 22 holds come from the three document-reading checks.** The two that came from behaviour split one false,
  one true.

**What that implies.** The checks that fail are the ones where a 35B model writes a line of prose and a parser of
ours decides what the prose promised. Each fix teaches the parser one more shape (LF.2206, 2207, 2213-2216, 2250,
2252, 2254, 2256, 2260, 2262: twelve in four days). The space of shapes is unbounded, so this converges only
asymptotically. The 12-16 review says so itself: "expect a long tail of one-off causes rather than one large one."
That sentence is the diagnosis of a design fault, written as a forecast.

**The decision that was not carried out.** On 12-13 the owner answered: rebuild as default-allow with four
blockers, evidence first. The evidence was gathered the same day (`reports/audits/2026-12-13-gate-replay-evidence.md`):
demote the contract check and the README replay; keep the crash-class probes. LF.2203 was built to do exactly that
(replay on 766 stored runs: blocked 171 to 76, false alarms 120 to 44). It sits on branch
`worktree-agent-a0645a071ccf5e19f`, unmerged; the fix log has no LF.2203 row. In its place LF.2214 was approved as
a "structural rule" inside the contract probe. It is a better pattern, not a different structure, and nine more
false holds followed it. Had LF.2203 shipped on 12-13, 17 of the 22 holds would have been deliveries with a
named known defect (inferred from the replay; not re-run by me).

**The notes wall is the same fault on the other side.** Since 5bc040c6 the median run carries 11.5 completion gaps
(6 to 23); a plain `delivered` run carries a median of 13. In 50 runs, 121 gaps are "Design review left open: the
specification says opposite things", a check the loop's own replay found false 31 of 31 and 8 of 8 times earlier.
A delivery note that is mostly known-false statements cannot be "honest in the delivery notes", whatever the verdict
word is.

**Is the architecture converging?** The build side: yes, on small briefs (full hidden marks at ceiling, time flat to
falling). The judgement side: no. `src/app` is 249,600 lines (unchanged from 12-12, which is good), `acceptance/` has
72 modules, and 17 of the 29 fix rows LF.2204-2262 (59%) repair the gate's judgement of a right product, up from
about 40% in the 12-12 review. The loop is spending a growing share of its fixes on its own referee.

### 1.3 How failures are found and prioritised: by recency, not by cost

Classes since 12-13, ranked by cost to the launch number (104 scored runs plus 5 failed starts; verified from the
batch log and the replay above):

| # | Class | Runs | Severity | Where the method stands |
|---|---|---|---|---|
| 1 | Gate holds a right product (document-reading checks) | 20 | a delivery lost, a user told "not deliverable" | Fixed one wording at a time. Structural fix built, unmerged. |
| 2 | Silent loss: the specification invents something the brief did not say, the suite copies it, the product follows | 6-8 (textkit 2 and 5, hours-cli 8, openhours 1-2, pantry 9, notes-api 6 is a different cause) | a wrong product delivered | Two prompt-level defences (LF.2253, LF.2257), each for one kind of invention. "A third kind is likely" (the loop's words). No measurement of the class as a whole. |
| 3 | Run fails from harness machinery (planned-files loop, shadowed test class, prose instead of a structured reply) | 5 | a run lost, 20 s to 2.5 h | Two fixed after one run; the prose class filed after two. |
| 4 | Rig scores a right product low | 7 | a false audit and fix cycle each | Widened after each; no symmetric audit. |
| 5 | Model writes a wrong build file outside the pack (Java) | 1 | run lost, outside launch scope | Rightly filed, not built. |

Class 1 is roughly three times the size of every other class and has been since November. The rule adopted on
12-12 ("fixed when seen in two runs of two families, or stops a run") was meant to force this ranking. In practice
"stops a run" is read as "stopped a delivery", which is true of every false hold, so the exception swallowed the
rule: LF.2250, 2251, 2252, 2254, 2255, 2256, 2258-2260 and 2262 each answer one run.

What is missing is a **standing failure taxonomy with counts**: under ten classes, every run's outcome coded into
one, the table regenerated per batch. The loop has excellent per-run forensics (each fix row is a small root-cause
analysis) and no ranked view across runs, so it works the newest item.

Class 2 deserves a method note. It is the only class that delivers a wrong product, it is produced upstream
(specification), and the defences are model-judged checks at the design review. That is the same shape as the
gate problem (a model's prose judged by another reading). Its true rate can only be seen with tests "next to the
brief" that the build never sees, which is what the quality rigs are; they are the instrument to grow, not the
design-review rules.

### 1.4 What the method does not look at (kept short: evidence about the instrument, not the product)

- **Operator interventions.** The batch log shows audits reading stage order, restarts, rescoring, and a failed run
  missed for 25 minutes. Runs are attended every 15 minutes by an agent. No count of interventions per run exists,
  so "unattended" is unmeasured. (The 12-02 launch plan asked for this count; it was not built.)
- **Failure experience.** A run that fails or is held is scored for the product, not for what the person is told.
  Nothing in the scorecard says whether a failed run ended inside its time budget with a reason a person can act on.
- **Time as a distribution.** Median minutes are reported; p90 and the worst case (2 h 15 min to a failure) are not
  part of any pass rule.
- **Briefs written by someone else.** Every brief was written by the loop. The 12-10 review asked for "two fresh
  prose briefs"; the 12-13 four are that, and they immediately produced new causes (a "website" read as full-stack;
  a negative requirement read as a missing feature). That is the instrument working; it should be the standing
  third of every batch, not a one-off.

### 1.5 Process risks

| Risk | Evidence | Consequence |
|---|---|---|
| The approved cadence does not hold | 12-10 freeze broken after nine runs; 12-13 "frozen weekly batch" became nine batches in three days, five of them of 2-11 runs. 177 commits in four days, 40 touching `docs/STATE.md`. | No version ever gets a sample that can carry a claim. The owner's decisions are being overridden by the loop's reflex, in good faith, through the ten-minute rule and the "stops a run" clause. |
| A reviewer's structural advice becomes point fixes | 12-10 said stop point-fixing four subsystems; 12-12 measured 11 such fixes in two days; 12-13 the owner chose the redesign; 12-16 there are twelve more. | Third review in a row with the same top finding. Reviews are not the bottleneck; execution of the one structural change is. |
| The state file is not the state | `docs/STATE.md` "Live now" still names `rc-rc9` of 12-05; "The last three runs" is from 11-20 to 11-25; the launch date line says "12-15 not reachable, owner to decide". | The one mandatory read misleads a new session about where the launch stands. |
| One local model, changed mid-stream | Model changed on 12-06 (Qwen 3.6 to qwen4) and again on 12-14 (IQ4_XS to IQ3_XXS quantisation, in the middle of batch 1 to 2). | Before-and-after comparisons across those dates are confounded. Every number in this review after 12-14 is on one build, which is clean; the comparison with batch 1 is not. |
| No stop rule | "Launch ready" has been a clean count (24 of 24, then held-out 7 of 8, then zero false holds) that moves when it is nearly met. | The loop can run indefinitely at 85-95%. Section 3.1 replaces the count with a threshold and a limit on repeats. |
| Launch blockers that are not engineering | Operator login in tracked `docs/HANDOVER.md`, no licence, no notification target: open since 12-02, all owner actions. | These, not the delivered rate, are what would actually stop an invited user on 12-22. |

---

## 2. Research: how others reach launch readiness for systems like this

Each source: what it taught, and how we compare. Fetched 2026-12-16 unless noted.

### 2.1 Evaluation design

- **Anthropic, "Demystifying evals for AI agents" (2026-01-09)** <https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents>.
  Capability evals "should start at a low pass rate"; regression evals "should have a nearly 100% pass rate"; "an
  eval at 100% tracks regressions but provides no signal for improvement"; saturated capability tasks graduate into
  the regression suite. Use pass^k "for agents where consistency is essential" (75% per trial is about 42% for three
  in a row). "One-sided evals create one-sided optimization." A 0% pass rate is "most often a signal of a broken
  task." Automated evals are complemented after launch by production monitoring, user feedback and transcript
  review. *Us:* our small families are a regression suite and should be run as one (few, fixed, cheap). We have no
  capability suite inside the launch scope, we do not report pass^k, and our rig audits are one-sided.
- **Miller, "Adding Error Bars to Evals" (arXiv 2411.00640)** <https://arxiv.org/abs/2411.00640>. Report a standard
  error with every score; cluster by related items; compare two versions on the same items as paired differences;
  do a power calculation before running. *Us:* no interval on any reported rate; runs of one family are a cluster
  (seven wordstats runs are not seven independent trials); comparisons are unpaired across changing family mixes.
- **Kapoor, Narayanan et al., "AI Agents That Matter" (arXiv 2407.01502, TMLR 2025)** <https://arxiv.org/abs/2407.01502>.
  Many agent benchmarks have inadequate or no holdout sets, which produces agents that "take shortcuts and overfit";
  evaluations should control for cost. *Us:* exactly our position: 2,260 fixes derived from the briefs they are
  scored on. (I read the abstract and summary only; the four "levels of generality" I did not verify.)
- **OpenAI, "Why we no longer evaluate SWE-bench Verified" (2026-02-23)** <https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/>
  and **"Separating signal from noise in coding evaluations" (2026-07-08)** <https://openai.com/index/separating-signal-from-noise-coding-evaluations>.
  A saturated, contaminated benchmark was dropped; its replacement was then audited and about 30% of tasks found
  broken (too-strict tests, underspecified prompts, low-coverage tests, misleading prompts), by an automated pass
  plus five engineers. Humans flagged low coverage on 9.4% of tasks, the automated pass 4.1%. *Us:* even the
  best-funded benchmarks need a two-directional audit of their tasks; ours has had only the "too strict" half.
- **Vibe Code Bench (arXiv 2603.04601, March 2026)** <https://arxiv.org/html/2603.04601v1>. The closest public
  benchmark to our task: 100 app specifications, 50 public and 50 held-out, scored by a browser agent over 964
  workflows; the best model delivers 61.8% of workflows; self-testing in a browser correlates with success
  (r = 0.72) and edit volume does not (r = 0.09); the automatic evaluator agrees with humans 86% of the time against
  89-94% between humans. *Us:* a held-out half is standard; outcome graded by using the product; frontier systems
  score about 60% on prompt-to-app, so a 90% bar on small services is already a strong claim and 100% is not a
  sensible launch bar. (Other 2026 application-level benchmarks named in the search, not read: RAL-Bench arXiv
  2602.03462, AppForge at ICLR 2026, E2EDevBench arXiv 2511.04064, WebCoderBench arXiv 2601.02430.)
- **tau-bench (arXiv 2406.12045)** <https://arxiv.org/abs/2406.12045>. Introduced pass^k; a model at 61% single-trial
  fell to about 25% for eight in a row. *Us:* consistency per brief is the number an invited user experiences.

### 2.2 Gates and verification

- **"Are LLMs Reliable Code Reviewers? Systematic Overcorrection in Requirement Conformance Judgement" (arXiv 2603.00539, 2026)**
  <https://arxiv.org/html/2603.00539v1>. Models judging code against a natural-language requirement reject correct
  code often (GPT-4o 26-36% with a direct prompt; a small Llama 75%), and asking for explanations and fixes raises
  false rejection to 73-88%. The mitigation that works is to **execute**: run the reviewer's proposed fix against
  tests and overturn the rejection when behaviour does not differ (false rejection 55% to 16%). *Us:* this is our
  gate's failure, measured by others: small models over-reject, more elaborate review prompts make it worse, and
  only behavioural evidence should be allowed to block. It supports "a blocker must be a run", not "more patterns".
- **Stroebl, Kapoor, Narayanan, "Inference Scaling fLaws" (arXiv 2411.17501)** <https://arxiv.org/abs/2411.17501>.
  With an imperfect verifier, more attempts stop helping and can hurt; weaker models have worse verifiers. *Us:*
  remediation rounds driven by a noisy gate are subject to the same limit. (Read from the search summary only.)
- **Replit, "Enabling Agent 3 to self-test at scale"** <https://replit.com/blog/automated-self-testing> (vendor
  source; figures unverified). Their reliability step was moving verification to executing the app like a user,
  to catch features that look built and are not. *Us:* same direction as above: behaviour, not documents.
- **Shankar et al., "Who Validates the Validators?" (UIST 2024, arXiv 2404.12272)** <https://arxiv.org/abs/2404.12272>.
  Criteria drift: evaluation criteria cannot be fully fixed before looking at outputs; evaluators must themselves be
  validated against human grades. *Us:* our gate rules were each calibrated once (11-18) and then edited many times
  without re-validation; the gate replay corpus is the right tool and should gate every gate change.

### 2.3 Finding failures

- **Husain and Shankar, error analysis** <https://hamel.dev/blog/posts/evals-faq/why-is-error-analysis-so-important-in-llm-evals-and-how-is-it-performed.html>.
  Read traces, write open notes, group them into a taxonomy of under ten failure modes, count, and work the largest;
  stop when new traces stop adding categories. *Us:* we do the notes superbly and skip the grouping and counting,
  which is why class 1 in section 1.3 has been the largest for six weeks and still gets fixed by instance.

### 2.4 Release criteria, staged rollout, and when to stop

- **Google SRE, "Reliable Product Launches at Scale"** <https://sre.google/sre-book/reliable-product-launches/>.
  Launches are staged: canaries, invitation systems and rate-limited sign-ups, each change revertible; the launch
  process should be "lightweight, robust, thorough, scalable, adaptable". *Us:* an invitation-only beta of 5-10
  people on one machine **is** the canary. Treating it as the thing to be perfect for inverts its purpose.
- **Google SRE Workbook, error budget policy** <https://sre.google/workbook/error-budget-policy/> (and the CRE posts
  on <https://cloud.google.com/blog/products/gcp/an-example-escalation-policy-cre-life-lessons>). Pick a target below
  100%; while inside the budget, ship; when the budget is spent, stop features and fix. *Us:* we have the reverse
  rule (stop shipping until the count is clean). A budget turns "is it ready" into arithmetic and gives the stop
  rule we lack.
- **GitHub Copilot coding agent** <https://github.blog/changelog/2025-05-19-github-copilot-coding-agent-in-public-preview/>,
  <https://github.blog/changelog/2025-09-25-copilot-coding-agent-is-now-generally-available/>. Preview to a narrow,
  opt-in tier in May 2025, widened in June, general availability in September: four months of staged exposure with
  feedback, for a product from a large vendor. *Us:* nobody in this field reaches general readiness on benchmarks
  alone; the preview is where the last causes are found. (I found no primary source for Devin's or Claude Code's
  preview timelines and make no claim about them.)

### 2.5 What "launch ready" means for comparable systems, in one paragraph

A threshold below 100% on a fixed regression set, stated before the run; evidence from tasks the system was not
tuned on; consistency over repeated trials, not a best run; a gate that blocks on executed behaviour; a narrow,
invited first audience with a way to stop and roll back; and monitoring of real use as the continuing instrument.
Our approach has the first-class pieces for four of these (hidden rigs, frozen SHAs, an invited beta, a gate
replay corpus) and is missing the threshold, the consistency number and the behavioural gate.

---

## 3. The fastest safe path to launch ready

### 3.1 A falsifiable definition (private beta, small briefs, Python and JavaScript)

Measured on **one frozen harness version and one model build**, over a **qualification batch of 40 started runs**:
20 briefs, each run twice; at least 7 of the 20 briefs never run on any harness version before (first contact);
only stacks in the supported matrix. Every started run counts, including failed ones.

| # | Criterion | Pass | Why this number |
|---|---|---|---|
| Q1 | Delivered (any `delivered*` verdict) | at least 34 of 40 starts (85%) | Batches 4-9 are at 79% by starts with the gate as it is; with the demotion the replay predicts about 90%. 85% is reachable and still excludes a harness that fails one run in four. |
| Q2 | Right when delivered: every hidden test passes | at least 90% of delivered runs; no delivered run under half marks | Current level is 94 of 104. Below 90% the build itself has regressed. |
| Q3 | Wrong product called delivered with no note naming the loss (hidden or quality) | at most 4 of 40 (10%) | Current rate is about 8-10%. This is the honesty budget: it says a beta user should still check edges, and the welcome note must say so. |
| Q4 | Right product held (`not_deliverable`, nothing lost) | at most 2 of 40 (5%) | The class the gate change removes. If it is above 5% after the change, the change did not work. |
| Q5 | Consistency: both runs of a brief delivered with full hidden marks | at least 15 of 20 briefs (75%) | pass^2. At 87% per run independent trials give 76%. |
| Q6 | First-contact briefs alone (14 runs) | at least 11 delivered, at least 11 at full hidden marks | The only held-out evidence. Reported apart, never pooled silently. |
| Q7 | Failure behaviour | every failed or held run ends inside its time budget with a reason and the workspace kept; operator interventions (any restart, resume, manual fix or rescoring needed to finish) at most 2 in 40 | A beta user has no audit agent. |
| Q8 | Time | 90th percentile of active minutes at or under 150 | The time budget to state to users. |
| Q9 | Delivery notes | in a hand sample of 10 delivered runs, at most 5 notes shown each and no shown note that is false | Checked by reading, once. |

**What 40 runs can and cannot say.** At 36 of 40 the 95% interval is 77-96%. The batch can tell 90% from 70%; it
cannot tell 93% from 87%, and no affordable batch can. That is why the rule has a threshold and a repeat limit
instead of a clean count.

**The stop rule.** If the batch passes: launch. If it fails: one fix bundle (at most five items, each naming the
criterion it moves), one repeat batch on new first-contact briefs. If the repeat fails on Q1, Q4 or Q9: launch
anyway to two design partners with the failing kind of brief stated as unsupported, because those criteria are
about convenience and the beta will measure them better. If it fails on Q2 or Q3 (wrong products), do not launch;
that needs the owner.

**Early stop.** If 7 of the first 20 starts are not delivered, stop the batch (Q1 is already lost) and go to the
bundle.

### 3.2 What to stop

| Stop | Evidence | Replaced by |
|---|---|---|
| Point fixes in the contract probe, README replay, final brief check and contradiction check | 20 of 22 holds; twelve fixes in four days; third review saying so | C1-C3 below, once |
| Reading "stopped a delivery" as "stops a run" | 10 single-run fixes since 12-15 | "Stops a run" means the run ended `failed`. A held or silently wrong run is filed and counted in the taxonomy. |
| Micro-batches and confirm-the-fix runs counted as measurement | batches 4-8 | Regression checks are labelled as such and kept out of the rates. |
| Reporting a rate without n and an interval; "evidence it held" tables from one run | 1.1 | The scorecard prints Wilson intervals and by-starts rates. |
| Sweeping every family every batch | 26 families since 12-13; small families are at ceiling | A fixed regression set of 8 briefs, once per version. The six non-Python/JavaScript notes families run once a fortnight as a smoke test; they are outside launch scope. |
| New design-review rules for each kind of specification invention | LF.2253, 2257, "a third kind is likely" | Measure the class with quality rigs first (C6); decide on a general defence from the count. |
| Treating the medium brief, Java, held-out languages and high briefs as launch conditions | owner scope of 12-02 | An intake message for anything outside scope; exploration runs beside the path, never on it. |
| Building every finding of this review | 12-12 rule: at most five accepted items | Section 4 has eight candidates; C1-C5 are the five I would accept. |

### 3.3 Minimal work, in order

| # | Work | Effort | Buys |
|---|---|---|---|
| 1 | Merge LF.2203 (contract and README-replay gaps become known defects); demote the final brief wording check the same way; contradiction escalations out of the shown notes | 0.5 day (built; rebase, replay on the corpus, both suites) | Q4 from about 15% to under 5% (replay: 17 of 22 holds removed, 3 more with the brief check). The largest single step to the launch number. |
| 2 | Unknown gap is a note; blocking needs a run (C1) | 1 day | Ends the mechanism that turns every new check into a new false-hold cause. |
| 3 | Failed starts recorded in `data/bench` and the scorecard; intervals; pass^2; a failure-class column (C2, C4) | 1 day, offline | The numbers in 3.1 become one command. |
| 4 | Ten new first-contact briefs with rigs, written in the plain style of the 12-13 four; each rig checked in both directions against a reference and a deliberately broken product (C5) | 1.5 days, offline, parallel with 1-3 | Q6, and an honest rig. |
| 5 | Notes cap: at most five shown, the rest in a file (C3) | 0.5 day | Q9. |
| 6 | Qualification batch | about 1.5 days of machine time (40 runs, two at once, about 65 minutes each) | The decision. |
| 7 | Owner actions: rotate the operator login and take it out of tracked docs; choose a licence; name where gate notifications go; pick the invited users | owner, about an hour | Without these there is no beta whatever the batch says. |
| 8 | Beta instrument: per run, a one-line outcome record and a two-question form (did it run for you; was anything wrong that the notes did not say) | 0.5 day | Turns the beta into the measurement that replaces benchmark tuning. |

Not on the path: any change to roles, switches, packs, medium-brief machinery, lookups or the UI. Nothing in 1-5
needs a model run; all of it can be replayed on the stored runs before the batch.

### 3.4 Measurement plan

1. **12-17, no model:** replay the gate change on the stored corpus (`loop.sh gate-replay`); the expected result is
   written down first (holds since 12-13 fall from 22 to about 3; runs that lost something and now read plain
   `delivered` do not rise). If the replay disagrees, stop and look before any deploy.
2. **12-17 evening, one deploy** at a moment with no run live. Then 4 regression runs (tasks-api, notes-api-js,
   web-todo, textkit-lib) only to show nothing broke. They are not counted.
3. **12-18 to 12-19, qualification batch:** 40 starts as in 3.1, order randomised with the two runs of a brief
   never adjacent, first-contact briefs spread through. No deploys, no rig edits during the batch; a suspected rig
   miss is recorded as "disputed", the run is scored both ways, and the pass rule is evaluated on the stricter one.
   Audits observe and count interventions.
4. **12-20:** the scorecard prints Q1-Q9. One page to the owner: pass or fail per row, with intervals.
5. **The medium run** (owner approved): one run of `tests/brief_medium.md` on the same frozen version, started
   after the batch so it does not take a slot from it. Its questions are written before it starts: does the first
   sprint end green without deferral; how many locked tests pass at 6 hours; does it end inside its budget with a
   partial delivery. It decides the post-launch medium plan, nothing about the launch.
6. **During the beta:** the weekly scorecard gains a beta table (runs started by users, delivered, user said it ran,
   user reported an unlisted fault, minutes). Budget: the same thresholds as Q1-Q4. Inside budget, widen the invite
   list; outside it, stop inviting and fix. Every user run with a fault becomes a brief in the regression set.
7. **Hosted check: not recommended now.** The owner said "not now" on 12-13 and the structural change is cheaper
   and addresses the same class. If Q3 fails twice, the one experiment worth costing is the design-review and
   suite-review stages on a stronger model for 16 runs (the 12-02 plan priced judgement stages at about $0.10 a run
   on Haiku 5.5, so under $5 inside the $30 already approved). That is an owner decision; I would ask only then.

### 3.5 Risk register and the decisions I need from the owner

| # | Risk | Likelihood / impact | Question for the owner | My recommendation |
|---|---|---|---|---|
| R1 | Demoting the document checks lets a real handover fault through (one of the 22 holds was a real file-mode fault) | certain at a low rate / low | Accept that such a fault ships as a named known defect instead of a hold? | Yes. It is named to the reader; today's gate held 20 right products to catch it. |
| R2 | The loop goes back to per-run fixes mid-batch | high / high | May the rule be absolute for the qualification batch: no deploy for anything but a harness crash that stops every run, and no use of the ten-minute rule to break it? | Yes. It is two days. |
| R3 | Silent wrong products (Q3) stay near 10% | medium / medium | Is a beta with "check the edges; here is what was not proven" in the welcome note acceptable at up to 10%? | Yes for invited users; it is the honest state and the beta will show which edges matter. |
| R4 | The batch fails twice | low to medium / high | Launch to two design partners anyway if the failures are holds, time or notes (not wrong products)? | Yes, as in 3.1. |
| R5 | Scope: other languages, medium briefs, change requests arrive from a user | high / medium | Confirm launch scope stays as decided 12-02, with an intake message for the rest? | Yes. "Experimental, may not deliver" for other stacks; red briefs need confirmation (already built). |
| R6 | Model build changes again before or during the batch | medium / high | Will the served model stay as it is from 12-17 to 12-20? | Please hold it; a change restarts the batch. |
| R7 | Owner actions not done by 12-21 (login rotation, licence, notification target, user list) | medium / blocks launch | Can these be done by 12-20? | They take about an hour and are the real critical path. |
| R8 | The qualification briefs become a development set after the batch | certain / medium | Agree that after each batch a third of the first-contact briefs are replaced and no fix may cite a brief still in the first-contact pool? | Yes. |
| R9 | Launch date | - | Tuesday 12-22 for two or three users, 12-29 for the rest? | Yes; the alternative of waiting for a clean count has no end date. |

### 3.6 Schedule (two weeks from 12-17)

| Date | Work | Checkpoint |
|---|---|---|
| Thu 12-17 | Stop gate point fixes. Merge LF.2203 plus the brief-check demotion and C1; replay on the corpus; both suites; one deploy in the evening. Offline in parallel: failed starts in the scorecard, intervals, pass^2; start the ten new briefs and rigs. | Replay matches the written prediction. Owner answers R1-R9. |
| Fri 12-18 | Four regression runs in the morning. Notes cap (C3) and the scorecard changes merged and deployed before noon; freeze; tag. Qualification batch starts at noon. | Frozen SHA recorded in STATE; batch queue committed before the first run. |
| Sat 12-19 | Batch runs. Audits observe, count interventions, file. Early-stop check at 20 starts. | No deploy, no rig edit. |
| Sun 12-20 | Batch ends; scorecard Q1-Q9; one-page result. Medium run starts on the same version. | **Go / one bundle.** |
| Mon 12-21 | Go: beta instrument (outcome record, form), welcome note stating scope, time budget and "check the edges"; owner actions done. No-go: build the bundle (at most five items). | Owner actions R7 complete. |
| Tue 12-22 | Go: first two or three invited users. No-go: deploy the bundle, repeat batch starts on replaced first-contact briefs. | **First users** (or repeat batch live). |
| Wed 12-23 | Medium run read against its three questions; one page. Beta runs watched. Repeat batch (if any) ends. | Medium plan for January decided from the run, not from opinion. |
| Thu 12-24 | Repeat-batch decision if needed (section 3.1 stop rule). Otherwise the first failure taxonomy over batch plus beta runs. | Latest first-user date under this plan. |
| Fri 12-25 to Mon 12-28 | No deploys. Beta runs and the scorecard only. Offline: symmetric rig audit of the eight regression briefs. | Beta table has its first numbers. |
| Tue 12-29 | Weekly scorecard with the beta table. Inside budget: widen to 5-10 users. Outside: stop inviting; one bundle from the taxonomy's largest class. | **Widen or hold.** |
| Wed 12-30 | Second weekly frozen batch begins the standing rhythm: 8 regression runs, 16 first-contact, 4 change-request or medium exploration. | The rhythm of 12-13, actually kept. |
| Thu 12-31 | Review of this plan against its own numbers: did Q4 fall, did runs per version rise above 30, did gate fix rows fall to zero. | Next deep review not before four batches. |

---

## 4. Candidate improvement-plan items (method changes; none built)

Each is general (no stack, framework or product named in code). C1-C5 are the five I recommend accepting.

**C1. A gap blocks only when a run of the product showed a failure; an unknown gap is a note.**
- Evidence: 53 note patterns and "any other kind blocks" in `completion_verdict.py`; 20 of 22 holds from three
  document-reading checks; precision 9% against a 12.5% base rate.
- Change: gaps become typed records (`check_id`, `class` in {run-failed, run-not-made, document-reading,
  judgement}, `evidence`). Blocking classes are a closed list: the product does not install or start from a clean
  copy; a locked acceptance test fails at release; a crash-class probe gets a server error, an accepted invalid
  write or a lost concurrent write. Everything else is a note or a known defect. The verdict reads the type, never
  the text.
- Fails on old code: a gap with a text the verdict has never seen makes the old verdict `not_deliverable`; the new
  one returns `delivered` with a note. A second test replays the 22 stored holds and expects at most 3.
- Expected effect: false holds under 5%; gate fix rows per week to about zero.

**C2. Every started run is a record; rates are by starts, with intervals.**
- Evidence: four failed starts in batches 6-9 absent from `data/bench`; "13 of 14" is 13 of 15.
- Change: a failed or cancelled run writes a scored record with `outcome: failed`, the stage and the reason; the
  scorecard prints delivered by starts with a Wilson interval, and pass^2 per brief.
- Fails on old code: a fixture of 14 delivered and 1 failed run prints 93% on the old scorecard and must print
  87% (62-96%) on the new.
- Expected effect: no more claims the data cannot carry; the launch rule becomes computable.

**C3. Delivery notes: at most five shown, ranked by class; the rest in a file.**
- Evidence: median 11.5 gaps a run, 13 on plain `delivered`; 121 contradiction escalations in 50 runs from a check
  measured false.
- Change: run-failed first, then cuts and known defects, then run-not-made; document-reading and judgement notes go
  to the file unless a run backs them.
- Fails on old code: a release with 12 gaps shows 12; must show 5 and a count.
- Expected effect: Q9; a reader can find the one note that matters.

**C4. A standing failure taxonomy, regenerated each batch.**
- Evidence: 1.3; the largest class has been the largest for six weeks while single newest cases were fixed.
- Change: under ten classes (gate held a right product; silent wrong product; run failed in harness machinery; run
  failed in the build; rig miss; over time; needed an operator). Each record carries one class, set by the scorer
  where it can be computed and by the audit otherwise. The plan's next bundle is taken from the top of the table.
- Fails on old code: not a behaviour fix; a script test that a fixture batch yields the expected table.
- Expected effect: fixes follow cost. Also the operator-intervention count the 12-02 plan asked for.

**C5. First-contact pool and two-directional rig check.**
- Evidence: every brief is fixed against within a day; seven upward rescorings and no downward audit.
- Change: a pool of briefs marked `first_contact` until their first batch is scored; a guard test refuses a fix-log
  row or test that names a brief in the pool. Each rig ships with a reference product that must score full marks
  under at least two interface shapes, and two deliberately broken products that must lose the test aimed at them.
  No rig edit during a batch; a disputed score is recorded both ways.
- Fails on old code: the guard passes today with a pool brief named in a test; a rig with a test that cannot fail
  passes today's rig checks.
- Expected effect: Q6 means something; the instrument stops drifting upward.

**C6. Measure the specification-invention class before adding a third rule.**
- Evidence: LF.2205, 2220, 2230, 2253, 2257 each answer one kind; 6-8 silent losses of this origin since 12-13.
- Change: for the eight regression briefs, add three to five "next to the brief" quality tests each on behaviours
  the brief states in one sentence (kept exactly, both forms, any spacing). Report the class rate per batch. Only
  then choose one general defence and test it as a two-arm batch.
- Fails on old code: a stored product known to carry such a loss scores full quality marks today and must lose one.
- Expected effect: the one class that delivers wrong products gets a number and a trend.

**C7. A gate change ships only with its replay.**
- Evidence: the gate rules were calibrated once (11-18) and have been edited by dozens of fix rows since (not counted exactly); the replay tool exists
  (`loop.sh gate-replay`) and was used once.
- Change: a commit touching the verdict or a release check carries the replay's before and after table over the
  stored runs (holds, holds that lost nothing, losses passed as delivered); a pre-merge check refuses it otherwise.
- Fails on old code: process guard; test that the check refuses a verdict change with no table.
- Expected effect: gate changes judged on hundreds of products in minutes, not on the next live run.

**C8. STATE says where the launch stands, generated.**
- Evidence: "Live now" names a release candidate of 12-05; "last three runs" are from November; the launch line is
  an unanswered question.
- Change: `loop.sh state` writes the launch block: frozen version, batch progress, Q1-Q9 so far, open owner
  actions. The hand-kept November history leaves the file.
- Fails on old code: copy and tooling; no test under the owner's no-test-for-copy rule beyond the generator's.
- Expected effect: the mandatory read is true.

---

## Appendix A. Sources

| Source | URL | Taught |
|---|---|---|
| Anthropic, Demystifying evals for AI agents (2026-01-09) | https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents | Capability against regression suites; saturation; pass^k; two-sided tasks; broken-task signals; what complements evals after launch |
| Miller, Adding Error Bars to Evals (2024) | https://arxiv.org/abs/2411.00640 | Standard errors, clustering, paired comparison, power |
| Kapoor et al., AI Agents That Matter (2024; TMLR 2025) | https://arxiv.org/abs/2407.01502 | Holdouts and overfitting in agent benchmarks (abstract and summary read only) |
| OpenAI, Why we no longer evaluate SWE-bench Verified (2026-02-23) | https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/ | A saturated, contaminated benchmark is retired (search summary read; page not fetched) |
| OpenAI, Separating signal from noise in coding evaluations (2026-07-08) | https://openai.com/index/separating-signal-from-noise-coding-evaluations | About 30% of a benchmark's tasks broken; four kinds; two-directional audit with people |
| Vibe Code Bench (2026-03) | https://arxiv.org/html/2603.04601v1 | Prompt-to-app benchmark: held-out half, graded by use, best 61.8%, self-testing predicts success (first 100,000 characters read) |
| tau-bench (2024) | https://arxiv.org/abs/2406.12045 | pass^k; consistency falls fast with k (search summary read) |
| Are LLMs Reliable Code Reviewers? (2026) | https://arxiv.org/html/2603.00539v1 | Model reviewers over-reject correct code; richer prompts worsen it; execution fixes it |
| Stroebl et al., Inference Scaling fLaws (2024, rev. 2026) | https://arxiv.org/abs/2411.17501 | Imperfect verifiers cap the value of retries (search summary read) |
| Shankar et al., Who Validates the Validators? (UIST 2024) | https://arxiv.org/abs/2404.12272 | Criteria drift; validators need validating (search summary read) |
| Husain, error analysis FAQ | https://hamel.dev/blog/posts/evals-faq/why-is-error-analysis-so-important-in-llm-evals-and-how-is-it-performed.html | Open notes, taxonomy under ten classes, count, work the largest (search summary read) |
| Google SRE book, Reliable Product Launches at Scale | https://sre.google/sre-book/reliable-product-launches/ | Staged, invitation-limited launches; lightweight launch process |
| Google SRE workbook, Example Error Budget Policy | https://sre.google/workbook/error-budget-policy/ | A target below 100% and a budget as the ship or fix rule (search summary read) |
| GitHub changelog, Copilot coding agent preview and general availability | https://github.blog/changelog/2025-05-19-github-copilot-coding-agent-in-public-preview/ ; https://github.blog/changelog/2025-09-25-copilot-coding-agent-is-now-generally-available/ | Four months of staged preview before general availability (search summary read) |
| Replit, Agent 3 self-testing | https://replit.com/blog/automated-self-testing | Verification by executing the app (vendor claims, unverified; search summary read) |

Not verified, or not found: Devin and Claude Code preview timelines (no primary source found, no claim made);
arXiv 2611.39209 (a replication the search returned with an unusual identifier; not used); the "four levels of
generality" in AI Agents That Matter; Vibe Code Bench's cost and time figures (the table did not say per app).

Queries run (generic, no project details): Anthropic demystifying evals capability regression saturation;
SWE-bench Verified saturated contamination 2026; Adding Error Bars to Evals; end-to-end app generation benchmark
2026; Husain error analysis open coding; Google SRE launch readiness error budget; AI Agents That Matter holdout;
tau-bench pass^k; Replit Agent 3 self-testing and Devin performance; LLM verifier false rejection of correct code;
Who Validates the Validators; Copilot coding agent preview to general availability.

## Appendix B. Computations (read-only Python over `data/bench/run-*.json`)

- 955 records, 28 families; 104 with `started_at` (12-12 15:52 to 12-16 21:08 JST), 26 families, 11 harness versions;
  models `qwen4-35b-a3b` 27, `Qwen4 35B A3B GSQ-RCO` 77.
- Per version (scored n; delivered any class; held with nothing lost; lost a hidden or quality test, of them held):
  ec5bffca 25; 18 (one more ended failed); 6; 1, 0. 11724955 27; 20; 5; 6, 2. 5bc040c6 15; 11; 4; 2, 0. 064d6e65 3; 2; 1; 2, 0.
  7b9da316 2; 2; 0; 0. 76558c23 2; 1; 1; 0. 3b3028ad 11; 11; 0; 1, 0. 9b1c2b0b 3; 2; 1; 0. 4782c9e4 14; 13; 1; 1, 0.
- Totals: 22 `not_deliverable`, 20 with nothing lost; 13 runs lost something, 2 held. "Lost" is as stored: some
  records were rescored after a rig fix and some were not (openhours-lib 1 and 3, signups-api 4 are stored at 0),
  so the 13 includes rig misses.
- Wilson 95% intervals: 18 of 25 = 52-86%; 13 of 14 = 69-99%; 13 of 15 = 62-96%; 31 of 39 = 64-89%; 36 of 40 = 77-96%.
- Fisher exact, two-sided: delivered 13 of 14 against 18 of 25, p = 0.216; false holds 1 of 14 against 6 of 25, p = 0.386;
  4 of 35 against 15 of 67, p = 0.284; by starts 13 of 15 against 18 of 25, p = 0.445 (batch 1's one failed run is in the stored data).
- Blocking gap per held run: `completion_verdict.split` applied to each run's stored `completion_gaps`
  (contract 14, README replay 3, final brief check 3, edge probe 1, milestone blocking finding 1; one run had both
  a contract line and a concurrent-write probe and is counted under contract).
- Gaps per run since 5bc040c6 (50 runs): median 11.5, range 6-23; plain `delivered` median 13; 121 gaps begin
  "An escalation left this open: Design review left open: The specification...".
- `completion_verdict._NOTES`: 53 alternatives. `src/app` Python lines 249,639; `acceptance/` 72 entries; 2,110
  test files; 177 commits since 12-13, 37 touching `src/app`, 40 touching `docs/STATE.md`.
- Fix rows LF.2204-2262 (29 rows), read and classed by hand: gate judged a right product wrong 17 (2206-2216 less
  2209, 2250-2252, 2254, 2256, 2260, 2262, with 2212 the contradiction notes); specification invention 5 (2205,
  2220, 2230, 2253, 2257); harness machinery failed or damaged a run 6 (2204, 2240, 2241, 2255, 2258, 2259);
  documentation 1 (2261); 2209 a real handover fault. Hand classes are indicative.
- LF.2203: commit 4c3db75a exists only on `worktree-agent-a0645a071ccf5e19f`; no LF.2203 row in the fix log; the
  contract-gap text is absent from the note patterns in the committed verdict module.
- Not done: I did not re-run any release check on a stored workspace, did not rescore anything, did not query the
  database or the admin pages, and did not check the deployed image against the committed tree (STATE says 4782c9e4
  is deployed and 5246071d committed).

## Appendix C. Product facts set aside (evidence only)

- Runs that delivered a wrong behaviour with no note since 12-13: textkit-lib (separator, then a line feed turned
  into a tab), hours-cli 8 (rounding), openhours-lib 1 and 2 (spacing), pantry-api 9 (a date not checked as a date),
  notes-api 6 (an unread request body). All but the last begin in the specification.
- Failed starts: fullstack-reading-list 9 and countdown-page 5 (a stage answered in prose three times),
  countdown-page 4 (planned-files loop), notes-api-java 16 (a build file with mismatched versions; outside launch
  scope), textkit-lib in batch 1 (a shadowed test class).
- The medium brief has no hidden rig; the last medium run (12-01) is analysed in
  `reports/reviews/2026-12-09-fable-medium-run-review.md`.
