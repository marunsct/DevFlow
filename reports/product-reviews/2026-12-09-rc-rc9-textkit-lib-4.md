# rc-rc9, textkit-lib 4 on qwen4 (12-09)

Short end-of-run review of RC textkit-lib 4 (run-80bdc90e-9a3e-4ae3-9a0b-277a7b0d2828; wholly on 8e81f8a; 30.6 active minutes, 67 model calls). Run with `CONTESTED_TESTS_CONFIRMED` on (its on-arm).

## What shipped
- Hidden 8/8, edges 7/7, locked suite 14/0, handoff 1.0, mutation 0.5 over 4 changes (thin; two of the four changed a file that is not the library).
- Verdict `not_deliverable`: a false alarm (nothing hidden lost). Does not count toward rc-rc9.

## What the product lacks
- It ships a stub web server: `tasks_api/main.py`, `tasks_api/__init__.py` and a `start.sh` that runs `python -m tasks_api.main`, in a library of four plain functions. The README's start line failed for a stranger. The library's tests never import the stub.
- Cause, shown from the workspace: the setup was replayed from the library entry proven for a service (same language, framework and runner, kind `http_api`), whose files include the stub. The setup replay never compared product kinds. Fixed in LF.2121 (an entry is considered only for the kind it was proven for). Not deployed yet.
- The mutation probe changed the stub twice, so the 0.5 does not describe the library.

## Does CONTESTED_TESTS_CONFIRMED fire?
No dispute ran in this run (locked suite green first time), so the on-arm shows nothing yet; the arm still needs a run with a contested test.

## Improvements to consider
- A library's start line is a README line only when the product has a start script of its own; the stranger replay should not treat a code example (`callable(textkit.slugify)  # -> True`) as a start line (filed, README handling in LF.2103/LF.2104 covers the generated sections only).
