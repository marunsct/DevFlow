# hours-cli 6 (held-out; qwen4, run-cf74a8df; 7222ab0e then c48e27e0, mixed) - 2026-12-12

- Score: 9/9 hidden, 6/6 edges, no hidden test lost; the release said not deliverable and the scoring marks it a false alarm.
- Started 15:08 JST, finished about 16:21 JST (about 1 h 13 min). The deploy of LF.2199 paused it for a few minutes at 16:03.
- The one gap: the interface contract held the line `npm run test:acceptance -> exit 0`. The locked suite had one test the run itself judged wrong and set aside as a cut (AC-2: the fixture compared a three-line file against a report built from a longer week), so the suite exited 1 by design and the same fact was charged twice. The product is correct on that criterion. LF.2200 leaves a line that runs the locked suite itself unchecked, with its reason.
- Also open: four locked tests reclassified under dispute, one test left deferred after the room for such rulings was spent (the late-dispute pattern seen on reading-list 3), and six design-review escalations of "opposite things" points (DR-15) that read like the design review's own contradiction check - worth a look at the points themselves next time (LF.2190 and LF.2196 were the same family).
- Held-out tally: not delivered, a false alarm (fixed, LF.2200).
