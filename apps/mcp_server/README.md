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
* `list_videos` lists the workspace's uploads; `analyze_video` returns a video's score (with its 90% interval) and evidence when the analysis is done, otherwise starts it (one analysis on the plan's quota, refused with the reset date when none is left) or reports progress. Upload videos in the app or with `POST /v1/videos`; MCP does not stream files.
* The report tools (`explain_score`, `extract_timeline`, `probe_video`, `score_hook`), library search, Hook Surgeon results, and Script Doctor and Creator Voice tools work. A score comes from the installed trained model (`make weights`), with its 90% interval; with no model installed the score tools say so and give no number.
* The cover lab tools (`extract_cover_candidates`) answer `unavailable` until the cover lab exists.
* Tools with a real cost (`generate_cover_variant`) are not listed for external clients and are refused if called.
* A missing or wrong key is refused before any tool runs.

Checked on 2026-12-10 with a real key over HTTP: 12 tools listed, `explain_score` returned the report's 16 evidence items, the paid tool was refused, a wrong key was turned away. Checked again on 2026-12-12 for `analyze_video` over HTTP: it started an analysis, returned the finished report with its 16 evidence items, refused a sixth analysis on the Free plan with the reset date, and a wrong key was refused. Tests: `tests/mcp/test_mcp_server.py`, `tests/mcp/test_mcp_videos.py`.
