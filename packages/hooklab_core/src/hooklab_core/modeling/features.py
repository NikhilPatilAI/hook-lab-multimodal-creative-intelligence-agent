"""Tier 0 hook features: a fixed, named vector measured from the timeline alone (spec D3).

Training (SnapUGC clips) and serving (uploads) both call :func:`tier0_features` on a timeline
from the same perception pipeline, so the model sees one feature definition.

Two kinds of "nothing" are kept apart, because they mean different things to a viewer:

* **missing** (``nan``): the signal could not be measured (speech recognition did not run, the
  clip is shorter than the window). LightGBM routes missing values on their own branch.
* **absent** (:data:`ABSENT_S` for times, ``0`` for counts): the signal was measured and is not
  there, such as no face in the clip or a silent video that has no speech.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Final

from hooklab_core.perception.assemble import OCR_MIN_CONFIDENCE
from hooklab_core.perception.schema import Timeline

HORIZON_S: Final = 5.0
WINDOWS: Final = 10  # 0.5 s windows over the first 5 s
ABSENT_S: Final = 10.0  # "never happens in the clip": SnapUGC clips are cut to 10 s
NAN: Final = math.nan

FEATURE_NAMES: Final[tuple[str, ...]] = (
    # format
    "duration_s",
    "aspect_ratio",
    "fps",
    "has_audio",
    # when things start
    "t_first_face",
    "t_first_word",
    "t_first_text",
    "t_first_cut",
    "leading_silence_s",
    # editing pace
    "cuts_5s",
    "cuts_per_s",
    # motion energy per 0.5 s window
    *(f"motion_w{i}" for i in range(WINDOWS)),
    "motion_mean_5s",
    "motion_std_5s",
    "motion_first_1s",
    # look
    "brightness_mean_5s",
    "colorfulness_mean_5s",
    # sound
    "mean_dbfs",
    "peak_dbfs",
    "loudness_slope_db_per_s",
    "loudness_first_1s",
    # speech
    "words_5s",
    "speech_rate_wps",
    "speech_frac_5s",
    "lang_en",
    "lang_hi",
    # on-screen text
    "text_frac_5s",
    "ocr_lines_5s",
    "max_text_height_5s",
    "mean_text_contrast_5s",
    "text_safe_zone_frac",
    # faces (presence only)
    "face_frac_5s",
    "max_face_area_5s",
    "mean_face_count_5s",
    # dead air
    "dead_windows_5s",
)


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else NAN


def _std(values: Sequence[float]) -> float:
    if not values:
        return NAN
    mu = _mean(values)
    return math.sqrt(sum((v - mu) ** 2 for v in values) / len(values))


def _frac(flags: Sequence[bool | None]) -> float:
    if not flags or any(f is None for f in flags):
        return NAN
    return sum(1.0 for f in flags if f) / len(flags)


def tier0_features(timeline: Timeline) -> dict[str, float]:
    video = timeline.video
    hook = [w for w in timeline.windows if w.start < HORIZON_S]
    by_index = {w.index: w for w in hook}
    f: dict[str, float] = dict.fromkeys(FEATURE_NAMES, NAN)

    f["duration_s"] = min(video.duration_s, ABSENT_S)
    f["aspect_ratio"] = video.height / video.width
    f["fps"] = video.fps
    f["has_audio"] = 1.0 if video.has_audio else 0.0

    # cuts
    cuts = sorted(timeline.cuts)
    f["t_first_cut"] = cuts[0] if cuts else ABSENT_S
    f["cuts_5s"] = float(sum(1 for c in cuts if c < HORIZON_S))
    f["cuts_per_s"] = len(cuts) / min(video.duration_s, ABSENT_S)

    # motion and look
    motion = [w.motion for w in hook]
    for i in range(WINDOWS):
        if i in by_index:
            f[f"motion_w{i}"] = by_index[i].motion
    f["motion_mean_5s"] = _mean(motion)
    f["motion_std_5s"] = _std(motion)
    f["motion_first_1s"] = _mean([w.motion for w in hook if w.start < 1.0])
    f["brightness_mean_5s"] = _mean([w.brightness for w in hook])
    f["colorfulness_mean_5s"] = _mean([w.colorfulness for w in hook])

    # sound
    audio = timeline.audio
    if audio.has_audio:
        f["leading_silence_s"] = audio.leading_silence_s
        f["mean_dbfs"] = audio.mean_dbfs
        f["peak_dbfs"] = audio.peak_dbfs
        f["loudness_slope_db_per_s"] = audio.slope_db_per_s
        f["loudness_first_1s"] = _mean(
            [w.loudness_dbfs for w in hook if w.start < 1.0 and w.loudness_dbfs is not None]
        )
    else:
        f["leading_silence_s"] = min(video.duration_s, ABSENT_S)

    # speech
    transcript = timeline.transcript
    if transcript is not None:
        words = sorted(transcript.words, key=lambda w: w.start)
        early = [w for w in words if w.start < HORIZON_S]
        f["t_first_word"] = words[0].start if words else ABSENT_S
        f["words_5s"] = float(len(early))
        span = (early[-1].end - early[0].start) if early else 0.0
        f["speech_rate_wps"] = len(early) / span if span > 0 else 0.0
        f["lang_en"] = 1.0 if transcript.language == "en" else 0.0
        f["lang_hi"] = 1.0 if transcript.language == "hi" else 0.0
    elif not video.has_audio:  # nothing to hear, so no speech rather than unknown speech
        f["t_first_word"] = ABSENT_S
        f["words_5s"] = 0.0
        f["speech_rate_wps"] = 0.0
        f["lang_en"] = 0.0
        f["lang_hi"] = 0.0
    f["speech_frac_5s"] = (
        0.0 if transcript is None and not video.has_audio else _frac([w.has_speech for w in hook])
    )

    # on-screen text
    text_flags = [w.has_text for w in hook]
    if text_flags and all(flag is not None for flag in text_flags):
        lines = [x for x in timeline.ocr if x.confidence >= OCR_MIN_CONFIDENCE]
        early_lines = [x for x in lines if x.t < HORIZON_S]
        f["t_first_text"] = min((x.t for x in lines), default=ABSENT_S)
        f["text_frac_5s"] = _frac(text_flags)
        f["ocr_lines_5s"] = float(len(early_lines))
        f["max_text_height_5s"] = max((x.text_height_frac for x in early_lines), default=0.0)
        f["mean_text_contrast_5s"] = _mean([x.contrast_ratio for x in early_lines])
        zoned = [x.in_safe_zone for x in early_lines if x.in_safe_zone is not None]
        f["text_safe_zone_frac"] = _mean([1.0 if z else 0.0 for z in zoned])

    # faces: presence and size only, never identity
    face_flags = [w.has_face for w in hook]
    if face_flags and all(flag is not None for flag in face_flags):
        seen = [s for s in timeline.faces if s.count > 0]
        early_samples = [s for s in timeline.faces if s.t < HORIZON_S]
        f["t_first_face"] = min((s.t for s in seen), default=ABSENT_S)
        f["face_frac_5s"] = _frac(face_flags)
        f["max_face_area_5s"] = max((s.largest_area_frac for s in early_samples), default=0.0)
        f["mean_face_count_5s"] = _mean([float(s.count) for s in early_samples])

    dead = [w.dead for w in hook]
    if dead and all(d is not None for d in dead):
        f["dead_windows_5s"] = float(sum(1 for d in dead if d))
    return f


def feature_vector(timeline: Timeline) -> list[float]:
    features = tier0_features(timeline)
    return [features[name] for name in FEATURE_NAMES]
