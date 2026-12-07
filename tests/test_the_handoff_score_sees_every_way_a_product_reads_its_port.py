"""The handoff score sees a port read as Rust reads it and as a Spring configuration names it (found on the sweep).

Measured on the language sweep: notes-api-rust (`env::var("PORT")`) and notes-api-java (`server.port=${PORT:8080}` in
`application.properties`) both read the port and both lost the handoff point for not reading it.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _reads_its_port(tmp_path, relative, text) -> bool:
    spec = importlib.util.spec_from_file_location("bench_score_port", ROOT / "scripts" / "bench" / "score.py")
    score = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(score)
    (tmp_path / "start.sh").write_text("#!/bin/sh\nexec ./run\n")
    target = tmp_path / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)
    return score.handoff(tmp_path)["handoff"]["start_reads_its_port"]


@pytest.mark.parametrize("relative,text", [
    ("src/main.rs", 'let port = env::var("PORT").unwrap_or_else(|_| "3000".into());\n'),
    ("src/main/resources/application.properties", "server.port=${PORT:8080}\n"),
    ("src/App/Program.cs", 'var port = Environment.GetEnvironmentVariable("PORT") ?? "5000";\n'),
    ("app.rb", "port = ENV.fetch('PORT', 4567)\n"),
    ("lib/app.ex", 'port = System.get_env("PORT") || "4000"\n'),
], ids=["rust", "spring", "dotnet", "ruby", "elixir"])
def test_a_product_reading_the_port_counts(tmp_path, relative, text):
    assert _reads_its_port(tmp_path, relative, text) is True


def test_a_product_that_reads_no_port_still_does_not_count(tmp_path):
    assert _reads_its_port(tmp_path, "src/main.rs", "let port = 3000;\n") is False
