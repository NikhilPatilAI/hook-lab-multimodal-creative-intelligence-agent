"""The perception pipeline: one upload in, one validated ``Timeline`` out.

validate → hash → normalize → (visual, keyframes, ASR in parallel; audio) → assemble.

* Every stage result is cached by (content SHA-256, stage, engine version), so a re-run of the same
  video only redoes what changed. Degraded results are never cached.
* Model stages degrade instead of crashing (AGENTS.md rule 2): a missing engine or a failure marks
  that signal unavailable (``None``), which is never confused with "absent".
* Working files live in a temporary directory that is always removed.
"""

from __future__ import annotations

import hashlib
import importlib.util
import tempfile
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final, Literal, TypeVar

from pydantic import BaseModel

from hooklab_core.cache import StageCache, StageStore
from hooklab_core.config import Settings, get_settings
from hooklab_core.media.normalize import VERSION as NORMALIZE_VERSION
from hooklab_core.media.normalize import normalize
from hooklab_core.media.validate import validate_upload
from hooklab_core.modeling.embeddings import ClipEmbedder, SiglipVision, WhisperEncoderAudio
from hooklab_core.perception import audio as audio_stage
from hooklab_core.perception import keyframes as keyframe_stage
from hooklab_core.perception import visual as visual_stage
from hooklab_core.perception.asr import AsrEngine, FasterWhisperEngine, SarvamEngine, align_to_audio
from hooklab_core.perception.assemble import build_timeline
from hooklab_core.perception.faces import FaceEngine, YuNetFaces
from hooklab_core.perception.ocr import OcrEngine, RapidOcrEngine
from hooklab_core.perception.schema import (
    AudioResult,
    EmbeddingSet,
    KeyframeResult,
    StageRun,
    Timeline,
    Transcript,
    VideoInfo,
    VisualResult,
)
from hooklab_core.retrieval.embed import LazyEmbedder

M = TypeVar("M", bound=BaseModel)
Progress = Callable[[str, str], None]
_UNSET: Final = object()
ALIGN_VERSION: Final = "align-1"


class PerceptionError(RuntimeError):
    """A core stage (normalize, visual, audio) failed, so no timeline can be built."""


@dataclass
class Engines:
    asr: AsrEngine | None
    ocr: OcrEngine | None
    faces: FaceEngine | None
    notes: list[str] = field(default_factory=list)
    # Tier 1 inputs; built only when a Tier 1 model is installed, so nothing else pays for it.
    embedder: ClipEmbedder | None = None


def _installed(module: str) -> bool:
    return importlib.util.find_spec(module) is not None


def build_engines(settings: Settings) -> Engines:
    """Pick engines from settings; anything not installed or not configured becomes ``None``."""
    notes: list[str] = []
    cache, download = settings.cache_dir, settings.allow_model_downloads
    asr: AsrEngine | None = None
    if settings.asr_engine == "sarvam":
        if settings.sarvam_api_key is not None:
            asr = SarvamEngine(settings.sarvam_api_key)
        else:
            notes.append(
                "Sarvam was selected but HOOKLAB_SARVAM_API_KEY is not set; using faster-whisper."
            )
    if asr is None and settings.asr_engine != "none":
        if _installed("faster_whisper"):
            asr = FasterWhisperEngine(
                settings.asr_model,
                cache_dir=cache,
                compute_type=settings.asr_compute_type,
                cpu_threads=settings.cpu_threads,
                allow_download=download,
            )
        else:
            notes.append(
                "faster-whisper is not installed (hooklab-core[perception]); speech is unavailable."
            )
    ocr: OcrEngine | None = None
    if settings.ocr_engine == "rapidocr":
        if _installed("rapidocr"):
            ocr = RapidOcrEngine(cache, allow_download=download, threads=settings.cpu_threads)
        else:
            notes.append(
                "rapidocr is not installed (hooklab-core[perception]); "
                "on-screen text is unavailable."
            )
    faces: FaceEngine | None = (
        YuNetFaces(cache, allow_download=download) if settings.face_engine == "yunet" else None
    )
    return Engines(
        asr=asr, ocr=ocr, faces=faces, notes=notes, embedder=_build_embedder(settings, asr)
    )


def _build_embedder(settings: Settings, asr: AsrEngine | None) -> ClipEmbedder | None:
    """The Tier 1 embedder when a Tier 1 model is installed and its runtimes are present."""
    if not (settings.tier1_model_dir / "LATEST").exists():
        return None
    if not (_installed("onnxruntime") and _installed("faster_whisper")):
        return None
    # The audio embedding must come from the encoder Tier 1 was trained with: Whisper small, int8.
    whisper = (
        asr
        if isinstance(asr, FasterWhisperEngine)
        and asr.model_size == "small"
        and asr.compute_type == "int8"
        else FasterWhisperEngine(
            "small",
            cache_dir=settings.cache_dir,
            compute_type="int8",
            cpu_threads=settings.cpu_threads,
            allow_download=settings.allow_model_downloads,
        )
    )
    return ClipEmbedder(
        vision=SiglipVision(
            settings.cache_dir,
            allow_download=settings.allow_model_downloads,
            threads=settings.cpu_threads,
        ),
        audio=WhisperEncoderAudio(whisper._load),
        text=LazyEmbedder(settings),
    )


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _cache_version(readable: str) -> str:
    return hashlib.sha256(readable.encode("utf-8")).hexdigest()[:24]


class _Runner:
    """Runs stages with caching, timing and a StageRun record each."""

    def __init__(self, sha: str, cache: StageStore | None, progress: Progress | None) -> None:
        self.sha, self.cache, self.progress = sha, cache, progress
        self.runs: list[StageRun] = []

    def note(self, name: str, status: str) -> None:
        if self.progress is not None:
            self.progress(name, status)

    def record(
        self,
        name: str,
        engine: str,
        version: str,
        status: Literal["ok", "degraded", "skipped"],
        seconds: float,
        *,
        cached: bool = False,
        detail: str = "",
    ) -> None:
        run = StageRun(
            name=name,
            engine=engine,
            version=version,
            status=status,
            seconds=round(seconds, 3),
            cached=cached,
            detail=detail[:500],
        )
        self.runs.append(run)
        self.note(name, f"{status}{' (cached)' if cached else ''}")

    def cached(self, name: str, engine: str, version: str, model: type[M]) -> M | None:
        if self.cache is None:
            return None
        hit = self.cache.get(self.sha, name, _cache_version(version), model)
        if hit is not None:
            self.record(name, engine, version, "ok", 0.0, cached=True)
        return hit

    def store(self, name: str, version: str, value: BaseModel) -> None:
        if self.cache is not None:
            self.cache.put(self.sha, name, _cache_version(version), value)


def _empty_transcript() -> Transcript:
    return Transcript(
        engine="none",
        model="none",
        language="und",
        language_probability=None,
        text="",
        romanized=None,
        words=[],
    )


def perceive(
    path: Path,
    *,
    settings: Settings | None = None,
    engines: Engines | None = None,
    cache: StageStore | object | None = _UNSET,
    progress: Progress | None = None,
) -> Timeline:
    """Build the timeline of one video. Raises ``UploadRejected`` for bad uploads and
    ``PerceptionError`` when a core stage fails."""
    settings = settings or get_settings()
    engines = engines or build_engines(settings)
    stage_cache: StageStore | None
    if cache is _UNSET:
        stage_cache = StageCache(settings.cache_dir / "stages")
    elif cache is None or isinstance(cache, StageStore):
        stage_cache = cache
    else:
        raise TypeError("cache must be a StageStore (StageCache, PgStageCache) or None")
    warnings = list(engines.notes)

    t0 = time.perf_counter()
    family, info = validate_upload(
        path, settings.media_limits(), timeout_s=min(60.0, settings.ffmpeg_timeout_s)
    )
    sha = file_sha256(path)
    run = _Runner(sha, stage_cache, progress)
    run.record("validate", "ffprobe", "validate-1", "ok", time.perf_counter() - t0)
    duration = info.duration_s
    video = VideoInfo(
        sha256=sha,
        filename=path.name,
        duration_s=duration,
        width=info.width,
        height=info.height,
        fps=info.fps or 30.0,
        has_audio=info.has_audio,
        orientation=info.orientation,
        container=family,
        video_codec=info.video_codec,
        audio_codec=info.audio_codec,
    )

    with tempfile.TemporaryDirectory(prefix="hooklab-perceive-") as tmp:
        t0 = time.perf_counter()
        try:
            media = normalize(
                path, Path(tmp), info, timeout_s=settings.ffmpeg_timeout_s, family=family
            )
        except Exception as exc:
            raise PerceptionError(f"could not decode the video: {exc}") from exc
        run.record("normalize", "ffmpeg", NORMALIZE_VERSION, "ok", time.perf_counter() - t0)

        def visual() -> VisualResult:
            version = f"{visual_stage.VERSION}+{NORMALIZE_VERSION}"
            if (hit := run.cached("visual", "ffmpeg+opencv", version, VisualResult)) is not None:
                return hit
            start = time.perf_counter()
            result = visual_stage.analyse_visual(
                media.proxy,
                media.width,
                media.height,
                duration,
                media.fps,
                timeout_s=settings.stage_timeout_s,
            )
            run.store("visual", version, result)
            run.record("visual", "ffmpeg+opencv", version, "ok", time.perf_counter() - start)
            return result

        def keyframes() -> KeyframeResult:
            ocr, faces = engines.ocr, engines.faces
            engine = f"{ocr.name if ocr else 'no-ocr'}+{faces.name if faces else 'no-faces'}"
            ocr_v, faces_v = (ocr.version if ocr else "none"), (faces.version if faces else "none")
            version = f"{keyframe_stage.VERSION}+{ocr_v}+{faces_v}"
            if (hit := run.cached("keyframes", engine, version, KeyframeResult)) is not None:
                return hit
            start = time.perf_counter()
            result, notes = keyframe_stage.analyse_keyframes(
                media.proxy,
                media.width,
                media.height,
                duration,
                ocr=ocr,
                faces=faces,
                timeout_s=settings.stage_timeout_s,
            )
            missing = [n for n, e in (("OCR", ocr), ("face presence", faces)) if e is None]
            detail = "; ".join(notes + [f"{m} engine not configured" for m in missing])
            status: Literal["ok", "degraded"] = "ok" if not notes and not missing else "degraded"
            if not notes:
                run.store("keyframes", version, result)
            warnings.extend(f"{n[0].upper()}{n[1:]}; that signal is unavailable." for n in notes)
            run.record(
                "keyframes", engine, version, status, time.perf_counter() - start, detail=detail
            )
            return result

        def transcript() -> Transcript | None:
            asr = engines.asr
            if media.wav is None:
                run.record(
                    "asr",
                    asr.name if asr else "none",
                    "none",
                    "skipped",
                    0.0,
                    detail="the video has no audio stream",
                )
                return _empty_transcript()
            if asr is None:
                run.record(
                    "asr",
                    "none",
                    "none",
                    "skipped",
                    0.0,
                    detail="no speech recognition engine installed",
                )
                return None
            version = f"{asr.version}+{ALIGN_VERSION}"
            if (hit := run.cached("asr", asr.name, version, Transcript)) is not None:
                return hit
            start = time.perf_counter()
            try:
                raw = asr.transcribe(media.wav)
                samples, rate = audio_stage.read_wav_mono(media.wav)
                result = align_to_audio(raw, samples, rate)
            except Exception as exc:
                warnings.append("Speech recognition failed; speech signals are unavailable.")
                run.record(
                    "asr",
                    asr.name,
                    version,
                    "degraded",
                    time.perf_counter() - start,
                    detail=str(exc),
                )
                return None
            run.store("asr", version, result)
            run.record("asr", asr.name, version, "ok", time.perf_counter() - start)
            return result

        with ThreadPoolExecutor(max_workers=3, thread_name_prefix="hooklab-stage") as pool:
            visual_future: Future[VisualResult] = pool.submit(visual)
            keyframe_future: Future[KeyframeResult] = pool.submit(keyframes)
            asr_future: Future[Transcript | None] = pool.submit(transcript)
            version = f"{audio_stage.VERSION}+{NORMALIZE_VERSION}"
            audio_result = run.cached("audio", "numpy", version, AudioResult)
            if audio_result is None:
                start = time.perf_counter()
                try:
                    audio_result = audio_stage.analyse_audio(media.wav, duration)
                except Exception as exc:
                    raise PerceptionError(f"audio analysis failed: {exc}") from exc
                run.store("audio", version, audio_result)
                run.record("audio", "numpy", version, "ok", time.perf_counter() - start)
            try:
                visual_result = visual_future.result()
            except Exception as exc:
                raise PerceptionError(f"visual analysis failed: {exc}") from exc
            keyframe_result = keyframe_future.result()
            transcript_result = asr_future.result()

    order = {
        "validate": 0,
        "normalize": 1,
        "visual": 2,
        "audio": 3,
        "keyframes": 4,
        "asr": 5,
        "embeddings": 6,
    }
    timeline = build_timeline(
        video=video,
        visual=visual_result,
        keyframes=keyframe_result,
        audio=audio_result,
        transcript=transcript_result,
        stages=sorted(run.runs, key=lambda s: order.get(s.name, 99)),
        warnings=warnings,
    )
    embedder = engines.embedder
    if embedder is None:
        return timeline
    embeddings = run.cached("embeddings", embedder.name, embedder.version, EmbeddingSet)
    if embeddings is None:
        start = time.perf_counter()
        try:
            clip = embedder.embed(path, family, timeline, timeout_s=settings.stage_timeout_s)
        except Exception as exc:  # Tier 1 inputs are optional: Tier 0 still scores the video
            run.record(
                "embeddings",
                embedder.name,
                embedder.version,
                "degraded",
                time.perf_counter() - start,
                detail=f"{type(exc).__name__}: {exc}"[:300],
            )
            return timeline.model_copy(
                update={"stages": sorted(run.runs, key=lambda s: order.get(s.name, 99))}
            )
        embeddings = clip.to_set()
        run.store("embeddings", embedder.version, embeddings)
        run.record("embeddings", embedder.name, embedder.version, "ok", time.perf_counter() - start)
    return timeline.model_copy(
        update={
            "embeddings": embeddings,
            "stages": sorted(run.runs, key=lambda s: order.get(s.name, 99)),
        }
    )
