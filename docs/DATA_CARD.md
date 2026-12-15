# Data card: SnapUGC subset (snapugc_v1)

Checked 2026-12-10 and 2026-12-11.

## Source

* Paper: Li et al., "Delving Deep into Engagement Prediction of Short Videos", ECCV 2024 (arXiv 2410.00289). Challenge release: VQualA 2025 EVQA-SnapUGC (arXiv 2508.02516).
* Files: `train_data.csv` (106,192 rows: Id, Title, Description, Download_link, ECR) and `val_data.csv` (6,000 rows, no labels), from the authors' Google Drive link in github.com/dasongli1/SnapUGC_Engagement.
* Videos: Snapchat Spotlight videos on Snap's CDN (`cf-st.sc-cdn.net`, `bolt-gcdn.sc-cdn.net`), fetched one by one from the links in the CSV. The downloader accepts https on those two hosts only, caps a download at 50 MB, and runs every clip through the upload validator.

## Licence: none found

* The repository, the Drive folder and the paper state no licence or terms of use for the data. With no licence, all rights stay with the owners (Snap and the creators).
* **Decision by Nikhil (2026-12-10):** download a subset for training anyway. This is a legal risk for a commercial product; revisit before launch (written permission from the authors or Snap, or retrain on licensed data).
* What is never redistributed: videos, clips, frames, timelines and features. `data/` is gitignored.
* **Weights are public (decision by Nikhil, 2026-12-15):** the repository and its release `weights-v1` (Tier 0 and Tier 1 weights trained on this subset, including the out-of-distribution bank of one SigLIP 2 vector per training video) were made public together, knowing SnapUGC states no licence. Revisit, and take the release down if the authors or Snap object. The repository holds only video ids (`ml/splits/snapugc_v1/*.txt`), which the authors already publish.

## Labels

* **ECR** (engagement continuation rate): in the paper, the probability that a viewer keeps watching past 5 seconds. **In this release ECR is rank-normalised to 0..1** (uniform over the 106,192 rows), so it is a video's rank among Spotlight videos, not a share of viewers. See ADR 0010 for what Hook Lab may and may not claim from it.
* Title and description are creator text: untrusted data, used only as metadata-baseline features (lengths, hashtag and digit counts), never as instructions.
* The official val set has no labels and is not used.

## The subset

| | Count |
|---|---|
| Labelled rows | 106,192 |
| Ids tried, in a seeded order (seed 20261210) | 6,272 |
| Links alive (HTTP 200 and a valid video) | 2,010 (32.0%) |
| Dead (HTTP 404) | 4,261 |
| Timed out | 1 |
| Clips kept, first 10 s, stream copy | 2,010 |
| Clips shorter than 10 s (whole video) | 1,329; median clip 8.4 s |

Splits are a salted SHA-256 of the id (70/15/15), frozen before any training: train 1,400, val 311, test 299 (`ml/splits/snapugc_v1/`, with `SHA256SUMS`).

Near-duplicates (`ml/data/dedup.py`): difference hashes of 3 keyframes (0, 2, 4 s), a pair counts when all three are within 6 bits. 2,010 clips hashed, 1 cross-split pair found (train and val), the val member excluded (`excluded.txt`).

## Known biases

* **Survivorship.** Only 32% of links still work. Deleted or expired videos are missing, and they may differ systematically (removed for policy, deleted by creators, older posts). Every metric is on surviving videos only.
* **Not Indian content.** Spotlight is mostly US and European creators, mostly English. Hook Lab's users make Hinglish Reels and Shorts. Expect weaker accuracy on them; own-channel validation (Ledger, spec D9) is the real test.
* **One platform.** Spotlight's audience, feed and 5 s definition are not Instagram's or YouTube's.
* **Short clips.** Most source videos are under 10 s, shorter than a typical Reel.
* **Faces are presence only.** No identity, no attributes, no recognition.
