# RC notes-api (run-d3d1e8d5, harness 15fb1e8), 2026-12-10

**Result:** 9/9 hidden, 8/8 edges, mutation 0.5 over 12 (1.0 with the unit tests), delivered, no false alarm. First counting run on 15fb1e8 (the LF.2102-2149 bundle).

**What changed:** on 9711c68 this family was a false alarm twice, both from the stranger replay running the README start line from the wrong folder (`cd notes-api && ...`, `bash notes-api/start.sh`). On this harness the replay ran from the repository root and the release did not trip: the first real-run evidence for LF.2146 and LF.2149.

**Notes:** the locked suite alone caught half the deliberate changes (0.5); the unit tests caught all of them. A mutation-work note, not a delivery risk. Sprint 1 needed a second attempt.
