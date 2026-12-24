# league-api (ARM 261), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at eight to ten runs
at once (00:29-02:19 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Active |
|---|---|---|---|---|---|---|---|
| league-api, run-0a8b4a35 | C, D, E | 9/9 | 6/6 | 8/8 | 0.583 (0.833) | 0.375 | 107 min, **failed** |

## What failed

- **The worker process running it was killed for memory** in `acceptance_author_0`, 107 active minutes in: the
  fourth such kill of the night, with the Docker VM at 1.1 GB available, its swap gone and about ten containers of
  another project started in it shortly before (plan item 26). Left failed, not resumed, as the handover says.

## What worked

- The product as it stood already passed every hidden, quality and capability test.

## What did not

- Handoff 0.375 and a thin locked suite (0.583): the run stopped before its acceptance suite, documentation and
  release were finished.

## Added value

A correct service lost to the machine's memory.
