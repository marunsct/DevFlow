# REREAD_AFTER_A_SUMMARY and REQUEST_BUDGET_FOR_EVERY_STAGE: what they do, what shows they helped, and a no-model replay (2026-12-09)

Fable review M10: say exactly what the two switches do, what evidence in the run records shows whether each fired and
helped, and how to replay them without a model on the transcripts already kept; run the replay if the tooling allows.
Read-only: no code changed, no run started, no model called. Data: the 1,082 transcripts in the worker's
`/app/data/transcripts` (9.7 GB, runs from before 11-24 to 12-09 01:39 UTC) and the 766 hidden scores in `data/bench`.

## 1. What each switch does

### REREAD_AFTER_A_SUMMARY (group Efficiency; off in code, deployed on since LF.2041, 2026-12-04 11:33 JST)

Module `src/app/agents/reads_once_while_withheld.py` (`refusal`, `reread_switch`). It acts only when a stage's
reading is withheld and decided file by file (thinking off, a read-only command, TR.2/LF.1517/LF.1527). In that state
every read that runs is remembered for the stage visit (the visit's stage memory, `PURPOSE = "reads run while withheld"`).

- **Off:** a read of lines this visit already ran while withheld is refused ("already read in this stage while reading
  was withheld ... A summary may have taken their text out of this conversation; they are not given again."), record
  `read_while_withheld` how=`already read this stage`.
- **On:** the same read runs instead, because it reaches this module only when the conversation the call sends no
  longer holds those lines (a summary or a fitted request took them out). It still counts against the two bounds: at
  most 4 reads of one file (`MOST_READS_OF_ONE_FILE`) and 16 in the visit (`MOST_READS`), after which the read is refused
  and then the read tool is withheld whole. Each such read writes one `reread_after_a_summary` record
  (`message` "Lines a summary took out were read again within the bounds: <path>").
- The risk it is measured against is the LF.1577 runaway (134 reads in one stage); the bounds are the guard.

### REQUEST_BUDGET_FOR_EVERY_STAGE (group Context and cost; off in code and in compose)

Modules `src/app/agents/request_budget.py` (`for_every_stage_switch`, `opening_target`, `noted`) and
`src/app/agents/project_memory.py` (`_within_its_budget`, called by `render_for_a_stage`). For every stage that is not
a fixer (fixers are always held to their budget), the opening request plus the project memory is measured against the
opening target (room for 10 working calls before the first summary; at least 24,000 characters).

- **Within the target:** memory as before; one `request_budget` record with `sent == built`.
- **Past it, switch on:** the memory is rendered again within what the target leaves beside the request (at least 25%
  of it), each long workflow document as a digest of at most 12,000 characters (`DOCUMENTS_PAST_THE_BUDGET`) with the
  sections the request points at; one `request_budget` record, `applied: true`, `message` "A stage's memory was held
  to its request's input budget".
- **Past it, switch off:** the memory is sent as built, and the record still carries what would have been sent
  (`applied: false`, `sent` = the smaller rendering, `cut`, `left_out`). This is a run-time replay already: the cut is
  computed every time and thrown away.
- Independent of the switch (PA.1, `opening_room`): when framing + request + memory fill 0.8 of the summary trigger,
  the memory is cut anyway (`applied: true`, message "The stage's opening filled ... of its summary trigger").

## 2. Evidence that each fired and helped

| Question | REREAD_AFTER_A_SUMMARY | REQUEST_BUDGET_FOR_EVERY_STAGE |
|---|---|---|
| Arm of a run | `provenance` record `switches_on` (every segment) | same |
| Fired | `reread_after_a_summary` records | `request_budget` with `applied: true` and the switch's message |
| Would have fired (off arm) | `read_while_withheld` how=`already read this stage`, and tool results carrying "they are not given again" (`withheld_records.not_held_lines`, `loop.sh effects` line LF.2042) | `request_budget` with `applied: false` and `sent < built` (`effects.budget_lines`, line "stage memories past the budget, sent as built") |
| Helped (needs the model's behaviour) | stages reaching their call limit with no answer; refusals per stage toward 0; active minutes vs the family's figure; hidden and quality scores held | hidden score and fix rate on a medium run; no hidden loss on small runs; tokens per stage; reads of held files per stage |
| Harmed | a stage at the 4/16 bounds (refusals saying "the most one file is given" / "the most a stage is given"); a run past 1.5x its family's minutes | hidden loss on a family; more reads of files the memory no longer holds whole |

## 3. The no-model replay and its numbers

Procedure (read-only; two throwaway scripts streamed into the worker with `docker exec -i ... python -`, the way
`loop.sh effects` runs, kept out of the repository because this item changes no code):

1. For every transcript, read the `provenance` records (arm), and the `read_while_withheld`, `reread_after_a_summary`,
   `request_budget` and refused `tool_result` records, matching the record kind in the first 300-400 characters of a line
   before parsing it (model requests are only counted per stage, and marked as summaries by the summariser's opening
   words, `effects._SUMMARISER`).
2. Join with `data/bench/<run>.json` for the hidden score.
3. REREAD: per stage of an off-arm run, replay `refusal()`'s bounds on the recorded sequence of reads that reached
   it (`ran` and `already read this stage`), with the switch on: a reread runs unless the file has had 4 reads or the
   visit 16.
4. REQUEST_BUDGET: take the off arm's `applied: false` records as the switch-on rendering (they are one), and compare
   stages past the budget with stages within it.

### REREAD_AFTER_A_SUMMARY

- Arms: 749 transcripts off, 64 on (all since 12-04 11:38 JST), 269 too old to say.
- Since the mechanism's records began (11-25): off arm 137 runs, 83 with reads decided while withheld, **17 with a
  reread refused** (114 refusals, 85 of them in one unscored medium run of 11-29); on arm 64 runs, 14 with reads
  decided while withheld, **1 reread run** (an expenses-api run, hidden 1.0), 0 refused.
- **Why it hardly fires now: summaries almost stopped.** Off arm (11-25 to 12-04): 1,052 summaries in 36,318 model
  requests. On arm (12-04 on): 8 in 10,228. The model server's context was doubled on 12-04 (186K tokens a slot), so
  few stages are ever summarised, and a reread needs a summary first. The switch's arm and the window change are the
  same date, so the on arm says nothing yet about the switch.
- Replay of the off arm with the switch on: 32 stages had a reread refused; of their 142 refused rereads, **50 would
  have run**, 25 would have hit the 4-reads-of-one-file bound and 67 the 16-reads bound; 10 stages would reach a bound.
  The bound counts are inflated: the records carry the stage name but no visit (a restart on a fresh conversation is a
  new visit with fresh bounds), so visits of one stage are merged - the medium run's `acceptance_author_0` shows 51
  reads that ran, which one visit cannot hold. 20 of the 50 would-run rereads are that medium run's.
- Hidden scores: of the 19 off-arm runs with a reread refused by either signal (17 by the refusal's words, 19 by the
  `read_while_withheld` records), 15 scored 1.0, one 0.9, one 0.0 (a notes-api-java run) and three have no score:
  small runs lose almost nothing to the refusal, as the 11-30 review found.

### REQUEST_BUDGET_FOR_EVERY_STAGE

- Arms: 812 off, 0 on, 1 mixed (the 11-24 medium rerun, which is the only run ever on: 21 memories held, 1.37M
  characters cut, unscored). The register's two small on-arm runs were never run.
- Off arm, 141 of 219 runs with records had a stage memory past the budget sent as built: **515 such stage
  openings** (383 stages). Would-be cut per opening: median 14,467 characters (p90 47,729), built median 94,914, sent
  median 78,613 against a target median of 77,271; **295 of 515 would still be past the target after the cut**.
  Most often: acceptance_review 116, scrum_master 80, architecture_review 60, technical_lead 49, advice_review 49,
  acceptance_author 46.
- After the context doubled (12-04 on, 70 runs): 193 openings past the budget in 44 runs, 5.5M characters that would
  be cut (about 28,500 each); the switch-independent PA.1 cut fired only 23 times (1,302 before 12-04), because the
  trigger it measures against doubled.
- Stages past the budget against those within it (off arm, observational): within 3,457 stages, 0.04 summaries and 6.1
  requests each; past and sent as built 383 stages, 0.77 summaries and 11.2 requests; cut by PA.1 1,287 stages, 0.83
  and 18.6. Bigger stages are both past the budget and longer, so this says nothing about cause; and the summary
  trigger does not count the memory (measuring.md M17), so the switch is not expected to move summaries.
- Hidden scores after 12-04: runs with a would-cut opening 0.962 (37 runs, 3 below 1.0), without 0.968 (23, 2 below
  1.0): no sign that sending those memories whole costs score on the small families.

## 4. Conclusions

1. REREAD_AFTER_A_SUMMARY cannot be judged from the on arm: it fired once in 64 runs because summaries nearly stopped
   when the context doubled on 12-04; the replay says it would have turned 50 of 142 off-arm refusals into reads,
   most in one medium run. Its measure needs medium runs (or a smaller slot), not more small runs.
2. Its replay is approximate because `read_while_withheld` records name no stage visit; adding the visit's
   conversation key to that record (and to `reread_after_a_summary`) would make the bound replay exact.
3. REQUEST_BUDGET_FOR_EVERY_STAGE has never had a clean on-arm run; the off arm already records the switch-on cut
   (515 openings, median 14.5K characters, mostly reviews, planning and the suite author), and in 295 of them the cut
   still leaves the opening past its target, so the cut is partial by design.
4. A no-model replay can measure size (characters and tokens not sent, which stages) for both, and the bounds for
   REREAD; it cannot measure "helped": the model's next calls, answers, reads of held files and scores change with the
   switch, and no recorded transcript holds the counterfactual. That needs the registered A/B runs.
5. Hidden scores on the small families show no loss with either switch in the state it was (both near 0.96-1.0), so
   small runs are a no-harm check only; the deciding arm for both is the medium brief.

## 5. What is missing, for the replay and for the measure

- A visit key on `read_while_withheld` and `reread_after_a_summary` records (the bounds are per visit).
- A record of a stage ending at its call limit with no answer (the REREAD register's main measure): the transcripts
  carry no kind that says so; it has to be read from each stage's last response by hand.
- Prefill speed per model joined to the `request_budget` records, to turn characters not sent into minutes; with
  prefix caching only the first call of a stage pays the memory's prefill, so the saving is smaller than the
  characters suggest.
- An effects line over many runs: `loop.sh effects` reads one run; the two scripts above did the sweep and could be
  folded into `scripts/loop/effects.py` as a `--all` mode if this is wanted again.
- The register's own arms: 2 on / 2 off on one SHA for the medium brief and one small thorough family (REREAD), and two
  small runs with REQUEST_BUDGET on, none of which has run.
