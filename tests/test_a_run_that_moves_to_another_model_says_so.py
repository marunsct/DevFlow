"""A run that follows the model settings says in its transcript when it moves to another model.

Measured: a run on a hosted model was let follow the settings mid-run; its next request went to the self-hosted
model the settings named, and nothing in its transcript said so - the change was found only by reading which model
answered each call.
"""
from __future__ import annotations

from app.models import model_pin

RUN = "run-moves"
HOSTED = {"LLM_PROVIDER": "anthropic", "OPENAI_BASE_URL": "https://api.hosted.example", "OPENAI_MODEL": "hosted-model"}
LOCAL = {"LLM_PROVIDER": "local", "OPENAI_BASE_URL": "http://host.docker.internal:4001/v1", "OPENAI_MODEL": "local-model"}


class _Store:
    def __init__(self, last):
        self.last = dict(last)

    def set_model_last(self, run_id, snapshot):
        self.last = dict(snapshot)
        return True


def _world(monkeypatch, last, settings):
    from app.observability import transcript
    from app.server import runtime_settings

    noted: list = []
    monkeypatch.setattr(model_pin, "_store", lambda: _Store(last))
    monkeypatch.setattr(runtime_settings, "global_model_snapshot", lambda: dict(settings))
    monkeypatch.setattr(transcript, "record", lambda run_id, stage, kind, **fields: noted.append((run_id, kind, fields)))
    model_pin.forget()
    return noted


def test_a_move_to_another_model_is_noted_with_both_models(monkeypatch):
    noted = _world(monkeypatch, HOSTED, LOCAL)

    model_pin.note_ran_on(RUN, model_pin.ModelState(False, HOSTED))

    assert [(run, kind) for run, kind, _ in noted] == [(RUN, "model_changed")]
    fields = noted[0][2]
    assert fields["was"] == {"model": "hosted-model", "endpoint": "api.hosted.example"}
    assert fields["now"] == {"model": "local-model", "endpoint": "host.docker.internal:4001"}


def test_nothing_is_noted_when_the_model_is_the_same_or_first_recorded(monkeypatch):
    noted = _world(monkeypatch, {}, LOCAL)
    model_pin.note_ran_on(RUN, model_pin.ModelState(False, {}))
    model_pin.note_ran_on(RUN, model_pin.ModelState(False, LOCAL))
    model_pin.note_ran_on(RUN, model_pin.ModelState(True, HOSTED))

    assert noted == []
