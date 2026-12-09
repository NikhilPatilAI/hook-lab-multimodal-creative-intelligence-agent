# ml

* `data/`: SnapUGC download, preprocessing, frozen splits, near-duplicate removal (M3).
* `train/`: Tier 0 (LightGBM), Tier 1 (embedding fusion) and Tier 2 (LoRA VLM) with YAML configs (M3, M6).
* `eval/`: metrics, bootstrap confidence intervals, conformal intervals, OOD, report generation (M3, M6).

Nothing in `data/` is ever committed.
