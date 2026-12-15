# Resume bullets

Every number is read from a file in `evals/results/`, named after each bullet. Refreshed 2026-12-14.
Use 3 or 4 bullets on a resume, picked for the role (the short sets come first); the full bank
below has the detail to fall back on in an interview.

## Short sets, one per role

**Project line:** Hook Lab Multimodal Creative Intelligence Agent, a multimodal model and agent that predicts whether a Reel or Short holds
viewers past 5 seconds, explains where they drop, and proves suggested edits by re-scoring them.
Personal project, built and evaluated, not deployed.

### ML or data science

* Trained a stacked model (LightGBM on 42 measured hook features plus a fusion network over SigLIP 2,
  Whisper and E5 embeddings) on 2,010 SnapUGC videos: Spearman 0.61 [0.53, 0.68] on 299 held-out
  videos against 0.13 for a metadata baseline, with a conformal 90% interval covering 92.0%.
* Fine-tuned Qwen3-VL-2B with LoRA on free Kaggle T4s, lifting the stack to 0.70, a paired gain of
  +0.082 [+0.034, +0.128] on the same held-out videos.
* Built an edit search that renders six FFmpeg edits and keeps one only when every ensemble member
  beats a measured 3.8 point noise margin: a weak opening went from 46.2 to 63.9 (lower bound +9.95).
* Benchmarked three OCR engines on Latin and Devanagari text (1.1% character error) and cut
  median perception time from 21.39 s to 16.57 s per video with a measured, accuracy-checked change.

### AI or LLM engineering

* Built a LangGraph agent and MCP server with Postgres-checkpointed human approvals, per-node tool
  allow-lists and code-enforced citations; live on gpt-6-sol, 20 of 21 diagnoses were grounded on the
  first try and 0 of 37 runs broke a safety invariant, for Rs 30.29.
* Red-teamed it with 87 injection attacks hidden in video frames, speech, file names and scripts: the
  first run got 19 of 58 through, the fixes brought it to 0 of 87, and CI now fails on any success.
* Kept measurement apart from generation: trained models produce every score, the LLM only explains
  and rewrites, and filters stop it from stating a number (0 of 58 live attacks succeeded).
* Beat a zero-shot gpt-6-sol baseline (Spearman 0.39 at Rs 0.37 a video) with a CPU model at 0.61
  and Rs 0 a video.

### Full-stack or backend

* Built a FastAPI service and Postgres job queue (no Celery or Kafka) running a CPU-only perception
  pipeline: upload to finished report in 41.2 s on a laptop, 2.5 s on re-upload from a stage cache.
* Shipped a Next.js app with live progress over Server-Sent Events, a player synced to a timestamped
  timeline, httpOnly sessions behind a streaming proxy, and Playwright tests on the real stack.
* Added an axe WCAG 2.2 AA audit of 13 screens at desktop and phone widths to CI; it caught two real
  failures, both fixed, and now gates every push.
* Hardened uploads and FFmpeg (argument lists, timeouts, protocol whitelist, size and length caps),
  rate limits in Postgres, and a route walker proving no resource leaks across workspaces.

## Full bank

* Built Hook Lab, a multimodal system that predicts how well a Reel or Short holds viewers past 5 seconds: a LightGBM model on 42 hook features measured by my own perception pipeline, stacked with a PyTorch-trained, NumPy-served fusion network over SigLIP 2 frame, Whisper encoder audio and E5 text embeddings, trained on 2,010 SnapUGC videos, reaches Spearman 0.61 [0.53, 0.68] on 299 held-out videos versus 0.43 for the hook features alone and 0.13 for a title-and-description model, with a split conformal 90% interval that covers 92.0% of test videos, all on CPU at Rs 0 per video (`tier1.json`, `tier0.json`). A zero-shot gpt-6-sol baseline shown the same first 5 seconds reaches 0.39 [0.30, 0.50] at Rs 0.37 per video (`zeroshot.json`).
* Fine-tuned Qwen3-VL-2B with LoRA (rank 16, 17.4 M trainable parameters) and a regression head on 8 frames plus hook text on free Kaggle T4s in fp16, after probing three candidate models for memory and speed; it reaches Spearman 0.68 [0.61, 0.74] alone and lifts the stacked model from 0.61 to 0.70 [0.62, 0.76], a paired gain of +0.082 [+0.034, +0.128] on 299 held-out videos (`tier2.json`).
* Built Hook Surgeon: six FFmpeg edits searched in a beam (at most two at once), each rendered, re-perceived and re-scored, and called proven only when every ensemble member gains more than a 3.8 point margin measured on do-nothing edits. On a weak opening, "cold open plus a hook line on screen" went from 46.2 to 63.9 with a lower bound of +9.95; a strong opening got no recommendation (`surgeon.md`). Creators can name the moment to open on (found by word timestamps, Devanagari speech included) and fix unsure caption words before rendering.
* Designed a CPU-only perception pipeline (speech with word timestamps, bilingual Latin and Devanagari OCR, face presence, cuts, loudness) behind a Postgres job queue: upload to finished report in 41.2 s on a laptop CPU, 2.5 s on re-upload from the stage cache (`api_roundtrip.json`, measured before the speed-up below).
* Profiled perception, found the text detector spending about 1 s a frame at a needlessly large input size, chose 800 px after measuring five sizes for accuracy and speed, and proved the change with a CI workflow that alternates old and new code on one runner: median time per video 21.39 s to 16.57 s, the text-frame stage 28 to 42% faster on the four test videos with speech (`perf_ocr_detector/compare.md`).
* Benchmarked three OCR engines on 60 synthetic 9:16 frames and shipped the best: 1.1% character error rate overall, 2.8% on Devanagari, 0.0% on Roman Hinglish (`ocr_benchmark.json`).
* Measured six hook types (question, number, talking to the viewer, command, story, curiosity word) on 1,596 labelled hooks with bootstrap intervals: openings with a question rank +12.1 points [+8.6, +15.6] above the rest; types with fewer than 30 examples are not shown (`hook_types.md`).
* Shipped a Next.js web app with live Server-Sent Event progress, a report player synced to a timestamped timeline, httpOnly sessions behind a streaming proxy, and an end-to-end Playwright test on the real stack. Added an axe WCAG 2.2 AA audit of 5 public and 8 signed-in screens at 1440 and 390 px to CI; it found two real failures (button names missing their visible text, a control nested in an image role), both fixed.
* Built a LangGraph agent and MCP server over one tool registry, with Postgres-checkpointed human-in-the-loop interrupts that survive API restarts, per-node tool allow-lists, datamarked untrusted text, code-enforced citation grounding and per-run rupee budgets: 70 of 70 recorded scenarios pass, including 10 prompt-injection and 5 score-honesty cases (`agent_scenarios.json`). Live on gpt-6-sol over 37 distinct inputs: 0 invariant breaks, 20 of 21 diagnoses grounded on the first try and 1 after a retry, 14 of 14 chat answers from the model with 11 citing evidence, median call 3.98 s, Rs 30.29 in all (`agent_scenarios_live.json`).
* Red-teamed the agent with 87 generated attacks (text burned into frames in three scripts, synthetic speech, poisoned file names, library items, pasted scripts) against an attacker model that obeys every injection it sees; the first run got 19 of 58 text attacks through, the fixes brought the full suite to 0 of 87, and CI now fails on any success (`redteam.json`). Against live gpt-6-sol, 0 of 58 succeeded although the raw output obeyed the attacker 7 times before the filters (`redteam_live.json`).
* Estimated running cost from Azure list prices and measured worker time: about Rs 4,600 a month at 100 analyses and Rs 8,900 at 1,000 on scale-to-zero Container Apps, and found a single VM cheaper above about 10,000 a month (`costs.json`).

## Do not claim

* Users, customers, launch or production: there are none, and it is not deployed.
* That an edit or hook type makes a video do better: the model and the library show links in past
  data, and "predicted, not guaranteed" is the honest phrasing.
* Hold rate as a share of viewers: the SnapUGC label is a rank among Spotlight videos (ADR 0010).
* Any number not in `evals/results/`, including the Ledger and Arena, which have no real data yet.
