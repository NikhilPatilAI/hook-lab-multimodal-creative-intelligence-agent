# ADR 0013: Script Doctor scores text with the trained model's text branch; Creator Voice is code

Date: 2026-12-12. Status: accepted.

## Context

Spec M10 asks Script Doctor to take a Hinglish or Devanagari script, write 5 rewrites and re-score them, and Creator Voice to learn a creator's style from their old scripts with a measurable effect. Three facts shaped how:

* **There is no text-only model to borrow, and an LLM may not score.** The served Tier 1 fusion model was trained with whole modalities dropped, so its text branch can run with frames and audio masked. Scored that way (`ml/eval/text_branch.py`, `evals/results/text_branch.md`), the opening speech alone ranks held-out hooks at SROCC 0.203 [0.057, 0.342] on 158 test videos, against 0.612 for the full model on video. It is weak, and it is a measured number from a trained model, which an LLM's opinion is not.
* **The training data has almost no Hinglish.** Of 737 training hooks with speech, 3 are in Devanagari and 0 in Roman Hinglish (at least 30% Hindi words). A score for a Hinglish script is unmeasured.
* **Most of the value is the rewrites, not the score.** With a 90% interval of plus or minus 45.4 rank points, a text score cannot tell two good hooks apart; it can only flag one that is clearly weaker.

## Decision

* **Scoring.** `TextScorer` embeds "speech: " plus the hook (E5, as in training) and runs the Tier 1 members with frames and audio masked (`Tier1Scorer.text_member_scores`). It is not blended with Tier 0, which needs video features. Only the opening that fits the first 5 s is scored: the 75% quantile of words spoken in the first 5 s of training videos (16 words).
* **Calibration asset.** The eval writes `hooklab_core/assets/script_doctor.json` (conformal half width 45.4 from val, test coverage 93.7%, SROCC, null-edit margin, hook length, training language counts, feature links), keyed to the model version. A different served model gets no Script Doctor score until the eval is run again (`make eval-text`).
* **"Beats your hook" rule.** As in ADR 0012, a rewrite beats the original only when every member's gain minus a null-edit margin is above zero. The margin is the 95% quantile of the largest member move under case and punctuation edits: 6.86 rank points (394 edits).
* **Language honesty.** Hindi or Hinglish text gets a warning quoting the training counts. The "Roman Hinglish default with a Devanagari toggle" in the spec is read as a script choice: the language mix follows the input and the voice; the Devanagari form is given when a line has Hindi.
* **Reasons are data descriptions.** Each rewrite lists which of five plain features it gains or loses (question early, talks to the viewer, number early, warning, greeting start) with the training-set difference and its CI. Only "question early" has a CI that excludes zero; the others are labelled as unclear. They describe the data, not causes.
* **Rewrites.** The strong LLM writes exactly 5 rewrites. The hook, the voice profile and example lines go in datamarked data blocks, with a canary. An answer is used only if it parses, cites only known example ids, repeats no canary, has no link, does not copy the hook, fits in twice the scored length, and has no score-like number that the creator's own hook does not contain. One retry, then template rewrites, labelled as templates. With no LLM (DEMO_MODE) templates are used from the start.
* **Creator Voice is code, not a model.** Uploaded `.txt`, `.md`, `.srt` and `.vtt` files (at most 20, 100,000 characters each) are cleaned of caption numbers and timestamps and split into lines. The profile is counted: Hindi and Devanagari shares, words per line, question and exclamation rates, viewer address, signature phrases (2 to 4 word phrases in at least 2 lines, never one with a number, a score word or a link) and vocabulary. Lines are embedded with E5 into pgvector; the rewriter sees the 5 lines nearest the hook, with a word-overlap fallback when E5 is missing.
* **Blind test.** For a voiced run, the best rewrite with the voice and the best without it are shown in random order; the creator's first pick is stored in `voice_tests` and tallied per voice. This is the evidence that matters, and M12's Arena reads it.
* **Agent and MCP tools never call the server's LLM.** `analyze_script` scores; `rewrite_hook` ranks the caller's own candidates, or template rewrites; `get_creator_voice` returns profiles as data. An MCP client writes its own rewrites and Hook Lab scores them.

## Consequences

* The score is a weak check and the UI says so next to it: rank correlation 0.20, a wide interval, "predicted, not guaranteed", and a language warning for Hindi and Hinglish.
* The red team found that a score in a voice document licensed the same score in a rewrite (the number check accepted numbers from the voice lines). Voice documents are now untrusted for numbers, and signature phrases never carry one. 15 voice-document cases (`voice_doc`) are in the red-team suite.
* The template eval (`make eval-voice`) shows the voice moves the Hindi mix of rewrites closer to the creator's, while the trained scorer never ranks the signature-phrase template first.
* **The voice decides the language (owner decision, 2026-12-12).** The first live run showed the rule "an English hook stays English" keeping Hinglish creators in English. Code now sets the rewrite language: Hinglish when the voice's lines are at least 30% Hindi words, or when the hook has Hindi; the rule in the prompt is built from numbers only, so no creator text reaches the system prompt. Re-measured live: the top rewrite's Hindi mix gap falls from 28.1% to 9.6% with the voice, and it uses a signature phrase in 25% of hooks (0% without). Whether rewrites sound like the creator is for blind tests with real creators.
* Hinglish scores stay unmeasured until labelled Hinglish hooks exist (M12 Ledger, or a licensed Indian dataset).
