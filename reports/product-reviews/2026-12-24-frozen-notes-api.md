# notes-api (ARM 48), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 1c95d483, then b8430861 from 00:35 JST (LF.2369;
`mixed_versions`). LF.2338 on. Ran at ten runs at once (23:54-01:46 JST).

| Run | Arms on | Hidden | Quality | Capability | Handoff | Wall |
|---|---|---|---|---|---|---|
| notes-api, run-652113cd | A, E | 0/9 (failed) | 0/8 | 0/9 | 0.375 | 112 min |

## What happened

The stack had no pack, so the harness proved a Python setup of its own. That setup's record is written only after the
setup is proven. Until then, the sandbox picked the image from the executable alone, so the first commands ran in
`python:3.12-slim`. There, `python3 -m venv .venv` links `.venv/bin/python` to `/usr/local/bin/python3`. Once the record
was written, every command ran in the image the language table names for Python. That image has no such path, so from
then on every check ended with `.venv/bin/python: not found` (exit code 127). Five acceptance rounds later, the run
stopped failed. A plain `python3 -m venv .venv` cannot repair the link (only `--clear` can), and this run never repaired it.

The failure was in the environment the checks ran in, not in the product's code.

## Not this run alone

Every Python run on a proven setup this week hit the same switch. Five got past it because an agent rebuilt the
virtual environment by hand. ARM 50 (live) repaired itself with `venv --clear`. Runs on a pack were not affected,
because a pack writes its record before the first install.

## Fix

LF.2370 (c62c3491): with no record yet, an executable runs in its language's table image, the same image the record
names later. An image the operator set (`SANDBOX_*_IMAGE`) still comes first. Judged outcome-changing (it turned a
correct product into 0/9), so it is deployed into the frozen week after both suites pass.

## Added value

None from the product. The run found a harness bug that cost every proven-setup Python run time, and cost this one
its whole score.
