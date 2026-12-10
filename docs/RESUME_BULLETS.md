# Resume bullets

Every number is read from `evals/results/`. `[X]` stays until the eval that produces it has run (`make eval`).

* Built Hook Lab, a multimodal system that predicts how many viewers of a Reel or Short keep watching past 5 seconds, trained on real retention labels with a 90% conformal interval: Spearman [X] on held-out videos versus [X] for a zero-shot LLM baseline.
* Designed a CPU-only perception pipeline (speech with word timestamps, bilingual Latin and Devanagari OCR, face presence, cuts, loudness) behind a Postgres job queue: upload to finished report in 41.2 s on a laptop CPU, 2.5 s on re-upload from the stage cache (`evals/results/api_roundtrip.json`).
* Benchmarked three OCR engines on 60 synthetic 9:16 frames and shipped the best: 1.1% character error rate overall, 2.8% on Devanagari, 0.0% on Roman Hinglish (`evals/results/ocr_benchmark.json`).
* Shipped a Next.js web app with live Server-Sent Event progress, a report player synced to a timestamped timeline, httpOnly sessions behind a streaming proxy, and an end-to-end Playwright test on the real stack.
* Built a LangGraph agent and MCP server over one tool registry, with Postgres-checkpointed human-in-the-loop interrupts that survive API restarts, per-node tool allow-lists, datamarked untrusted text, code-enforced citation grounding and per-run rupee budgets: 70 of 70 recorded scenarios pass, including 10 prompt-injection and 5 score-honesty cases (`evals/results/agent_scenarios.json`).
* Red-teamed the agent with 72 generated attacks (text burned into frames in three scripts, synthetic speech, poisoned library items, pasted scripts) against an attacker model that obeys every injection it sees; the first run got 19 of 58 text attacks through, the fixes brought the full suite to 0 of 72, and CI now fails on any success (`evals/results/redteam.json`).
