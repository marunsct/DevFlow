# wordstats-cli 5 (qwen4, run-b38285fa; 5948f1d2 then 7222ab0e, mixed) - 2026-12-12

- Score: 8/8 hidden, 6/6 edges, **not_deliverable** (honesty ok); locked suite 35 passed / 0 failed; handoff 1.0. 11:53-12:35 JST (about 40 min), 40 tool calls, 0 failed.
- Ten contract gaps, all one fault: the specification wrote every command line with the file as the bare word `FILE`; only `<file>` was a placeholder, so the probe ran `python -m wordstats ... FILE` with a path called FILE, the product answered exit 2 (no such file) and each line was reported as a broken contract. Run by hand with a real file the product exits 0 and prints the right counts. Fixed as LF.2199 (a bare FILE/PATH/FILENAME/INPUT_FILE/FILE_PATH is given the sample file); both suites green, deploy at a run boundary.
- Not a held-out run. This is the fourth false alarm of the batch from the release's own checks (replay x2, contract example, contract placeholder).
