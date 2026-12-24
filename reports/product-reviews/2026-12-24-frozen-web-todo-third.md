# web-todo (third frozen run), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(14:10-15:36 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation | Wall |
|---|---|---|---|---|---|---|
| web-todo, run-d6e96c2f | A, C, E (D off) | 1/10 | 0/6 | 0/6 | not taken (scoring hit its 15-minute limit) | 86 min |

## What happened

- The run failed in acceptance authoring, after five author rounds, with the locked suite never run (0 passed /
  0 failed). Its own suite was ended at its time limit; even the dry run was ended at 30 seconds.
- In the sealed command container, a run that is ended at its time limit gets back no exit status. The suite
  reader took that as an ordinary exit and told the author that the way the command asks for its report was wrong.
  So the rounds went into the report setting, and the real fault, a page that hangs while loading, was never named.
  This is plan §3.00 item 25, fixed as LF.2372 (09e35288), not deployed.
- The hidden tests agree. Nine of the ten failed with "Test timeout of 30000ms exceeded", and so did all six quality
  edges. The one that passed (a viewport is declared for mobile browsers) reads the markup only. Handoff scored 0.333: there was no README and no CI file,
  because the run never reached release.
- Arm effects: LF.2338, LF.2347 and LF.2349 were all "not reached", so this run says nothing about the arms.

## Against the earlier web-todo runs this week

The two earlier frozen web-todo runs both scored 10/10: run-ed1b966e (12-23, no arms) and run-d4ee191e (12-24,
ARM 51, all arms on). This is the first web-todo loss of the week. It comes from a misread time-out, not from an arm.

## Features to improve

- **Done, held:** LF.2372 tells the author the suite was ended at its time limit. The next step is to say where it
  hung: the page never finished loading. Item 25 says to look at why even the dry run hung.
- **Score cost:** a product that hangs makes every hidden test wait its full 30 seconds, and mutation then ran past
  the scoring limit. A first check that the page loads at all could fail the score fast. This is a scoring rig
  change, so it is filed for after the week.

## How other harnesses handle it

I did not survey other harnesses for this review. The fault here was that our reader replaced the runner's own
time-out with a wrong diagnosis. Passing the raw outcome through when the reader is not
sure is the safer default, and LF.2372 does that for this case.
