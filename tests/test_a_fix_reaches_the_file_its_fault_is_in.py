"""The step that picks the file to change, and the rewrite of it, reach the file the fault is in.

Measured: a schema file missed one separator, so the service did not start. The step that picks the file was not shown
that the schema file exists and named the file that reads it, twice, the second time not told that a fix there had just
failed; the fixer was shown the schema, wrote the cause in a comment, and could write only the file it was handed.
Measured on another product: the fault was in the file that defines a named symbol, and the files that import it were
rewritten instead.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

from app.graph import another_file_named, localisation, rewritten_fixes

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
STORE = ("SCHEMA = 'schema/items.sql'\n\n\ndef ensure_schema(db):\n    for part in open(SCHEMA).read().split(';'):\n"
         "        db.execute(part)\n")
SCHEMA = "CREATE TABLE items (id INTEGER)\nCREATE INDEX by_id ON items (id)\n"
TRACE = 'File "/workspace/stock/store.py", line 6, in ensure_schema\nnear "CREATE": syntax error'


class _Model:
    """Answers each request with the next reply and keeps what it was asked."""

    def __init__(self, *replies):
        self.replies, self.asked = list(replies), []

    def model_copy(self, update=None):
        return self

    def invoke(self, messages, **kwargs):
        self.asked.append(messages[-1].content)
        return SimpleNamespace(content=self.replies.pop(0))


def _defect(**extra):
    return SimpleNamespace(**{"description": "The product does not start", "expected_behavior": "It starts",
                              "actual_behavior": TRACE, "affected_files": [], "reproduction_steps": [], **extra})


def _project(tmp_path, **files):
    for name, text in {"stock/store.py": STORE, "stock/schema/items.sql": SCHEMA, **files}.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return tmp_path


def _where(*files, symbols=()):
    return json.dumps({"files": list(files), "symbols": list(symbols), "hypothesis": "h"})


def _anything(path):
    return True


def test_the_localiser_is_shown_the_data_file_the_failing_file_reads(tmp_path):
    model = _Model(_where("stock/schema/items.sql"))

    localisation.asked(_defect(), TRACE, _project(tmp_path), model, _anything)

    assert "- stock/schema/items.sql (read by stock/store.py)" in model.asked[0]
    assert "CREATE INDEX by_id ON items (id)" in model.asked[0]


def test_a_data_file_the_localiser_names_is_kept_though_it_holds_none_of_the_symbols(tmp_path):
    model = _Model(_where("stock/schema/items.sql", symbols=["ensure_schema"]))

    files = localisation.asked(_defect(), TRACE, _project(tmp_path), model, lambda path: path.endswith(".sql"))

    assert files == ["stock/schema/items.sql"]


def test_the_localiser_is_told_what_a_failed_fix_changed(tmp_path, monkeypatch):
    monkeypatch.setenv("DECISION_LEDGER", "on")
    before = {"stage": "defect_fix_1_0", "files": ["stock/store.py"], "did": "split the statements another way",
              "outcome": "left open: its own tests still fail"}
    model = _Model(_where("stock/store.py"))

    localisation.asked(_defect(attempts=[before]), TRACE, _project(tmp_path), model, _anything)

    assert "split the statements another way" in model.asked[0]
    assert localisation.THE_FIX_BEFORE_FAILED in model.asked[0]


def test_a_named_symbol_brings_in_the_file_that_defines_it_ahead_of_the_file_that_uses_it(tmp_path):
    root = _project(tmp_path, **{
        "shop/validation.js": "export const productPatchSchema = z.object({ name: z.string() });\n",
        "shop/routes.js": "import { productPatchSchema } from './validation.js';\nfunction routes(app) {\n"
                          "  app.patch('/products/:id', check(productPatchSchema));\n}\n"})
    model = _Model(_where("shop/routes.js", symbols=["productPatchSchema"]))

    files = localisation.asked(_defect(actual_behavior="422"), "422", root, model, _anything)

    assert files == ["shop/validation.js", "shop/routes.js"]


def test_a_rewrite_that_names_another_file_has_that_file_rewritten_in_the_same_round(tmp_path):
    root = _project(tmp_path)
    fixed = SCHEMA.replace("INTEGER)\n", "INTEGER);\n")
    model = _Model(f"{another_file_named.SAYS} `stock/schema/items.sql`", f"```sql\n{fixed}```")

    output = rewritten_fixes.fix_by_rewriting(_defect(), root, model, files=["stock/store.py"], may_write=_anything)

    assert output.changed_files == ["stock/schema/items.sql"]
    assert (root / "stock/schema/items.sql").read_text() == fixed
    assert (root / "stock/store.py").read_text() == STORE
    assert another_file_named.SAYS in model.asked[0], "the fixer is told it may name another file"


def test_a_rewrite_that_names_a_file_it_may_not_change_is_asked_once_more_for_its_own(tmp_path):
    root = _project(tmp_path)
    model = _Model(f"{another_file_named.SAYS} stock/schema/items.sql", "```python\nfixed = True\n```")

    output = rewritten_fixes.fix_by_rewriting(_defect(), root, model, files=["stock/store.py"],
                                              may_write=lambda path: path == "stock/store.py")

    assert output.changed_files == ["stock/store.py"]
    assert another_file_named.SAYS not in model.asked[1]


def test_a_candidate_that_names_another_file_changes_that_file(tmp_path):
    root = _project(tmp_path)
    fixed = SCHEMA.replace("INTEGER)\n", "INTEGER);\n")
    model = _Model(f"{another_file_named.SAYS} stock/schema/items.sql", f"```sql\n{fixed}```")
    passes = lambda: (root / "stock/schema/items.sql").read_text() == fixed  # noqa: E731

    output = rewritten_fixes.fix_by_candidates(_defect(), root, model, passes, files=["stock/store.py"],
                                               may_write=_anything, candidates=1)

    assert output.changed_files == ["stock/schema/items.sql"]


def test_a_whole_file_that_holds_the_line_is_a_file():
    lines = "\n".join(f"line {n}" for n in range(20))

    assert another_file_named.named_in(f"```\n{another_file_named.SAYS} a.py\n{lines}\n```") == ""


def test_the_words_added_to_the_requests_use_none_of_the_banned_ones():
    from app.graph import files_beside_the_code

    said = " ".join([another_file_named.offer("a.py"), localisation.THE_FIX_BEFORE_FAILED, files_beside_the_code.LISTED,
                     files_beside_the_code.SHOWN])
    assert not BANNED.search(said)
