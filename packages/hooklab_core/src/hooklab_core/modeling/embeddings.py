"""Tier 1 inputs (spec D4): what the first 5 seconds look, sound and read like, as embeddings.

* Visual: SigLIP 2 base/16 pooled embeddings of 8 frames, the centres of 8 equal bins over the
  first 5 s (or the whole video when it is shorter). Frames are decoded on a fixed 16 fps grid,
  so a low frame rate or a still image never yields fewer than 8 frames.
* Audio: the Whisper-small encoder (already loaded for speech) over the first 10 s, mean pooled
  over the 20 ms encoder frames of the first 5 s. A 10 s window instead of Whisper's padded
  30 s is about 3 times faster and keeps the pooled vectors close to the 30 s ones
  (``evals/results/embedding_choices.json``, ADR 0011). ``None`` without an audio track.
* Text: multilingual E5 small (already loaded for retrieval) over the speech and the on-screen
  text of the first 5 s. ``None`` when there is neither. Titles are left out: uploads have none,
  so training on them would teach the model something it never sees in use.

The same functions produce the training cache (``ml/data/embed.py``) and the embeddings stage of
``perceive``, so training and serving inputs match.
"""

from __future__ import annotations

import base64
import logging
import math
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Protocol

import numpy as np
from numpy.typing import NDArray

from hooklab_core.media.ffmpeg import MediaToolError, input_args, iter_raw_frames, run_tool
from hooklab_core.model_store import SIGLIP2_REVISION, SIGLIP2_VISION, fetch_hf_file
from hooklab_core.perception.schema import EmbeddingSet, Timeline

log = logging.getLogger(__name__)

N_FRAMES: Final = 8
HOOK_S: Final = 5.0
DECODE_FPS: Final = 16
FRAME_SIZE: Final = 224
SAMPLE_RATE: Final = 16000
AUDIO_WINDOW_S: Final = 10.0
ENCODER_FRAME_S: Final = 0.02
WHISPER_MEL_FRAMES: Final = 1000  # 10 s of 10 ms mel frames
VISUAL_DIM: Final = 768
AUDIO_DIM: Final = 768
TEXT_DIM: Final = 384
MAX_TEXT_CHARS: Final = 1000
EMBED_VERSION: Final = f"emb-1+siglip2-{SIGLIP2_REVISION[:7]}+whisper-small-enc10s+e5-small"

F32 = NDArray[np.float32]
U8 = NDArray[np.uint8]


def frame_times(duration_s: float) -> list[float]:
    """Centres of ``N_FRAMES`` equal bins over the first 5 s (or the whole, shorter video)."""
    span = max(min(HOOK_S, duration_s), 1.0 / DECODE_FPS)
    return [(i + 0.5) * span / N_FRAMES for i in range(N_FRAMES)]


def frame_indices(times: Sequence[float], *, available: int) -> list[int]:
    """Index of each time on the 16 fps decode grid, clamped to the frames actually decoded."""
    last = max(available - 1, 0)
    return [min(round(t * DECODE_FPS), last) for t in times]


def siglip_pixels(frames: U8) -> F32:
    """SigLIP preprocessing for frames already resized to 224 x 224: x / 255, then (x - 0.5) / 0.5,
    channels first."""
    x = frames.astype(np.float32) / np.float32(255.0)
    x = (x - np.float32(0.5)) / np.float32(0.5)
    return np.ascontiguousarray(x.transpose(0, 3, 1, 2))


def audio_pool_frames(samples: int) -> int:
    """Number of 20 ms Whisper encoder frames that hold real audio within the first 5 s."""
    seconds = min(samples / SAMPLE_RATE, HOOK_S)
    return math.ceil(round(seconds / ENCODER_FRAME_S, 6))


def hook_text(timeline: Timeline) -> str | None:
    """Speech and on-screen text of the first 5 s, for the text embedding; ``None`` if neither."""
    words = (
        [w.text.strip() for w in timeline.transcript.words if w.start < HOOK_S]
        if timeline.transcript is not None
        else []
    )
    seen: set[str] = set()
    lines: list[str] = []
    for line in sorted(timeline.ocr, key=lambda o: o.t):
        text = " ".join(line.text.split())
        if line.t < HOOK_S and text and text.casefold() not in seen:
            seen.add(text.casefold())
            lines.append(text)
    speech = " ".join(w for w in words if w)
    if not speech and not lines:
        return None
    parts = []
    if speech:
        parts.append(f"speech: {speech}")
    if lines:
        parts.append(f"on screen: {' | '.join(lines)}")
    return "\n".join(parts)[:MAX_TEXT_CHARS]


def _pack(array: NDArray[Any]) -> str:
    return base64.b64encode(np.asarray(array, dtype="<f2").tobytes()).decode("ascii")


def _unpack(text: str, shape: tuple[int, ...]) -> F32:
    raw = np.frombuffer(base64.b64decode(text, validate=True), dtype="<f2")
    if raw.size != math.prod(shape):
        raise ValueError(f"embedding has {raw.size} values, expected {shape}")
    return raw.astype(np.float32).reshape(shape)


@dataclass(frozen=True, slots=True)
class ClipEmbedding:
    version: str
    visual: F32  # (N_FRAMES, VISUAL_DIM)
    audio: F32 | None  # (AUDIO_DIM,)
    text: F32 | None  # (TEXT_DIM,)

    def to_set(self) -> EmbeddingSet:
        return EmbeddingSet(
            version=self.version,
            frames=int(self.visual.shape[0]),
            visual=_pack(self.visual),
            audio=None if self.audio is None else _pack(self.audio),
            text=None if self.text is None else _pack(self.text),
        )

    @classmethod
    def from_set(cls, data: EmbeddingSet) -> ClipEmbedding:
        return cls(
            version=data.version,
            visual=_unpack(data.visual, (data.frames, VISUAL_DIM)),
            audio=None if data.audio is None else _unpack(data.audio, (AUDIO_DIM,)),
            text=None if data.text is None else _unpack(data.text, (TEXT_DIM,)),
        )


def read_hook_frames(path: Path, family: str | None, duration_s: float, timeout_s: float) -> U8:
    """All frames of the first 5 s on a 16 fps grid, squashed to 224 x 224 as SigLIP's processor
    does (no crop), as ``(n, 224, 224, 3)`` RGB."""
    span = min(HOOK_S, duration_s) + 1.0 / DECODE_FPS
    args = [
        "-hide_banner",
        "-loglevel",
        "error",
        *input_args(path, family=family),
        "-t",
        f"{span:.3f}",
        "-an",
        "-vf",
        f"fps={DECODE_FPS},scale={FRAME_SIZE}:{FRAME_SIZE}:flags=bilinear",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-",
    ]
    frames = list(iter_raw_frames(args, FRAME_SIZE, FRAME_SIZE, timeout_s=timeout_s))
    if not frames:
        raise MediaToolError("no frames decoded for the embeddings")
    return np.stack(frames)


def read_hook_audio(path: Path, family: str | None, timeout_s: float) -> F32:
    """The first 10 s as 16 kHz mono float32; empty when the file has no audio track."""
    args = [
        "-hide_banner",
        "-loglevel",
        "error",
        *input_args(path, family=family),
        "-t",
        f"{AUDIO_WINDOW_S:.1f}",
        "-vn",
        "-map",
        "0:a:0?",
        "-ac",
        "1",
        "-ar",
        str(SAMPLE_RATE),
        "-f",
        "f32le",
        "-",
    ]
    raw = run_tool("ffmpeg", args, timeout_s=timeout_s)
    return np.frombuffer(raw, dtype="<f4").astype(np.float32)


class VisionModel(Protocol):
    def embed(self, frames: U8) -> F32: ...


class AudioModel(Protocol):
    def embed(self, audio: F32) -> F32 | None: ...


class TextModel(Protocol):
    def embed_passages(self, texts: list[str]) -> list[list[float]]: ...


class SiglipVision:
    """SigLIP 2 vision tower on ONNX Runtime (CPU), loaded on first use."""

    def __init__(self, cache_dir: Path, *, allow_download: bool, threads: int = 0) -> None:
        self._cache_dir = cache_dir
        self._allow = allow_download
        self._threads = threads
        self._session: Any = None
        self._lock = threading.Lock()

    def _load(self) -> Any:
        with self._lock:
            if self._session is None:
                import onnxruntime as ort

                path = fetch_hf_file(SIGLIP2_VISION, self._cache_dir, allow_download=self._allow)
                options = ort.SessionOptions()
                options.log_severity_level = 3
                options.intra_op_num_threads = self._threads
                self._session = ort.InferenceSession(
                    str(path), sess_options=options, providers=["CPUExecutionProvider"]
                )
            return self._session

    def embed(self, frames: U8) -> F32:
        session = self._load()
        out = session.run(["pooler_output"], {"pixel_values": siglip_pixels(frames)})
        return np.asarray(out[0], dtype=np.float32)


class WhisperEncoderAudio:
    """Mean of Whisper-small encoder states over the first 5 s, reusing the loaded ASR model."""

    def __init__(self, load_model: Callable[[], Any]) -> None:
        self._load_model = load_model

    def embed(self, audio: F32) -> F32 | None:
        frames = audio_pool_frames(audio.size)
        if frames == 0:
            return None
        import ctranslate2
        from faster_whisper.audio import pad_or_trim

        model = self._load_model()
        mel = pad_or_trim(model.feature_extractor(audio), WHISPER_MEL_FRAMES)
        view = ctranslate2.StorageView.from_array(np.ascontiguousarray(mel[None], dtype=np.float32))
        states = np.asarray(model.model.encode(view, to_cpu=True), dtype=np.float32)
        return np.asarray(states[0, :frames].mean(axis=0), dtype=np.float32)


class ClipEmbedder:
    """All three Tier 1 embeddings of one video. ``audio`` and ``text`` models are optional: a
    missing model gives a missing modality, which the fusion model was trained to handle."""

    name = "siglip2+whisper-enc+e5"
    version = EMBED_VERSION

    def __init__(
        self,
        *,
        vision: VisionModel,
        audio: AudioModel | None,
        text: TextModel | None,
        read_frames: Callable[[Path, str | None, float, float], U8] = read_hook_frames,
        read_audio: Callable[[Path, str | None, float], F32] = read_hook_audio,
    ) -> None:
        self._vision = vision
        self._audio = audio
        self._text = text
        self._read_frames = read_frames
        self._read_audio = read_audio

    def embed(
        self, path: Path, family: str | None, timeline: Timeline, *, timeout_s: float
    ) -> ClipEmbedding:
        duration = timeline.video.duration_s
        decoded = self._read_frames(path, family, duration, timeout_s)
        picks = frame_indices(frame_times(duration), available=int(decoded.shape[0]))
        visual = self._vision.embed(np.ascontiguousarray(decoded[picks]))
        audio: F32 | None = None
        if self._audio is not None and timeline.video.has_audio:
            samples = self._read_audio(path, family, timeout_s)
            audio = self._audio.embed(samples) if samples.size else None
        text: F32 | None = None
        words = hook_text(timeline)
        if self._text is not None and words is not None:
            text = np.asarray(self._text.embed_passages([words])[0], dtype=np.float32)
        return ClipEmbedding(version=self.version, visual=visual, audio=audio, text=text)
