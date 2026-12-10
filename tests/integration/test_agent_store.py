"""The agent's Postgres stores: tool audit replay, the LLM ledger, the pgvector cache, API keys."""

from __future__ import annotations

import math
import uuid

import pytest
from sqlalchemy import Engine, func, select
from tests.integration.helpers import make_workspace

from hooklab_core.agent.gateway import AuditEntry, PgAudit
from hooklab_core.agent.llm import Completion, LlmCall, PgLedger, PgPromptCache, Semantic
from hooklab_core.auth import hash_password, hash_token, new_api_key
from hooklab_core.db import repo
from hooklab_core.db.tables import EMBEDDING_DIM, tool_audit

pytestmark = pytest.mark.integration


def test_audit_records_and_replays_only_successes(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    audit = PgAudit(pg_engine)
    base = {
        "workspace_id": ws,
        "caller": "agent",
        "run_id": "r",
        "node": "diagnose",
        "tool": "explain_score",
        "idempotency_key": "k1",
        "duration_ms": 3,
        "cost_inr": 0.0,
        "args": {"report_id": "x"},
    }
    audit.record(AuditEntry(**base, status="error", result=None))  # type: ignore[arg-type]
    assert audit.find_ok(ws, "k1") is None
    audit.record(AuditEntry(**base, status="ok", result={"status": "ok", "n": 1}))  # type: ignore[arg-type]
    assert audit.find_ok(ws, "k1") == {"status": "ok", "n": 1}
    assert audit.find_ok(make_workspace(pg_engine, "other"), "k1") is None
    with pg_engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(tool_audit)).scalar_one() == 2


def test_ledger_sums_per_run_and_per_month(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    ledger = PgLedger(pg_engine)
    ledger.record(LlmCall(ws, "r1", "chat", "m", 10, 5, 0.25, False, "ok"))
    ledger.record(LlmCall(ws, "r2", "chat", "m", 10, 5, 0.5, False, "ok"))
    ledger.record(LlmCall(ws, "r2", "chat", "cache", 10, 5, 0.0, True, "ok"))
    assert ledger.spent_run("r1") == pytest.approx(0.25)
    assert ledger.spent_run("r2") == pytest.approx(0.5)
    assert ledger.spent_month(ws) == pytest.approx(0.75)
    assert ledger.spent_month(make_workspace(pg_engine, "other")) == 0.0


def _unit(index: int, tilt: float = 0.0) -> list[float]:
    vec = [0.0] * EMBEDDING_DIM
    vec[index] = 1.0
    vec[(index + 1) % EMBEDDING_DIM] = tilt
    norm = math.sqrt(1.0 + tilt * tilt)
    return [v / norm for v in vec]


def test_prompt_cache_exact_and_semantic_hits_stay_in_their_workspace(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    other = make_workspace(pg_engine, "other")
    cache = PgPromptCache(pg_engine)
    done = Completion("cached answer", "anthropic/claude-sonnet-5-5", 100, 20)
    cache.put("k1", ws, "chat", "strong", "prompt", Semantic("ctx-a", _unit(0)), done)
    exact = cache.get("k1", ws, "chat", "strong", None)
    assert exact is not None
    assert exact.text == "cached answer"
    near = cache.get("k2", ws, "chat", "strong", Semantic("ctx-a", _unit(0, tilt=0.05)))
    assert near is not None
    assert near.similarity > 0.97
    assert cache.get("k2", ws, "chat", "strong", Semantic("ctx-a", _unit(5))) is None
    # The same question with another report or conversation in front of it never hits.
    assert cache.get("k2", ws, "chat", "strong", Semantic("ctx-b", _unit(0, tilt=0.05))) is None
    assert cache.get("k1", other, "chat", "strong", None) is None
    assert cache.get("k2", other, "chat", "strong", Semantic("ctx-a", _unit(0, tilt=0.05))) is None
    with pytest.raises(ValueError, match="dimensions"):
        cache.put("k3", ws, "chat", "strong", "p", Semantic("ctx-a", [1.0, 0.0]), done)


def test_api_keys_resolve_to_their_workspace_until_revoked(pg_engine: Engine) -> None:
    principal = repo.create_account(
        pg_engine,
        email="mcp@example.com",
        password_hash=hash_password("a long password 1"),
        workspace_name="w",
    )
    key, key_hash = new_api_key()
    row = repo.create_api_key(pg_engine, principal, "Claude Desktop", key_hash, key[:8])
    assert repo.principal_for_api_key(pg_engine, hash_token(key)) == principal
    assert [k.name for k in repo.list_api_keys(pg_engine, principal.workspace_id)] == [
        "Claude Desktop"
    ]
    assert not repo.revoke_api_key(pg_engine, uuid.uuid4(), row.id)
    assert repo.revoke_api_key(pg_engine, principal.workspace_id, row.id)
    assert repo.principal_for_api_key(pg_engine, hash_token(key)) is None
    assert repo.list_api_keys(pg_engine, principal.workspace_id) == []


def test_prompt_cache_discard_is_scoped(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    other = make_workspace(pg_engine, "other")
    cache = PgPromptCache(pg_engine)
    cache.put("k", ws, "chat", "strong", "p", None, Completion("x", "m", 1, 1))
    cache.discard("k", other)
    assert cache.get("k", ws, "chat", "strong", None) is not None
    cache.discard("k", ws)
    assert cache.get("k", ws, "chat", "strong", None) is None
