# dupes-cli: what it is for

Held out since 2026-12-13: Measure runs only (`MEASURE=1 loop.sh bench dupes-cli`), never a source of fixes. One of
four second fresh prose briefs for a future frozen batch: the first held-out program that reads a folder tree, not a
file's text.

**What it probes.** Whether the harness builds an installable Python command from a customer's prose that names the
command and two options: a walk through nested folders, copies found by their contents alone (not names, not sizes),
empty files left out, groups ordered by the space they waste, the space to get back summed over the groups, a minimum
size, a readable report and a JSON one, nothing in the folder changed, big files read in parts, and a missing folder
(or a minimum size that is no number) answered with a short error and a failing exit, no traceback.

**Left open on purpose:** how the program is installed and started (a console script, a script, a module), the JSON's
shape and keys, paths written in full or relative (to the folder or to where it ran), sizes in bytes or in a larger
unit, the readable layout and wording, the order inside a group.

**How the tests run the product** (`hidden/conftest.py`, the same file in `quality/`): the program is found the way an
install would find it, the product's own declaration first: the `dupes` entry (else the only one) of `pyproject.toml`'s
`[project.scripts]` or `[tool.poetry.scripts]`, `setup.cfg`'s console scripts or `setup.py`; else an executable `dupes`
script; else `python -m dupes`; else a usual entry file or the only package with a `__main__.py`. It runs as its own
process with the product's own interpreter when it ships one that runs, else with the packages it declares installed
first. The folder is passed as `photos`, relative to where it runs. JSON groups are found wherever they are (a list of
lists of paths, objects holding their files, an object keyed by a hash), a path counting when it is a file of the
folder however written; the space to get back is the shallowest number (or sized text, a `kB` read as 1000 or 1024
bytes) under a key saying wasted, reclaimable, recoverable, saved, free or space, or such a number inside an object
under that key (`{"bytes": n, "human": "2.7 kB"}`). The readable report is held to each copy's path and the space in bytes or a
usual unit, rounded as people round. Test contents are made of hashes, so no two files match unless meant to.

**Proven (2026-12-13):** `tests/test_the_second_held_out_briefs_read_any_usual_shape.py` runs both sets the way
`scripts/bench/score.py` runs them on two right products written there - a package declared in `[project.scripts]`
printing objects of absolute paths and a total in bytes; a bare `bin/dupes` script printing groups keyed by a hash with
paths relative to where it ran and sizes in KiB - which score 10/10 and 5/5 (the second also with `score.py` itself);
one that takes files of one size for copies, which loses exactly the hidden test aimed at it; and an empty product,
whose every test fails with "rig could not find the program". The same file checks the program is found from a
`pyproject.toml` script, a `setup.cfg` console script, the only poetry script, a script, a module, the only package and
an entry file. `reference/` and `mutants.json` are still to be committed (`reference_pending`).

**Widened 2026-12-15** (audit after two other rigs scored right products 0): a JSON space written as `humanize` writes
it ("2.7 kB", 1000 bytes to a kB) was read as KiB and failed the space test by 65 bytes; an object under the space's key
was not read; a key saying "free" was not one. A third right product (the package with `"reclaimable": "2.7 kB"`)
scores 10/10 and 5/5 and fails on the rig before; reader tests hold each shape and that a wrong size still fails.
Rescored with `score.py`, both stored products score 10/10 and 5/5 before and after.
