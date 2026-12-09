"""The perception pipeline end to end on a synthetic video, with stub model engines (fast).

The real engines (Whisper, RapidOCR, YuNet) run in ``test_perceive_fixtures.py`` (marked slow).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray

from hooklab_core.cache import StageCache
from hooklab_core.config import Settings
from hooklab_core.media.validate import UploadRejected
from hooklab_core.perception.geometry import BBox
from hooklab_core.perception.pipeline import Engines, perceive
from hooklab_core.perception.schema import Timeline, Transcript, Word
from hooklab_core.synth.fixtures import FIXTURES, render_fixture

pytestmark = pytest.mark.media


class StubAsr:
    name = "stub-asr"
    version = "stub-asr-1"

    def __init__(self) -> None:
        self.calls = 0

    def transcribe(self, wav: Path) -> Transcript:
        self.calls += 1
        return Transcript(
            engine=self.name,
            model="stub",
            language="en",
            language_probability=1.0,
            text="hello there",
            romanized=None,
            words=[Word(text="hello", start=3.1, end=3.4), Word(text="there", start=3.5, end=3.9)],
        )


class StubOcr:
    name = "stub-ocr"
    version = "stub-ocr-1"

    def __init__(self) -> None:
        self.calls = 0

    def read(self, rgb: NDArray[np.uint8]) -> list[tuple[NDArray[np.float32], str, float]]:
        self.calls += 1
        quad = np.array([[100, 500], [600, 500], [600, 600], [100, 600]], dtype=np.float32)
        return [(quad, "Stub caption", 0.99)] if rgb.mean() > 40 else []


class BrokenFaces:
    name = "broken-faces"
    version = "broken-1"

    def detect(self, rgb: NDArray[np.uint8]) -> list[BBox]:
        raise RuntimeError("model file missing")


@pytest.fixture(scope="module")
def slow_start(tmp_path_factory: pytest.TempPathFactory) -> Path:
    spec = next(f for f in FIXTURES if f.name == "slow_start")
    return render_fixture(spec, tmp_path_factory.mktemp("fx"), tts=None).path


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(cache_dir=tmp_path / "cache", allow_model_downloads=False)


def test_pipeline_assembles_a_valid_timeline(slow_start: Path, settings: Settings) -> None:
    asr, ocr = StubAsr(), StubOcr()
    tl = perceive(
        slow_start, settings=settings, engines=Engines(asr=asr, ocr=ocr, faces=BrokenFaces())
    )
    assert isinstance(tl, Timeline)
    Timeline.model_validate_json(tl.model_dump_json())
    assert tl.video.duration_s == pytest.approx(9.0, abs=0.1)
    assert (tl.video.width, tl.video.height) == (720, 1280)
    assert len(tl.windows) == 10
    assert tl.transcript is not None
    assert tl.transcript.engine == "stub-asr"
    stages = {s.name: s for s in tl.stages}
    assert {"validate", "normalize", "visual", "audio", "keyframes", "asr"} <= set(stages)
    assert stages["keyframes"].status == "degraded"
    assert "model file missing" in stages["keyframes"].detail
    assert all(w.has_face is None for w in tl.windows)
    assert any("face" in w.lower() for w in tl.warnings)
    # the first 2.5 s are a still, empty, near black frame: OCR sees no text there
    assert [w.has_text for w in tl.windows[:5]] == [False] * 5
    assert tl.windows[6].has_text is True
    # rendered without TTS the soundtrack is digital silence, so the stub's words cannot be speech:
    # the audio alignment step drops them
    assert tl.transcript.words == []
    assert all(w.has_speech is False for w in tl.windows)


def test_stage_results_are_cached_by_content_hash(slow_start: Path, settings: Settings) -> None:
    ocr = StubOcr()
    first = perceive(
        slow_start, settings=settings, engines=Engines(asr=StubAsr(), ocr=ocr, faces=None)
    )
    calls = ocr.calls
    asr = StubAsr()
    second = perceive(slow_start, settings=settings, engines=Engines(asr=asr, ocr=ocr, faces=None))
    assert ocr.calls == calls
    assert asr.calls == 0
    assert all(s.cached for s in second.stages if s.name in {"visual", "audio", "keyframes", "asr"})
    assert second.windows == first.windows
    no_cache = perceive(
        slow_start, settings=settings, engines=Engines(asr=asr, ocr=ocr, faces=None), cache=None
    )
    assert asr.calls == 1
    assert not any(s.cached for s in no_cache.stages)
    assert StageCache(settings.cache_dir / "stages").root.is_dir()


def test_missing_engines_mean_unavailable_not_absent(slow_start: Path, settings: Settings) -> None:
    tl = perceive(
        slow_start, settings=settings, engines=Engines(asr=None, ocr=None, faces=None), cache=None
    )
    assert tl.transcript is None
    assert all(
        w.has_speech is None and w.has_text is None and w.has_face is None for w in tl.windows
    )
    assert all(w.dead is None or w.dead is False for w in tl.windows)
    assert {s.name: s.status for s in tl.stages}["asr"] == "skipped"


def test_silent_video_has_an_empty_transcript_without_running_asr(
    tmp_path: Path, settings: Settings
) -> None:
    spec = next(f for f in FIXTURES if f.name == "static_slide")
    video = render_fixture(spec, tmp_path, tts=None).path
    asr = StubAsr()
    tl = perceive(
        video, settings=settings, engines=Engines(asr=asr, ocr=StubOcr(), faces=None), cache=None
    )
    assert asr.calls == 0
    assert tl.transcript is not None
    assert tl.transcript.words == []
    assert all(w.has_speech is False for w in tl.windows)
    assert not tl.video.has_audio
    assert tl.audio.has_audio is False


def test_rejected_upload_raises_before_any_work(tmp_path: Path, settings: Settings) -> None:
    fake = tmp_path / "clip.mp4"
    fake.write_bytes(b"not a video at all, just text pretending")
    with pytest.raises(UploadRejected) as info:
        perceive(fake, settings=settings, engines=Engines(asr=None, ocr=None, faces=None))
    assert info.value.code == "bad_magic"
