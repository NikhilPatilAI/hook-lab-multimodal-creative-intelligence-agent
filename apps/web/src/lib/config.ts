import "server-only";

/** Where the FastAPI service listens. Server side only: the browser talks to /api/hl. */
/** The MCP endpoint an MCP client such as Claude Desktop connects to, shown on the API keys page. */
export const MCP_URL = process.env.HOOKLAB_MCP_URL ?? "http://127.0.0.1:8001/mcp";

export const API_URL = (process.env.HOOKLAB_API_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
