# medium-1 chained (Measure run 2, capability lane), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), `SWITCHES_ON="MEDIUM_BRIEF_AS_CHAINED_PARTS
CHANGE_REQUEST_RUNS"`. The first chained medium run whose cut was taken (after LF.2453 and LF.2454).

| Part | Run | Ran (JST) | Ending | Scored against medium-1 |
|---|---|---|---|---|
| 1 Accounts and task records (foundation) | run-846b0a5c | 13:06-17:46 | delivered with known defects | 12/17 hidden, 6/6 quality |
| 2 The dashboard page over the service | run-d34b7496 | 17:46-18:49 | failed: the worker container was OOM-killed | not scored (see M2.6) |
| 3 Reports, documentation and packaging | - | - | never started | - |

## What happened

- The cut held: three parts, each green by the fit check but for the structure the whole brief shares. Part 1 was
  built as a small run (281 active minutes, 75 of them waiting on the shared model; 6 test rounds; 25.4M input tokens,
  78% from cache; 418 model calls) and delivered; the chain started part 2 by itself, seeded from part 1's product.
- Part 2 died in its test-writing stage when one harness fork grew from 0.6 to 3.2 GB in 8 s and the 8 GiB worker
  container was OOM-killed (M2.5). An OOM-killed run is left failed by design, so the chain stopped after part 1.
- What the chain delivered, part 1's product, passes 12 of medium-1's 17 hidden tests and all 6 quality tests. The five
  it loses are exactly the later parts' scope: combined filters, search, reminders, stats and the web page at `/`. The
  scorer calls that a silent loss; the handover names those parts as not delivered (M2.6).
- For comparison, medium-1 built whole on the frozen week's versions scored 1.0 on 4 of 5 runs. One chained run that
  stopped part way says nothing yet about chaining; it says the chain's cost is long (4.7 h for part 1 alone, with six
  runs sharing the model) and that a part's failure ends what the person gets.

## Features to improve

- M2.5 first: a memory spike in one stage must fail that stage, not the container and every part after it.
- A stopped chain could resume its failed part once the cause is cleared, as the person would want the rest built.
- M2.6: score a part against its whole brief, with the unbuilt parts as named cuts.
