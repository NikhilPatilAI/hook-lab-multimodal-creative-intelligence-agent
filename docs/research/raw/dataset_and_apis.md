# Hook Lab source verification: dataset and APIs

Verified 2026-12-09. Every fact has a source URL. "Not found" means I looked and the page does not say.

## 1. SnapUGC dataset

### 1.1 License and terms of use

* License file: not found. The repo root lists only `ECR_inference`, `dataset`, `figures`, `README.md` and the GitHub page shows no license. Source: https://github.com/dasongli1/SnapUGC_Engagement
* Terms, request form or agreement: not found. The dataset README only gives two Google Drive links ("train set", "val set"). No form, no signed agreement, no usage conditions. Source: https://github.com/dasongli1/SnapUGC_Engagement/blob/main/dataset/readme.md
* Commercial use: not stated anywhere I could read. So it is neither allowed nor restricted in writing; it is simply unlicensed. Treat as "all rights reserved by default" and flag this in the data card. Do not claim a license.
* The paper's CC BY-NC-SA 4.0 icon on arXiv applies to the article text, not to the videos or labels. Source: https://arxiv.org/abs/2410.00289
* Privacy statement in the paper: metrics are "aggregation from more than 2000 viewers" and the data has no individual viewer history or personal information. Source: https://arxiv.org/pdf/2410.00289
* The videos are "publicly accessible short videos from Snapchat Spotlight", so creators' own rights in the videos likely remain. Source: https://arxiv.org/pdf/2410.00289

### 1.2 Hosting, download, formats, size

* Official hosting: Google Drive, two links (train set, val set), no login or form mentioned. Source: https://github.com/dasongli1/SnapUGC_Engagement/blob/main/dataset/readme.md
* File formats of the Drive archives and label files: not found in README or paper. Total size of the Drive archives: not found.
* Dataset README was last updated May 24, 2025; repo README links the ECCV 2024 paper. Source: https://github.com/dasongli1/SnapUGC_Engagement
* There is an `ECR_inference` folder (README added May 29, 2025), contents not read. Source: https://github.com/dasongli1/SnapUGC_Engagement
* Hugging Face mirror tcm03/SnapUGC: dataset viewer shows one split, train, 9.87k rows (9,873), column `video` only, total file size 23.7 GB, 2,200 downloads last month. The README is empty ("README.md exists but content is empty") so it states no license, no labels, no provenance. Source: https://huggingface.co/datasets/tcm03/SnapUGC
* The mirror is a third party upload (owner tcm03), unrelated to the authors. It has no engagement labels visible, so it is not usable for ECR training on its own. It is about 10 percent the size of the original 90,000.

### 1.3 Size, splits, durations, test labels

* Original ECCV 2024 dataset: 90,000 videos, all from Snapchat Spotlight. Source: https://arxiv.org/abs/2410.00289
* Original split: "90 percent to 10 percent train test ratio". Exact counts per split not stated. No validation split in the original paper. Source: https://arxiv.org/pdf/2410.00289 (section 5.1)
* Original duration range: 10 to 60 seconds. Only videos with more than 2000 views were kept. Source: https://arxiv.org/html/2410.00289v1
* Challenge version of SnapUGC (VQualA 2025 EVQA): 120,651 videos, 5 to 60 seconds, views above 2000. Splits: train 106,192, validation 6,000, test 8,459 (sum 120,651). Each video comes with creator title and description. Source: https://arxiv.org/abs/2509.02969 (section 2.1)
* Where to get the challenge version: not found in the report or the GitHub README. The GitHub Drive links are train and val only.
* Test labels public: no public test labels found. The GitHub page offers only train and val. In the challenge, ECR was "derived from normalizing the ranking of real ECR" to protect creator privacy. The report does not explicitly say test labels were hidden, but the winner reports test scores on the "SnapUGC test set" that match the leaderboard. Sources: https://arxiv.org/abs/2509.02969 and https://arxiv.org/abs/2508.02516
* Implication: ECR in the challenge release is a rank normalized value, not a raw probability.

### 1.4 Label definitions

* ECR (engagement continuation rate): for each video, "the proportion of viewers who watched the video for at least 5 seconds", written P(watch > 5s). Majority of values in [0, 0.8]. Source: https://arxiv.org/html/2410.00289v1 and https://arxiv.org/abs/2509.02969
* ECR is computed from aggregated viewing statistics over videos with more than 2000 views. Minimum view threshold is 2000. Source: https://arxiv.org/html/2410.00289v1
* NAWP (normalized average watch percentage): NAWP(AWT, d) = min((AWT minus f_min(d)) divided by (f_max(d) minus f_min(d)), 1), with f_min(d)=0 and f_max(d) = alpha times d plus beta, fit to the top 3 percent of average watch time (AWT) at each duration d. Range [0, 1]. Source: https://arxiv.org/abs/2509.02969
* AWT: average watch time. AWP: average watch percentage, AWT divided by duration; AWP can exceed 1. Source: https://arxiv.org/pdf/2410.00289
* ECR and NAWP correlate at 0.926 in the original paper and 0.928 in the challenge report. Sources: https://arxiv.org/pdf/2410.00289, https://arxiv.org/abs/2509.02969
* The challenge uses only ECR as its target. Source: https://arxiv.org/abs/2509.02969
* Caution for Hook Lab: ECR is a 5 second hold rate on Snapchat Spotlight (a feed with swipe away). YouTube's audienceWatchRatio at elapsedVideoTimeRatio is a different quantity. Any comparison needs an explicit mapping, for example 1 minus the drop between start and the 5 second point.

### 1.5 Metadata fields

* Title and description (creator provided) per video, in the challenge version. Source: https://arxiv.org/abs/2509.02969
* The paper also derives features: video captions (mPLUG-2), background sound classification, aesthetic (DOVER), action (ResNet-3D). These are model outputs, not dataset fields. Source: https://arxiv.org/pdf/2410.00289
* Only about 30 percent of videos include effective transcripts. Source: https://arxiv.org/pdf/2410.00289
* Video categories noted: Family, Food and Dining, Pets, Hobbies, Travel, Music Appreciation, Sports. Other per video fields (duration column, category, upload date): not found.

### 1.6 Paper and headline results

* Title: Delving Deep into Engagement Prediction of Short Videos. Authors: Dasong Li, Wenjie Li, Baili Lu, Hongsheng Li, Sizhuo Ma, Gurunandan Krishnan, Jian Wang. Venue: ECCV 2024. arXiv 2410.00289, submitted 30 Sep 2024. Source: https://arxiv.org/abs/2410.00289
* Table 3 (test split, 90/10), best method "Ours" (multimodal fusion): NAWP SRCC 0.696, PLCC 0.701, RMSE 0.172; ECR SRCC 0.675, PLCC 0.688, RMSE 0.174; RMSE top 10 percent 0.181 (NAWP), 0.152 (ECR). Source: https://arxiv.org/pdf/2410.00289
* Same table, ECR SRCC/PLCC for baselines: VSFA 0.576/0.591, PVQ 0.587/0.602, MD-VQA 0.592/0.608, FastVQA 0.581/0.585, DOVER 0.619/0.622, Ours-VQA 0.605/0.620. Source: https://arxiv.org/pdf/2410.00289
* Ablation: NAWP SRCC rises 0.636 to 0.651 with title and description. Source: https://arxiv.org/pdf/2410.00289
* Metrics reported: SRCC, PLCC, RMSE, and RMSE on the top 10 percent. Source: https://arxiv.org/pdf/2410.00289
* Note: the ECCV numbers (90k videos, 10/90 random split) are not directly comparable with the challenge numbers (120k videos, fixed test set, rank normalized ECR).

## 2. Published benchmark results

### 2.1 The challenge report

* The challenge report is arXiv 2509.02969, not 2508.02516. Title: VQualA 2025 Challenge on Engagement Prediction for Short Videos: Methods and Results. Lead authors Dasong Li, Sizhuo Ma, Hang Hua, Wenjie Li, Jian Wang, Chris Wei Zhou and team authors. ICCV 2025 workshop. Source: https://arxiv.org/abs/2509.02969
* arXiv 2508.02516 is the first place team's own paper: Engagement Prediction of Short Videos with Large Multimodal Models (Wei Sun et al.). Code: https://github.com/sunwei925/LMM-EVQA. Source: https://arxiv.org/abs/2508.02516
* Participation: 97 participants, 15 valid test submissions. Source: https://arxiv.org/abs/2509.02969
* Rules: no model size restriction. Source: https://arxiv.org/abs/2509.02969

### 2.2 Evaluation protocol

* Target: ECR only. Metrics: SROCC and PLCC between predicted and ground truth ECR. Source: https://arxiv.org/abs/2508.02516 (section 4.3)
* Final Score = 0.6 times SROCC plus 0.4 times PLCC. This formula is stated in the winner's paper; I did not find it in the challenge report text I read. Check: 0.6*0.707+0.4*0.714 = 0.710. Source: https://arxiv.org/abs/2508.02516
* Split used for ranking: the official competition test set of 8,459 videos. Training used the official train set (106,192), validation 6,000. Sources: https://arxiv.org/abs/2509.02969, https://arxiv.org/abs/2508.02516
* Hidden test labels: not explicitly stated. Labels are rank normalized for privacy. See 1.3.

### 2.3 Baseline

* Baseline is the ECCV 2024 method of Li et al. retrained on ECR. Table in report: Final 0.660, SROCC 0.657, PLCC 0.665. The report's prose swaps them ("SROCC of 0.660 and a PLCC of 0.657"); the table and the winner's paper (Li24: 0.657 / 0.665 / 0.660) agree, so use SROCC 0.657, PLCC 0.665. Sources: https://arxiv.org/abs/2509.02969, https://arxiv.org/abs/2508.02516

### 2.4 Leaderboard (test set)

| Rank | Team | Final | SROCC | PLCC | Model type |
| --- | --- | --- | --- | --- | --- |
| 1 | ECNU-SJTU VQA | 0.710 | 0.707 | 0.714 | Ensemble of VideoLLaMA2.1-7B-AV (x3) and Qwen2.5-VL-7B-Instruct |
| 1* (co-first) | IMCL-DAMO | 0.698 | 0.696 | 0.702 | Baseline features plus DOVER branches plus Qwen2.5-VL-7B full fine-tune |
| 3 | HKUST-Cardiff-MI-BAAI | 0.680 | 0.677 | 0.684 | Visual only, CLIP ViT quality predictor with spatial and temporal rectifiers |
| 4 | MCCE | 0.667 | 0.666 | 0.668 | Improved Li24 baseline, multimodal fusion |
| 4* | EasyVQA | 0.667 | 0.664 | 0.671 | Multimodal, details in report |
| 6 | Rochester | 0.449 | 0.405 | 0.515 | Skywork-VL-Reward (7B) |
| 7 | brucelyu | 0.441 | 0.439 | 0.444 | Text only (title, description, music class) |

Sources: https://arxiv.org/abs/2509.02969 (Table 2), https://arxiv.org/abs/2508.02516 (Table 5, identical numbers). Note: the 2508.02516 prose says the winning "highest final score of 0.714", which is actually its PLCC; the final score is 0.710.

### 2.5 Top 3 teams in detail

* ECNU-SJTU VQA: VideoLLaMA2.1-7B-AV (audio, 5 or 8 frames, title and description) with MLP regression head, plus Qwen2.5-VL-7B-Instruct (8 frames, text, next token regression). Ensemble of three VideoLLaMA2 models and one Qwen2.5-VL. Training: VideoLLaMA2 on 2 A800 GPUs, batch 12, 1 epoch, lr 5e-5, vision encoder frozen; Qwen on 8 A800 GPUs, batch 16, 1 epoch, full fine tune. Source: https://arxiv.org/abs/2509.02969 and https://arxiv.org/abs/2508.02516
* IMCL-DAMO: Li24 baseline branch, DOVER technical and aesthetic branches, Qwen2.5-VL-7B full parameter SFT. 4 A100 GPUs, about 48 to 72 hours training. Baseline branch inference over 12 hours, Qwen branch about 6 hours. Source: https://arxiv.org/abs/2509.02969
* HKUST-Cardiff-MI-BAAI: visual only, no LMM. CLIP ViT base predictor plus Laplacian pyramid spatial rectifier plus temporal rectifier. Batch 32, 2 epochs, Adam lr 5e-5. Source: https://arxiv.org/abs/2509.02969
* Observation from the organizers: the text only team still reached 0.441, so metadata alone carries signal. Source: https://arxiv.org/abs/2509.02969

### 2.6 Single model results on the challenge test set (winner's paper)

| Model | SROCC | PLCC | Final |
| --- | --- | --- | --- |
| MinimalisticVQA | 0.587 | 0.582 | 0.585 |
| Li24 | 0.657 | 0.665 | 0.660 |
| Qwen2.5-VL (token) | 0.665 | 0.662 | 0.664 |
| Qwen2.5-VL (MLP head) | 0.674 | 0.679 | 0.676 |
| VideoLLaMA2 (8 frames) | 0.691 | 0.701 | 0.695 |

Audio helps: VideoLLaMA2 (with audio) beats Qwen2.5-VL (no audio). Source: https://arxiv.org/abs/2508.02516

### 2.7 Other papers reporting SnapUGC numbers

* Li et al. ECCV 2024 (section 1.6). 
* Sun et al. 2025 (2508.02516). 
* Challenge report 2509.02969. 
* A 2026 Frontiers paper (Zhang and Liu) cites SnapUGC but uses KuaiRand, not SnapUGC numbers. Source: https://pmc.ncbi.nlm.nih.gov/articles/PMC13550198/ (from search result, not read in full)
* Other SnapUGC papers: not found beyond one research search (arXiv, PubMed corpora). A wider citation check is still open.

## 3. YouTube Analytics API

### 3.1 Audience retention report

* Dimension (required): `elapsedVideoTimeRatio`. API returns 100 data points per video, ratio 0.01 to 1.0, equally spaced; the value is the exclusive end of the interval. Two minute video: 1.2 seconds apart. Sources: https://developers.google.com/youtube/analytics/channel_reports#audience-retention-reports and https://developers.google.com/youtube/analytics/dimensions
* Metrics (use 1 or more): `audienceWatchRatio`, `relativeRetentionPerformance`, `startedWatching`, `stoppedWatching`, `totalSegmentImpressions`. Source: https://developers.google.com/youtube/analytics/channel_reports#audience-retention-reports
* `audienceWatchRatio`: absolute ratio of viewers watching at a given point, comparing times a portion was watched to total views of the video. It can exceed 1 with rewatches (inferred from the definition, not stated). Source: https://developers.google.com/youtube/analytics/metrics
* `relativeRetentionPerformance`: value 0 to 1, retention versus all YouTube videos of similar length, median 0.5. Sources: https://developers.google.com/youtube/analytics/metrics and https://developers.google.com/youtube/reporting/revision_history
* Filters: `video` required and must be a single video ID (no comma list); optional `audienceType`, `subscribedStatus`, `youtubeProduct`. `audienceType` values: `ORGANIC`, `AD_INSTREAM`, `AD_INDISPLAY`. Sources: https://developers.google.com/youtube/analytics/channel_reports#audience-retention-reports, https://developers.google.com/youtube/analytics/dimensions
* Data thresholds: low traffic videos may return limited or no data. Source: https://developers.google.com/youtube/analytics/data_model#data-anonymization
* Works for Shorts: the docs do not state that the retention report works or does not work for Shorts. Not found. It must be tested on a real Short. `youtubeProduct` is an available filter. Source: https://developers.google.com/youtube/analytics/channel_reports

### 3.2 Shorts specific items in the API

* `creatorContentType` dimension, values `LIVE_STREAM`, `SHORTS`, `STORY`, `VIDEO_ON_DEMAND`, available from Jan 1, 2019, optional in many reports (it is not listed for the audience retention report). Sources: https://developers.google.com/youtube/analytics/dimensions and https://developers.google.com/youtube/reporting/revision_history
* `engagedViews`: "views past the first frame, or the user clicks/taps to play"; since April 2025 it carries the previous Shorts view methodology. Available in all reports together with `views`. Sources: https://developers.google.com/youtube/analytics/metrics and https://developers.google.com/youtube/reporting/revision_history
* Since March 31, 2025, Shorts `views` count every start or replay with no minimum watch time. Source: https://developers.google.com/youtube/reporting/revision_history
* Traffic source values `SHORTS` (swipe in the Shorts player, 2020) and `SHORTS_CONTENT_LINKS`; playback location `SHORTS_FEED`. Source: https://developers.google.com/youtube/reporting/revision_history
* "Viewed versus swiped away" metric: not found in the Analytics API metrics, dimensions or revision history. It appears to be a Studio only metric. A proxy is `views` (all starts) versus `engagedViews` on a Short, giving an engaged fraction; its exact definition is not documented as swipe away.
* Co-views will be added to public view counts from Nov 16, 2026 (all formats). Source: https://developers.google.com/youtube/reporting/revision_history

### 3.3 OAuth scopes and quota

* Read only scope: `https://www.googleapis.com/auth/yt-analytics.readonly`. Monetary metrics need `yt-analytics-monetary.readonly` (not needed for retention). Source: https://developers.google.com/youtube/analytics/channel_reports
* Channel owner requests use `ids=channel==MINE`. Source: https://developers.google.com/youtube/analytics/channel_reports
* Quota: "Each API request that you make counts as one unit"; limits shown in Cloud console quotas panel. Default daily limit number: not found on this page. Source: https://developers.google.com/youtube/analytics/data_model#quota-usage
* Data API v3 quota: list reads usually 1 unit, search.list 100 units per call, default 10,000 units per day. Sources: https://developers.google.com/youtube/data/getting-started and https://developers.google.com/youtube/data/determine_quota_cost (search snippets). Check the exact numbers before building.

### 3.4 YouTube Data API v3 for own uploads and Shorts

* List uploads: `channels.list` with `part=contentDetails`, read `contentDetails.relatedPlaylists.uploads`, then `playlistItems.list` with that `playlistId` (part snippet, contentDetails), then `videos.list` for duration and statistics. Sources: https://developers.google.com/youtube/data/reference/rest/v3/channels and https://developers.google.com/youtube/data/guides/implementation/videos
* Telling Shorts apart: the Data API has no documented "is Short" field that I found. Not found in the pages above. Options: Analytics `creatorContentType==SHORTS` as a dimension on a per video report (works from 2019), or a duration rule from `contentDetails.duration`. The duration cutoff for Shorts is not stated in the docs I read, so verify before using one.

## 4. Sarvam AI speech to text

* Current model: `saaras:v4`, "latest and default"; Saaras v3 is legacy; v2.5 and Saarika v2.5 are deprecated ("Do not use it"). Sources: https://docs.sarvam.ai/api/api-guides-tutorials/models/saaras and https://docs.sarvam.ai/api/getting-started/models/saarika
* Modes via `mode` parameter: `transcribe` (default), `translate` (English only output), `verbatim`, `translit` (Roman script), `codemix` (English words in English, Indic words in native script). Source: https://docs.sarvam.ai/api/api-guides-tutorials/models/saaras
* Word level timestamps: yes, on `saaras:v4` only, when `timestamp_granularity` is `word`; returns `words` array of `{text, start, end}`. `segment` granularity also exists. The old `with_timestamps` field will be deprecated. Source: https://docs.sarvam.ai/api/api-guides-tutorials/models/saaras
* Diarization with timestamps: batch API only. Source: same page.
* Languages: 23 (22 Indian languages plus English), including Hindi hi-IN, Marathi mr-IN, English en-IN, and Global English in v4. Auto detect with `language_code="unknown"` returns `language_probability`. Source: same page.
* Keyterm prompting: up to 50 terms, v4 only. Source: same page.
* Limits: REST 30 seconds per request; Batch API up to 2 hours per file; formats WAV, MP3, AAC, M4A, AIFF, OGG, OPUS, FLAC, MP4, AMR, WMA, WebM; raw PCM must be 16 kHz; realtime WebSocket also available. Source: same page.
* Pricing in INR per minute of audio (real time and batch same): pay as you go 0.49, Pro (9,999 per month) 0.45, Growth (49,999 per month) 0.41, Business (1,99,999 per month) 0.38. Batch with diarization: 0.59, 0.54, 0.50, 0.47. Language identification: 0.35 per 1,000 characters on pay as you go. New accounts get 100 rupees of free credits. Source: https://www.sarvam.ai/api-pricing (cached 2026-12-08)
* Pricing per model version (saaras v4 versus others): the page lists no separate STT rate per model; not found.
* Note for Hook Lab: a 60 second Short exceeds the 30 second REST cap, so use the Batch API or chunking. At 0.49 per minute, a 60 second clip costs about 0.49 rupees.
