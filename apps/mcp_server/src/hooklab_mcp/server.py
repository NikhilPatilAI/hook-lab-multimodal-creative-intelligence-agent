"""Build the MCP server from the tool registry.

Every registry tool becomes an MCP tool with the same input schema. A call goes through the same
``ToolGateway`` the agent uses, with the external allow-list, so validation, idempotency,
timeouts and the audit log are identical. The workspace comes from the caller's API key, never
from the arguments: the input schemas have no workspace field, and extra fields are refused.
"""

from __future__ import annotations

import inspect
import uuid
from collections.abc import Callable, Collection
from typing import Annotated, Any

import anyio
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import AnyHttpUrl

from hooklab_core.agent.gateway import ApprovalRequired, ForbiddenTool, ToolGateway
from hooklab_core.agent.tools import EXTERNAL_TOOLS, REGISTRY, ToolSpec

GatewayFactory = Callable[[uuid.UUID], ToolGateway]
WorkspaceResolver = Callable[[], uuid.UUID | None]
# Counts one call for the current key: None to go ahead, else seconds to wait.
Throttle = Callable[[], int | None]

INSTRUCTIONS = (
    "Hook Lab measures the first 5 seconds of a short video. Scores come only from trained "
    "models, and a score marked 'unavailable' means no trained model exists yet: never invent "
    "one. Cite evidence ids (ev.*) when you explain a report."
)


def token_key() -> str | None:
    """The API key on this request, used only as a rate limit key (hashed before storage)."""
    from mcp.server.auth.middleware.auth_context import get_access_token

    token = get_access_token()
    return None if token is None else token.token


def token_workspace() -> uuid.UUID | None:
    """The workspace of the API key on this request (set by ``ApiKeyVerifier``)."""
    from mcp.server.auth.middleware.auth_context import get_access_token

    token = get_access_token()
    if token is None or token.subject is None:
        return None
    try:
        return uuid.UUID(token.subject)
    except ValueError:
        return None


class ApiKeyVerifier(TokenVerifier):
    """Bearer API keys (``hlk_...``) looked up by their SHA-256 only."""

    def __init__(self, lookup: Callable[[str], uuid.UUID | None]) -> None:
        self._lookup = lookup

    async def verify_token(self, token: str) -> AccessToken | None:
        workspace_id = await anyio.to_thread.run_sync(self._lookup, token)
        if workspace_id is None:
            return None
        return AccessToken(
            token=token, client_id="hooklab-api-key", scopes=["tools"], subject=str(workspace_id)
        )


def _signature(spec: ToolSpec) -> inspect.Signature:
    params = []
    for name, info in spec.input_model.model_fields.items():
        default = inspect.Parameter.empty if info.is_required() else info.default
        params.append(
            inspect.Parameter(
                name,
                inspect.Parameter.KEYWORD_ONLY,
                annotation=Annotated[info.annotation, info],
                default=default,
            )
        )
    return inspect.Signature(params, return_annotation=dict[str, Any])


def _tool_function(
    spec: ToolSpec,
    make_gateway: GatewayFactory,
    workspace_of: WorkspaceResolver,
    allowed: Collection[str],
    throttle: Throttle | None,
) -> Callable[..., Any]:
    async def run(**kwargs: Any) -> dict[str, Any]:
        workspace_id = workspace_of()
        if workspace_id is None:
            raise ToolError("Authenticate with a Hook Lab API key.")
        if throttle is not None and (wait := await anyio.to_thread.run_sync(throttle)) is not None:
            raise ToolError(f"Too many requests. Try again in {wait} s.")
        gateway = make_gateway(workspace_id)
        try:
            record = await anyio.to_thread.run_sync(
                lambda: gateway.call(spec.name, kwargs, allowed=allowed, node="mcp")
            )
        except ForbiddenTool as exc:
            raise ToolError(f"{spec.name} is not available to MCP clients.") from exc
        except ApprovalRequired as exc:
            raise ToolError(f"{spec.name} needs approval in the Hook Lab app.") from exc
        if record.status in ("error", "timeout") or record.result is None:
            raise ToolError(record.error or "The tool failed.")
        return record.result

    run.__name__ = spec.name
    run.__doc__ = spec.description
    sig = _signature(spec)
    run.__signature__ = sig  # type: ignore[attr-defined]
    run.__annotations__ = {
        **{p.name: p.annotation for p in sig.parameters.values()},
        "return": dict[str, Any],
    }
    return run


def build_server(
    make_gateway: GatewayFactory,
    *,
    workspace_of: WorkspaceResolver = token_workspace,
    allowed: Collection[str] = EXTERNAL_TOOLS,
    verifier: TokenVerifier | None = None,
    public_url: str | None = None,
    throttle: Throttle | None = None,
) -> MCPServer:
    auth = None
    if verifier is not None and public_url is not None:
        auth = AuthSettings(
            issuer_url=AnyHttpUrl(public_url),
            resource_server_url=AnyHttpUrl(f"{public_url.rstrip('/')}/mcp"),
            required_scopes=["tools"],
        )
    server = MCPServer(
        name="hooklab",
        title="Hook Lab",
        instructions=INSTRUCTIONS,
        token_verifier=verifier,
        auth=auth,
    )
    for name in sorted(allowed):
        spec = REGISTRY[name]
        server.add_tool(
            _tool_function(spec, make_gateway, workspace_of, allowed, throttle),
            name=spec.name,
            description=spec.description,
            annotations=ToolAnnotations(
                read_only_hint=spec.read_only,
                destructive_hint=False,
                idempotent_hint=True,
                open_world_hint=False,
            ),
            structured_output=True,
        )
    return server
