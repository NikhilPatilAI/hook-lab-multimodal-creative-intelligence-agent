# ADR 0016: Tier 2 is Qwen3-VL-2B with LoRA and a regression head, trained on Kaggle T4s

Date: 2026-12-12. Status: accepted. Measurements: `data/models/tier2_runs/probe/probe.json` (Kaggle, Tesla T4, 2026-12-12); results of the trained model: `evals/results/tier2.md`.

## Context

Spec D5 asks for the best current small open vision language model with multi-image or video support, a permissive licence and good Hugging Face support (candidates: Qwen3-VL 2B to 8B, the Qwen3.5 small models), LoRA on attention and MLP projections, a regression head on mean-pooled final hidden states, 8 frames of the first 5 s plus the text, MSE plus a ranking loss, bf16, gradient checkpointing, a 4-bit option for 16 GB GPUs, and one script for Colab, Kaggle or an Azure VM. The only GPU is Kaggle's free 2 x T4 (16 GB each, about 30 h a week; Nikhil, 2026-12-11). The laptop is too slow for model work (Nikhil, 2026-12-12).

## Decision

* **Model: `Qwen/Qwen3-VL-2B-Instruct`** (Apache 2.0, revision 89644892), loaded with `AutoModel` (no language model head). Chosen by measurement, one model and batch size per fresh process, 8 frames of 256 x 448 (about 980 tokens a video):

  | Model | Fits batch | Peak at that batch | Train seconds a video | Minutes an epoch (1,209 videos) |
  | --- | --- | --- | --- | --- |
  | Qwen3-VL-2B-Instruct | 2 | 13.2 GB | 0.905 | 18.2 |
  | Qwen3.5-2B | 1 | 11.4 GB | 1.315 | 26.5 |
  | Qwen3.5-0.8B | 2 | 13.2 GB | 0.910 | 18.3 |

  Qwen3.5's linear attention layers have no fast kernel on a T4 (`flash-linear-attention` and `causal-conv1d` fall back to reference PyTorch), so its 2B model is 45% slower and fits only batch 1; its 0.8B model is no faster than Qwen3-VL-2B at under half the size. Newer Qwen releases (3.6, 3.8, 4) have no small sizes.
* **No number as text.** A linear head on the mean-pooled final hidden states predicts the label; the model never writes a score. Reasons: a smooth loss on the actual target (no cross entropy over digit tokens), no tokenization artifacts (`"9"` vs `"90"`), outputs that the same split conformal method can calibrate, and one forward pass with no decoding, which is faster.
* **Inputs** (`hooklab_core.modeling.tier2`): 8 frames at the Tier 1 times as images (multi-image input; video input would merge frame pairs, and the processor's video path needs frame metadata the pack does not keep), then the fixed template with the title and the hook's speech and on-screen text in labelled blocks. The text is untrusted: angle brackets are replaced so it cannot close its block, control characters are dropped, each block is capped at 600 characters. It is a feature for a regression head, never an instruction.
* **Training:** LoRA rank 16, alpha 32, dropout 0.05 on the language model's `q/k/v/o/gate/up/down` projections (196 modules, 17.4 M trainable parameters); the vision tower is frozen. Head learning rate 1e-3, LoRA 1e-4 or 2e-4 (the sweep), AdamW, cosine schedule with 6% warm-up, batch 2 with 4 accumulation steps, 3 epochs, gradient checkpointing. Loss: MSE on the 0..1 scale plus 0.2 x the Tier 1 pairwise logistic ranking loss.
* **Reality differs from the spec: fp16, not bf16.** The T4 has no bf16. Autocast in fp16 with LoRA and head weights in fp32, a gradient scaler and a stop on any non-finite loss. On a bf16 GPU the same script would need only the dtype changed. The 4-bit QLoRA option (`four_bit`) is in the script but was not needed: batch 2 fits in fp16.
* **Selection and honesty:** each config keeps its epoch with the best Spearman on the train split's early-stopping rows (the Tier 1 hash, 191 videos). The config to keep is chosen the same way. Val sets the blend weight with the served Tier 0 + Tier 1 stack and the conformal interval; test is scored once, by `ml/eval/tier2.py`.
* **Small sweep, by budget:** two learning rates at rank 16 and 8 frames, run side by side on the two T4s. Rank and frame count were not swept; the probe and the budget are the reason, not a finding.
* **Running it:** `ml/train/kaggle_tier2.py` uploads the data pack as a private dataset (derived frames and text, never clips) and pushes private script kernels; `ml/train/tier2.py` runs unchanged on Kaggle, Colab or an Azure GPU VM, checkpoints every epoch and resumes. MLflow logs to a local file store when installed.

## Result (2026-12-12, `evals/results/tier2.md`)

* The sweep ran both learning rates on the two T4s in 3 epochs each (about 90 minutes). Train holdout Spearman: 0.651 at 1e-4, 0.650 at 2e-4; 1e-4 was kept by the rule above.
* Test, 299 videos: Tier 2 alone 0.680 [0.608, 0.742], better than the served Tier 0 + Tier 1 stack on the same rows (0.614 [0.531, 0.687]). Stacked at weight 0.55 on Tier 2 (set on val): 0.697 [0.622, 0.759]. **Paired gain +0.082 [+0.034, +0.128]**, above zero. The run not chosen gives +0.072 [+0.030, +0.114], so the result does not depend on the pick. The rebuilt served stack matches the committed Tier 1 number exactly (0.61426).
* 90% conformal interval with Tier 2: plus or minus 34.8 rank points (37.3 without), 92.3% test coverage.
* Inference: 0.73 s a video on a T4.

## Consequences

* Serving Tier 2 needs a GPU. On the laptop CPU even the 0.8B model took 11.4 s a video with 4 frames, so the free CPU demo keeps Tier 0 + Tier 1. The gain is real, so Tier 2 earns a GPU path: a scorer service on a serverless T4 (about INR 0.0095 a second list, so roughly INR 0.007 of GPU time per video at 0.73 s, before cold starts) that the worker calls when it is configured, falling back to Tier 0 + Tier 1 when it is not. That service, its hot reload and the latency including cold start are not built yet (PLAN.md, M6).
* The weights are LoRA adapters on top of a 4 GB base model downloaded from Hugging Face at a pinned revision.
