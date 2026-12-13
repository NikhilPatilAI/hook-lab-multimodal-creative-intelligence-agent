"""The six Hook Surgeon edits: when each applies (from measured perception, never a guess), where it
acts, how word times move through the edits, and the FFmpeg graph and caption file they become.

Every edit is rendered from the original video in one FFmpeg pass: the cold-open teaser is cut from
original times, the body is trimmed and its intro sped up, the parts are joined, then the punch-in
and the burned text run on the joined stream. Captions and the hook line are an ASS file drawn by
libass (HarfBuzz shaping, so Devanagari renders correctly) with the bundled Noto fonts.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from hooklab_core.perception.romanize import has_devanagari, romanize
from hooklab_core.perception.schema import Timeline, Word

EditKind = Literal[
    "trim_dead_start",
    "speed_intro",
    "cold_open",
    "punch_in",
    "word_captions",
    "text_hook_overlay",
]
ORDER: Final[tuple[EditKind, ...]] = (
    "trim_dead_start",
    "speed_intro",
    "cold_open",
    "punch_in",
    "word_captions",
    "text_hook_overlay",
)
LABELS: Final[dict[EditKind, str]] = {
    "trim_dead_start": "Trim the dead start",
    "speed_intro": "Speed up the intro",
    "cold_open": "Cold open",
    "punch_in": "Punch-in zoom",
    "word_captions": "Word captions",
    "text_hook_overlay": "Hook line on screen",
}

MAX_TRIM_S: Final = 2.0
MIN_TRIM_S: Final = 0.5
TRIM_GUARD_S: Final = 0.1  # never cut closer than this to the first spoken word
INTRO_S: Final = 3.0
SPEED_FACTOR: Final = 1.2
SLOW_SPEECH_WPS: Final = 2.5
MIN_SPEECH_SPAN_S: Final = 1.0
COLD_LENGTH_S: Final = 2.0
COLD_EARLIEST_S: Final = 3.0
COLD_MIN_DURATION_S: Final = 6.0
COLD_LEAD_S: Final = 0.15  # a named moment starts just before its first word
COLD_PHRASE_MAX_CHARS: Final = 120
COLD_MIN_MATCHED: Final = 0.6  # share of the named words that must be heard in order
PUNCH_ZOOM: Final = 1.15
PUNCH_S: Final = 1.5
HOOK_LINE_S: Final = 2.5
HOOK_LINE_MAX_CHARS: Final = 80
CAPTION_WORDS: Final = 3
MIN_CAPTION_WORDS: Final = 3
# Variants and the original are compared at the same length, so a shorter video cannot win just
# by being shorter (Tier 0 reads the duration): everything is cut to compare_length(duration).
MAX_REMOVED_S: Final = MAX_TRIM_S + INTRO_S - INTRO_S / SPEED_FACTOR
COMPARE_CAP_S: Final = 15.0
MIN_COMPARE_S: Final = 5.0


class Edit(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: EditKind
    start_s: float = Field(default=0.0, ge=0.0)
    length_s: float = Field(default=0.0, ge=0.0)
    factor: float = Field(default=1.0, ge=1.0, le=1.25)
    text: str = Field(default="", max_length=HOOK_LINE_MAX_CHARS)

    def describe(self) -> str:
        match self.kind:
            case "trim_dead_start":
                return f"Cut the first {self.length_s:.1f} s, where nothing happens"
            case "speed_intro":
                return f"Play the first {INTRO_S:.0f} s at {self.factor:.2f}x"
            case "cold_open":
                end = self.start_s + self.length_s
                return f"Open with the moment at {self.start_s:.1f} to {end:.1f} s"
            case "punch_in":
                return f"Zoom in to {PUNCH_ZOOM:.2f}x over the first {PUNCH_S:.1f} s"
            case "word_captions":
                return "Burn in word-by-word captions from the speech"
            case "text_hook_overlay":
                return f'Show "{self.text}" for the first {HOOK_LINE_S:.1f} s'


def canonical(edits: Sequence[Edit]) -> tuple[Edit, ...]:
    """Edits in the one order they are applied in (so a pair is rendered the same either way)."""
    return tuple(sorted(edits, key=lambda e: ORDER.index(e.kind)))


def _first_word_s(timeline: Timeline) -> float | None:
    if timeline.transcript is None or not timeline.transcript.words:
        return None
    return min(w.start for w in timeline.transcript.words)


def dead_start_s(timeline: Timeline) -> float:
    """Seconds of leading dead footage, capped at 2 s and never into the first spoken word."""
    end = 0.0
    for window in sorted(timeline.windows, key=lambda w: w.start):
        if window.dead is not True:
            break
        end = window.end
    cut = min(end, MAX_TRIM_S)
    first = _first_word_s(timeline)
    if first is not None:
        cut = min(cut, max(0.0, first - TRIM_GUARD_S))
    return round(cut, 3)


def speech_rate(timeline: Timeline) -> float | None:
    """Words a second in the first 3 s, from the first word on; ``None`` with under a second of
    speech there (too little to call it slow)."""
    if timeline.transcript is None:
        return None
    words = [w for w in timeline.transcript.words if w.start < INTRO_S]
    if not words:
        return None
    span = INTRO_S - min(w.start for w in words)
    if span < MIN_SPEECH_SPAN_S:
        return None
    return len(words) / span


def _salience(timeline: Timeline) -> list[tuple[float, float]]:
    """(start, salience) per window: motion plus speech, a face, text and a cut; dead is zero."""
    out: list[tuple[float, float]] = []
    for w in sorted(timeline.windows, key=lambda x: x.start):
        if w.dead is True:
            out.append((w.start, 0.0))
            continue
        value = w.motion + 0.5 * sum(
            1.0 for flag in (w.has_speech, w.has_face, w.has_text) if flag is True
        )
        value += 0.5 if w.cut_count > 0 else 0.0
        out.append((w.start, value))
    return out


def salient_moment(timeline: Timeline) -> float | None:
    """Start of the most salient 2 s stretch after the opening, or ``None``."""
    duration = timeline.video.duration_s
    if duration < COLD_MIN_DURATION_S:
        return None
    scores = _salience(timeline)
    span = max(1, round(COLD_LENGTH_S / timeline.window_s))
    best: tuple[float, float] | None = None
    for i in range(len(scores) - span + 1):
        start = scores[i][0]
        if start < COLD_EARLIEST_S or start + COLD_LENGTH_S > duration:
            continue
        total = sum(v for _, v in scores[i : i + span])
        if total > 0 and (best is None or total > best[1]):
            best = (start, total)
    return None if best is None else best[0]


# Prompted cold open (research idea, M9): the creator names the moment ("when the cake
# explodes") and its word timestamps find it. Only matching, never an LLM: the words are the
# creator's own and the times are the transcript's.

_TOKEN = re.compile(r"[^\W_]+(?:'[^\W_]+)?")
_VOWELS = re.compile(r"[aeiouy]")
_SOUNDS: Final = (
    ("ph", "f"), ("kh", "k"), ("gh", "g"), ("bh", "b"), ("dh", "d"), ("th", "t"),
    ("sh", "s"), ("ch", "c"), ("ck", "k"), ("q", "k"), ("w", "v"), ("z", "j"),
)  # fmt: skip


_Cell = tuple[int, int, int, int]
"""One alignment cell: score, first and last heard index, named words matched."""


@dataclass(frozen=True, slots=True)
class Located:
    start_s: float
    end_s: float
    matched: str


def _tokens(text: str) -> list[str]:
    text = romanize(text) if has_devanagari(text) else text
    return [t.lower() for t in _TOKEN.findall(text)]


def _skeleton(token: str) -> str:
    """Consonants only, with Roman Hinglish spellings folded (ph is f, c is k), so a Devanagari
    word read back in Roman letters ("kek") still meets the English spelling ("cake")."""
    t = token
    for a, b in _SOUNDS:
        t = t.replace(a, b)
    t = t.replace("c", "k").replace("h", "")
    return _VOWELS.sub("", t)


def _same_word(a: str, b: str) -> bool:
    if a == b:
        return True
    skeleton = _skeleton(a)
    if len(skeleton) >= 2 and skeleton == _skeleton(b):
        return True
    return min(len(a), len(b)) >= 4 and SequenceMatcher(None, a, b).ratio() >= 0.75


def locate_phrase(timeline: Timeline, phrase: str) -> Located | None:
    """Where the creator's named moment is spoken, from word timestamps, or ``None``.

    A local alignment of the phrase against the transcript: a word heard in order scores 2, a
    missing or extra word costs 1, so a moment survives an ASR slip or a filler word. The best
    alignment must hear at least 60% of the named words, start after the opening 3 s and leave
    room for the 2 s teaser."""
    named = _tokens(phrase[:COLD_PHRASE_MAX_CHARS])
    if not named or timeline.transcript is None:
        return None
    heard: list[tuple[str, Word]] = []
    for word in sorted(timeline.transcript.words, key=lambda w: w.start):
        heard.extend((tok, word) for tok in _tokens(word.text))
    if not heard:
        return None
    empty: _Cell = (0, -1, -1, 0)
    prev: list[_Cell] = [empty] * (len(named) + 1)
    best: _Cell = empty
    for i, (tok, _) in enumerate(heard):
        row: list[_Cell] = [empty]
        for j, want in enumerate(named, start=1):
            options: list[_Cell] = [empty]
            diag = prev[j - 1]
            if _same_word(tok, want):
                begin = diag[1] if diag[0] > 0 else i
                options.append((diag[0] + 2, begin, i, (diag[3] if diag[0] > 0 else 0) + 1))
            elif diag[0] > 0:
                options.append((diag[0] - 1, diag[1], diag[2], diag[3]))
            for gap in (prev[j], row[j - 1]):  # an extra heard word, or a named word missed
                if gap[0] > 0:
                    options.append((gap[0] - 1, gap[1], gap[2], gap[3]))
            cell = max(options, key=lambda c: (c[0], c[3]))
            row.append(cell)
            if (cell[0], cell[3]) > (best[0], best[3]):
                best = cell
        prev = row
    if best[0] <= 0 or best[3] < max(1, round(COLD_MIN_MATCHED * len(named) + 1e-9)):
        return None
    first, last = heard[best[1]][1], heard[best[2]][1]
    duration = timeline.video.duration_s
    if first.start < COLD_EARLIEST_S or duration < COLD_MIN_DURATION_S:
        return None
    start = max(0.0, first.start - COLD_LEAD_S)
    if start + COLD_LENGTH_S > duration:
        return None
    words: list[str] = []
    for _, word in heard[best[1] : best[2] + 1]:
        text = word.text.strip(".,!?;:\"'()[]")
        if text and (not words or words[-1] != text):
            words.append(text)
    return Located(start_s=round(start, 3), end_s=last.end, matched=" ".join(words))


def _text_on_screen_before(timeline: Timeline, t: float) -> bool:
    return any(line.t < t and line.text.strip() for line in timeline.ocr)


def candidates(
    timeline: Timeline, *, hook_line: str | None, cold_open_at: float | None = None
) -> list[Edit]:
    """The edits that apply to this video, with their parameters, from measured perception.
    ``cold_open_at`` is a moment the creator named (``locate_phrase``); it replaces the most
    salient moment as the cold open."""
    out: list[Edit] = []
    cut = dead_start_s(timeline)
    if cut >= MIN_TRIM_S:
        out.append(Edit(kind="trim_dead_start", length_s=cut))
    rate = speech_rate(timeline)
    if rate is not None and rate < SLOW_SPEECH_WPS:
        out.append(Edit(kind="speed_intro", factor=SPEED_FACTOR))
    moment = cold_open_at if cold_open_at is not None else salient_moment(timeline)
    if moment is not None:
        out.append(Edit(kind="cold_open", start_s=moment, length_s=COLD_LENGTH_S))
    out.append(Edit(kind="punch_in"))
    words = timeline.transcript.words if timeline.transcript is not None else []
    if len(words) >= MIN_CAPTION_WORDS and not _text_on_screen_before(
        timeline, timeline.hook_horizon_s
    ):
        out.append(Edit(kind="word_captions"))
    line = " ".join((hook_line or "").split())[:HOOK_LINE_MAX_CHARS]
    if line and not _text_on_screen_before(timeline, 1.0):
        out.append(Edit(kind="text_hook_overlay", text=line))
    return out


def _find(edits: Sequence[Edit], kind: EditKind) -> Edit | None:
    return next((e for e in edits if e.kind == kind), None)


def map_time(edits: Sequence[Edit], t: float) -> float | None:
    """Where original time ``t`` lands in the edited video (``None`` if it was cut)."""
    trim = _find(edits, "trim_dead_start")
    if trim is not None:
        if t < trim.length_s:
            return None
        t -= trim.length_s
    speed = _find(edits, "speed_intro")
    if speed is not None:
        t = t / speed.factor if t < INTRO_S else t - INTRO_S + INTRO_S / speed.factor
    cold = _find(edits, "cold_open")
    if cold is not None:
        t += cold.length_s
    return t


def segments(edits: Sequence[Edit], *, duration_s: float) -> list[tuple[float, float, float]]:
    """(start, end, speed) pieces of the original, in output order."""
    out: list[tuple[float, float, float]] = []
    cold = _find(edits, "cold_open")
    if cold is not None:
        out.append((cold.start_s, min(cold.start_s + cold.length_s, duration_s), 1.0))
    trim = _find(edits, "trim_dead_start")
    start = trim.length_s if trim is not None else 0.0
    speed = _find(edits, "speed_intro")
    if speed is not None:
        split = min(start + INTRO_S, duration_s)
        out.append((start, split, speed.factor))
        if split < duration_s:
            out.append((split, duration_s, 1.0))
    else:
        out.append((start, duration_s, 1.0))
    return out


def _n(x: float) -> str:
    return f"{x:.6g}"


def filtergraph(
    edits: Sequence[Edit],
    *,
    duration_s: float,
    has_audio: bool,
    size: tuple[int, int],
    fps: float,
    ass_file: str | None,
    scale_to: tuple[int, int] | None = None,
) -> str:
    """The ``-filter_complex`` graph; outputs ``[vout]`` (and ``[aout]`` with audio).
    ``scale_to`` resizes the input first (for 360p proxies), at a constant frame rate."""
    segs = segments(edits, duration_s=duration_s)
    n = len(segs)
    pre = ""
    if scale_to is not None:
        pre = f"scale={scale_to[0]}:{scale_to[1]},setsar=1,fps={_n(fps)},"
    parts = [f"[0:v]{pre}split=" + str(n) + "".join(f"[sv{i}]" for i in range(n))]
    if has_audio:
        parts.append("[0:a]asplit=" + str(n) + "".join(f"[sa{i}]" for i in range(n)))
    for i, (a, b, f) in enumerate(segs):
        parts.append(f"[sv{i}]trim=start={_n(a)}:end={_n(b)},setpts=(PTS-STARTPTS)/{_n(f)}[v{i}]")
        if has_audio:
            tempo = f",atempo={_n(f)}" if f != 1.0 else ""
            parts.append(
                f"[sa{i}]atrim=start={_n(a)}:end={_n(b)},asetpts=PTS-STARTPTS{tempo}[a{i}]"
            )
    if has_audio:
        joined = "".join(f"[v{i}][a{i}]" for i in range(n))
        parts.append(f"{joined}concat=n={n}:v=1:a=1[vc][aout]")
    else:
        parts.append("".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[vc]")
    post: list[str] = []
    if _find(edits, "punch_in") is not None:
        w, h = size
        z = f"'if(lt(it,{_n(PUNCH_S)}),1+{_n(PUNCH_ZOOM - 1)}*it/{_n(PUNCH_S)},1)'"
        post.append(
            f"zoompan=z={z}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={w}x{h}:fps={_n(fps)}"
        )
    if ass_file is not None:
        post.append(f"ass={ass_file}:fontsdir=fonts")
    post.append("format=yuv420p")
    parts.append("[vc]" + ",".join(post) + "[vout]")
    return ";".join(parts)


# Full-width look-alikes for the characters ASS reads as override tags.
_ASS_SAFE: Final = str.maketrans({"\\": chr(0xFF3C), "{": chr(0xFF5B), "}": chr(0xFF5D)})


def ass_escape(text: str) -> str:
    """Untrusted text (speech, an LLM line) drawn as text only: braces and backslashes would be
    ASS override tags, so they become full-width look-alikes; line breaks become spaces."""
    return " ".join(text.split()).translate(_ASS_SAFE)


def _ts(t: float) -> str:
    t = max(0.0, t)
    h, rest = divmod(t, 3600)
    m, s = divmod(rest, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _deva(text: str) -> bool:
    return any("ऀ" <= ch <= "ॿ" for ch in text)


def ass_document(edits: Sequence[Edit], timeline: Timeline, *, size: tuple[int, int]) -> str:
    """The caption file for the text edits, timed through the time-changing edits."""
    w, h = size
    hook_size, cap_size = round(h * 0.045), round(h * 0.04)
    outline = max(2, round(h * 0.004))
    margin_x = round(w * 0.08)
    top, bottom = round(h * 0.16), round(h * 0.30)  # inside the 9:16 safe zone

    def style(name: str, font: str, size_px: int, align: int, margin_v: int) -> str:
        return (
            f"Style: {name},{font},{size_px},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,"
            f"-1,0,0,0,100,100,0,0,1,{outline},0,{align},{margin_x},{margin_x},{margin_v},1"
        )

    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {w}",
        f"PlayResY: {h}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        style("Hook", "Noto Sans", hook_size, 8, top),
        style("HookDeva", "Noto Sans Devanagari", hook_size, 8, top),
        style("Caption", "Noto Sans", cap_size, 2, bottom),
        style("CaptionDeva", "Noto Sans Devanagari", cap_size, 2, bottom),
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    def event(start: float, end: float, base: str, text: str) -> str:
        name = base + ("Deva" if _deva(text) else "")
        return f"Dialogue: 0,{_ts(start)},{_ts(end)},{name},,0,0,0,,{ass_escape(text)}"

    if _find(edits, "word_captions") is not None and timeline.transcript is not None:
        mapped: list[tuple[float, float, str]] = []
        for word in sorted(timeline.transcript.words, key=lambda x: x.start):
            start, end = map_time(edits, word.start), map_time(edits, word.end)
            if start is not None and end is not None and word.text.strip():
                mapped.append((start, max(end, start + 0.1), word.text.strip()))
        for i in range(0, len(mapped), CAPTION_WORDS):
            chunk = mapped[i : i + CAPTION_WORDS]
            end = max(chunk[-1][1], chunk[0][0] + 0.3)
            lines.append(event(chunk[0][0], end, "Caption", " ".join(c[2] for c in chunk)))
    hook = _find(edits, "text_hook_overlay")
    if hook is not None and hook.text.strip():
        lines.append(event(0.0, HOOK_LINE_S, "Hook", hook.text))
    return "\n".join(lines) + "\n"


def default_hook_line(timeline: Timeline, max_words: int = 8) -> str | None:
    """The creator's own opening words (up to the first sentence end or ``max_words``), used as
    the on-screen hook line when no rewriter is configured."""
    if timeline.transcript is None:
        return None
    out: list[str] = []
    for word in sorted(timeline.transcript.words, key=lambda w: w.start):
        text = word.text.strip()
        if not text:
            continue
        out.append(text)
        if len(out) >= max_words or text[-1] in ".!?\u0964":
            break
    line = " ".join(out).rstrip(".,;:")
    return line or None


def compare_length(duration_s: float) -> float | None:
    """The length every variant and the original are cut to before scoring, or ``None`` when the
    video is too short to compare at one length past the 5 s hook."""
    length = min(COMPARE_CAP_S, duration_s - MAX_REMOVED_S)
    return round(length, 3) if length >= MIN_COMPARE_S else None
