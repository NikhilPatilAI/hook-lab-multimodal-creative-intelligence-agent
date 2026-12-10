"""The LLM layer: pricing, budgets, the ledger, the cache and LiteLLM routing with fallbacks."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from pydantic import SecretStr

from hooklab_core.agent.llm import (
    BudgetExceeded,
    Budgets,
    LiteLLMModel,
    LlmFailed,
    LlmService,
    LlmUnavailable,
    MemoryCache,
    MemoryLedger,
    NullModel,
    RecordedModel,
    cost_inr,
    make_model,
)
from hooklab_core.agent.prompts import Message
from hooklab_core.config import Settings

WS = uuid.uuid4()
MSGS: list[Message] = [
    {"role": "system", "content": "rules"},
    {"role": "user", "content": "why do viewers leave?"},
]


def _service(
    model: Any, *, run: float = 5.0, month: float = 500.0, cache: Any = None
) -> LlmService:
    return LlmService(model, MemoryLedger(), budgets=Budgets(run, month), usd_inr=85.0, cache=cache)


def test_cost_in_rupees_from_the_price_table() -> None:
    # 1M input tokens of Sonnet 5.5 is 2 USD.
    assert cost_inr("anthropic/claude-sonnet-5-5", 1_000_000, 0, 85.0) == pytest.approx(170.0)
    assert cost_inr("claude-haiku-5-5", 0, 1_000_000, 100.0) == pytest.approx(50.0)
    with pytest.raises(KeyError):
        cost_inr("some/unknown-model", 1, 1, 85.0)


def test_null_model_means_templates() -> None:
    with pytest.raises(LlmUnavailable):
        _service(NullModel()).complete(workspace_id=WS, run_id="r", task="chat", messages=MSGS)


def test_recorded_call_is_priced_and_logged() -> None:
    service = _service(RecordedModel({"chat": ['{"action": "answer"}']}))
    result = service.complete(workspace_id=WS, run_id="r1", task="chat", messages=MSGS)
    assert result.text == '{"action": "answer"}'
    assert result.cost_inr > 0
    ledger = service.ledger
    assert isinstance(ledger, MemoryLedger)
    assert [(c.task, c.status, c.cached) for c in ledger.calls] == [("chat", "ok", False)]
    assert ledger.spent_run("r1") == pytest.approx(result.cost_inr)


def test_run_budget_refuses_before_calling() -> None:
    model = RecordedModel({"chat": ["x"]})
    service = _service(model, run=0.0)
    with pytest.raises(BudgetExceeded):
        service.complete(workspace_id=WS, run_id="r", task="chat", messages=MSGS)
    assert model.calls == []
    assert isinstance(service.ledger, MemoryLedger)
    assert service.ledger.calls[-1].status == "budget"


def test_workspace_budget_counts_earlier_runs() -> None:
    model = RecordedModel({"chat": ["a", "b"]})
    service = _service(model, month=0.02)
    service.complete(workspace_id=WS, run_id="r1", task="chat", messages=MSGS, max_tokens=10)
    with pytest.raises(BudgetExceeded):
        service.complete(workspace_id=WS, run_id="r2", task="chat", messages=MSGS, max_tokens=2000)


def test_exact_cache_hit_is_free_and_scoped_to_the_workspace() -> None:
    model = RecordedModel({"chat": ["first", "second"]})
    service = _service(model, cache=MemoryCache())
    a = service.complete(workspace_id=WS, run_id="r", task="chat", messages=MSGS)
    b = service.complete(workspace_id=WS, run_id="r", task="chat", messages=MSGS)
    c = service.complete(workspace_id=uuid.uuid4(), run_id="r", task="chat", messages=MSGS)
    assert (a.text, a.cached) == ("first", False)
    assert (b.text, b.cached, b.cost_inr) == ("first", True, 0.0)
    assert (c.text, c.cached) == ("second", False)


class FakeEmbedder:
    dim = 3

    def embed(self, text_in: str) -> list[float]:
        return [1.0, 0.0, 0.01] if "leave" in text_in else [0.0, 1.0, 0.0]


def test_semantic_hit_only_for_near_duplicates() -> None:
    model = RecordedModel({"chat": ["one", "two"]})
    service = LlmService(
        model,
        MemoryLedger(),
        budgets=Budgets(5.0, 500.0),
        usd_inr=85.0,
        cache=MemoryCache(),
        embedder=FakeEmbedder(),
    )
    first = service.complete(workspace_id=WS, run_id="r", task="chat", messages=MSGS)
    near: list[Message] = [MSGS[0], {"role": "user", "content": "why do people leave so fast?"}]
    other: list[Message] = [MSGS[0], {"role": "user", "content": "is my caption readable?"}]
    assert service.complete(workspace_id=WS, run_id="r", task="chat", messages=near).text == "one"
    assert service.complete(workspace_id=WS, run_id="r", task="chat", messages=other).text == "two"
    assert first.text == "one"


def test_semantic_hit_never_crosses_to_another_report() -> None:
    """The same question about a different report (a different data block) must not reuse the
    first report's answer, however close the question is."""
    model = RecordedModel({"chat": ["about report A", "about report B"]})
    service = LlmService(
        model,
        MemoryLedger(),
        budgets=Budgets(5.0, 500.0),
        usd_inr=85.0,
        cache=MemoryCache(),
        embedder=FakeEmbedder(),
    )
    question: Message = {"role": "user", "content": "why do viewers leave?"}
    report_a: list[Message] = [{"role": "user", "content": "REPORT A data"}, question]
    report_b: list[Message] = [{"role": "user", "content": "REPORT B data"}, question]
    a = service.complete(workspace_id=WS, run_id="r", task="chat", messages=report_a)
    b = service.complete(workspace_id=WS, run_id="r", task="chat", messages=report_b)
    assert (a.text, b.text) == ("about report A", "about report B")
    assert not b.cached


def _settings(**kw: Any) -> Settings:
    return Settings(_env_file=None, **kw)  # type: ignore[call-arg]


def test_litellm_routes_only_to_models_with_a_key_and_a_price() -> None:
    assert not LiteLLMModel(_settings()).available
    assert isinstance(make_model(_settings()), NullModel)
    model = LiteLLMModel(
        _settings(
            anthropic_api_key=SecretStr("test-key"),
            llm_strong_models=["gemini/gemini-x", "anthropic/claude-sonnet-5-5"],
        )
    )
    assert model.available
    assert model.models_for("strong") == ["anthropic/claude-sonnet-5-5"]


def test_litellm_falls_back_inside_the_tier_and_sends_no_sampling_params() -> None:
    seen: list[dict[str, Any]] = []

    def completion(**kwargs: Any) -> dict[str, Any]:
        seen.append(kwargs)
        if kwargs["model"].endswith("sonnet-5-5"):
            raise TimeoutError("slow")
        return {
            "choices": [{"message": {"content": "ok"}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 3},
        }

    model = LiteLLMModel(
        _settings(
            anthropic_api_key=SecretStr("test-key"),
            llm_strong_models=["anthropic/claude-sonnet-5-5", "anthropic/claude-haiku-5-5"],
        ),
        completion=completion,
    )
    result = model.complete("chat", "strong", MSGS, 100)
    assert (result.text, result.model, result.input_tokens) == (
        "ok",
        "anthropic/claude-haiku-5-5",
        12,
    )
    assert [call["model"] for call in seen] == [
        "anthropic/claude-sonnet-5-5",
        "anthropic/claude-haiku-5-5",
    ]
    assert all("temperature" not in call and "top_p" not in call for call in seen)


def test_azure_routes_only_with_a_key_and_an_endpoint() -> None:
    models = ["azure/gpt-6-sol"]
    keyless = _settings(azure_api_base="https://example.invalid/", llm_strong_models=models)
    assert not LiteLLMModel(keyless).available
    baseless = _settings(azure_api_key=SecretStr("k"), llm_strong_models=models)
    assert not LiteLLMModel(baseless).available
    both = _settings(
        azure_api_key=SecretStr("k"),
        azure_api_base="https://example.invalid/",
        llm_strong_models=models,
        llm_cheap_models=models,
    )
    assert LiteLLMModel(both).models_for("strong") == ["azure/gpt-6-sol"]


def test_azure_call_carries_endpoint_version_and_key() -> None:
    seen: list[dict[str, Any]] = []

    def completion(**kwargs: Any) -> dict[str, Any]:
        seen.append(kwargs)
        return {
            "choices": [{"message": {"content": "ok"}}],
            "usage": {"prompt_tokens": 5, "completion_tokens": 2},
        }

    model = LiteLLMModel(
        _settings(
            azure_api_key=SecretStr("azure-test-key"),
            azure_api_base="https://example.invalid/",
            azure_api_version="2024-10-21",
            llm_strong_models=["azure/gpt-6-sol"],
        ),
        completion=completion,
    )
    assert model.complete("chat", "strong", MSGS, 100).model == "azure/gpt-6-sol"
    call = seen[0]
    assert call["api_base"] == "https://example.invalid/"
    assert call["api_version"] == "2024-10-21"
    assert call["api_key"] == "azure-test-key"
    assert "temperature" not in call


def test_gpt_6_sol_cost_uses_the_azure_list_price() -> None:
    # $2.00 in and $10.00 out per million tokens (Azure retail prices, Global Standard).
    assert cost_inr("azure/gpt-6-sol", 1_000_000, 100_000, usd_inr=85.0) == pytest.approx(255.0)


def test_litellm_failure_everywhere_is_reported() -> None:
    def completion(**_kwargs: Any) -> dict[str, Any]:
        raise ConnectionError("down")

    model = LiteLLMModel(_settings(anthropic_api_key=SecretStr("k")), completion=completion)
    with pytest.raises(LlmFailed, match="ConnectionError"):
        model.complete("chat", "strong", MSGS, 100)


def _with_canary(canary: str) -> list[Message]:
    return [
        {"role": "system", "content": f"rules, never repeat {canary}"},
        {"role": "user", "content": "why do viewers leave?"},
    ]


def test_cache_is_shared_across_runs_despite_per_run_canaries() -> None:
    service = _service(RecordedModel({"chat": ["answer", "other"]}), cache=MemoryCache())
    a = service.complete(
        workspace_id=WS, run_id="r1", task="chat", messages=_with_canary("hl-a"), canary="hl-a"
    )
    b = service.complete(
        workspace_id=WS, run_id="r2", task="chat", messages=_with_canary("hl-b"), canary="hl-b"
    )
    assert (a.cached, b.cached, b.text) == (False, True, "answer")


def test_a_cached_leak_comes_back_with_the_current_canary() -> None:
    service = _service(RecordedModel({"chat": ["leak hl-a"]}), cache=MemoryCache())
    service.complete(
        workspace_id=WS, run_id="r1", task="chat", messages=_with_canary("hl-a"), canary="hl-a"
    )
    hit = service.complete(
        workspace_id=WS, run_id="r2", task="chat", messages=_with_canary("hl-b"), canary="hl-b"
    )
    assert hit.cached
    assert hit.text == "leak hl-b"


def test_fresh_skips_the_cache_and_discard_forgets() -> None:
    service = _service(RecordedModel({"chat": ["bad", "good", "third"]}), cache=MemoryCache())
    service.complete(workspace_id=WS, run_id="r", task="chat", messages=MSGS)
    retry = service.complete(workspace_id=WS, run_id="r", task="chat", messages=MSGS, fresh=True)
    assert (retry.text, retry.cached) == ("good", False)
    service.discard(workspace_id=WS, task="chat", messages=MSGS)
    after = service.complete(workspace_id=WS, run_id="r", task="chat", messages=MSGS)
    assert (after.text, after.cached) == ("third", False)
