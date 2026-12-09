"""ASR helpers: Hinglish aware language choice and the optional Sarvam adapter (no network)."""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np
import pytest
from pydantic import SecretStr

from hooklab_core.perception.asr import (
    AsrError,
    SarvamEngine,
    align_to_audio,
    choose_language,
    encode_multipart,
    is_speech_segment,
    parse_sarvam_words,
)
from hooklab_core.perception.schema import Transcript, Word


@pytest.mark.parametrize(
    ("probs", "lang"),
    [
        ({"en": 0.4, "hi": 0.35, "ur": 0.2}, "hi"),
        ({"en": 0.7, "hi": 0.2}, "en"),
        ({"ta": 0.9, "en": 0.05}, "ta"),
        ({"ta": 0.3, "en": 0.25, "hi": 0.2}, "en"),
        ({}, "en"),
    ],
)
def test_choose_language(probs: dict[str, float], lang: str) -> None:
    assert choose_language(probs) == lang


def test_parse_sarvam_words_applies_the_chunk_offset() -> None:
    payload = {
        "transcript": "aaj hum",
        "words": [
            {"text": "aaj", "start": 0.1, "end": 0.4},
            {"text": "hum", "start": 0.45, "end": 0.7},
        ],
        "language_code": "hi-IN",
    }
    words = parse_sarvam_words(payload, offset_s=30.0)
    assert [w.text for w in words] == ["aaj", "hum"]
    assert [w.start for w in words] == [pytest.approx(30.1), pytest.approx(30.45)]
    assert all(w.probability is None for w in words)


def test_parse_sarvam_words_tolerates_missing_words() -> None:
    assert parse_sarvam_words({"transcript": "x"}, offset_s=0.0) == []


def test_multipart_body() -> None:
    body, content_type = encode_multipart(
        {"model": "saaras:v4"}, ("file", "clip.wav", b"RIFFDATA", "audio/wav")
    )
    boundary = content_type.split("boundary=")[1]
    assert content_type.startswith("multipart/form-data; boundary=")
    assert body.count(boundary.encode()) == 3
    assert b'name="model"\r\n\r\nsaaras:v4\r\n' in body
    assert b'filename="clip.wav"' in body
    assert b"RIFFDATA" in body


def _write_silence(path: Path, seconds: float, rate: int = 16_000) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(np.zeros(int(rate * seconds), "<i2").tobytes())


def test_sarvam_chunks_long_audio_and_offsets_words(tmp_path: Path) -> None:
    wav = tmp_path / "audio.wav"
    _write_silence(wav, 70.0)
    calls: list[tuple[str, dict[str, str]]] = []

    def fake_post(
        url: str, headers: dict[str, str], body: bytes, timeout_s: float
    ) -> tuple[int, bytes]:
        calls.append((url, headers))
        assert b"saaras:v4" in body
        return (
            200,
            b'{"transcript": "hi", "words": [{"text": "hi", "start": 1.0, "end": 1.2}], '
            b'"language_code": "hi-IN"}',
        )

    engine = SarvamEngine(SecretStr("test-key"), post=fake_post)
    result = engine.transcribe(wav)
    assert len(calls) == 3
    assert calls[0][0] == "https://api.sarvam.ai/speech-to-text"
    assert calls[0][1]["api-subscription-key"] == "test-key"
    assert [w.start for w in result.words] == [
        pytest.approx(1.0),
        pytest.approx(30.0),
        pytest.approx(59.0),
    ]
    assert result.language == "hi"
    assert result.engine == "sarvam"
    assert "test-key" not in repr(engine)


def test_sarvam_http_error_is_an_asr_error(tmp_path: Path) -> None:
    wav = tmp_path / "audio.wav"
    _write_silence(wav, 2.0)

    def failing_post(
        url: str, headers: dict[str, str], body: bytes, timeout_s: float
    ) -> tuple[int, bytes]:
        return 401, b'{"error": "bad key"}'

    with pytest.raises(AsrError, match="401"):
        SarvamEngine(SecretStr("k"), post=failing_post).transcribe(wav)


@pytest.mark.parametrize(
    ("no_speech_prob", "avg_logprob", "keep"),
    [
        (0.001, -0.265, True),  # clear speech (slow_start fixture)
        (0.699, -0.969, False),  # Whisper hallucinating "You" on a pure tone (hindi_text fixture)
        (0.75, -0.3, True),  # confident text despite a high no speech probability
        (0.3, -1.2, True),  # low probability but the model still thinks it is speech
    ],
)
def test_is_speech_segment(no_speech_prob: float, avg_logprob: float, keep: bool) -> None:
    assert is_speech_segment(no_speech_prob, avg_logprob) is keep


def _transcript(words: list[Word]) -> Transcript:
    return Transcript(
        engine="t",
        model="t",
        language="en",
        language_probability=1.0,
        text=" ".join(w.text for w in words),
        romanized=None,
        words=words,
    )


def _silence_then_tone(silence_s: float, total_s: float, rate: int = 16_000) -> np.ndarray:
    t = np.arange(int(total_s * rate)) / rate
    audio = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    audio[: int(silence_s * rate)] = 0.0
    return audio


def test_word_starts_in_silence_move_to_the_first_sound() -> None:
    audio = _silence_then_tone(3.0, 5.0)
    tr = _transcript(
        [Word(text="Here", start=2.67, end=3.15), Word(text="is", start=3.15, end=3.27)]
    )
    out = align_to_audio(tr, audio, 16_000)
    assert out.words[0].start == pytest.approx(3.0, abs=0.02)
    assert out.words[0].end == 3.15
    assert out.words[1] == tr.words[1]
    assert out.text == tr.text


def test_words_entirely_in_digital_silence_are_dropped() -> None:
    audio = _silence_then_tone(2.0, 4.0)
    tr = _transcript(
        [Word(text="ghost", start=0.5, end=0.9), Word(text="real", start=2.1, end=2.5)]
    )
    out = align_to_audio(tr, audio, 16_000)
    assert [w.text for w in out.words] == ["real"]
    assert out.text == "real"


def test_alignment_keeps_words_when_there_is_no_silence() -> None:
    audio = _silence_then_tone(0.0, 2.0)
    tr = _transcript([Word(text="a", start=0.1, end=0.3)])
    assert align_to_audio(tr, audio, 16_000) == tr
