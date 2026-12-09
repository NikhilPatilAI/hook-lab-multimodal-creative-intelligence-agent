"""Speech recognition with word timestamps.

* Default (DEMO_MODE, CPU, no keys): faster-whisper with a pinned CTranslate2 Whisper model, Silero
  VAD, and a Hinglish aware language choice (Hindi and Urdu probabilities are merged, because
  Whisper often labels Hindi speech as Urdu). Devanagari output also gets a casual Hinglish
  romanization for the rewriting layer.
* Optional: Sarvam ``saaras:v4`` over REST, when ``HOOKLAB_SARVAM_API_KEY`` is set. Its REST API
  takes at most 30 s per request, so audio is sent in 29 s chunks and word times are offset.
"""

from __future__ import annotations

import io
import json
import math
import secrets
import threading
import urllib.error
import urllib.request
import wave
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, Protocol

import numpy as np
from numpy.typing import NDArray
from pydantic import SecretStr

from hooklab_core.model_store import WHISPER_MODELS, fetch_hf_snapshot
from hooklab_core.perception.audio import (
    FRAME_S,
    SILENCE_THRESHOLD_DBFS,
    frame_rms_dbfs,
    read_wav_mono,
)
from hooklab_core.perception.romanize import has_devanagari, romanize
from hooklab_core.perception.schema import Transcript, Word

if TYPE_CHECKING:
    from faster_whisper import WhisperModel

PostFn = Callable[[str, dict[str, str], bytes, float], tuple[int, bytes]]
SARVAM_URL: Final = "https://api.sarvam.ai/speech-to-text"
# A short code mixed prompt nudges Whisper to keep English words in Latin script in Hindi speech.
NO_SPEECH_PROB: Final = 0.6
CONFIDENT_LOGPROB: Final = -0.5
DIGITAL_SILENCE_DBFS: Final = -60.0
HINGLISH_PROMPT: Final = "Hinglish video. आज हम एक useful tip देखेंगे, इसे end तक watch करना।"


class AsrError(RuntimeError):
    """Speech recognition failed."""


class AsrEngine(Protocol):
    name: str

    @property
    def version(self) -> str: ...

    def transcribe(self, wav: Path) -> Transcript: ...


def choose_language(probs: Mapping[str, float]) -> str:
    """Pick the transcription language from detection probabilities, Hinglish aware."""
    if not probs:
        return "en"
    top, p = max(probs.items(), key=lambda kv: kv[1])
    if top not in {"en", "hi", "ur"} and p > 0.5:
        return top
    hindi = probs.get("hi", 0.0) + probs.get("ur", 0.0)
    return "hi" if hindi > probs.get("en", 0.0) else "en"


def _romanized(text: str) -> str | None:
    return romanize(text) if has_devanagari(text) else None


def is_speech_segment(no_speech_prob: float, avg_logprob: float) -> bool:
    """Whisper's own silence rule, tightened: a segment the model thinks is probably not speech is
    kept only when its text is also confident. On a pure tone Whisper wrote "You" with
    no_speech_prob 0.70 and avg_logprob -0.97, just inside faster-whisper's default -1.0 cut."""
    return not (no_speech_prob >= NO_SPEECH_PROB and avg_logprob < CONFIDENT_LOGPROB)


def align_to_audio(transcript: Transcript, samples: NDArray[np.float32], rate: int) -> Transcript:
    """Correct word times with the waveform: a word that starts in silence starts at the first
    sound inside it (Whisper pulls first words early), and a word lying wholly in digital silence
    cannot be speech and is dropped."""
    levels = frame_rms_dbfs(samples, rate)
    if levels.size == 0:
        return transcript
    words: list[Word] = []
    changed = False
    for word in transcript.words:
        i0 = min(int(word.start / FRAME_S), levels.size - 1)
        i1 = min(max(i0 + 1, math.ceil(word.end / FRAME_S)), levels.size)
        span = levels[i0:i1]
        if bool(np.all(span < DIGITAL_SILENCE_DBFS)):
            changed = True
            continue
        if levels[i0] < SILENCE_THRESHOLD_DBFS:
            loud = np.flatnonzero(span >= SILENCE_THRESHOLD_DBFS)
            if loud.size and (start := round((i0 + int(loud[0])) * FRAME_S, 3)) < word.end:
                word = word.model_copy(update={"start": start})
                changed = True
        words.append(word)
    if not changed:
        return transcript
    dropped = len(words) != len(transcript.words)
    text = " ".join(w.text for w in words) if dropped else transcript.text
    return transcript.model_copy(
        update={"words": words, "text": text, "romanized": _romanized(text)}
    )


class FasterWhisperEngine:
    """Local Whisper (CTranslate2) on CPU; the model is downloaded once at a pinned revision."""

    name = "faster-whisper"

    def __init__(
        self,
        model_size: str = "small",
        *,
        cache_dir: Path,
        compute_type: str = "int8",
        cpu_threads: int = 0,
        allow_download: bool = True,
    ) -> None:
        if model_size not in WHISPER_MODELS:
            raise ValueError(
                f"unknown Whisper model {model_size!r}; choose from {sorted(WHISPER_MODELS)}"
            )
        self.model_size = model_size
        self.repo, self.revision = WHISPER_MODELS[model_size]
        self.cache_dir = cache_dir
        self.compute_type = compute_type
        self.cpu_threads = cpu_threads
        self.allow_download = allow_download
        self._model: WhisperModel | None = None
        self._lock = threading.Lock()

    @property
    def version(self) -> str:
        return f"fw-{self.model_size}-{self.revision[:7]}-{self.compute_type}-1"

    def _load(self) -> WhisperModel:
        with self._lock:
            if self._model is None:
                from faster_whisper import WhisperModel

                path = fetch_hf_snapshot(
                    self.repo, self.revision, self.cache_dir, allow_download=self.allow_download
                )
                self._model = WhisperModel(
                    str(path),
                    device="cpu",
                    compute_type=self.compute_type,
                    cpu_threads=self.cpu_threads,
                )
            return self._model

    def _segments(
        self, model: WhisperModel, audio: NDArray[np.float32], language: str | None
    ) -> tuple[Any, Any]:
        result: tuple[Any, Any] = model.transcribe(
            audio,
            language=language,
            task="transcribe",
            beam_size=3,
            word_timestamps=True,
            vad_filter=True,
            condition_on_previous_text=False,
            initial_prompt=HINGLISH_PROMPT if language == "hi" else None,
        )
        return result

    def transcribe(self, wav: Path) -> Transcript:
        audio, rate = read_wav_mono(wav)
        if rate != 16_000:
            raise AsrError(f"expected 16 kHz audio, got {rate} Hz")
        model = self._load()
        if audio.size < rate // 10:
            return Transcript(
                engine=self.name,
                model=self.model_size,
                language="en",
                language_probability=None,
                text="",
                romanized=None,
                words=[],
            )
        # The first call detects the language on the VAD filtered audio; segments are lazy, so a
        # second call (Hindi needs the code mixed prompt) costs no extra decoding.
        segments, info = self._segments(model, audio, None)
        probs = dict(info.all_language_probs or [(info.language, info.language_probability)])
        language = choose_language(probs)
        if language != info.language or language == "hi":
            segments, info = self._segments(model, audio, language)
        prob = probs.get(language, 0.0) + (probs.get("ur", 0.0) if language == "hi" else 0.0)
        words: list[Word] = []
        texts: list[str] = []
        for seg in segments:
            if not is_speech_segment(float(seg.no_speech_prob), float(seg.avg_logprob)):
                continue
            texts.append(seg.text.strip())
            for w in seg.words or []:
                token = w.word.strip()
                if token:
                    start = max(0.0, float(w.start))
                    words.append(
                        Word(
                            text=token,
                            start=start,
                            end=max(start, float(w.end)),
                            probability=min(1.0, max(0.0, float(w.probability))),
                        )
                    )
        text = " ".join(t for t in texts if t)
        return Transcript(
            engine=self.name,
            model=f"{self.model_size}@{self.revision[:7]}",
            language=language,
            language_probability=min(1.0, prob),
            text=text,
            romanized=_romanized(text),
            words=words,
        )


def encode_multipart(
    fields: Mapping[str, str], file: tuple[str, str, bytes, str]
) -> tuple[bytes, str]:
    """Encode form fields and one file as ``multipart/form-data``."""
    boundary = f"hooklab-{secrets.token_hex(16)}"
    parts: list[bytes] = []
    for key, value in fields.items():
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n'
            f"{value}\r\n".encode()
        )
    field, filename, data, content_type = file
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n".encode()
        + data
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def parse_sarvam_words(payload: Mapping[str, Any], offset_s: float) -> list[Word]:
    """Words from a Sarvam response (``timestamp_granularity=word``), shifted by the offset."""
    words: list[Word] = []
    for item in payload.get("words") or []:
        try:
            start = offset_s + max(0.0, float(item["start"]))
            end = offset_s + max(0.0, float(item["end"]))
            text = str(item["text"]).strip()
        except (KeyError, TypeError, ValueError):
            continue
        if text:
            words.append(Word(text=text, start=start, end=max(start, end), probability=None))
    return words


def _urllib_post(
    url: str, headers: dict[str, str], body: bytes, timeout_s: float
) -> tuple[int, bytes]:
    if not url.startswith("https://"):
        raise AsrError("speech API URLs must use https")
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")  # noqa: S310
    try:
        # https only, checked above
        with urllib.request.urlopen(request, timeout=timeout_s) as response:  # noqa: S310
            return int(response.status), bytes(response.read())
    except urllib.error.HTTPError as exc:
        return int(exc.code), bytes(exc.read())


def _wav_bytes(samples: np.ndarray[Any, np.dtype[np.float32]], rate: int) -> bytes:
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


class SarvamEngine:
    """Optional Sarvam speech to text (paid, about 0.49 rupees a minute; see docs/research)."""

    name = "sarvam"

    def __init__(
        self,
        api_key: SecretStr,
        *,
        model: str = "saaras:v4",
        mode: str = "codemix",
        language_code: str = "unknown",
        chunk_s: float = 29.0,
        timeout_s: float = 60.0,
        post: PostFn | None = None,
    ) -> None:
        self._key = api_key
        self.model = model
        self.mode = mode
        self.language_code = language_code
        self.chunk_s = chunk_s
        self.timeout_s = timeout_s
        self._post = post or _urllib_post

    def __repr__(self) -> str:
        return f"SarvamEngine(model={self.model!r}, mode={self.mode!r})"

    @property
    def version(self) -> str:
        return f"sarvam-{self.model.replace(':', '-')}-{self.mode}-1"

    def transcribe(self, wav: Path) -> Transcript:
        samples, rate = read_wav_mono(wav)
        step = int(self.chunk_s * rate)
        words: list[Word] = []
        texts: list[str] = []
        language: str | None = None
        language_probability: float | None = None
        for begin in range(0, max(1, len(samples)), step):
            chunk = samples[begin : begin + step]
            body, content_type = encode_multipart(
                {
                    "model": self.model,
                    "mode": self.mode,
                    "language_code": self.language_code,
                    "timestamp_granularity": "word",
                },
                ("file", "chunk.wav", _wav_bytes(chunk, rate), "audio/wav"),
            )
            headers = {
                "api-subscription-key": self._key.get_secret_value(),
                "Content-Type": content_type,
            }
            status, raw = self._post(SARVAM_URL, headers, body, self.timeout_s)
            if status != 200:
                raise AsrError(f"Sarvam returned HTTP {status}")
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise AsrError("Sarvam returned invalid JSON") from exc
            words.extend(parse_sarvam_words(payload, begin / rate))
            if text := str(payload.get("transcript") or "").strip():
                texts.append(text)
            language = payload.get("language_code") or language
            if isinstance(payload.get("language_probability"), int | float):
                language_probability = float(payload["language_probability"])
        text = " ".join(texts)
        return Transcript(
            engine=self.name,
            model=self.model,
            language=(language or "unknown").split("-")[0],
            language_probability=language_probability,
            text=text,
            romanized=_romanized(text),
            words=words,
        )
