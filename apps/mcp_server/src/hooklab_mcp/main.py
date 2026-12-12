"""``hooklab-mcp``: serve the tool registry over Streamable HTTP for external MCP clients.

Clients authenticate with a per-user API key (create one in the app or with
``POST /v1/api-keys``) sent as ``Authorization: Bearer hlk_...``.
"""

from __future__ import annotations

import sys
import uuid
from functools import partial

import uvicorn

from hooklab_core.agent.gateway import PgAudit, ToolGateway
from hooklab_core.agent.sources import PgReportSource
from hooklab_core.agent.tools import ToolContext
from hooklab_core.agent.videos import PgVideoService
from hooklab_core.auth import hash_token
from hooklab_core.config import Settings, get_settings
from hooklab_core.db import repo
from hooklab_core.db.engine import make_engine
from hooklab_core.db.migrate import upgrade
from hooklab_core.queue import Queue
from hooklab_core.ratelimit import Limit, hit
from hooklab_core.retrieval.embed import LazyEmbedder
from hooklab_core.retrieval.examples import library_lookup
from hooklab_core.scoring import load_scorer
from hooklab_core.script.service import build_script_service
from hooklab_core.storage import LocalStorage
from hooklab_core.surgeon import store as surgeon_store
from hooklab_mcp.server import ApiKeyVerifier, build_server, token_key


def create_app(settings: Settings) -> object:
    if settings.database_url is None:
        raise SystemExit("HOOKLAB_DATABASE_URL is required for the MCP server")
    engine = make_engine(settings.database_url.get_secret_value())
    if settings.auto_migrate:
        upgrade(engine)
    source = PgReportSource(engine, LocalStorage(settings.storage_dir))
    audit = PgAudit(engine)
    scorer = load_scorer(settings)
    library = library_lookup(settings, engine)
    # The MCP tools never call the server's language model: the client writes rewrites and
    # Hook Lab scores them, so no LLM is passed here.
    script = build_script_service(
        engine=engine, scorer=scorer, embedder=LazyEmbedder(settings), llm=None
    )

    queue = Queue(
        engine,
        max_attempts=settings.job_max_attempts,
        backoff_base_s=settings.job_backoff_base_s,
        backoff_cap_s=settings.job_backoff_cap_s,
    )
    videos = PgVideoService(engine, queue)

    def make_gateway(workspace_id: uuid.UUID) -> ToolGateway:
        ctx = ToolContext(
            workspace_id=workspace_id,
            reports=source,
            scorer=scorer,
            library=library,
            surgeon=partial(surgeon_store.latest_result, engine),
            script=script,
            videos=videos,
        )
        return ToolGateway(ctx, audit, caller="mcp")

    def lookup(key: str) -> uuid.UUID | None:
        principal = repo.principal_for_api_key(engine, hash_token(key))
        return None if principal is None else principal.workspace_id

    per_key = Limit("mcp_key", settings.rate_mcp_per_key_minute, 60)

    def throttle() -> int | None:
        decision = hit(engine, per_key, token_key() or "anonymous")
        return None if decision.allowed else decision.retry_after_s

    server = build_server(
        make_gateway,
        verifier=ApiKeyVerifier(lookup),
        public_url=settings.mcp_public_url,
        throttle=throttle,
    )
    return server.streamable_http_app(host=settings.mcp_host)


def main() -> int:
    settings = get_settings()
    app = create_app(settings)
    uvicorn.run(app, host=settings.mcp_host, port=settings.mcp_port, log_level="info")  # type: ignore[arg-type]
    return 0


if __name__ == "__main__":
    sys.exit(main())
