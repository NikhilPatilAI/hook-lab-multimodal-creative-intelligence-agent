# Hook Lab model card: weights v1

Published 2026-12-11 as the GitHub release `weights-v1` of this repository (archive `hooklab-weights-v1.tar.gz`, checksum in the release's `SHA256SUMS`). Install with `make weights`.

## What is in the archive

* `tier0/tier0-20261211-94b9b42e`: LightGBM on 42 hook features measured by Hook Lab's perception pipeline (`model.txt`), with the feature names, the training label quantiles and the 1st and 99th percentile of each feature (`meta.json`).
* `tier1/tier1-20261211-dc7407ac`: five seeds of the fusion network over SigLIP 2 frame, Whisper-small encoder audio and multilingual E5 small text embeddings of the first 5 seconds (`weights.npz`), the audio normalisation and the out-of-distribution reference bank (`norm.npz`), and the stacking weight, interval and OOD threshold (`meta.json`). Served in NumPy, stacked on Tier 0 with weight 0.5.
* `LATEST` in each folder, and this card.

The embedding models themselves are not in the archive: Hook Lab downloads them at run time from their own sources (`docs/VERSIONS.md`), each under its own licence.

**Derived from training videos:** the OOD bank in `norm.npz` holds one 768-number SigLIP 2 vector per training video (1,400 vectors, float16, no ids, titles or text). It is used only to flag a new video as unlike anything in training. It cannot rebuild a video, but it is data derived from SnapUGC clips, so it carries the same licence caveat as the rest.

## What the score means

A **rank among Snapchat Spotlight videos** on a 0 to 100 scale, not a share of viewers who keep watching: the SnapUGC label is rank-normalised by its authors (ADR 0010). It is a prediction with a 90% interval, never a guarantee.

## Measured quality (test split snapugc_v1, from `evals/results/tier1.json`)

* Spearman rank correlation 0.614 [0.529, 0.682] on 299 held-out videos (95% bootstrap interval). Tier 0 alone: 0.426; a title-and-description model: 0.130 (`evals/results/tier0.json`).
* 90% split conformal interval: plus or minus 37.3 rank points, covering 92.0% of test videos.
* 2.0% of test videos flagged out of distribution.
* A zero-shot gpt-6-sol baseline shown the same first 5 seconds: 0.394 [0.296, 0.496] (`evals/results/zeroshot.json`).

Full tables: `RESULTS.md`.

## Tier 2 (not in the weights v1 archive, not served yet)

* `Qwen/Qwen3-VL-2B-Instruct` (Apache 2.0, revision `89644892`), LoRA rank 16 on the language model's projections plus a linear head on mean-pooled hidden states, 8 frames of the first 5 s and the hook text as input, 3 epochs on a Kaggle Tesla T4 in fp16 (ADR 0016). Learning rate 1e-4, chosen over 2e-4 on the train holdout (Spearman 0.651 against 0.650).
* Test (299 videos, `evals/results/tier2.json`): alone 0.680 [0.608, 0.742]; stacked with Tier 0 + Tier 1 at weight 0.55 (set on val) 0.697 [0.622, 0.759]; paired gain over the served stack +0.082 [+0.034, +0.128]; 90% interval plus or minus 34.8 rank points with 92.3% test coverage.
* Needs a GPU: 0.73 s a video on a T4. The LoRA adapter (about 70 MB) and head stay in `data/models/tier2_runs/` (gitignored) until serving is decided.

## Training data and its limits

* 2,010 SnapUGC clips whose links still worked (1,400 train, 310 val, 299 test, split by a hash of the id; first 10 s only). See `docs/DATA_CARD.md`.
* Mostly English, non-Indian Spotlight content. Accuracy on Instagram Reels, YouTube Shorts and Hinglish videos has not been measured.
* **Licence:** SnapUGC publishes no licence or terms of use. The Apache 2.0 licence of this repository covers the code that trains and serves these weights, not any rights in the data. Nikhil Patil decided to train on it and publish the weights (2026-12-10 and 2026-12-11), and made the repository and the release public on 2026-12-15, knowing this risk; revisit before a commercial launch.

## Intended use

Ranking the opening of a creator's own video against Spotlight norms, inside Hook Lab, with its interval and out-of-distribution warning shown. Not for judging people, ranking creators against each other, or any decision about a person.
