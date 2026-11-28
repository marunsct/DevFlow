"""A mutation score says what it rests on, and a change that measured nothing is replaced by another (review item 5).

Measured over 103 runs: 134 of 1,013 changes turned every test red - the product no longer built or started - and
measured nothing; Rust's scores rested on 13 conclusive changes of 59, and one run read 1.0 from 2 of 11. Neither the
score nor the ledger said so. 80 of Rust's 88 such changes were a type's bracket (`::<_, i64>`, `Formatter<'_>`,
`Result<(), E>`), which never compiles as a comparison.
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance import mutation, suite
from app.stacks import contract

ROOT = Path(__file__).resolve().parents[1]
BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _passed(*names):
    return SimpleNamespace(report=SimpleNamespace(tests=[SimpleNamespace(name=n, outcome="passed") for n in names]))


def _benchmark_probe(tmp_path, monkeypatch, breaks_everything):
    """The benchmark probe over eight changes, those on a line in `breaks_everything` turning every test red."""
    mutate = _load(ROOT / "scripts" / "bench" / "mutate.py", "bench_mutate_base")
    (tmp_path / "ws").mkdir()
    (tmp_path / "ws" / "a.ts").write_text("x")
    monkeypatch.setattr("app.stacks.contract.the_pack", lambda root: None)
    monkeypatch.setattr("app.acceptance.suite.location", lambda root: ("",))
    monkeypatch.setattr(mutate, "source_files", lambda project, kept: [])
    monkeypatch.setattr(mutate, "sites", lambda files, project: [
        {"file": "a.ts", "line": n, "column": 0, "original": "<", "replacement": ">="} for n in range(1, 9)])
    changed = []
    monkeypatch.setattr(mutate, "apply", lambda project, site: changed.append(site["line"]) or b"x")

    runs: list[int] = []

    def the_suite(root, save=False):
        runs.append(1)
        if len(runs) == 1:
            return _passed("[AC-1] adds", "[AC-2] lists")  # the unchanged product
        if changed[len(runs) - 2] in breaks_everything:
            return _passed()
        return _passed("[AC-2] lists")  # one specific test noticed

    monkeypatch.setattr("app.acceptance.suite.run", the_suite)
    monkeypatch.setattr("app.acceptance.mutation_guided._run_the_unit_tests", lambda root: None)
    return mutate


def test_three_changes_in_four_breaking_the_build_still_yield_the_conclusive_changes_wanted(tmp_path, monkeypatch):
    mutate = _benchmark_probe(tmp_path, monkeypatch, breaks_everything={1, 2, 3, 5, 6, 7})

    result = mutate.mutate(tmp_path / "ws", tmp_path / "out.json", 2)

    assert result["conclusive"] == 2
    assert result["tried"] == 8 and result["inconclusive"] == 6
    assert result["base"] == "1 over 2 conclusive change(s) of 8 tried"
    assert json.loads((tmp_path / "out.json").read_text())["base"] == result["base"]


def test_the_redraws_stop_at_their_bound_and_the_score_says_it_rests_on_nothing(tmp_path, monkeypatch):
    mutate = _benchmark_probe(tmp_path, monkeypatch, breaks_everything=set(range(1, 9)))

    result = mutate.mutate(tmp_path / "ws", tmp_path / "out.json", 2, redraws=1)

    assert result["tried"] == 3 and result["conclusive"] == 0
    assert result["score"] is None
    assert result["base"] == "no score over 0 conclusive change(s) of 3 tried"


def _release_project(tmp_path, monkeypatch):
    (tmp_path / "svc" / "src").mkdir(parents=True)
    source = tmp_path / "svc" / "src" / "rules.js"
    source.write_text("export function adult(age) { return age >= 18; }\nexport function pages(n) { return n + 1; }\n",
                      encoding="utf-8")
    monkeypatch.setattr(contract, "the_pack", lambda root: (SimpleNamespace(kind="http_api", kept_files=()),
                                                           {"project": "svc"}))
    monkeypatch.setattr(suite, "is_locked", lambda root: True)
    return source


def test_at_release_a_change_that_turned_every_test_red_is_replaced_and_the_gap_says_its_base(tmp_path, monkeypatch):
    source = _release_project(tmp_path, monkeypatch)

    def run():
        text = source.read_text(encoding="utf-8")
        broken = ">= 18" not in text  # the product no longer starts: every test fails
        return SimpleNamespace(report=SimpleNamespace(tests=[
            SimpleNamespace(name="adult at 18", outcome="failed" if broken else "passed"),
            SimpleNamespace(name="pages exist", outcome="failed" if broken else "passed"),
        ]))

    gaps = mutation.what_the_suite_does_not_notice(tmp_path, count=1, run=run)

    assert len(gaps) == 1
    assert "line 2" in gaps[0] and "rules.js" in gaps[0]
    assert "one of 1 conclusive change(s) of 2 tried" in gaps[0]
    assert not BANNED.search(gaps[0])
    assert ">= 18" in source.read_text(encoding="utf-8")


@pytest.mark.parametrize("name, line", [
    ("lib.rs", "            id: row.get::<_, i64>(0)? as u64,"),
    ("lib.rs", "    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {"),
    ("lib.rs", "pub fn validate_title(title: Option<&str>) -> Result<(), String> {"),
    ("lib.rs", ") -> Result<impl IntoResponse, (StatusCode, Json<ErrorResponse>)> {"),
    ("lib.rs", "    let notes = match tokio::task::spawn_blocking(move || store.list()).await {"),
    ("lib.rs", "    STORE.get_or_init(|| store);"),
    ("lib.rs", "        Ok(true) => StatusCode::NO_CONTENT.into_response(),"),
    ("Api.java", "    public ResponseEntity<?> deleteNote(@PathVariable Long id) {"),
    ("Api.java", "        Map<String, Object> body = new LinkedHashMap<>();"),
    ("Api.cs", "    private static async Task<(NoteInput? Input, IResult? Error)> ReadInputAsync(HttpRequest request)"),
    ("App.tsx", "  const [filter, setFilter] = useState<'all' | 'done'>('all');"),
    ("App.tsx", "  const filters: Array<{ label: string }> = ["),
    ("App.tsx", "    <>"),
    ("App.tsx", '      <a onClick={() => { setOpen(!open); }} className="edit">Edit</a>'),
    ("main.go", "\t<-quit"),
    ("index.php", "<?php"),
    ("app.rb", "class App < Sinatra::Base"),
], ids=["rust-turbofish", "rust-lifetime", "rust-reference-and-unit", "rust-nested-close", "rust-move-closure",
        "rust-closure", "rust-match-arm", "java-wildcard", "java-diamond", "csharp-tuple", "ts-literal-type",
        "ts-object-type", "tsx-fragment", "tsx-tag-after-an-arrow", "go-receive", "php-open-tag", "ruby-superclass"])
def test_a_change_that_cannot_build_is_never_drawn(tmp_path, name, line):
    (tmp_path / name).write_text(line + "\n")

    assert mutation.sites([tmp_path / name], tmp_path) == []


@pytest.mark.parametrize("name, line, original", [
    ("lib.rs", "        |row| row.get::<_, i64>(0).map(|c| c > 0),", ">"),
    ("lib.rs", "    if changes == 0 {", "=="),
    ("lib.rs", "        || port > 65535", "||"),
    ("lib.rs", "    let ok = a || b;", "||"),
    ("Api.java", "        if (size < limit) {", "<"),
    ("App.tsx", "  const [items, setItems] = useState<Item[]>(rows.length > 3 ? rows : []);", ">"),
    ("main.go", "\tif n < 0 {", "<"),
    ("app.rb", "    halt 422 if title.length < 1", "<"),
], ids=["rust-in-a-closure", "rust-equals", "rust-or-on-its-own-line", "rust-or", "java", "tsx", "go", "ruby"])
def test_a_real_comparison_beside_those_is_still_drawn(tmp_path, name, line, original):
    (tmp_path / name).write_text(line + "\n")

    assert original in [site["original"] for site in mutation.sites([tmp_path / name], tmp_path)]


ledger = _load(ROOT / "scripts" / "loop" / "kpi_ledger.py", "loop_kpi_ledger_base")


def _earlier(tmp_path):
    path = tmp_path / "ledger.csv"
    for number in range(5):
        ledger.append(path, {"run": f"r{number}", "mutation_score": 0.8, "mutation_conclusive": 12,
                             "mutation_tried": 12})
    return path


def test_a_thin_mutation_score_is_not_taken_for_a_weaker_suite(tmp_path):
    path = _earlier(tmp_path)
    row = {"run": "now", "mutation_score": 0.0, "mutation_conclusive": 2, "mutation_tried": 11}

    flagged = ledger.regressions(ledger.append(path, row), row)

    assert flagged == []
    assert ledger.mutation_base(row) == "mutation_score 0 over 2 conclusive change(s) of 11 tried - thin, not compared"


def test_a_weaker_suite_over_enough_changes_is_flagged_with_its_base(tmp_path):
    path = _earlier(tmp_path)
    row = {"run": "now", "mutation_score": 0.4, "mutation_conclusive": 10, "mutation_tried": 12}

    flagged = ledger.regressions(ledger.append(path, row), row)

    assert flagged == ["mutation_score: 0.4 over 10 conclusive change(s) against a 5-run mean of 0.8"]


def test_the_ledger_takes_the_base_from_the_benchmark_s_result(tmp_path):
    (tmp_path / "mutation").mkdir()
    (tmp_path / "mutation" / "r.json").write_text(json.dumps({"score": 1.0, "tried": 11, "inconclusive": 9}))

    row = ledger.with_the_scores({"run": "r"}, tmp_path)

    assert (row["mutation_score"], row["mutation_conclusive"], row["mutation_tried"]) == (1.0, 2, 11)
