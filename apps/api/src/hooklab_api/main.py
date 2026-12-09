"""FastAPI application factory."""

from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel

from hooklab_core import __version__


class Health(BaseModel):
    """Liveness answer: the process is up."""

    status: str
    version: str


class Readiness(BaseModel):
    """Readiness answer: every dependency this process needs is reachable."""

    status: str
    checks: dict[str, str]


def create_app() -> FastAPI:
    """Build the API. Kept as a factory so tests and workers can create isolated instances."""
    api = FastAPI(title="Hook Lab API", version=__version__)

    @api.get("/healthz", tags=["ops"])
    def healthz() -> Health:
        return Health(status="ok", version=__version__)

    @api.get("/readyz", tags=["ops"])
    def readyz() -> Readiness:
        # M4 adds the database and storage checks here.
        return Readiness(status="ready", checks={})

    return api


app = create_app()
