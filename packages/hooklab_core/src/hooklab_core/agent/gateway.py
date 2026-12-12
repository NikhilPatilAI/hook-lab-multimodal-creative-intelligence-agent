"""The tool gateway: the only way the agent or an MCP client runs a tool.

Order of checks for every call:

1. The tool must be on the caller's allow-list (the agent node's list, or the external MCP
   list). Anything else raises ``ForbiddenTool`` and is audited, and the tool never runs.
   The allow-list lives here, in code, so no prompt or tool output can widen it.
2. Arguments are validated against the tool's input schema (extra fields are refused, so a
   caller cannot slip in another workspace id).
3. Costly tools need ``approved=True``, which only a human's resume of an approval interrupt
   sets.
4. An earlier successful call with the same idempotency key is replayed from the audit log.
5. The handler runs under the tool's timeout. Every outcome is written to the audit log.
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import time
import uuid
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from pydantic import ValidationError
from sqlalchemy import Engine, insert, select

from hooklab_core.agent.tools import REGISTRY, ToolContext, ToolFailed, ToolSpec
from hooklab_core.db.tables import tool_audit

AuditStatus = Literal["ok", "unavailable", "error", "forbidden", "timeout"]


class ForbiddenTool(PermissionError):
    """The tool is not on this caller's allow-list (or does not exist)."""


class ApprovalRequired(PermissionError):
    """A costly tool was called without a human approval."""


@dataclass(frozen=True)
class AuditEntry:
    workspace_id: uuid.UUID
    caller: str
    run_id: str | None
    node: str | None
    tool: str
    idempotency_key: str
    status: AuditStatus
    duration_ms: int
    cost_inr: float
    args: dict[str, Any]
    result: dict[str, Any] | None


class AuditSink(Protocol):
    def record(self, entry: AuditEntry) -> None: ...

    def find_ok(self, workspace_id: uuid.UUID, key: str) -> dict[str, Any] | None: ...


@dataclass
class MemoryAudit:
    entries: list[AuditEntry] = field(default_factory=list)

    def record(self, entry: AuditEntry) -> None:
        self.entries.append(entry)

    def find_ok(self, workspace_id: uuid.UUID, key: str) -> dict[str, Any] | None:
        for entry in reversed(self.entries):
            if (
                entry.workspace_id == workspace_id
                and entry.idempotency_key == key
                and entry.status in ("ok", "unavailable")
            ):
                return entry.result
        return None


class PgAudit:
    """The audit log in Postgres (``tool_audit``)."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def record(self, entry: AuditEntry) -> None:
        with self._engine.begin() as conn:
            conn.execute(
                insert(tool_audit).values(
                    workspace_id=entry.workspace_id,
                    caller=entry.caller,
                    run_id=entry.run_id,
                    node=entry.node,
                    tool=entry.tool,
                    idempotency_key=entry.idempotency_key,
                    status=entry.status,
                    duration_ms=entry.duration_ms,
                    cost_inr=entry.cost_inr,
                    args=entry.args,
                    result=entry.result,
                )
            )

    def find_ok(self, workspace_id: uuid.UUID, key: str) -> dict[str, Any] | None:
        with self._engine.connect() as conn:
            row = conn.execute(
                select(tool_audit.c.result)
                .where(
                    tool_audit.c.workspace_id == workspace_id,
                    tool_audit.c.idempotency_key == key,
                    tool_audit.c.status.in_(("ok", "unavailable")),
                )
                .order_by(tool_audit.c.id.desc())
                .limit(1)
            ).first()
        return None if row is None else row[0]


@dataclass(frozen=True)
class ToolCallRecord:
    """One tool call as the trace panel and the agent state see it."""

    tool: str
    node: str | None
    args: dict[str, Any]
    status: AuditStatus
    result: dict[str, Any] | None
    error: str | None
    duration_ms: int
    cost_inr: float
    replayed: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "tool": self.tool,
            "node": self.node,
            "args": self.args,
            "status": self.status,
            "result": self.result,
            "error": self.error,
            "duration_ms": self.duration_ms,
            "cost_inr": self.cost_inr,
            "replayed": self.replayed,
        }


def _canonical(args: Mapping[str, Any]) -> str:
    return json.dumps(args, sort_keys=True, separators=(",", ":"), default=str)


def idempotency_key(workspace_id: uuid.UUID, spec: ToolSpec, args: Mapping[str, Any]) -> str:
    raw = f"{workspace_id}|{spec.name}|{spec.version}|{_canonical(args)}"
    return hashlib.sha256(raw.encode()).hexdigest()


# One shared pool: a timed out handler keeps its thread until it returns (Python threads cannot
# be killed), so the pool is sized for a few stragglers.
_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=8, thread_name_prefix="hooklab-tool")


class ToolGateway:
    def __init__(
        self,
        ctx: ToolContext,
        audit: AuditSink,
        *,
        caller: str,
        run_id: str | None = None,
        registry: Mapping[str, ToolSpec] = REGISTRY,
    ) -> None:
        self.ctx = ctx
        self.audit = audit
        self.caller = caller
        self.run_id = run_id
        self.registry = registry

    def _audit(
        self,
        tool: str,
        node: str | None,
        key: str,
        status: AuditStatus,
        started: float,
        cost: float,
        args: dict[str, Any],
        result: dict[str, Any] | None,
    ) -> int:
        duration_ms = int((time.perf_counter() - started) * 1000)
        self.audit.record(
            AuditEntry(
                workspace_id=self.ctx.workspace_id,
                caller=self.caller,
                run_id=self.run_id,
                node=node,
                tool=tool,
                idempotency_key=key,
                status=status,
                duration_ms=duration_ms,
                cost_inr=cost,
                args=args,
                result=result,
            )
        )
        return duration_ms

    def call(
        self,
        name: str,
        args: Mapping[str, Any],
        *,
        allowed: Collection[str],
        node: str | None = None,
        approved: bool = False,
    ) -> ToolCallRecord:
        started = time.perf_counter()
        raw_args = json.loads(_canonical(args))
        spec = self.registry.get(name)
        if spec is None or name not in allowed:
            self._audit(name, node, "-", "forbidden", started, 0.0, raw_args, None)
            raise ForbiddenTool(f"tool {name!r} is not allowed here")

        key = idempotency_key(self.ctx.workspace_id, spec, raw_args)
        try:
            parsed = spec.input_model.model_validate(raw_args)
        except ValidationError as exc:
            message = "; ".join(
                f"{'.'.join(str(p) for p in err['loc']) or 'arguments'}: {err['msg']}"
                for err in exc.errors()
            )
            ms = self._audit(name, node, key, "error", started, 0.0, raw_args, None)
            return ToolCallRecord(name, node, raw_args, "error", None, message, ms, 0.0)

        if spec.needs_approval and not approved:
            raise ApprovalRequired(f"tool {name!r} needs a human approval")

        cached = self.audit.find_ok(self.ctx.workspace_id, key) if spec.replay else None
        if cached is not None:
            status: AuditStatus = "unavailable" if cached.get("status") == "unavailable" else "ok"
            ms = self._audit(name, node, key, status, started, 0.0, raw_args, cached)
            return ToolCallRecord(name, node, raw_args, status, cached, None, ms, 0.0, True)

        cost = spec.est_cost_inr or 0.0
        future = _POOL.submit(spec.handler, self.ctx, parsed)
        try:
            output = future.result(timeout=spec.timeout_s)
        except concurrent.futures.TimeoutError:
            ms = self._audit(name, node, key, "timeout", started, cost, raw_args, None)
            error = f"timed out after {spec.timeout_s:g} s"
            return ToolCallRecord(name, node, raw_args, "timeout", None, error, ms, cost)
        except ToolFailed as exc:
            ms = self._audit(name, node, key, "error", started, cost, raw_args, None)
            return ToolCallRecord(name, node, raw_args, "error", None, str(exc), ms, cost)
        except Exception as exc:
            ms = self._audit(name, node, key, "error", started, cost, raw_args, None)
            error = f"tool failed ({type(exc).__name__})"
            return ToolCallRecord(name, node, raw_args, "error", None, error, ms, cost)

        result = output.model_dump(mode="json")
        status = "unavailable" if output.status == "unavailable" else "ok"
        ms = self._audit(name, node, key, status, started, cost, raw_args, result)
        return ToolCallRecord(name, node, raw_args, status, result, None, ms, cost)
