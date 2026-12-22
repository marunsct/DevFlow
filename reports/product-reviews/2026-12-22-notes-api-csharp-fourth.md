# notes-api-csharp, 2026-12-22 (fourth run)

run-819f8d26, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, **LF.2338 on**. Started 22:04 JST, finished 23:46 JST,
wall 102 minutes, on the deployed 3f2d3336 throughout.

| Hidden tests | Quality tests | Capability tests (new) | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 8/8 | 9/9 | all present | none |

## What worked

The run passed every hidden, quality and capability test. The verdict was "delivered", and it was honest. At 102 minutes
it was quick for the C# family.

## What did not

- **Three locked tests were reclassified under dispute.** They covered the listing, survival across a restart, and a
  missing or null body. These are core behaviours, so a weaker product could have passed the suite. A disputed locked
  test that lands on a core behaviour is the pattern plan item 2 (the suite strengthened before the lock, arm A) is
  meant to prevent.

## Added value

A correct notes service in C#. This is the last run before the shakedown's sealed runs. The mutation score is in
`data/bench/mutation/` when its scoring finishes.
