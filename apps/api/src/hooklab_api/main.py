"""FastAPI application factory."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import Engine, text

from hooklab_api.routes import (
    account,
    agent,
    api_keys,
    arena,
    auth,
    billing,
    captions,
    jobs,
    ledger,
    reports,
    script,
    share,
    surgeon,
    videos,
    voices,
)
from hooklab_api.state import AppState, get_state
from hooklab_core import __version__
from hooklab_core.agent.checkpoint import PgCheckpointer
from hooklab_core.agent.runtime import build_agent_service, build_script, conninfo_for
from hooklab_core.config import Settings, get_settings
from hooklab_core.db.engine import make_engine
from hooklab_core.db.migrate import upgrade
from hooklab_core.queue import Queue
from hooklab_core.storage import LocalStorage


class Health(BaseModel):
    """Liveness answer: the process is up."""

    status: str
    version: str


class Readiness(BaseModel):
    """Readiness answer: every dependency this process needs is reachable."""

    status: str
    checks: dict[str, str]


def create_app(settings: Settings | None = None, *, engine: Engine | None = None) -> FastAPI:
    """Build the API. Tests pass their own settings and a migrated engine."""
    settings = settings or get_settings()
    state = AppState(settings=settings, storage=LocalStorage(settings.storage_dir))

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        owned: Engine | None = None
        db = engine
        if db is None and settings.database_url is not None:
            db = owned = make_engine(settings.database_url.get_secret_value())
            if settings.auto_migrate:
                await run_in_threadpool(upgrade, db)
        if db is not None:
            state.engine = db
            state.queue = Queue(
                db,
                max_attempts=settings.job_max_attempts,
                backoff_base_s=settings.job_backoff_base_s,
                backoff_cap_s=settings.job_backoff_cap_s,
            )
            conninfo, schema = await run_in_threadpool(conninfo_for, db)
            checkpointer = await run_in_threadpool(PgCheckpointer, conninfo, schema=schema)
            state.checkpointer = checkpointer
            state.script = build_script(settings, db)
            state.agent = build_agent_service(
                settings, db, state.storage, checkpointer.saver, script=state.script
            )
        try:
            yield
        finally:
            if state.checkpointer is not None:
                state.checkpointer.close()
                state.checkpointer = None
                state.agent = None
                state.script = None
            if owned is not None:
                owned.dispose()

    api = FastAPI(title="Hook Lab API", version=__version__, lifespan=lifespan)
    api.state.hooklab = state

    @api.get("/healthz", tags=["ops"])
    def healthz() -> Health:
        return Health(status="ok", version=__version__)

    @api.get(
        "/readyz", tags=["ops"], response_model=Readiness, responses={503: {"model": Readiness}}
    )
    def readyz(current: Annotated[AppState, Depends(get_state)]) -> Readiness | JSONResponse:
        checks: dict[str, str] = {}
        if current.engine is None:
            checks["database"] = "not configured"
        else:
            try:
                with current.engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                checks["database"] = "ok"
            except Exception as exc:
                checks["database"] = f"error: {type(exc).__name__}"
        try:
            current.storage.ping()
            checks["storage"] = "ok"
        except Exception as exc:
            checks["storage"] = f"error: {type(exc).__name__}"
        ready = all(value == "ok" for value in checks.values())
        body = Readiness(status="ready" if ready else "not ready", checks=checks)
        if ready:
            return body
        return JSONResponse(body.model_dump(), status_code=status.HTTP_503_SERVICE_UNAVAILABLE)

    for module in (
        auth,
        videos,
        jobs,
        reports,
        surgeon,
        captions,
        script,
        voices,
        agent,
        api_keys,
        billing,
        share,
        account,
        ledger,
        arena,
    ):
        api.include_router(module.router)
    return api


app = create_app()
