"""Each score names the model the run ran on, and reports its locked suite's pass rate beside the hidden score.

Owner, 2026-11-04: store the model a run ran on. A hidden score with no model beside it could not be compared across
models; the run's record keeps the model's non-secret settings and the score takes the name, the endpoint and the
provider from there.

Plan item 21: a run whose own suite passes far more than the hidden tests do measured itself on a weaker standard than
the one it is judged by; the score alone cannot show that, so the gap is reported.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

SCORE = Path(__file__).resolve().parents[1] / "scripts" / "bench" / "score.py"


def _score_module():
    spec = importlib.util.spec_from_file_location("bench_score", SCORE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_model_name_endpoint_and_provider_come_from_the_run_s_record():
    last = json.dumps({"LLM_PROVIDER": "local", "OPENAI_BASE_URL": "http://host.docker.internal:8888/v1",
                       "OPENAI_MODEL": "unsloth/Qwen3.6-35B-A3B-MTP-GGUF", "MODEL_CONTEXT_WINDOW": "180000"})
    assert _score_module().the_model(last) == {
        "model": "unsloth/Qwen3.6-35B-A3B-MTP-GGUF", "endpoint": "host.docker.internal:8888", "provider": "local",
    }


def test_no_record_or_no_model_names_nothing():
    module = _score_module()
    assert module.the_model("") == {}
    assert module.the_model("not json") == {}
    assert module.the_model(json.dumps({"OPENAI_BASE_URL": "http://h:1/v1"})) == {}


def test_the_gap_is_visible_less_hidden():
    module = _score_module()
    found = module.visible_and_hidden({"score": 0.556, "harness": {"locked_passed": 12, "locked_failed": 0}})
    assert found == {"visible_score": 1.0, "visible_hidden_gap": 0.444}


def test_an_unscored_run_or_an_empty_suite_reports_none():
    module = _score_module()
    assert module.visible_and_hidden({"score": 1.0, "unscored": True, "harness": {"locked_passed": 3}}) == {}
    assert module.visible_and_hidden({"score": 1.0, "harness": {}}) == {}
