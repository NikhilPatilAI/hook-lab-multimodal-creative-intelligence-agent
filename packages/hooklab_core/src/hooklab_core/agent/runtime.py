"""Build the agent service from settings: the one place the production pieces are wired.

Live LLM calls happen only when a key is set; otherwise every answer is a template (DEMO_MODE).
"""

from __future__ import annotations

import uuid
from functools import partial
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from sqlalchemy import Engine, text

from hooklab_core.agent.gateway import PgAudit, ToolGateway
from hooklab_core.agent.graph import AgentConfig, AgentService
from hooklab_core.agent.llm import Budgets, LlmService, PgLedger, PgPromptCache, make_model
from hooklab_core.agent.sources import PgReportSource
from hooklab_core.agent.tools import ToolContext
from hooklab_core.agent.tracing import make_tracer
from hooklab_core.config import Settings
from hooklab_core.retrieval.embed import LazyEmbedder
from hooklab_core.retrieval.examples import library_lookup
from hooklab_core.scoring import load_scorer
from hooklab_core.storage import Storage
from hooklab_core.surgeon import store as surgeon_store


def conninfo_for(engine: Engine) -> tuple[str, str]:
    """A psycopg connection string and the current schema for the engine's database, so the
    checkpointer shares the engine's database and, in tests, its throwaway schema."""
    url = engine.url.set(drivername="postgresql").render_as_string(hide_password=False)
    with engine.connect() as conn:
        schema = str(conn.execute(text("SELECT current_schema()")).scalar_one())
    return url, schema


def build_agent_service(
    settings: Settings,
    engine: Engine,
    storage: Storage,
    checkpointer: BaseCheckpointSaver[Any],
) -> AgentService:
    source = PgReportSource(engine, storage)
    audit = PgAudit(engine)
    scorer = load_scorer(settings)
    embedder = LazyEmbedder(settings)
    library = library_lookup(settings, engine)

    def make_gateway(workspace_id: uuid.UUID, run_id: str) -> ToolGateway:
        ctx = ToolContext(
            workspace_id=workspace_id,
            reports=source,
            scorer=scorer,
            library=library,
            surgeon=partial(surgeon_store.latest_result, engine),
        )
        return ToolGateway(ctx, audit, caller="agent", run_id=run_id)

    llm = LlmService(
        make_model(settings),
        PgLedger(engine),
        budgets=Budgets(
            run_inr=settings.agent_run_budget_inr,
            workspace_month_inr=settings.workspace_monthly_budget_inr,
        ),
        usd_inr=settings.usd_inr,
        cache=PgPromptCache(engine),
        embedder=embedder,
        tracer=make_tracer(settings),
    )
    config = AgentConfig(
        interval_width_max=settings.agent_interval_width_max,
        surgeon_percentile=settings.agent_surgeon_percentile,
        max_surgeon_iterations=settings.agent_max_surgeon_iterations,
        run_budget_inr=settings.agent_run_budget_inr,
    )
    return AgentService(make_gateway, llm, checkpointer, config)
