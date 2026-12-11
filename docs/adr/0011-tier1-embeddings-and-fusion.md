# ADR 0011: Tier 1 embeddings and fusion on a CPU laptop

Date: 2026-12-11. Status: accepted.

## Context

Spec D4 asks for SigLIP 2 frame embeddings, CLAP or Whisper-encoder audio embeddings, a
multilingual text embedding, and a fusion MLP trained with MSE plus a ranking loss and modality
dropout. There is no GPU. The app must run with zero paid keys, and its images should stay small.

## Decision

* **Visual:** SigLIP 2 base/16 at 224 px, the vision tower of the official ONNX export (Apache-2.0), full precision. The int8 export was measured and rejected: barely faster and far from the full model (`evals/results/embedding_choices.json`, `siglip2_vision`). Eight frames, the centres of 8 bins over the first 5 s, decoded on a fixed 16 fps grid so a still image or a low frame rate still yields 8 frames. Frames are squashed to 224 x 224, as SigLIP's own processor does.
* **Audio:** the Whisper-small encoder Hook Lab already ships for speech, not CLAP: no new model, and it hears speech well, which matters for hooks. Input is the first 10 s instead of Whisper's padded 30 s (about 3 times faster, pooled states stay close: `whisper_small_encoder` in the same file), mean pooled over the 0 to 5 s encoder frames. Weak on music; recorded as a limitation.
* **Text:** multilingual E5 small, already pinned for retrieval, over the speech and on-screen text of the first 5 s. Titles are left out on purpose: uploads have no title, and training on one would teach the model a signal it never sees in use.
* **Fusion:** attention pooling over frames, one projection per modality (LayerNorm, GELU, masked), a small head; MSE plus a pairwise logistic ranking loss; whole modalities dropped at random in training so masking one at test time is a valid ablation. Five seeds averaged. Model size and the ranking loss weight are picked on the early stopping rows of train only.
* **Training in PyTorch, serving in NumPy.** PyTorch (CPU build, its own index so Linux never pulls CUDA) lives in a `train` dependency group that CI and the app images never install. The training script refuses to save if the NumPy forward pass disagrees with PyTorch by more than 0.01 rank points.
* **Stacking and calibration (D7):** the served score is w x Tier 1 + (1 - w) x Tier 0, with w chosen on validation, and one split conformal interval for that stack, also calibrated on validation (one scalar fitted on the same rows; test coverage is reported so any optimism shows).
* **Out of distribution (D7):** mean cosine distance from the clip's mean SigLIP embedding to its 5 nearest training clips, above the 99th percentile of validation distances.
* **Embeddings live in the timeline** (`Timeline.embeddings`, base64 float16, about 20 KB), so a report can be re-scored without decoding the video again. The perception stage runs only when a Tier 1 model is installed; without one, nothing downloads and Tier 0 scores alone. A timeline without embeddings is scored by Tier 0.

## Consequences

* Each upload gains an embeddings stage of a few seconds on a laptop CPU (measured in `evals/results/tier1.json`).
* Tier 1 is only as good as 1,400 training clips allow. How much it counts is decided on validation, never on test: a stacking weight of 0 means Tier 0 alone. RESULTS.md reports Tier 0, Tier 1 and the stack on the same test rows, whichever wins.
* A different Whisper size or compute type for speech does not change the audio embedding: the embedder always uses Whisper small int8.
