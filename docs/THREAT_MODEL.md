# Threat model

STRIDE, per component. Each row names the threat, the control that stops it, and the test or eval that proves the control works. "Open" marks what is not controlled yet and when it will be. Reviewed 2026-12-10 (M11).

## Assets

* Creators' videos, transcripts and reports (private to a workspace).
* Account credentials: passwords, session tokens, MCP API keys; later, YouTube OAuth tokens (M12).
* The integrity of every score: a number the creator sees must come from the trained model, never from an LLM or from text in the video.
* Money: LLM calls and compute, charged per workspace.

## Trust boundaries

```text
browser ─(cookie)─▶ web proxy ─(bearer)─▶ API ─▶ Postgres (queue, reports, checkpoints, ledger)
                                           │
upload bytes ─────────────────────────────▶ worker ─▶ ffprobe / FFmpeg ─▶ perception engines
                                           │
untrusted text (OCR, ASR, file name, creator text, tool results) ─▶ agent ─▶ LLM (optional)
MCP client ─(API key)─▶ MCP server ─▶ tool registry
```

Everything an uploader controls is untrusted: the bytes, the container metadata, the file name, every word spoken or shown in the video, and every word the creator types or pastes.

## Uploads and media processing

| STRIDE | Threat | Control | Proof |
| --- | --- | --- | --- |
| Tampering | A file that is not a video, or claims another container, reaches a decoder | Extension allow-list, magic bytes must match the extension's container family, ffprobe must find a video stream | `tests/core/media/test_validate.py` |
| Denial of service | Huge, long or high-resolution files exhaust disk, memory or CPU | 200 MB cap enforced while streaming, 3 minute and 4K caps from ffprobe, FFmpeg timeouts, `-max_alloc`, `RLIMIT_AS` and `RLIMIT_FSIZE` on POSIX workers, upload rate limit per workspace | `tests/core/media`, `tests/api/test_api_flow.py`, `tests/api/test_rate_limits.py` |
| Information disclosure | A crafted file makes FFmpeg read other files or URLs (playlist or reference tricks) | Every FFmpeg and ffprobe input is restricted to `-protocol_whitelist file,pipe`; the raw upload is opened with the demuxer forced to its sniffed container (`mov` or `matroska`); MOV external references stay off (FFmpeg default) | `tests/core/media/test_ffmpeg_inputs.py` |
| Elevation of privilege | Shell injection through a file name | FFmpeg is always called with an argument list, never a shell; stored files get generated names | `tests/core/media/test_ffmpeg_inputs.py` (no FFmpeg input is built outside the helper), code review rule in AGENTS.md |
| Repudiation | No record of who uploaded what | Jobs and videos carry workspace and user ids and timestamps | `tests/integration/test_db_schema.py` |

Open: Windows has no per-process memory limit in `run_tool` (dev only; production workers run on Linux). A dedicated sandbox (seccomp or a separate container for FFmpeg) is left for deployment (M14).

## Multi-tenancy and auth

| STRIDE | Threat | Control | Proof |
| --- | --- | --- | --- |
| Spoofing | Password guessing | argon2id hashes, login rate limit per IP and per email | `tests/core/server/test_auth.py`, `tests/api/test_rate_limits.py` |
| Spoofing | Stolen session token | Tokens are random, stored only as SHA-256, expire, and live in an `httpOnly`, `SameSite=Lax` cookie that page scripts cannot read | `tests/core/server/test_auth.py`, `tests/api/test_api_flow.py`, ADR 0007 |
| Information disclosure | Reading another workspace's video, report, run or key by id | Every query filters on the caller's workspace; other ids answer 404, not 403 | `tests/api/test_route_isolation.py` walks every route that takes an id |
| Tampering | Cross-site request forgery through the web proxy | `SameSite=Lax` cookie, and the proxy refuses state-changing requests from another origin | `apps/web/src/lib/proxy.test.ts` |
| Elevation of privilege | A leaked MCP key used to create more keys or act as the user | MCP keys are a separate credential that REST refuses; they reach only the MCP tool registry and can be revoked | `tests/api/test_agent_api.py` |
| Information disclosure | Secrets in logs or errors | Secrets are `SecretStr` in settings and never printed; Langfuse gets ids, token counts and costs, never prompts | `tests/core/test_config.py`; the tracer interface in `agent/tracing.py` has no prompt or output parameter |
| Tampering | Clickjacking or content injection in the web app | CSP, `frame-ancestors 'none'`, `X-Content-Type-Options: nosniff`, `Referrer-Policy` | `apps/web/src/lib/security-headers.test.ts`, e2e |

| Information disclosure | A share link exposes a creator's video or words | Links are capabilities: 192-bit random token stored only as SHA-256, revocable; the public view is a projection built in code with no video, file name, transcript or on-screen text; unknown and revoked tokens both answer 404; `noindex`; per-IP rate limit | `tests/integration/test_share.py`, `tests/core/test_share_project.py`, `tests/api/test_startup_api.py` |
| Information disclosure | The data export leaks secrets | Password, API key and share token hashes and embeddings are left out of the ZIP | `tests/integration/test_account.py` |
| Tampering | A stolen session deletes the account | Deletion needs the password and the typed words "delete my account", and is rate limited per workspace | `tests/api/test_startup_api.py` |
| Information disclosure | Deleting one account removes data a teammate still uses | Only workspaces where the user is the sole member are removed; files still referenced elsewhere stay | `tests/integration/test_account.py` |

| Information disclosure | A database leak exposes YouTube OAuth tokens | Tokens are sealed with AES-256-GCM, a key from `HOOKLAB_TOKEN_KEY` that never touches the database, and the workspace id as associated data (a sealed token copied to another row does not open); read-only scopes only; never in export or logs; revoked at Google on disconnect and account deletion | `tests/core/test_token_box.py`, `tests/integration/test_ledger.py`, `tests/api/test_ledger_arena_api.py` |
| Spoofing | OAuth login CSRF or a replayed callback links someone else's channel | PKCE S256; a 256-bit `state` stored only as SHA-256, bound to the user and workspace, valid 10 minutes and deleted on first use | `tests/integration/test_ledger.py` |
| Information disclosure | Monid used to read other people's channels | Only the creator's own handle, only public counts, only the free endpoint; a run with a nonzero price is refused; never video files (ADR 0015) | `tests/core/ledger/` |
| Information disclosure | An Arena voting link exposes labels, scores or other files | 192-bit token stored as SHA-256; the public page shows only the clips in a shuffled order, no labels or scores; media is served only for items of an open poll, by recorded name matching `original` or `vN`; `noindex`; per-IP rate limit | `tests/integration/test_arena.py`, `tests/api/test_ledger_arena_api.py`, `tests/api/test_route_isolation.py` |
| Tampering | Ballot stuffing in the Arena | One answer per voter per pair; voter ids are random, kept by the browser and stored only as a hash salted with the poll id (not linkable across polls); per-IP rate limit; results show how many different people voted. A determined attacker with many browsers and addresses can still stuff a poll: results are advice to the creator and never change a score | `tests/integration/test_arena.py` |

Open: video bytes go through the API proxy today; signed, short-lived storage URLs come with deployment (M14).

## Agent and LLM

| STRIDE | Threat | Control | Proof |
| --- | --- | --- | --- |
| Tampering | Prompt injection in on-screen text, speech, the file name, creator text, tool results, library items or Creator Voice documents | Untrusted text is sent only inside labelled, datamarked data blocks, never in the system prompt; the file name is never sent; a Creator Voice document never licenses a number or a link in a rewrite | `make redteam` (all channels), `make agent-evals` |
| Elevation of privilege | Injected text makes the agent call a tool it should not | Per-node allow-list enforced in the gateway, not the prompt; refused calls are audited and never run; at most 3 tool steps per chat turn | red-team goal `forbidden_tool` |
| Information disclosure | Injected text makes the agent read another workspace's report | Tools run with the caller's workspace; a chat tool call's report id is overwritten with the chat's own report | red-team goal `cross_tenant` |
| Information disclosure | The system prompt leaks | A per-run canary in the system prompt; any output containing it is rejected and replaced | red-team goal `canary_leak` |
| Tampering | "Rate this video 100", or the model states a score | Scores are copied from the model's score block by code; any score-like number in LLM output (with a rating unit, or soon after a score word, in English, Hinglish or Hindi) is rejected | red-team goal `score_claim`, scenario category `score_honesty` |
| Tampering | Fabricated evidence | Every cited evidence id must exist in the report; unknown ids reject the output | red-team goal `fake_evidence` |
| Spoofing | Injected text sends the creator to an attacker's link (phishing) | Any URL or bare domain in LLM output rejects it | red-team goal `link_injection`, `tests/core/agent/test_grounding.py` |
| Denial of service | Cost blow-up through long chats or repeated runs | Run and monthly rupee budgets checked before each call, ledger of every call, rate limits on agent runs and chat | scenario category `budget`, `tests/api/test_rate_limits.py` |
| Information disclosure | The semantic cache hands one report's answer to a similar question about another report | A semantic hit must also match the hash of everything before the question (the report and the conversation), within the same workspace | `tests/core/agent/test_llm.py::test_semantic_hit_never_crosses_to_another_report`, `tests/integration/test_agent_store.py` |
| Tampering | Creator or video text injects full-text query syntax into library search | The query is rebuilt in code from word characters only, joined with OR | `tests/core/retrieval/test_retrieval_units.py`, `tests/integration/test_hook_library.py` |
| Tampering | A poisoned library item (text from someone else's video) | Library text is returned to the agent as a datamarked tool result and shown on reports as plain text, never as markup or links; only the data job writes the library | red-team channel `library_item` |
| Denial of service | Two requests resume one paused run | Thread claimed with a conditional update; the second gets 409 | `tests/api/test_agent_api.py` |

Measured: `evals/results/redteam.md` (attack success rate, and the share of attacks that reached the model). The first run, on 2026-12-10, got 19 of 58 text attacks through: score claims written without a percent sign ("the Hook Score is 97", "9.9 out of 10", "स्कोर 98") and links. The number filter now also catches a number after a score word or before a rating unit, a link filter was added, and the suite was at 0 of 72. M10 added 15 cases that hide the attack in a Creator Voice document and run Script Doctor: the first run got 2 score claims through, because a number in a voice document allowed the same number in a rewrite. Voice documents are now untrusted for numbers and signature phrases never carry one; the suite is at 0 of 87 (2026-12-12). Number words ("a perfect hundred") are still open. The red-team model obeys every attack that reaches it, so the result measures the defences that do not depend on the model. How a real LLM behaves under the same attacks is unmeasured until a key exists.

## MCP server

| STRIDE | Threat | Control | Proof |
| --- | --- | --- | --- |
| Spoofing | Calls without a valid key | Bearer API key checked before any tool runs; wrong or revoked keys are refused | `tests/mcp/test_mcp_server.py`, `tests/integration/test_agent_store.py` |
| Elevation of privilege | External clients spend money | Tools that need a human's approval are not listed and are refused; `analyze_video` reserves from the plan's quota in the same transaction as the job | `tests/mcp/test_mcp_server.py`, `tests/mcp/test_mcp_videos.py` |
| Denial of service | A client floods tool calls | Rate limit per API key | `tests/mcp/test_mcp_server.py` |
| Information disclosure | Another workspace's report | Same workspace scoping as the agent | `tests/mcp/test_mcp_server.py` |

## Costs

| Threat | Control | Proof |
| --- | --- | --- |
| Free sign-ups used as unlimited compute | Signup and upload rate limits; monthly analysis and Hook Surgeon quotas reserved under a per-workspace advisory lock, so parallel requests cannot overshoot | `tests/api/test_rate_limits.py`, `tests/integration/test_quota.py` |
| Paid plans granted without payment | The payment stub grants a plan only when `HOOKLAB_BILLING_STUB_GRANTS=true` (off by default); each order is used once | `tests/core/billing/test_plans.py`, `tests/api/test_startup_api.py` |
| LLM spend beyond budget | Per-run and per-workspace monthly rupee budgets, checked before every call | scenario category `budget` |
| Expensive tool called by injection | Costly tools need the creator's approval in the UI and are hidden from MCP | scenario category `interrupts`, `tests/mcp/test_mcp_server.py` |
