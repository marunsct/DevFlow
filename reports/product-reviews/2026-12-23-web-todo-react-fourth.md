# web-todo-react, 2026-12-23 (fourth run)

run-0b9da261, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, **LF.2338 on**. Started 2026-12-22 20:35 JST,
**failed** 2026-12-23 00:49 JST on its whole-run budget (252 active minutes against 240). Mixed versions (the evening
deploys).

| Hidden tests | Quality tests | Capability tests (new) | Handoff | Silent loss |
|---|---|---|---|---|
| 10/10 | 6/6 | 5/6 | all present | none |

## What worked

The product the run left behind is correct by every hidden and quality test, and by five of six capability tests. The
budget stop worked as designed: no new work was started past the limit.

## What did not

- **A correct product was refused as "not deliverable".** The last two hours went on two criteria (marking items done
  and the status filter) that the locked suite said were failing. The dispute judge ruled several of those locked tests
  wrong ("called wrong": three in one round, one again in a later round). The last acceptance run was 23 of 24. The
  run was still sent through escalation, two release attempts and a second build pass until the budget ran out.
- The one capability test lost: an item marked not done while the "completed" view is shown stays in that list. This
  is a real edge the locked suite never covered.
- 17 defects left open against a 5-run mean of 3. Identical repeated tool calls were at 4.9% against a mean of 3.1%.

## Filed (for after the freeze)

When the dispute judge has called a locked test wrong, the work that test drives should stop at once. Today it keeps
driving fix rounds and escalations, so a run can spend its budget against a test already judged faulty. This joins the
filed items "a flagged review fault should block the lock" and "an empty-token header test counts as a test fault".

## Added value

A near-complete to-do page in React, lost to the budget on a suite that was partly wrong. It is the strongest case of
the day for arm A, which makes the suite right before it is locked.
