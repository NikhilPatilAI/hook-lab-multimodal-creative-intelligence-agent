"""What every request needs: settings, the database engine, storage and the queue."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import Engine

from hooklab_core.agent.checkpoint import PgCheckpointer
from hooklab_core.agent.graph import AgentService
from hooklab_core.config import Settings
from hooklab_core.queue import Queue
from hooklab_core.script.service import ScriptService
from hooklab_core.storage import LocalStorage


@dataclass
class AppState:
    settings: Settings
    storage: LocalStorage
    engine: Engine | None = None
    queue: Queue | None = None
    checkpointer: PgCheckpointer | None = None
    agent: AgentService | None = None
    script: ScriptService | None = None


@dataclass(frozen=True)
class Db:
    """The parts of the state that exist only when Postgres is configured."""

    settings: Settings
    storage: LocalStorage
    engine: Engine
    queue: Queue


def get_state(request: Request) -> AppState:
    state: AppState = request.app.state.hooklab
    return state


def get_db(state: Annotated[AppState, Depends(get_state)]) -> Db:
    if state.engine is None or state.queue is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "The database is not configured (set HOOKLAB_DATABASE_URL).",
        )
    return Db(
        settings=state.settings, storage=state.storage, engine=state.engine, queue=state.queue
    )


DbDep = Annotated[Db, Depends(get_db)]


def get_agent(state: Annotated[AppState, Depends(get_state)]) -> AgentService:
    if state.agent is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "The agent needs the database (set HOOKLAB_DATABASE_URL).",
        )
    return state.agent


AgentDep = Annotated[AgentService, Depends(get_agent)]


def get_script(state: Annotated[AppState, Depends(get_state)]) -> ScriptService:
    if state.script is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Script Doctor needs the database (set HOOKLAB_DATABASE_URL).",
        )
    return state.script


ScriptDep = Annotated[ScriptService, Depends(get_script)]
