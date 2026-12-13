"""Hook Surgeon planning: which edits apply to a video, where they act, how captions follow the
edits in time, and the FFmpeg graph and caption file they become."""

from __future__ import annotations

from typing import Any

import pytest
from tests.core.server.timeline_factory import make_timeline

from hooklab_core.perception.schema import Transcript, Word
from hooklab_core.surgeon.edits import (
    MAX_REMOVED_S,
    Edit,
    ass_document,
    ass_escape,
    candidates,
    canonical,
    compare_length,
    dead_start_s,
    filtergraph,
    map_time,
    segments,
    speech_rate,
)


def _windows(dead: list[bool], motion: list[float] | None = None) -> list[dict[str, object]]:
    motion = motion or [0.1] * len(dead)
    return [
        {
            "index": i,
            "start": i * 0.5,
            "end": (i + 1) * 0.5,
            "motion": m,
            "brightness": 0.4,
            "colorfulness": 0.1,
            "loudness_dbfs": -60.0 if d else -20.0,
            "has_speech": not d,
            "has_text": False,
            "has_face": False,
            "cut_count": 0,
            "dead": d,
        }
        for i, (d, m) in enumerate(zip(dead, motion, strict=True))
    ]


def _timeline(
    *, dead: list[bool], words: list[tuple[str, float]], duration: float = 12.0, motion=None
):  # type: ignore[no-untyped-def]
    base = make_timeline()
    from hooklab_core.perception.schema import Window

    transcript = Transcript(
        engine="faster-whisper",
        model="small",
        romanized=None,
        language="en",
        language_probability=0.99,
        text=" ".join(w for w, _ in words),
        words=[Word(text=w, start=s, end=s + 0.3, probability=0.9) for w, s in words],
    )
    return base.model_copy(
        update={
            "video": base.video.model_copy(update={"duration_s": duration}),
            "windows": [Window.model_validate(w) for w in _windows(dead, motion)],
            "transcript": transcript if words else None,
        }
    )


SLOW: dict[str, Any] = {
    "dead": [True] * 5 + [False] * 19,
    "words": [("Here", 2.7), ("is", 3.1), ("how", 3.3), ("to", 3.4), ("fix", 3.5), ("it.", 3.7)],
}
STRONG: dict[str, Any] = {
    "dead": [False] * 24,
    "words": [
        ("Stop", 0.0),
        ("scrolling.", 0.5),
        ("This", 1.2),
        ("one", 1.4),
        ("change", 1.5),
        ("doubles", 1.7),
        ("your", 2.0),
        ("watch", 2.2),
        ("time.", 2.4),
    ],
}


def test_dead_start_is_the_leading_dead_footage_capped_before_the_first_word() -> None:
    assert dead_start_s(_timeline(**SLOW)) == pytest.approx(2.0)  # capped at 2 s
    assert dead_start_s(_timeline(**STRONG)) == 0.0
    early_word = _timeline(dead=[True] * 5 + [False] * 19, words=[("Hi", 1.2)])
    assert dead_start_s(early_word) == pytest.approx(1.1)  # never cuts into the first word


def test_speech_rate_counts_words_spoken_in_the_first_three_seconds() -> None:
    assert speech_rate(_timeline(**STRONG)) == pytest.approx(3.0)
    assert speech_rate(_timeline(**SLOW)) is None  # under a second of speech before 3 s
    slow_talker = _timeline(dead=[False] * 24, words=[("So", 0.2), ("today", 1.4), ("we", 2.6)])
    assert speech_rate(slow_talker) == pytest.approx(3 / 2.8)


def test_candidates_for_a_slow_start_include_a_trim_and_skip_speed() -> None:
    kinds = {e.kind for e in candidates(_timeline(**SLOW), hook_line="Fix a slow hook")}
    assert "trim_dead_start" in kinds
    assert "speed_intro" not in kinds
    assert {"punch_in", "word_captions", "text_hook_overlay", "cold_open"} <= kinds


def test_candidates_for_a_strong_start_have_no_trim_and_no_overlay_without_a_line() -> None:
    kinds = {e.kind for e in candidates(_timeline(**STRONG), hook_line=None)}
    assert "trim_dead_start" not in kinds
    assert "text_hook_overlay" not in kinds
    assert "speed_intro" not in kinds  # 3 words a second is not slow


def test_cold_open_takes_the_most_salient_moment_after_the_opening() -> None:
    motion = [0.05] * 24
    motion[16:20] = [0.9] * 4  # 8.0 to 10.0 s is the busiest stretch
    tl = _timeline(dead=[False] * 24, words=[("a", 0.1)], motion=motion)
    cold = [e for e in candidates(tl, hook_line=None) if e.kind == "cold_open"]
    assert len(cold) == 1
    assert cold[0].start_s == pytest.approx(8.0)
    assert cold[0].length_s == pytest.approx(2.0)


def test_edits_are_applied_in_one_canonical_order() -> None:
    a = Edit(kind="word_captions")
    b = Edit(kind="trim_dead_start", length_s=2.0)
    assert canonical((a, b)) == (b, a)


def test_time_map_follows_trim_speed_and_cold_open() -> None:
    trim = Edit(kind="trim_dead_start", length_s=2.0)
    speed = Edit(kind="speed_intro", factor=1.25)
    cold = Edit(kind="cold_open", start_s=8.0, length_s=2.0)
    assert map_time((trim,), 1.0) is None
    assert map_time((trim,), 2.5) == pytest.approx(0.5)
    assert map_time((speed,), 2.0) == pytest.approx(1.6)
    assert map_time((speed,), 4.0) == pytest.approx(3.4)
    assert map_time((trim, speed, cold), 4.0) == pytest.approx(2.0 / 1.25 + 2.0)


def test_segments_put_the_teaser_first_and_speed_only_the_intro() -> None:
    edits = (
        Edit(kind="trim_dead_start", length_s=2.0),
        Edit(kind="speed_intro", factor=1.2),
        Edit(kind="cold_open", start_s=8.0, length_s=2.0),
    )
    assert segments(edits, duration_s=12.0) == [(8.0, 10.0, 1.0), (2.0, 5.0, 1.2), (5.0, 12.0, 1.0)]
    assert segments((), duration_s=12.0) == [(0.0, 12.0, 1.0)]


def test_filtergraph_has_no_audio_chain_for_a_silent_video() -> None:
    edits = (Edit(kind="trim_dead_start", length_s=1.0), Edit(kind="punch_in"))
    graph = filtergraph(
        edits, duration_s=10.0, has_audio=False, size=(360, 640), fps=30.0, ass_file=None
    )
    assert "atrim" not in graph
    assert "atempo" not in graph
    assert "zoompan" in graph
    assert graph.endswith("[vout]")
    with_audio = filtergraph(
        edits, duration_s=10.0, has_audio=True, size=(360, 640), fps=30.0, ass_file="hook.ass"
    )
    assert "atrim=start=1" in with_audio
    assert "[aout]" in with_audio
    assert "ass=hook.ass:fontsdir=fonts" in with_audio


def test_ass_text_cannot_carry_override_tags_or_line_breaks() -> None:
    wide = {"\\": chr(0xFF3C), "{": chr(0xFF5B), "}": chr(0xFF5D)}
    expected = "{\\pos(0,0)}hi there\\N".translate(str.maketrans(wide))
    assert ass_escape("{\\pos(0,0)}hi\nthere\\N") == expected


def test_ass_document_times_captions_through_the_edits_and_picks_devanagari_font() -> None:
    tl = _timeline(**SLOW)
    edits = (
        Edit(kind="trim_dead_start", length_s=2.0),
        Edit(kind="word_captions"),
        Edit(kind="text_hook_overlay", text="यह देखो, slow hook ठीक करो"),
    )
    doc = ass_document(edits, tl, size=(360, 640))
    assert "PlayResX: 360" in doc
    assert "PlayResY: 640" in doc
    assert "0:00:00.70" in doc  # "Here" at 2.7 s lands at 0.7 s after the 2 s trim
    hook_line = next(line for line in doc.splitlines() if "slow hook" in line)
    assert hook_line.startswith("Dialogue: 0,0:00:00.00,0:00:02.50,HookDeva")


def test_compared_length_leaves_room_for_every_edit() -> None:
    assert compare_length(9.0) == pytest.approx(9.0 - MAX_REMOVED_S)
    assert compare_length(60.0) == pytest.approx(15.0)
    assert compare_length(7.0) is None  # too short to compare at the same length past 5 s


# Prompted cold open (research idea, M9): the creator names the moment, word times find it.

STORY = [
    ("So", 0.2), ("today", 0.5), ("I", 0.9), ("tried", 1.1), ("the", 1.4), ("viral", 1.6),
    ("recipe", 2.0), ("and", 3.0), ("then", 3.4), ("the", 6.1), ("whole", 6.3), ("cake", 6.6),
    ("exploded", 6.9), ("in", 7.4), ("the", 7.5), ("oven.", 7.7),
]  # fmt: skip


def test_the_named_moment_is_found_by_its_words() -> None:
    from hooklab_core.surgeon.edits import COLD_LEAD_S, locate_phrase

    tl = _timeline(dead=[False] * 24, words=STORY)
    found = locate_phrase(tl, "the cake exploded")
    assert found is not None
    assert found.start_s == pytest.approx(6.1 - COLD_LEAD_S)
    assert found.matched == "the whole cake exploded"


def test_the_named_moment_tolerates_punctuation_case_and_small_asr_slips() -> None:
    from hooklab_core.surgeon.edits import locate_phrase

    tl = _timeline(dead=[False] * 24, words=STORY)
    found = locate_phrase(tl, "Cake EXPLODES in the oven!")
    assert found is not None
    assert found.start_s == pytest.approx(6.6 - 0.15)


def test_a_devanagari_transcript_matches_a_roman_hinglish_phrase() -> None:
    from hooklab_core.surgeon.edits import locate_phrase

    words = [
        ("आज", 0.2),
        ("मैंने", 0.6),
        ("बनाया", 1.0),
        ("और", 3.2),
        ("फिर", 6.0),
        ("केक", 6.4),
        ("फट", 6.8),
        ("गया", 7.1),
    ]
    tl = _timeline(dead=[False] * 24, words=words)
    found = locate_phrase(tl, "cake phat gaya")
    assert found is not None
    assert 6.0 <= found.start_s + 0.15 <= 6.5


def test_a_phrase_that_is_not_said_or_falls_in_the_opening_is_not_used() -> None:
    from hooklab_core.surgeon.edits import locate_phrase

    tl = _timeline(dead=[False] * 24, words=STORY)
    assert locate_phrase(tl, "the dog barked loudly") is None
    assert locate_phrase(tl, "tried the viral recipe") is None  # already in the first 3 s
    assert locate_phrase(tl, "   ") is None
    assert locate_phrase(_timeline(dead=[False] * 24, words=[]), "cake") is None


def test_a_named_moment_replaces_the_salient_one_in_the_candidates() -> None:
    motion = [0.05] * 24
    motion[16:20] = [0.9] * 4
    tl = _timeline(dead=[False] * 24, words=STORY, motion=motion)
    cold = [e for e in candidates(tl, hook_line=None, cold_open_at=5.95) if e.kind == "cold_open"]
    assert len(cold) == 1
    assert cold[0].start_s == pytest.approx(5.95)


def test_the_report_says_whether_the_named_moment_was_found() -> None:
    from hooklab_core.surgeon.run import cold_open_for

    tl = _timeline(dead=[False] * 24, words=STORY)
    found = cold_open_for(tl, "  the cake   exploded ")
    assert found is not None
    assert found.phrase == "the cake exploded"
    assert found.matched == "the whole cake exploded"
    assert found.start_s == pytest.approx(5.95)
    missing = cold_open_for(tl, "the dog barked")
    assert missing is not None
    assert missing.matched is None
    assert missing.start_s is None
    assert cold_open_for(tl, None) is None
    assert cold_open_for(tl, "   ") is None
