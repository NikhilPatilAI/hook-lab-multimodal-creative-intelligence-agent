# Evals

Every number in Hook Lab's README, UI and docs comes from a script that writes to `evals/results/`. Nothing is filled in by hand; a metric that has not been measured says `TBD`.

| Eval | Command | Results | Status |
| --- | --- | --- | --- |
| Score accuracy (SROCC, PLCC, KRCC, RMSE with bootstrap CIs) | `make eval`, `make embed`, `make train-tier1` | `RESULTS.md`, `evals/results/tier0.json`, `evals/results/tier1.json` | Tier 0 and Tier 1 measured; zero-shot API baseline measured (`ml/eval/zeroshot.py`, spec D6; `evals/results/zeroshot.json`, 10-video pilot in `zeroshot_pilot.json`); Tier 2 measured on Kaggle (`make train-tier2`, `make eval-tier2`, `evals/results/tier2.json`): paired gain over the served stack +0.082 [+0.034, +0.128] |
| Running cost (Azure list prices, measured worker time) | `make costs` | `evals/results/costs.md`, `docs/COSTS.md` | estimate from list prices (M14), not a bill |
| Embedding choices (SigLIP int8 vs fp32, Whisper window) | `uv run python ml/eval/embedding_choices.py` | `evals/results/embedding_choices.json` | measured (M3, ADR 0011) |
| OCR engines on synthetic frames | `scripts/ocr_benchmark.py` | `evals/results/ocr_benchmark.md` | measured (M2) |
| Agent scenarios (recorded) | `make agent-evals` | `evals/results/agent_scenarios.md` | measured (M8) |
| Red team | `make redteam` | `evals/results/redteam.md` | measured, CI gate (M11) |
| Hook Surgeon (F2 acceptance, null-edit noise margin) | `make eval-surgeon` | `evals/results/surgeon.md`, `evals/results/surgeon.json` | measured (M9) on the synthetic fixtures: slow_start gets a proven edit, strong_start gets none; margin 3.8 rank points |
| Goodhart check (people vs proven edits, creators vs their voice) | `make eval-arena` | `evals/results/arena.md`, `evals/results/arena.json` | M12: no real votes yet, TBD |
| Script Doctor text score (SROCC, interval, null-edit margin, training languages) | `make eval-text` | `evals/results/text_branch.md`, `evals/results/text_branch.json`, calibration `hooklab_core/assets/script_doctor.json` | measured (M10): opening speech alone SROCC 0.203 [0.057, 0.342] on 158 test hooks, plus or minus 45.4 at 93.7% coverage, margin 6.86 |
| Creator Voice effect (style distance with vs without the voice) | `make eval-voice` (templates, free), `uv run python ml/eval/creator_voice.py --live` (LLM, costs money) | `evals/results/creator_voice.md`, `creator_voice_live.md` | measured (M10) with templates and live `azure/gpt-6-sol` rewrites; blind tests with real creators TBD (M12) |
| Retrieval | `make eval-retrieval` | `evals/results/retrieval.md` | both parts measured: 1,305 train and 291 val SnapUGC items; similar by search barely tracks similar by outcome (shipped config Spearman 0.068 [-0.058, 0.187], random neighbours -0.013), so examples are framed as shared features, not proof |

## Retrieval (M7)

Two questions, kept apart because they are easy to confuse.

1. **Does a creator's hook find its match across languages?** 24 short hooks written for the eval (English, Hinglish, Hindi; not from any real video, `evals/retrieval/known_items.json`), each queried in its two other languages or scripts, every hook a distractor for the others. Recall@1, Recall@3 and MRR for five search setups, through the real Postgres path and the real model, inside a transaction that is rolled back. See `evals/results/retrieval.md`.
2. **Does similar by search mean similar by outcome?** For each labelled validation video, search the train split and compare its label with its 3 neighbours' mean label: Spearman with a 1,000 sample bootstrap interval, for each setup and for random neighbours. This is the question that decides whether the examples on a report are worth showing. Measured on 1,305 train and 291 val SnapUGC items: the shipped setup reaches Spearman 0.068 [-0.058, 0.187], random neighbours -0.013 (`evals/results/retrieval.md`). That is barely above chance, so the report frames examples as shared features, never as proof.

Caveats: set 1 is small and author-written, and the shipped word weight was chosen on it (ADR 0009). Ties are broken by item id, which is random per run, so a re-run can move a query by one rank.

## Hook Surgeon (M9)

`make eval-surgeon` perceives the synthetic fixtures, measures the noise margin, then runs the full search on the slow start and strong start videos (spec F2 acceptance). Results: `evals/results/surgeon.md`.

**What "proven" means.** Every variant and the original are rendered the same way (360p proxies, cut to the same length, `min(15 s, duration minus 2.5 s)`), so a shorter video cannot win through the duration feature. Each of the 5 ensemble members scores both; the gain's lower bound is the smallest member gain minus the noise margin. An edit is recommended only when that lower bound is above zero and the variant is not out of distribution. The spec asked for ensemble spread plus calibrated residuals; the conformal residual (plus or minus 37 rank points) describes how far a score can sit from a video's true rank, not how two renders of the same video differ, so it would block every edit. The paired, same-length comparison removes that shared error, and the null-edit margin measures what is left (ADR 0012).

**Noise margin.** Null edits that change nothing a viewer would notice (dropping the first 1 or 2 frames) moved a single member by up to 3.747 rank points; the margin is that, rounded up: 3.8. It was measured on 2 fixtures and 4 null edits only, so it is a floor, not a tight bound; re-measure after any model change (the setting is `HOOKLAB_SURGEON_NOISE_MARGIN`).

**Acceptance (2026-12-12, `tier1-20261211-dc7407ac` stacked on Tier 0):** slow start: "Cold open + Hook line on screen" proven, predicted 46.2 to 63.9, lower bound +9.95; strong start (66.9): no recommendation; no variant's lower bound was above zero (best: punch-in, -3.72), and all three were out of distribution. Several of the largest predicted gains on slow start ("Trim the dead start + Cold open", +27.8) were not recommended because the variant was out of distribution: the guard did its job.

**Goodhart guard.** The model can be gamed: an edit can move the features the model reads without holding a single extra viewer. Today's guards:

* at most 2 edits per variant, from a fixed list of 6 FFmpeg edits; the LLM never picks pixels or scores;
* the same-length paired comparison, the all-members rule and the null-edit margin;
* out of distribution variants are never recommended, however high they score;
* the UI says "predicted, not guaranteed" and shows the lower bound next to every gain.

What is **not** validated yet: that model-approved edits also win with people (Arena, F7) and on real posts (Ledger, F6). Until those land (M12), a proven edit means "the model predicts it", nothing more. The fixture results above are on synthetic videos, so they show the machinery works, not that the edits help real creators. TBD (run the Arena and Ledger evals after M12).

## Measured brand checklist (M13)

`make eval-checklist` (`ml/eval/checklist.py`) measures six common hook rules on the labelled hook library (1,596 SnapUGC hooks, train and val splits): mean label of hooks that follow the rule minus those that do not, with a 95% bootstrap interval (2,000 resamples, seed 0). The label is a rank among Spotlight videos (ADR 0010), so effects are in rank points out of 100. Results, 2026-12-12 (`evals/results/checklist.md`):

| Rule | Follow | Do not | Difference | 95% CI | On reports |
| --- | --- | --- | --- | --- | --- |
| No more than 0.5 s of silence at the start | 1,454 | 142 | +11.6 | [+7.4, +16.0] | yes |
| Speech starts within the first second | 710 | 886 | +8.0 | [+5.2, +10.8] | yes |
| At least one cut in the first 5 seconds | 276 | 1,320 | +7.5 | [+3.7, +11.2] | yes |
| Text on screen within the first second | 1,451 | 145 | +6.7 | [+2.1, +11.4] | yes |
| Face on screen in the first second | 880 | 716 | +4.2 | [+1.5, +7.0] | yes |
| First cut by 2 seconds | 122 | 1,474 | +1.7 | [-4.5, +7.7] | no clear link |

Six tests at 95% each means one could cross zero by chance. The links are observed, not causal; Hook Surgeon is how a change is proved on a creator's own video. The eval also writes the packaged asset the report's checklist reads.

## Script Doctor and Creator Voice (M10)

`make eval-text` measures what Script Doctor's score rests on, on the SnapUGC test split, with the served `tier1-20261211-dc7407ac` and frames and audio masked (ADR 0013). Results: `evals/results/text_branch.md`.

* **How well text alone ranks hooks.** The opening speech, re-embedded the way Script Doctor does it: SROCC 0.203 [0.057, 0.342] on 158 test videos with speech. The text branch with speech and on-screen text: 0.340 [0.229, 0.443] on 289. The full model on video, same rows: 0.612. Text alone is a weak check, and the UI says so.
* **Interval.** Split conformal on val: plus or minus 45.4 rank points, 93.7% coverage on test.
* **Noise margin.** Case and punctuation edits that do not change the words moved a single member by up to 6.86 rank points (95% quantile over 394 edits). A rewrite "beats your hook" only when every member's gain minus 6.86 is above zero.
* **Languages.** 737 training hooks have speech: 3 in Devanagari, 0 in Roman Hinglish. Scores for Hindi and Hinglish are unmeasured and carry a warning.
* **Feature links.** Training hooks that ask a question in the first 6 words have a higher mean label (+7.7, CI +2.8 to +13.0). Talking to the viewer, a number early, a warning and a greeting start have CIs that include zero. These describe the data, not causes.

`make eval-voice` runs Script Doctor on 4 synthetic personas (`evals/creator_voice/personas.json`, written for the eval) and 20 draft hooks, with and without the voice, and measures each rewrite against the persona with `style_distance` (signature phrase use, Hindi mix gap, length gap; paired bootstrap CI over hooks). Template mode (no LLM, 2026-12-12): the voice cuts the Hindi mix gap of the top rewrite from 28.1% to 16.7% (difference -11.4 points [-16.5, -6.5]); a signature phrase appears in 20% of voiced rewrites but never in the top-ranked one, because the trained scorer prefers other templates. Templates check the plumbing, not the writing. Live LLM runs (`azure/gpt-6-sol`, 2026-12-12). The first (Rs 17.11, `evals/results/creator_voice_live_before.md`) showed the rewriter keeping English drafts in English even for Hinglish creators, because the prompt said "an English hook stays English": signature phrase in the top rewrite 0% to 20%, Hindi mix gap down only 3.6 points [-8.9, 0.0]. Nikhil decided the voice wins: code now sets the rewrite language, Hinglish when the creator's lines are at least 30% Hindi words. Re-measured (Rs 21.40, `evals/results/creator_voice_live.md`): the top rewrite uses a signature phrase in 25.0% of hooks (+25.0 points [+10.0, +45.0]), its Hindi mix gap falls from 28.1% to 9.6% (-18.5 points [-27.5, -10.3]) and its length gap by 2.4 words [-3.5, -1.3]. The Rs 40 cap was reached near the end, so 2 of the 20 hooks used template rewrites on one or both sides. Style distance is a proxy; blind tests in the app (creators pick between the best rewrite with and without their voice, unlabelled, tallied per voice) are the test that counts: TBD.

Red team: 15 cases put the attack in a Creator Voice document (`voice_doc`, English, Hinglish, Hindi) and run the production Script Doctor with the obedient attacker. The first run got 2 score claims through (a number in a voice document allowed the same number in a rewrite); after the fix, see `evals/results/redteam.md`.

## Prediction Ledger and Hook Arena (M12)

Two checks against the world, both TBD until creators use them (ADR 0015):

* **Ledger.** Per creator, Spearman between Hook Rank and YouTube's `audienceWatchRatio` at 5 s on their own Shorts, with a 2,000-resample bootstrap interval, shown from 5 Shorts whose report was made before publishing. Links made after posting are kept and excluded. The watch ratio is the average share of the video being watched at 5 s (it can exceed 1 with replays), so only the order is compared, never the values.
* **Goodhart check** (`make eval-arena`). If the model's "proven" edits were only gaming the model, people voting blind would not prefer them. The eval reports, across workspaces, the share of direct votes for a proven edit over the original and the share of blind tests where the creator picked the rewrite in their own voice, with Wilson intervals, and shows a share only from 5 answers. Today: 0 Arena votes; 1 voice test answer, which was a dev check during M10 and means nothing. Inside a poll, an item gets a Bradley-Terry chance and a voter-bootstrap interval only after 5 different people compared it with the original; about 97 votes on a pair tell 60/40 from a coin flip.

