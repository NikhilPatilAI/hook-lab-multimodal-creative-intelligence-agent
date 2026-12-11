"""Measure the two Tier 1 embedding shortcuts considered in ADR 0011, on real SnapUGC clips.

1. SigLIP 2 vision tower: full precision ONNX against the int8 (dynamically quantised) export.
   Cosine between their pooled frame embeddings, and time per clip of 8 frames.
2. Whisper-small encoder: the first 10 s as input against Whisper's padded 30 s window.
   Cosine between the 0 to 5 s mean pooled states, and time per clip.

Run: uv run python ml/eval/embedding_choices.py   Writes: evals/results/embedding_choices.json
"""

from __future__ import annotations

import json
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from hooklab_core.config import get_settings
from hooklab_core.media.ffmpeg import input_args, run_tool
from hooklab_core.model_store import SIGLIP2_VISION, SIGLIP2_VISION_INT8, fetch_hf_file
from hooklab_core.modeling.embeddings import (
    SAMPLE_RATE,
    audio_pool_frames,
    frame_indices,
    frame_times,
    read_hook_frames,
    siglip_pixels,
)
from hooklab_core.perception.asr import FasterWhisperEngine

ROOT = Path(__file__).resolve().parents[2]
CLIPS = ROOT / "data" / "snapugc" / "clips"
N_CLIPS = 20


def _cos(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return (a * b).sum(-1) / (np.linalg.norm(a, axis=-1) * np.linalg.norm(b, axis=-1))


def main() -> int:
    import ctranslate2
    import onnxruntime as ort
    from faster_whisper.audio import pad_or_trim

    settings = get_settings()
    clips = sorted(CLIPS.glob("*.mp4"))[:N_CLIPS]
    frames = []
    for clip in clips:
        decoded = read_hook_frames(clip, None, 10.0, 120.0)
        frames.append(decoded[frame_indices(frame_times(10.0), available=len(decoded))])

    vision: dict[str, Any] = {}
    embeddings = {}
    for label, spec in (("fp32", SIGLIP2_VISION), ("int8", SIGLIP2_VISION_INT8)):
        session = ort.InferenceSession(
            str(fetch_hf_file(spec, settings.cache_dir)), providers=["CPUExecutionProvider"]
        )
        session.run(["pooler_output"], {"pixel_values": siglip_pixels(frames[0])})  # warm up
        out, ms = [], []
        for f in frames:
            start = time.perf_counter()
            out.append(session.run(["pooler_output"], {"pixel_values": siglip_pixels(f)})[0])
            ms.append((time.perf_counter() - start) * 1000)
        embeddings[label] = np.stack(out)
        vision[f"{label}_ms_per_clip_p50"] = statistics.median(ms)
    cos = _cos(embeddings["fp32"], embeddings["int8"]).ravel()
    vision["int8_vs_fp32_cosine_mean"] = float(cos.mean())
    vision["int8_vs_fp32_cosine_min"] = float(cos.min())

    model = FasterWhisperEngine("small", cache_dir=settings.cache_dir, compute_type="int8")._load()
    audio: dict[str, Any] = {}
    sims, ms10, ms30 = [], [], []
    for clip in clips:
        raw = run_tool(
            "ffmpeg",
            [
                *["-hide_banner", "-loglevel", "error", *input_args(clip)],
                *["-t", "30", "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "f32le", "-"],
            ],
            timeout_s=120,
        )
        samples = np.frombuffer(raw, dtype="<f4").astype(np.float32)
        n = audio_pool_frames(samples.size)
        if n == 0:
            continue
        pooled = {}
        for mel_frames, bucket in ((1000, ms10), (3000, ms30)):
            mel = pad_or_trim(model.feature_extractor(samples[: mel_frames * 160]), mel_frames)
            start = time.perf_counter()
            states = np.asarray(
                model.model.encode(
                    ctranslate2.StorageView.from_array(np.ascontiguousarray(mel[None])),
                    to_cpu=True,
                )
            )
            bucket.append((time.perf_counter() - start) * 1000)
            pooled[mel_frames] = states[0, :n].mean(axis=0)
        sims.append(float(_cos(pooled[1000], pooled[3000])))
    audio["clips_with_audio"] = len(sims)
    audio["window10_vs_window30_cosine_mean"] = float(np.mean(sims))
    audio["window10_vs_window30_cosine_min"] = float(np.min(sims))
    audio["window10_ms_p50"] = statistics.median(ms10)
    audio["window30_ms_p50"] = statistics.median(ms30)

    result = {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "clips": len(clips),
        "machine": "laptop CPU, ONNX Runtime and CTranslate2 default threads",
        "siglip2_vision": vision,
        "whisper_small_encoder": audio,
    }
    out_path = ROOT / "evals" / "results" / "embedding_choices.json"
    out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
