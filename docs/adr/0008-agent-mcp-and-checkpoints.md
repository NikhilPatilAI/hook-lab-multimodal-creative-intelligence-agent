# ADR 0008: Agent runtime, MCP bridge and checkpoint storage

* Status: accepted
* Date: 2026-12-10

## Context

M8 adds the MCP server, the LangGraph agent (diagnosis with interrupts, and Ask Hook Lab chat), LLM routing with budgets, a semantic cache and tracing. The spec names `langchain-mcp-adapters` to connect LangGraph to the MCP tools and a Postgres checkpointer. Four facts on the ground changed the plan:

* `langchain-mcp-adapters` 0.3.2 pins `mcp<2`, and the current MCP SDK is 2.3.0 (checked on PyPI 2026-12-10).
* `langgraph-checkpoint-postgres` creates and migrates its own tables (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations`) through its `setup()`; it does not ship Alembic revisions.
* Its async saver needs psycopg's async mode, which on Windows requires a selector event loop that uvicorn does not use by default. The dev machine is Windows.
* No LLM key and no trained model exist yet, so every live answer and every real score is blocked (`TODO(blocked)` in PLAN.md).

## Decision

* **One tool registry, our own bridge.** `hooklab_core.agent.tools` holds every tool once: Pydantic input and output, timeout, rupee estimate, idempotency, audit. The agent calls it in process through `ToolGateway`; `apps/mcp_server` (MCPServer, Streamable HTTP) exposes the same registry to external clients. No `langchain-mcp-adapters`. A test calls a tool through the MCP server and through the gateway and checks both return the same result.
* **The allow-list lives in the gateway, not the prompt.** Each graph node has its own tool list (`NODE_TOOLS`). A call outside it is refused, audited and never run. Chat tool calls always use the chat's own report id, whatever the model asks for.
* **MCP auth is a per-workspace API key** (`hlk_` prefix, SHA-256 stored, shown once, revocable from `/api-keys`). REST endpoints accept only session tokens, so a leaked MCP key cannot mint more keys. Tools with a real cost are hidden from external clients.
* **LangGraph's sync `PostgresSaver` on a psycopg pool**, called from FastAPI's threadpool. It works on Windows without touching the event loop and costs one thread per active run, which is fine at our scale.
* **LangGraph owns its checkpoint tables.** Alembic leaves them alone (`include_name` in `db/tables.py`), and the schema drift test skips them. Our own agent tables (`agent_threads`, `tool_calls`, `llm_calls`, `llm_cache`, `api_keys`) stay in Alembic.
* **A thread is claimed before it is driven**: an atomic `UPDATE ... WHERE status = expected` so two requests never resume the same run. A second resume answers 409.
* **Grounding is enforced by code.** The model's output must parse into `Diagnosis` or `ChatAnswer`, cite only real evidence ids, carry no percentage or score-like number and not leak the run's canary. A failure is retried once with the cache bypassed, then replaced by the template, which says it was written by code.
* **The semantic cache is scoped to a workspace,** and the per-run canary is masked in the key and the stored text, so a cache hit never crosses tenants and can still hit across runs. A rejected answer is deleted from the cache.
* **LiteLLM is the router, but optional at import time.** Only models that have a key and a price in `PRICES_USD_PER_MTOK` are tried; budgets are checked before each call and every call is written to the rupee ledger. The USD to INR rate is an operator setting (`HOOKLAB_USD_INR`), not a measurement.
* **Langfuse gets ids, token counts and costs only,** never prompts or creator text, and is a no-op without keys.

## Consequences

* LangGraph can change its checkpoint schema in a minor release. Its version is pinned exactly and `setup()` runs on every start, which is how LangGraph applies its own migrations.
* Without a key the agent is fully usable but every answer is a template; the UI says so on each answer. Live answer quality is unmeasured (TBD, needs a key).
* Without a score (M3), real reports never take the interrupt branches. The 70 recorded scenarios inject labelled synthetic score blocks to cover them; the restart test and the manual UI run did the same on a local test report that was deleted afterwards.
* If `langchain-mcp-adapters` moves to MCP 2, switching would buy little: the in-process gateway would stay for speed, and the MCP server already serves external clients.
