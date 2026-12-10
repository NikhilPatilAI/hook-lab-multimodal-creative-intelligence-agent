# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Next.js (latest stable, App Router, TypeScript), Tailwind CSS, shadcn/ui, Framer Motion used sparingly, a typed client generated from the FastAPI OpenAPI schema (pinned by the founding spec, `docs/BUILD_PROMPT.md` section 11). The app lives in `apps/web` and talks to the M4 API.

## Users

Primary (confirmed 2026-12-09): solo Indian creators posting Instagram Reels and YouTube Shorts, Hinglish first, mostly working on their phones. Their job: "Before I post this, tell me if the opening will hold, where people will drop, and help me fix it in my own Hinglish."

Secondary: small creator agencies checking many clients' videos and needing a number with evidence they can defend; D2C brands choosing which short ad opening to run.

## Product Purpose

Hook Lab predicts the share of viewers who keep watching past the first 5 seconds, explains where in those 5 seconds they are likely to drop with timestamped evidence, and proves suggested edits by re-scoring them before showing them. Success: a creator changes an opening because of Hook Lab and their real retention confirms it.

## Positioning

A number trained on real viewing outcomes, with a 90% interval and a public track record, at a creator price, Hinglish first. Neighbours either give an unvalidated virality score (clipping tools), measure eye tracking instead of retention, or need enterprise ad history. Measurement is separated from generation: trained models produce every number; language models only explain and rewrite. Detail: `docs/POSITIONING.md`.

## Operating Context

The creator finishes an edit on their phone, uploads the video (MP4, MOV or WEBM, up to 3 minutes and 200 MB), watches each analysis stage finish live, then reads the report beside the player: the Attention Risk Timeline (ten 0.5 s windows over the first 5 s, dead moments flagged), evidence chips that seek the video, and later Hook Surgeon's tested edits and Script Doctor's Hinglish rewrites. Analysis takes tens of seconds on a CPU.

## Capabilities and Constraints

* Built: perception (cuts, motion, speech with word times, on-screen Latin and Devanagari text with size, contrast and safe zone, face presence only, loudness), the timeline and evidence chips, the upload API with live SSE progress and reports.
* Not yet: any Hook Score. Until a model trained on SnapUGC exists (blocked on its licence check), reports say the score is unavailable. No surface may show a placeholder score.
* Planned screens (spec section 11): landing, sign up and onboarding, upload with live progress, report, Hook Surgeon before and after, Script Doctor, Creator Voice, Arena, Ledger, `/science`, share page, settings.
* Face presence only: no recognition or identity inference, ever.

## Brand Commitments

* Name: Hook Lab. Its own identity, never a copy of a competitor's UI, branding or copy.
* Honest UI: intervals, out of distribution warnings, "predicted, not guaranteed". Never overclaim.
* UI copy is English only (Nikhil, 2026-12-09). Hinglish lives in the product's work on the creator's own content (hook rewrites in Roman Hinglish, Devanagari or English), never in interface copy.
* Visual direction is open (Nikhil, 2026-12-09): the spec's dark editorial lab look is a starting idea, not a pin; light, dark or colour-led are all allowed.

## Evidence on Hand

* Measured: OCR benchmark (`evals/results/ocr_benchmark.md`), perception timings (`evals/results/perception_timings.md`), API round trip 41.2 s upload to report and 2.5 s re-upload (`evals/results/api_roundtrip.md`).
* Synthetic fixture videos and their real timelines (`tests/fixtures/generated/`), usable as labelled demo material.
* Absent, never to be fabricated: accuracy numbers (SROCC, PLCC), Hook Scores, users, testimonials, customer logos, pricing, press.

## Product Principles

1. Measured, not vibes: every number on screen comes from an eval output or a trained model; otherwise it says TBD or unavailable.
2. Prove, don't claim: show the evidence with its timestamp before the conclusion.
3. The first 5 seconds are the product: every screen keeps them at the centre.
4. Built for a phone in a creator's hand. Interface in English; rewrites in the creator's own language.
5. Untrusted text inside videos is shown as data, never as instructions.

## Accessibility & Inclusion

WCAG AA contrast, full keyboard navigation, captions on every player (spec section 11). Devanagari must render with correct shaping.
