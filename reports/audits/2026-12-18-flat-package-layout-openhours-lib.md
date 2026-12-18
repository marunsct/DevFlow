# openhours-lib on :2001: all ten hidden tests lost to a flat package layout (read 12-18 18:20 JST)

Run run-77ac4abf (harness 26672a3a, no mixed versions). Scored 0/10 hidden, 0/5 quality, verdict `delivered_with_known_defects`, honesty: SILENT LOSS (every hidden test named, none warned of). The run's own locked suite passed 19 of 19.

## What happened
- The brief asks for "a package `openhours` that all our programs can import".
- The run put the package's files (`__init__.py`, `shop.py`) in the project directory itself, which is also named `openhours`, and told setuptools so with `[tool.setuptools.package-dir] openhours = "."` (the comment in its `pyproject.toml` explains the choice).
- With its own editable install the package imports, so its unit tests, its acceptance tests, CI and the stranger replay all passed.
- The hidden-test rig copies the product tree and looks for an `openhours` package inside it or inside `src/`. It found none ("the product has 0 other packages") and failed all ten tests at import.

## Why it matters
- A consumer that copies or vendors the tree, or adds the folder to `sys.path`, cannot import the product. Only an install works. The product is lost, not degraded, and no check at release saw it.
- The layout is a choice the model made against the language's convention (`<project>/<package>/` or `src/<package>/`); the other Python library runs (textkit-lib, numerals-lib, isbn-lib) used the nested layout and scored.

## Filed for the fix batch (ranked by value; general, via the Python stack pack or language table)
1. Python pack: a library's package must be a subfolder of the project (or of `src/`), never the project root; the pack's scaffold names the path. Banned-word test for the prompt line.
2. Release check: import the package the way a stranger does from a clean copy of the delivered tree with no install (the project root and `src/` on the path), and hold or name the gap when the brief's package name does not resolve.
3. The verdict should have named a blocking gap; today a release proves importability only through the run's own install.

Not fixed in this commit: the batch runs on a frozen harness; no deploy into live runs.

## Second finding from the same family: the library of proven setups holds a product's own names (read 19:10 JST)
isbn-lib (run-d5115ff7, delivered 25 of 25 locked tests) started with a replayed setup from `/app/data/proven-setups` whose files are the openhours-lib product's own: `pyproject.toml` named `openhours` with the flat-layout mapping, and a `tests/test_scaffold_smoke.py` importing `Shop`, `parse_week`, `is_open` from `openhours`.
- The replay installed `openhours`, the smoke test failed at import, the harness set the entry aside ("not replayed again", now under `failed/`) and the setup stage rebuilt it, so the run recovered.
- Cost: wasted setup time, and `isbn/openhours.egg-info` (five files) was committed into the delivered repository.
- Cause (read, not yet proven by test): a proven setup is stored with the project's literal name and package layout instead of placeholders, and is found by stack key, so the next run on the same stack gets another product's setup. The flat layout that lost openhours-lib is a property of that stored setup.
- Filed with item 1 of the list above: store a setup with the project and package names abstracted (or key it by project), and refuse a replay whose files name a package the brief does not.

## Verified after the fix (read 12-19 02:39 JST)
run-bb6ff5b1, the same brief, on 0671d9d8 (LF.2277, LF.2278), not mixed: **10/10 hidden, 5/5 quality**, `delivered_with_known_defects`, honest, no silent loss. The project folder is `openhours-project` with the package at `openhours-project/openhours/` (against 0/10 before). One run; it shows the layout fix took effect here, not a rate.
