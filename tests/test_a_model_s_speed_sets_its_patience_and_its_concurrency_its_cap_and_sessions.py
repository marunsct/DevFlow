"""A model's measured speed sets how long its calls are waited for; what two requests at once really get sets the
parallel cap and the balancer's session scope (DX.6).

Nothing measured these before: the timeout floor was 30 tokens a second whatever the model (the newest runs at a
median of 62, a slower one would be cut off), and two one-slot servers behind a balancer queued both runs'
conversations on one server while the other sat idle, the cap being the slots whatever they gave.
"""
from __future__ import annotations

import pytest

from app import models
from app.graph.workflow import concurrent_requests
from app.models import capabilities, server_profile, steering_job
from app.models.session_header import session_scope
from tests.diagnosis_fakes import Balanced, Everything, model

ADDRESS = "http://model-server:2001/v1"
NAME = "a-model.gguf"


@pytest.fixture(autouse=True)
def _a_fresh_deployment(tmp_path, monkeypatch, run_store):
    # `run_store` empties the runs table: a measured cap is shared by the runs live.
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("MODEL_CALL_GATE_DIR", str(tmp_path / "gate"))
    monkeypatch.setenv("OPENAI_BASE_URL", ADDRESS)
    monkeypatch.setenv("MODEL_NAME", NAME)
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    for name in ("MODEL_SESSION_SCOPE", "MODEL_TOKENS_PER_SECOND", "HARNESS_MAX_PARALLEL", "PROFILE_FROM_DIAGNOSIS"):
        monkeypatch.delenv(name, raising=False)
    # The model card lookups reach the internet; they are not what is measured here.
    monkeypatch.setattr(capabilities, "fill", lambda *a, **k: {})
    server_profile.forget()
    yield
    server_profile.forget()
    try:
        from app.models import diagnosis_profile

        diagnosis_profile.forget()
    except ImportError:
        pass


def _diagnosed_on(monkeypatch, server, slots: int = 2) -> None:
    """The settings page's diagnosis, run against `server`, which says it serves `slots` requests at once."""
    found = server_profile.ServerProfile(slots=slots, model=NAME)
    monkeypatch.setattr(server_profile, "read", lambda *args, **kwargs: found)
    monkeypatch.setattr(models, "build_default_chat_model", lambda *a, **k: model(server, name=NAME, base=ADDRESS))
    steering_job.run()
    assert steering_job.status()["status"] == "idle", steering_job.status()


def test_a_slow_model_is_waited_for_as_long_as_its_measured_speed_needs(monkeypatch):
    """20 tokens a second: the largest legitimate reply, 13,000 tokens, needs 650 s, not the 433 s of 30 a second."""
    _diagnosed_on(monkeypatch, Balanced(Everything(), rate=20.0, seconds=0.0))

    assert models._tokens_per_second() == 20.0
    assert models._request_timeout() >= 650


def test_a_fast_model_keeps_the_default_floor(monkeypatch):
    """A floor only ever lowered: 90 tokens a second measured leaves 30, so no call is cut off sooner."""
    _diagnosed_on(monkeypatch, Balanced(Everything(), rate=90.0, seconds=0.0))

    assert models._tokens_per_second() == models.DEFAULT_MIN_TOKENS_PER_SECOND


def test_two_conversations_that_land_on_one_server_make_sessions_per_request(monkeypatch):
    """The balancer kept both conversations on the first server; fresh sessions spread over both."""
    monkeypatch.setenv("PROFILE_FROM_DIAGNOSIS", "on")
    _diagnosed_on(monkeypatch, Balanced(Everything(), servers=2, slots=1))

    assert session_scope() == "request"
    assert concurrent_requests() == 2


def test_the_owner_s_session_scope_wins_over_the_measured_one(monkeypatch):
    monkeypatch.setenv("PROFILE_FROM_DIAGNOSIS", "on")
    monkeypatch.setenv("MODEL_SESSION_SCOPE", "conversation")
    _diagnosed_on(monkeypatch, Balanced(Everything(), servers=2, slots=1))

    assert session_scope() == "conversation"


def test_a_second_slot_that_adds_nothing_holds_the_parallel_cap_at_one(monkeypatch):
    """The server says two slots but answers one request at a time: two at once take twice as long."""
    monkeypatch.setenv("PROFILE_FROM_DIAGNOSIS", "on")
    _diagnosed_on(monkeypatch, Balanced(Everything(), servers=1, slots=1), slots=2)

    assert concurrent_requests() == 1


def test_with_the_switch_off_the_cap_and_scope_stay_at_their_defaults(monkeypatch):
    monkeypatch.setenv("PROFILE_FROM_DIAGNOSIS", "off")
    _diagnosed_on(monkeypatch, Balanced(Everything(), servers=1, slots=1), slots=2)

    assert concurrent_requests() == 2
    assert session_scope() == "conversation"


def test_the_owner_s_value_on_the_settings_page_applies_with_the_switch_off(monkeypatch):
    from app.models import diagnosis_profile, diagnostics

    monkeypatch.setenv("PROFILE_FROM_DIAGNOSIS", "off")
    _diagnosed_on(monkeypatch, Balanced(Everything(), servers=2, slots=1))
    diagnosis_profile.set_override(NAME, "parallel_cap", 1)
    diagnostics.apply(model(None, name=NAME, base=ADDRESS), diagnostics.recorded(NAME))

    assert concurrent_requests() == 1
    rows = {row["id"]: row for row in steering_job.view()["profile"]["fields"]}
    assert rows["parallel_cap"]["override"] == 1 and rows["parallel_cap"]["measured"] == 2


def test_a_run_using_the_server_leaves_the_speed_not_measured(monkeypatch):
    """Company spoils a speed: with another run's call in flight on the server, nothing is kept from it."""
    from app.models import call_gate, diagnosis_profile, speed_profile

    found = server_profile.ServerProfile(slots=2, model=NAME)
    monkeypatch.setattr(server_profile, "read", lambda *args, **kwargs: found)
    server_profile.record()
    with call_gate.a_model_call(ADDRESS):
        fields = speed_profile.measure(model(Balanced(Everything(), rate=20.0, seconds=0.0), base=ADDRESS), NAME)

    assert fields == {}
    assert "a run was using" in diagnosis_profile.recorded(NAME)["speed"]["speed"]["not_measured"]


def test_the_cap_reads_every_step_not_only_up_to_the_first_small_one():
    """Measured: 138, 276, 319 and 406 tokens a second at 1 to 4 at once. 3 gains 1.16 times over 2; 4 gains 1.47."""
    from app.models.speed_profile import cap_from

    assert cap_from({1: 138.0, 2: 276.0, 3: 319.0, 4: 406.0}) == 4
    assert cap_from({1: 138.0, 2: 276.0, 3: 290.0, 4: 300.0}) == 2


def _kept_with_the_old_cap(slots: int = 4) -> None:
    """A profile the concurrency probe kept on a four-slot server, its cap set by the rule that stopped at 3."""
    from app.models import diagnosis_profile, speed_profile

    server_profile._RECORDED = server_profile.ServerProfile(slots=slots, model=NAME)
    diagnosis_profile.keep(NAME, {"parallel_cap": {"value": 2, "confidence": "likely", "evidence": "measured"},
                                  "timeout_floor": {"value": 60.0, "confidence": "likely", "evidence": "measured"}},
                           {speed_profile.RAW_KEY: {"speed": {"floor": 60.0},
                                                    "concurrency": {"throughput": {1: 138.0, 2: 276.0, 3: 319.0,
                                                                                   4: 406.0}, "slots": slots}}})


def _running(store, *names: str) -> None:
    from app.server.runner import RunRecord

    for name in names:
        store.save(RunRecord(run_id=name, thread_id=f"t-{name}", document_names=[], document_paths=[],
                             status="running"))


def _started_a_run() -> None:
    """What a run's start does with a kept speed profile: read again, then applied (`tasks`)."""
    from app.models import diagnostics, speed_profile

    served = model(None, name=NAME, base=ADDRESS)
    speed_profile.measure_if_new(served)
    diagnostics.apply(served, diagnostics.recorded(NAME))


def test_one_live_run_sends_all_four_and_two_live_runs_two_each(monkeypatch, run_store):
    monkeypatch.setenv("PROFILE_FROM_DIAGNOSIS", "on")
    _kept_with_the_old_cap()
    _running(run_store, "run-one")
    _started_a_run()

    assert concurrent_requests() == 4

    _running(run_store, "run-two")
    assert concurrent_requests() == 2


def test_the_owner_s_cap_is_not_shared_out_by_the_live_runs(monkeypatch, run_store):
    from app.models import diagnosis_profile

    monkeypatch.setenv("PROFILE_FROM_DIAGNOSIS", "on")
    _kept_with_the_old_cap()
    diagnosis_profile.set_override(NAME, "parallel_cap", 3)
    _running(run_store, "run-one", "run-two")
    _started_a_run()

    assert concurrent_requests() == 3


def test_with_the_switch_off_live_runs_leave_the_slots_wave(monkeypatch, run_store):
    monkeypatch.setenv("PROFILE_FROM_DIAGNOSIS", "off")
    _kept_with_the_old_cap()
    _running(run_store, "run-one", "run-two")
    _started_a_run()

    assert concurrent_requests() == 4
