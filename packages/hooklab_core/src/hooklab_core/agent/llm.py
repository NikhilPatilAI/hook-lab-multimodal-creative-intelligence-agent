"""LLM calls: models, task routing, rupee pricing, budgets, the call ledger and the prompt cache.

* ``ChatModel`` turns messages into text. ``RecordedModel`` replays recorded responses (the agent
  scenarios), ``NullModel`` means "no LLM" (DEMO_MODE with no key: callers use templates) and
  ``LiteLLMModel`` calls a provider through LiteLLM with fallbacks inside each tier.
* ``LlmService`` wraps a model with the cache, both budgets, the ledger and the tracer. Every
  call, hit, refusal and failure is written to the ledger with its tokens and rupee cost.
"""

from __future__ import annotations

import hashlib
import json
import math
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Final, Literal, NamedTuple, Protocol

from sqlalchemy import Engine, delete, func, insert, select, text

from hooklab_core.agent.prompts import Message
from hooklab_core.agent.tracing import NoopTracer, Tracer
from hooklab_core.config import Settings
from hooklab_core.db.tables import EMBEDDING_DIM, llm_cache, llm_calls
from hooklab_core.retrieval.embed import EmbedderUnavailable

Tier = Literal["cheap", "strong"]
CallStatus = Literal["ok", "error", "budget"]

# USD per million tokens (input, output), from Anthropic's model table (cached 2026-11-03, see
# docs/VERSIONS.md). Haiku's price is for prompts up to 100K tokens; Hook Lab prompts are far
# smaller. A model missing here cannot be routed to, so no call is ever made at an unknown price.
PRICES_USD_PER_MTOK: Final[Mapping[str, tuple[float, float]]] = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    # Azure retail prices API, Global Standard, short context, effective 2026-09 (checked
    # 2026-12-10, docs/VERSIONS.md). Long context costs more; Hook Lab prompts stay short.
    "gpt-6-sol": (2.00, 10.00),
}

# Which tier each task uses (spec section 8).
TASK_TIERS: Final[Mapping[str, Tier]] = {
    "diagnose": "strong",
    "chat": "strong",
    "ask_context": "cheap",
    "classify": "cheap",
}

# Tasks whose answers may come from a near-duplicate prompt (semantic cache). Grounding still
# checks a cached answer against the current report's evidence ids.
SEMANTIC_TASKS: Final = frozenset({"chat"})
SEMANTIC_MIN_SIMILARITY: Final = 0.97


class LlmUnavailable(RuntimeError):
    """No model is configured (DEMO_MODE with no key). Callers use the template."""


class BudgetExceeded(RuntimeError):
    """The call could push the run or the workspace past its rupee budget."""


class LlmFailed(RuntimeError):
    """Every model in the tier failed."""


def base_model(model: str) -> str:
    return model.split("/", 1)[-1]


def cost_inr(model: str, input_tokens: int, output_tokens: int, usd_inr: float) -> float:
    price_in, price_out = PRICES_USD_PER_MTOK[base_model(model)]
    usd = (input_tokens * price_in + output_tokens * price_out) / 1_000_000
    return round(usd * usd_inr, 6)


def estimate_tokens(messages: Sequence[Message]) -> int:
    """A deliberately high estimate (3 characters a token) for the budget check."""
    return math.ceil(sum(len(m["content"]) for m in messages) / 3) + 16 * len(messages)


@dataclass(frozen=True)
class Completion:
    text: str
    model: str
    input_tokens: int
    output_tokens: int


class ChatModel(Protocol):
    available: bool

    def models_for(self, tier: Tier) -> list[str]: ...

    def complete(
        self, task: str, tier: Tier, messages: Sequence[Message], max_tokens: int
    ) -> Completion: ...


class NullModel:
    """No LLM: DEMO_MODE without a key. Every caller falls back to its template."""

    available = False

    def models_for(self, tier: Tier) -> list[str]:
        return []

    def complete(
        self, task: str, tier: Tier, messages: Sequence[Message], max_tokens: int
    ) -> Completion:
        raise LlmUnavailable("no language model is configured")


@dataclass
class RecordedModel:
    """Replays recorded responses per task, in order. Tokens are counted from the text, so the
    ledger and budgets behave as they would live."""

    responses: dict[str, list[str]]
    model: str = "anthropic/claude-sonnet-5-5"
    available: bool = True
    calls: list[tuple[str, list[Message]]] = field(default_factory=list)

    def models_for(self, tier: Tier) -> list[str]:
        return [self.model]

    def complete(
        self, task: str, tier: Tier, messages: Sequence[Message], max_tokens: int
    ) -> Completion:
        queue = self.responses.get(task) or []
        if not queue:
            raise LlmFailed(f"no recorded response left for task {task!r}")
        text_out = queue.pop(0)
        self.calls.append((task, list(messages)))
        return Completion(
            text=text_out,
            model=self.model,
            input_tokens=estimate_tokens(messages),
            output_tokens=max(1, math.ceil(len(text_out) / 4)),
        )


CompletionFn = Callable[..., Any]


class LiteLLMModel:
    """Live calls through LiteLLM. Each tier lists models in order; a model whose provider has no
    key is skipped, and a failing model falls through to the next.

    Run live against Azure AI Foundry ``gpt-6-sol`` (2026-12-10). Sonnet 5.5 and Haiku 5.5
    reject sampling parameters, so none are sent to any provider.
    """

    def __init__(self, settings: Settings, completion: CompletionFn | None = None) -> None:
        self._keys: dict[str, str] = {}
        if settings.anthropic_api_key is not None:
            self._keys["anthropic"] = settings.anthropic_api_key.get_secret_value()
        if settings.gemini_api_key is not None:
            self._keys["gemini"] = settings.gemini_api_key.get_secret_value()
        self._extra: dict[str, dict[str, str]] = {}
        if settings.azure_api_key is not None and settings.azure_api_base:
            self._keys["azure"] = settings.azure_api_key.get_secret_value()
            self._extra["azure"] = {
                "api_base": settings.azure_api_base,
                "api_version": settings.azure_api_version,
            }
        self._tiers: dict[Tier, list[str]] = {
            "cheap": [m for m in settings.llm_cheap_models if self._routable(m)],
            "strong": [m for m in settings.llm_strong_models if self._routable(m)],
        }
        self._completion = completion
        self.available = bool(self._tiers["cheap"] or self._tiers["strong"])

    def _routable(self, model: str) -> bool:
        provider = model.split("/", 1)[0] if "/" in model else ""
        return provider in self._keys and base_model(model) in PRICES_USD_PER_MTOK

    def models_for(self, tier: Tier) -> list[str]:
        return self._tiers[tier] or self._tiers["strong"] or self._tiers["cheap"]

    def complete(
        self, task: str, tier: Tier, messages: Sequence[Message], max_tokens: int
    ) -> Completion:
        completion = self._completion
        if completion is None:
            import litellm

            completion = litellm.completion
        errors: list[str] = []
        for model in self.models_for(tier):
            provider = model.split("/", 1)[0]
            try:
                response = completion(
                    model=model,
                    messages=list(messages),
                    max_tokens=max_tokens,
                    api_key=self._keys[provider],
                    timeout=60,
                    **self._extra.get(provider, {}),
                )
                usage = response["usage"]
                return Completion(
                    text=response["choices"][0]["message"]["content"] or "",
                    model=model,
                    input_tokens=int(usage["prompt_tokens"]),
                    output_tokens=int(usage["completion_tokens"]),
                )
            except Exception as exc:  # try the next model in the tier
                errors.append(f"{model}: {type(exc).__name__}")
        raise LlmFailed("; ".join(errors) or "no model in this tier has a key")


def make_model(settings: Settings) -> ChatModel:
    model = LiteLLMModel(settings)
    return model if model.available else NullModel()


# The ledger.


@dataclass(frozen=True)
class LlmCall:
    workspace_id: uuid.UUID
    run_id: str
    task: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_inr: float
    cached: bool
    status: CallStatus


class Ledger(Protocol):
    def record(self, call: LlmCall) -> None: ...

    def spent_run(self, run_id: str) -> float: ...

    def spent_month(self, workspace_id: uuid.UUID) -> float: ...


@dataclass
class MemoryLedger:
    calls: list[LlmCall] = field(default_factory=list)

    def record(self, call: LlmCall) -> None:
        self.calls.append(call)

    def spent_run(self, run_id: str) -> float:
        return sum(c.cost_inr for c in self.calls if c.run_id == run_id)

    def spent_month(self, workspace_id: uuid.UUID) -> float:
        return sum(c.cost_inr for c in self.calls if c.workspace_id == workspace_id)


class PgLedger:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def record(self, call: LlmCall) -> None:
        with self._engine.begin() as conn:
            conn.execute(
                insert(llm_calls).values(
                    workspace_id=call.workspace_id,
                    run_id=call.run_id,
                    task=call.task,
                    model=call.model,
                    input_tokens=call.input_tokens,
                    output_tokens=call.output_tokens,
                    cost_inr=call.cost_inr,
                    cached=call.cached,
                    status=call.status,
                )
            )

    def spent_run(self, run_id: str) -> float:
        with self._engine.connect() as conn:
            value = conn.execute(
                select(func.coalesce(func.sum(llm_calls.c.cost_inr), 0.0)).where(
                    llm_calls.c.run_id == run_id
                )
            ).scalar_one()
        return float(value)

    def spent_month(self, workspace_id: uuid.UUID) -> float:
        with self._engine.connect() as conn:
            value = conn.execute(
                select(func.coalesce(func.sum(llm_calls.c.cost_inr), 0.0)).where(
                    llm_calls.c.workspace_id == workspace_id,
                    llm_calls.c.created_at >= text("date_trunc('month', now())"),
                )
            ).scalar_one()
        return float(value)


# The prompt cache.


class Embedder(Protocol):
    dim: int

    def embed(self, text_in: str) -> list[float]: ...


class Semantic(NamedTuple):
    """A semantic lookup key: the question's vector, and the hash of everything before the
    question (the report and the conversation). A hit needs both to match."""

    context: str
    vector: list[float]


def context_hash(messages: Sequence[Message]) -> str:
    raw = json.dumps(list(messages[:-1]), sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


@dataclass(frozen=True)
class CacheHit:
    text: str
    input_tokens: int
    output_tokens: int
    similarity: float


class PromptCache(Protocol):
    def get(
        self, key: str, workspace_id: uuid.UUID, task: str, tier: str, semantic: Semantic | None
    ) -> CacheHit | None: ...

    def put(
        self,
        key: str,
        workspace_id: uuid.UUID,
        task: str,
        tier: str,
        prompt: str,
        semantic: Semantic | None,
        completion: Completion,
    ) -> None: ...

    def discard(self, key: str, workspace_id: uuid.UUID) -> None: ...


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


@dataclass
class MemoryCache:
    rows: dict[str, tuple[uuid.UUID, str, str, Semantic | None, Completion]] = field(
        default_factory=dict
    )

    def get(
        self, key: str, workspace_id: uuid.UUID, task: str, tier: str, semantic: Semantic | None
    ) -> CacheHit | None:
        row = self.rows.get(key)
        if row is not None and row[0] == workspace_id:
            c = row[4]
            return CacheHit(c.text, c.input_tokens, c.output_tokens, 1.0)
        if semantic is None:
            return None
        best: tuple[float, Completion] | None = None
        for row_ws, row_task, row_tier, row_sem, completion in self.rows.values():
            if row_ws != workspace_id or row_task != task or row_tier != tier or row_sem is None:
                continue
            if row_sem.context != semantic.context:
                continue
            sim = _cosine(semantic.vector, row_sem.vector)
            if sim >= SEMANTIC_MIN_SIMILARITY and (best is None or sim > best[0]):
                best = (sim, completion)
        if best is None:
            return None
        return CacheHit(best[1].text, best[1].input_tokens, best[1].output_tokens, best[0])

    def put(
        self,
        key: str,
        workspace_id: uuid.UUID,
        task: str,
        tier: str,
        prompt: str,
        semantic: Semantic | None,
        completion: Completion,
    ) -> None:
        self.rows[key] = (workspace_id, task, tier, semantic, completion)

    def discard(self, key: str, workspace_id: uuid.UUID) -> None:
        row = self.rows.get(key)
        if row is not None and row[0] == workspace_id:
            del self.rows[key]


def _vector_literal(values: Sequence[float]) -> str:
    return "[" + ",".join(f"{v:.7g}" for v in values) + "]"


class PgPromptCache:
    """Exact hits by hash; semantic hits by pgvector cosine distance (HNSW index)."""

    def discard(self, key: str, workspace_id: uuid.UUID) -> None:
        with self._engine.begin() as conn:
            conn.execute(
                delete(llm_cache).where(
                    llm_cache.c.key_hash == key, llm_cache.c.workspace_id == workspace_id
                )
            )

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def get(
        self, key: str, workspace_id: uuid.UUID, task: str, tier: str, semantic: Semantic | None
    ) -> CacheHit | None:
        with self._engine.connect() as conn:
            row = conn.execute(
                select(
                    llm_cache.c.response, llm_cache.c.input_tokens, llm_cache.c.output_tokens
                ).where(llm_cache.c.key_hash == key, llm_cache.c.workspace_id == workspace_id)
            ).first()
            if row is not None:
                return CacheHit(row[0], row[1], row[2], 1.0)
            if semantic is None:
                return None
            near = conn.execute(
                text(
                    "SELECT response, input_tokens, output_tokens, "
                    "1 - (embedding <=> CAST(:vec AS vector)) AS similarity "
                    "FROM llm_cache WHERE workspace_id = :ws AND task = :task AND model = :tier "
                    "AND context_hash = :ctx AND embedding IS NOT NULL "
                    "ORDER BY embedding <=> CAST(:vec AS vector) LIMIT 1"
                ),
                {
                    "vec": _vector_literal(semantic.vector),
                    "ctx": semantic.context,
                    "ws": workspace_id,
                    "task": task,
                    "tier": tier,
                },
            ).first()
        if near is None or float(near[3]) < SEMANTIC_MIN_SIMILARITY:
            return None
        return CacheHit(near[0], near[1], near[2], float(near[3]))

    def put(
        self,
        key: str,
        workspace_id: uuid.UUID,
        task: str,
        tier: str,
        prompt: str,
        semantic: Semantic | None,
        completion: Completion,
    ) -> None:
        if semantic is not None and len(semantic.vector) != EMBEDDING_DIM:
            raise ValueError(f"cache embeddings have {EMBEDDING_DIM} dimensions")
        with self._engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO llm_cache (key_hash, workspace_id, task, model, prompt, "
                    "embedding, context_hash, response, input_tokens, output_tokens) VALUES (:key, "
                    ":ws, :task, :tier, :prompt, CAST(:vec AS vector), :ctx, :response, :inp, "
                    ":out) "
                    "ON CONFLICT (key_hash) DO NOTHING"
                ),
                {
                    "key": key,
                    "ws": workspace_id,
                    "task": task,
                    "tier": tier,
                    "prompt": prompt,
                    "vec": None if semantic is None else _vector_literal(semantic.vector),
                    "ctx": None if semantic is None else semantic.context,
                    "response": completion.text,
                    "inp": completion.input_tokens,
                    "out": completion.output_tokens,
                },
            )


CANARY_MASK: Final = "{{CANARY}}"


def _mask_text(text_in: str, canary: str | None) -> str:
    return text_in.replace(canary, CANARY_MASK) if canary else text_in


def _unmask(text_in: str, canary: str | None) -> str:
    return text_in.replace(CANARY_MASK, canary) if canary else text_in


def _mask(messages: Sequence[Message], canary: str | None) -> list[Message]:
    return [{"role": m["role"], "content": _mask_text(m["content"], canary)} for m in messages]


def cache_key(workspace_id: uuid.UUID, task: str, tier: str, messages: Sequence[Message]) -> str:
    """Scoped to one workspace: a cached answer quotes that workspace's video."""
    body = {"ws": str(workspace_id), "task": task, "tier": tier, "messages": list(messages)}
    raw = json.dumps(body, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


@dataclass(frozen=True)
class Budgets:
    run_inr: float
    workspace_month_inr: float


@dataclass(frozen=True)
class LlmResult:
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_inr: float
    cached: bool


class LlmService:
    def __init__(
        self,
        model: ChatModel,
        ledger: Ledger,
        *,
        budgets: Budgets,
        usd_inr: float,
        cache: PromptCache | None = None,
        embedder: Embedder | None = None,
        tracer: Tracer | None = None,
    ) -> None:
        self.model = model
        self.ledger = ledger
        self.budgets = budgets
        self.usd_inr = usd_inr
        self.cache = cache
        self.embedder = embedder
        self.tracer = tracer or NoopTracer()

    @property
    def available(self) -> bool:
        return self.model.available

    def discard(
        self,
        *,
        workspace_id: uuid.UUID,
        task: str,
        messages: Sequence[Message],
        canary: str | None = None,
    ) -> None:
        """Forget a cached answer that failed grounding, so it is never served again."""
        if self.cache is None:
            return
        tier = TASK_TIERS.get(task, "strong")
        self.cache.discard(
            cache_key(workspace_id, task, tier, _mask(messages, canary)), workspace_id
        )

    def _ceiling_inr(self, tier: Tier, input_tokens: int, max_tokens: int) -> float:
        models = self.model.models_for(tier)
        if not models:
            return 0.0
        return max(cost_inr(m, input_tokens, max_tokens, self.usd_inr) for m in models)

    def complete(
        self,
        *,
        workspace_id: uuid.UUID,
        run_id: str,
        task: str,
        messages: Sequence[Message],
        max_tokens: int = 1200,
        canary: str | None = None,
        fresh: bool = False,
    ) -> LlmResult:
        """``canary`` is masked in the cache key and in stored text, so runs share the cache, and
        restored on a hit, so a cached answer that leaked a canary is still caught. ``fresh``
        skips the cache lookup (a retry after a rejected answer must not get it back)."""
        if not self.model.available:
            raise LlmUnavailable("no language model is configured")
        tier = TASK_TIERS.get(task, "strong")
        key = cache_key(workspace_id, task, tier, _mask(messages, canary))
        semantic: Semantic | None = None
        if self.cache is not None and not fresh:
            if self.embedder is not None and task in SEMANTIC_TASKS:
                masked = _mask(messages, canary)
                try:
                    vector = self.embedder.embed(masked[-1]["content"])
                except EmbedderUnavailable:
                    vector = None
                if vector is not None:
                    semantic = Semantic(context_hash(masked), vector)
            hit = self.cache.get(key, workspace_id, task, tier, semantic)
            if hit is not None:
                self.ledger.record(
                    LlmCall(
                        workspace_id,
                        run_id,
                        task,
                        f"cache:{tier}",
                        hit.input_tokens,
                        hit.output_tokens,
                        0.0,
                        True,
                        "ok",
                    )
                )
                self.tracer.generation(
                    run_id=run_id,
                    task=task,
                    model=f"cache:{tier}",
                    input_tokens=hit.input_tokens,
                    output_tokens=hit.output_tokens,
                    cost_inr=0.0,
                    cached=True,
                )
                return LlmResult(
                    _unmask(hit.text, canary),
                    f"cache:{tier}",
                    hit.input_tokens,
                    hit.output_tokens,
                    0.0,
                    True,
                )

        ceiling = self._ceiling_inr(tier, estimate_tokens(messages), max_tokens)
        over_run = self.ledger.spent_run(run_id) + ceiling > self.budgets.run_inr
        over_month = (
            self.ledger.spent_month(workspace_id) + ceiling > self.budgets.workspace_month_inr
        )
        if over_run or over_month:
            self.ledger.record(
                LlmCall(workspace_id, run_id, task, tier, 0, 0, 0.0, False, "budget")
            )
            which = "run" if over_run else "workspace's monthly"
            raise BudgetExceeded(f"this call could exceed the {which} LLM budget")

        try:
            completion = self.model.complete(task, tier, messages, max_tokens)
        except Exception:
            self.ledger.record(LlmCall(workspace_id, run_id, task, tier, 0, 0, 0.0, False, "error"))
            raise
        cost = cost_inr(
            completion.model, completion.input_tokens, completion.output_tokens, self.usd_inr
        )
        self.ledger.record(
            LlmCall(
                workspace_id,
                run_id,
                task,
                completion.model,
                completion.input_tokens,
                completion.output_tokens,
                cost,
                False,
                "ok",
            )
        )
        self.tracer.generation(
            run_id=run_id,
            task=task,
            model=completion.model,
            input_tokens=completion.input_tokens,
            output_tokens=completion.output_tokens,
            cost_inr=cost,
            cached=False,
        )
        if self.cache is not None:
            masked = _mask(messages, canary)
            prompt = json.dumps(masked, ensure_ascii=False)
            stored = replace(completion, text=_mask_text(completion.text, canary))
            self.cache.put(key, workspace_id, task, tier, prompt, semantic, stored)
        return LlmResult(
            completion.text,
            completion.model,
            completion.input_tokens,
            completion.output_tokens,
            cost,
            False,
        )
