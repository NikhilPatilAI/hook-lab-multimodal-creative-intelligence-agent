"""Tracing: Langfuse when its keys are set, a no-op otherwise (DEMO_MODE needs no account).

The trace panel in the app does not depend on this: it reads the run's own trace, stored with
the agent state in Postgres. Langfuse is for operators.
"""

from __future__ import annotations

import logging
from typing import Any, Protocol

from hooklab_core.config import Settings

log = logging.getLogger(__name__)


class Tracer(Protocol):
    def generation(
        self,
        *,
        run_id: str,
        task: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        cost_inr: float,
        cached: bool,
    ) -> None: ...

    def tool(self, *, run_id: str, tool: str, status: str, duration_ms: int) -> None: ...


class NoopTracer:
    def generation(self, **_kwargs: Any) -> None:
        return None

    def tool(self, **_kwargs: Any) -> None:
        return None


class LangfuseTracer:
    """TODO(blocked: keys): built against langfuse 5.3, not yet run against a live project.

    Only ids, model names, token counts and costs are sent, never prompts or video text."""

    def __init__(self, settings: Settings) -> None:
        from langfuse import Langfuse

        if settings.langfuse_public_key is None or settings.langfuse_secret_key is None:
            raise ValueError("Langfuse needs both keys")
        self._client = Langfuse(
            public_key=settings.langfuse_public_key.get_secret_value(),
            secret_key=settings.langfuse_secret_key.get_secret_value(),
            host=settings.langfuse_host,
        )

    def generation(
        self,
        *,
        run_id: str,
        task: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        cost_inr: float,
        cached: bool,
    ) -> None:
        try:
            span = self._client.start_observation(
                name=f"llm.{task}",
                as_type="generation",
                model=model,
                metadata={"run_id": run_id, "cached": cached, "cost_inr": cost_inr},
                usage_details={"input": input_tokens, "output": output_tokens},
            )
            span.end()
        except Exception:  # tracing must never break a run
            log.warning("langfuse generation export failed", exc_info=True)

    def tool(self, *, run_id: str, tool: str, status: str, duration_ms: int) -> None:
        try:
            span = self._client.start_observation(
                name=f"tool.{tool}",
                as_type="tool",
                metadata={"run_id": run_id, "status": status, "duration_ms": duration_ms},
            )
            span.end()
        except Exception:
            log.warning("langfuse tool export failed", exc_info=True)


def make_tracer(settings: Settings) -> Tracer:
    if settings.langfuse_public_key is not None and settings.langfuse_secret_key is not None:
        return LangfuseTracer(settings)
    return NoopTracer()
