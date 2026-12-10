# Hook Lab MCP server

Exposes Hook Lab's tools to MCP clients such as Claude Desktop and Claude Code over Streamable HTTP, on the official Python MCP SDK (2.3). The tools come from the same registry the in-app agent uses (`hooklab_core.agent.tools`); design notes are in [ADR 0008](../../docs/adr/0008-agent-mcp-and-checkpoints.md).

## Run it

```bash
export HOOKLAB_DATABASE_URL=postgresql://hooklab:hooklab-dev-only@127.0.0.1:5432/hooklab
make mcp        # http://127.0.0.1:8001/mcp
```

Settings: `HOOKLAB_MCP_HOST` (default `127.0.0.1`), `HOOKLAB_MCP_PORT` (default `8001`), `HOOKLAB_MCP_PUBLIC_URL`.

## Connect a client

1. Sign in to the web app, open **API keys** (`/api-keys`) and create a key. It is shown once; Hook Lab stores only its hash.
2. Claude Code:

   ```bash
   claude mcp add --transport http hooklab http://127.0.0.1:8001/mcp --header "Authorization: Bearer <your key>"
   ```

3. Claude Desktop starts local servers, so it reaches Hook Lab through [mcp-remote](https://www.npmjs.com/package/mcp-remote) (needs Node.js). Add this to `claude_desktop_config.json` and restart the app:

   ```json
   {
     "mcpServers": {
       "hooklab": {
         "command": "npx",
         "args": ["-y", "mcp-remote", "http://127.0.0.1:8001/mcp", "--header", "Authorization:${HOOKLAB_AUTH}"],
         "env": { "HOOKLAB_AUTH": "Bearer <your key>" }
       }
     }
   }
   ```

   The header has no space after the colon and the bearer value sits in `env` because Claude Desktop on Windows does not escape spaces inside `args` (from the mcp-remote 0.18.1 README, read 2026-12-10). The `/api-keys` page fills in both snippets for you.

## What a client can do

* Every tool reads only the workspace the key belongs to; another workspace's report answers "not found".
* `explain_score`, `extract_timeline`, `probe_video` and `score_hook` work today. `score_hook` and `explain_score` return no number until a model is trained (M3), and say why.
* Tools whose engines land later (`search_hook_library`, `propose_edits`, `render_variant`, `rescore_variant`, `rewrite_hook`, `analyze_script`, `get_creator_voice`, `extract_cover_candidates`) answer `unavailable` with the milestone that brings them.
* Tools with a real cost (`generate_cover_variant`) are not listed for external clients and are refused if called.
* A missing or wrong key is refused before any tool runs.

Checked on 2026-12-10 with a real key over HTTP: 12 tools listed, `explain_score` returned the report's 16 evidence items, the paid tool was refused, a wrong key was turned away. Tests: `tests/mcp/test_mcp_server.py`.
