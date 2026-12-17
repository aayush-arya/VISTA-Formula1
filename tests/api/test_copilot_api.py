"""Copilot chat endpoint over the committed SYNTHETIC demo bundle. The 'mock' provider is a
rule-based stand-in, not a language model. No network."""
import json

import pytest
from fastapi.testclient import TestClient
from vista_api.copilot_service import fit_for_copilot, holdout_race_id
from vista_api.deps import (
    _cached_choice,
    get_copilot_tools,
    get_provider_choice,
    get_repo,
    get_settings,
)
from vista_api.main import app
from vista_api.providers import ProviderChoice
from vista_api.repository import DemoRepository
from vista_api.schemas import RaceSummary
from vista_api.settings import ROOT, Settings

from vista.copilot.provider import ProviderError, QuotaExhaustedError, ScriptedProvider
from vista.copilot.types import ProviderResponse, ToolCall

RACE = "2099_Demo_Grand_Prix"


@pytest.fixture
def client():
    settings = Settings("demo", ROOT / "demo_bundle", ROOT / "data" / "none", ROOT / "footage_none")
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_repo] = lambda: DemoRepository(settings.demo_dir)
    app.dependency_overrides.pop(get_copilot_tools, None)
    yield TestClient(app)
    app.dependency_overrides.clear()


def events(response) -> list[tuple[str, dict]]:
    out = []
    for block in response.text.strip().split("\n\n"):
        name, data = block.split("\n", 1)
        assert name.startswith("event: ") and data.startswith("data: ")
        out.append((name[len("event: "):], json.loads(data[len("data: "):])))
    return out


def chat(client, **body):
    payload = {"race_id": RACE, "lap": 10, "driver": "BRV", "question": "Can cars overtake behind "
               "the safety car?"} | body
    return client.post("/copilot/chat", json=payload)


def test_stream_has_the_documented_events_and_ends_with_exactly_one_done(client):
    res = chat(client)
    assert res.status_code == 200 and res.headers["content-type"].startswith("text/event-stream")
    evs = events(res)
    names = [n for n, _ in evs]
    assert names[0] == "tool_call" and names[-1] == "done" and names.count("done") == 1
    assert {"tool_result", "citation", "token"} <= set(names)
    for name, data in evs:
        assert data["type"] == name


def test_done_event_labels_the_mock_and_the_answer_equals_the_streamed_tokens(client):
    evs = events(chat(client))
    done = evs[-1][1]
    assert done["is_mock"] is True and done["provider"] == "mock-rule-based"
    assert done["stop_reason"] == "answer" and done["violations"] == []
    assert "".join(d["text"] for n, d in evs if n == "token") == done["answer"]
    cites = [d for n, d in evs if n == "citation"]
    assert cites and all(c["synthetic"] for c in cites)


def test_tool_results_carry_latency_and_the_state_numbers(client):
    evs = events(chat(client, question="How far behind is my driver?"))
    result = next(d for n, d in evs if n == "tool_result" and d["name"] == "get_race_state")
    assert result["ok"] and result["latency_s"] >= 0
    assert result["data"]["focus"]["driver"] == "BRV"


def test_unknown_race_with_nothing_else_to_retrieve_abstains_with_the_reason(client):
    done = events(chat(client, race_id="nope", question="How far behind is my driver?"))[-1][1]
    assert done["stop_reason"] == "abstained" and "unknown race" in done["answer"]


def test_unknown_race_still_answers_the_rules_part_and_reports_the_error(client):
    done = events(chat(client, race_id="nope"))[-1][1]
    assert done["stop_reason"] == "answer"
    assert "returned an error" in done["answer"] and "[rule:2099:D5.2]" in done["answer"]


@pytest.mark.parametrize("body", [{"question": "x"}, {"lap": 0}, {"question": "y" * 501}])
def test_invalid_requests_are_rejected_with_422(client, body):
    assert chat(client, **body).status_code == 422


def test_openapi_documents_the_event_schemas(client):
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    assert {"TokenEventOut", "ToolCallEventOut", "ToolResultEventOut", "CitationEventOut",
            "ErrorEventOut", "CopilotInfo",
            "DoneEventOut", "ChatRequest"} <= set(schemas)


class _Repo:
    is_demo = True

    def __init__(self, repo: DemoRepository) -> None:
        self._r = repo

    def list_races(self) -> list[RaceSummary]:
        return self._r.list_races()

    def get_laps(self, race_id: str):
        return self._r.get_laps(race_id)


def test_the_degradation_model_never_trains_on_the_held_out_race():
    repo = _Repo(DemoRepository(ROOT / "demo_bundle"))
    assert fit_for_copilot(repo, holdout=None).trained_on == [RACE]  # type: ignore[arg-type, union-attr]
    assert fit_for_copilot(repo, holdout=RACE) is None  # type: ignore[arg-type]


def test_holdout_is_read_from_the_races_config():
    settings = Settings("demo", ROOT / "demo_bundle", ROOT / "none", ROOT / "none")
    assert holdout_race_id(settings) == "2023_British_Grand_Prix"


# ---- provider selection (done on the server, never by the request) ----------------------------


def use_provider(provider) -> None:
    """Make the API answer with `provider`, labelled as a real (non-mock) model."""
    app.dependency_overrides[get_provider_choice] = lambda: ProviderChoice(
        "gemini", "test-model", False, True, lambda: provider
    )


class Raising:
    name, is_mock = "gemini:test-model", False

    def __init__(self, exc: Exception) -> None:
        self.exc = exc

    def complete(self, messages, tools):
        raise self.exc


def test_info_reports_the_mock_by_default(client):
    info = client.get("/copilot/info").json()
    assert info == {
        "provider": "mock", "model": None, "is_mock": True, "available": True,
        "detail": None, "sends_prompts_off_device": False,
    }


def test_info_says_why_a_real_provider_is_unavailable_without_echoing_any_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    _cached_choice.cache_clear()
    settings = Settings(
        "demo", ROOT / "demo_bundle", ROOT / "data" / "none", ROOT / "footage_none",
        copilot_provider="gemini",
    )
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        info = TestClient(app).get("/copilot/info").json()
    finally:
        app.dependency_overrides.clear()
    assert info["provider"] == "gemini" and info["available"] is False
    assert "GEMINI_API_KEY" in info["detail"] and info["sends_prompts_off_device"] is True


def test_chat_returns_503_when_the_selected_provider_is_not_configured(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    _cached_choice.cache_clear()
    settings = Settings(
        "demo", ROOT / "demo_bundle", ROOT / "data" / "none", ROOT / "footage_none",
        copilot_provider="gemini",
    )
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_repo] = lambda: DemoRepository(settings.demo_dir)
    try:
        res = chat(TestClient(app))
    finally:
        app.dependency_overrides.clear()
    assert res.status_code == 503 and "GEMINI_API_KEY" in res.json()["detail"]


def test_a_request_cannot_choose_the_provider(client):
    res = chat(client, provider="gemini")  # an unknown field is ignored, not obeyed
    assert events(res)[-1][1]["provider"] == "mock-rule-based"


def test_quota_exhaustion_is_a_single_error_event_and_no_done(client):
    use_provider(Raising(QuotaExhaustedError("Daily free quota reached. Try again after midnight.")))
    evs = events(chat(client))
    assert [n for n, _ in evs] == ["error"]
    assert evs[0][1]["kind"] == "quota" and "midnight" in evs[0][1]["message"]


def test_other_provider_failures_are_labelled_provider(client):
    use_provider(Raising(ProviderError("API key not valid")))
    evs = events(chat(client))
    assert [n for n, _ in evs] == ["error"] and evs[0][1]["kind"] == "provider"


def test_a_real_provider_is_labelled_not_mock_and_still_goes_through_the_guardrails(client):
    # Ungrounded: no tool was called, yet the draft states a number. The guardrails must refuse it.
    use_provider(ScriptedProvider(
        [ProviderResponse(content="BRV is 3.2 s behind.")] * 3,
        name="gemini:test-model", is_mock=False,
    ))
    done = events(chat(client))[-1][1]
    assert done["type"] == "done" and done["is_mock"] is False
    assert done["provider"] == "gemini:test-model" and done["stop_reason"] == "abstained"
    assert "3.2" not in done["answer"]


def test_a_real_provider_answer_that_uses_only_tool_numbers_passes(client):
    use_provider(ScriptedProvider(
        [
            ProviderResponse(tool_calls=(ToolCall("1", "get_race_state",
                                                  {"race_id": RACE, "lap": 10, "driver": "BRV"}),)),
            ProviderResponse(content="Lap 10 data was retrieved."),
        ],
        name="gemini:test-model", is_mock=False,
    ))
    evs = events(chat(client))
    done = evs[-1][1]
    assert done["stop_reason"] == "answer" and done["is_mock"] is False
    assert "tool_call" in [n for n, _ in evs] and "tool_result" in [n for n, _ in evs]
