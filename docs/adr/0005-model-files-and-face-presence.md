# ADR 0005: Model files in plain verified folders; YuNet as the only face engine

* Status: accepted
* Date: 2026-12-09

## Context

Two things in the environment differed from the plan.

1. **Hugging Face cache on Windows.** `huggingface_hub` 2.6 stores downloads in a shared blob store reached through two chained relative symlinks (`snapshots/<rev>/file` to `models--x/blobs/<sha>` to `hf/blobs/27/<sha>`). On this Windows 11 laptop, without developer mode, Python could list the snapshot entry but `open()` failed with `FileNotFoundError`, so the first fixture render crashed while loading the Piper voice.
2. **OpenCV 5.** The plan used OpenCV's Haar cascade as a fallback face detector. `opencv-python-headless` 5.1 no longer exposes `cv2.CascadeClassifier` (`AttributeError` at runtime), although the cascade XML files still ship in `cv2.data`.

## Decision

* Every pinned model is fetched with `hf_hub_download(..., local_dir=...)` or `snapshot_download(..., local_dir=...)` into `<cache_dir>/models/<org>--<repo>/<full commit>/`: real files, no symlinks. A revision must be a full 40 character commit hash, and repository and file names are checked so a path can never leave the cache.
* Each file is verified before use: SHA-256 for LFS files, the git blob SHA-1 for small JSON files. A file that fails is deleted. A whole snapshot (Whisper) is reused only after a completion marker is written. `HOOKLAB_ALLOW_MODEL_DOWNLOADS=false` turns all network access for models off.
* RapidOCR keeps its own downloader, which checks the SHA-256 pinned in its package data (`rapidocr` 3.10.1, locked), into `<cache_dir>/models/rapidocr-<version>/`.
* Face presence uses YuNet (`face_detection_yunet_2023mar.onnx`, MIT, pinned revision and SHA-256) through `cv2.FaceDetectorYN` only. If YuNet cannot load, faces are reported as unavailable (`has_face: null`), never as "no face".

## Consequences

* Downloads behave the same on Windows, Linux and in containers, and the model cache is easy to inspect and to bake into a Docker image.
* We lose huggingface_hub's cross repository deduplication; our models share no files, so nothing is duplicated.
* There is no second face engine. Face presence on real faces is not yet measured: our synthetic fixtures contain no people (AGENTS.md rule 12), so tests only check that YuNet reports no false faces on them. Measuring recall needs a licensed face set or creator consented uploads (TODO, M3).
