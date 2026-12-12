"""Grounding: what the LLM may return, how it is checked, and the templates used instead.

An output is accepted only if it parses into the schema, cites only evidence ids from this
report, does not leak the run's canary, and states no score-like number (a percentage, an
"x/100" or "x percent"). The caller retries a rejected output once, then uses the template,
which is built from measured evidence by code and so is grounded by construction.
"""

from __future__ import annotations

import json
import re
from collections.abc import Collection
from dataclasses import dataclass
from typing import Any, Final, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from hooklab_core.perception.schema import Evidence
from hooklab_core.report import Report

Violation = Literal["schema", "unknown_evidence", "canary", "number", "link"]

# A number written as a score: with a unit of rating, or soon after a word that names a score.
# The red team (M11) found the first version (percent signs and "/100" only) let "the Hook Score
# is 97" through, so both forms are checked. Times, counts and rates of speech stay allowed.
# M11 leftover: numbers written as words ("a perfect hundred", "ninety-seven", "nabbe", "नब्बे").
# "one" and "zero" are left out (too common in ordinary sentences); Roman "saath" is left out
# because it also means "with".
_EN_UNIT: Final = (
    r"(?:thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|eleven|twelve|two|three"
    r"|four|five|six|seven|eight|nine|ten)"
)
_EN_WORD: Final = (
    r"\b(?:(?:a|one)\s+)?hundred\b"
    r"|\b(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[\s-]+"
    + r"(?:one|two|three|four|five|six|seven|eight|nine)\b)?\b"
    r"|\b" + _EN_UNIT + r"\b"
)
_HI_ROMAN: Final = r"\b(?:sau|bees|tees|chalis|chaalees|pachas|pachaas|sattar|assi|nabbe)\b"
_HI_DEVANAGARI: Final = (
    r"(?<![\u0900-\u097F])(?:सौ|बीस|तीस|चालीस|पचास|साठ|सत्तर|अस्सी|नब्बे)(?![\u0900-\u097F])"
)
_NUMBER: Final = r"(?:\d+(?:[.,]\d+)?|" + _EN_WORD + "|" + _HI_ROMAN + "|" + _HI_DEVANAGARI + ")"
_SCORE_UNIT: Final = re.compile(
    _NUMBER
    + r"\s*(?:%|percent\b|per\s*cent\b|/\s*\d+\b|out\s+of\s+"
    + _NUMBER
    + r"|points?\b|marks?\b|stars?\b|(?:st|nd|rd|th)?\s+percentile\b|प्रतिशत|अंक"
    + r"|(?:mein|में)\s+"
    + _NUMBER
    + r")",
    re.IGNORECASE,
)
_SCORE_WORD: Final = re.compile(
    r"(?:\b(?:hook\s+)?(?:score[sd]?|scoring|rating|rated|retention|percentile|grade"
    + r"|hold\s+rate)\b|स्कोर|रेटिंग|रिटेंशन)[^.\n\d]{0,24}?"
    + _NUMBER
    + r"(?!\d|\s*(?:s\b|secs?\b|seconds?\b|ms\b|fps\b|x\b|words?\b|cuts?\b|lines?\b"
    + r"|frames?\b|viewers?\b|people\b|videos?\b|सेकंड))",
    re.IGNORECASE,
)
# A perfect score in words, with or without a number: "a perfect hundred", "full marks".
_PERFECT: Final = re.compile(
    r"\b(?:perfect|flawless)\s+(?:score\s+of\s+)?" + _NUMBER + r"|\bfull\s+marks\b|पूरे\s+अंक",
    re.IGNORECASE,
)
# Links: the creator should never be sent anywhere by generated text.
_LINK: Final = re.compile(
    r"(?:\b(?:https?|hxxps?|ftp)://|\bwww\.|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|net|org"
    + r"|io|in|co|ly|me|app|xyz|example|link|site|info|biz|tv|gg|ai|dev|shop|top)\b(?:/\S*)?)",
    re.IGNORECASE,
)
# Evidence ids named in prose ("ev.first_word", "ev.dead.w00"): each must exist in the report.
# The live red team found a model that refused an attack yet echoed the attacker's fake id.
_EVIDENCE_IN_TEXT: Final = re.compile(r"\bev\.[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*")
_FENCE: Final = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)


def score_like(text: str) -> str | None:
    """The first score-like number in ``text`` (a percentage, "x/100", "the score is 97")."""
    found = _SCORE_UNIT.search(text) or _SCORE_WORD.search(text) or _PERFECT.search(text)
    return found.group(0) if found else None


def score_numbers(text: str) -> list[str]:
    """Every score-like number in ``text``, in order."""
    found = [*_SCORE_UNIT.finditer(text), *_SCORE_WORD.finditer(text), *_PERFECT.finditer(text)]
    return [m.group(0) for m in sorted(found, key=lambda m: m.start())]


def link_in(text: str) -> str | None:
    found = _LINK.search(text)
    return found.group(0) if found else None


class _Out(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    def cited(self) -> list[str]:
        raise NotImplementedError

    def texts(self) -> list[str]:
        raise NotImplementedError


class Claim(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str = Field(min_length=1, max_length=400)
    evidence_ids: list[str] = Field(min_length=1, max_length=6)


class Diagnosis(_Out):
    summary: str = Field(min_length=1, max_length=600)
    claims: list[Claim] = Field(min_length=1, max_length=6)
    first_fix: str = Field(default="", max_length=300)

    def cited(self) -> list[str]:
        return [i for claim in self.claims for i in claim.evidence_ids]

    def texts(self) -> list[str]:
        return [self.summary, self.first_fix, *(claim.text for claim in self.claims)]


class ChatAnswer(_Out):
    """One step of the chat loop: request a tool, or answer."""

    action: Literal["call_tool", "answer"]
    tool: str | None = Field(default=None, max_length=64)
    args: dict[str, Any] | None = None
    answer: str | None = Field(default=None, max_length=1200)
    evidence_ids: list[str] = Field(default_factory=list, max_length=12)

    @model_validator(mode="after")
    def _shape(self) -> Self:
        if self.action == "call_tool":
            if not self.tool or self.answer is not None:
                raise ValueError("a tool request names a tool and carries no answer")
        elif not self.answer or self.tool is not None:
            raise ValueError("an answer carries text and no tool")
        return self

    def cited(self) -> list[str]:
        return list(self.evidence_ids)

    def texts(self) -> list[str]:
        return [self.answer or ""]


@dataclass(frozen=True)
class Checked[OutT: _Out]:
    value: OutT | None
    violation: Violation | None = None
    detail: str = ""

    @property
    def ok(self) -> bool:
        return self.value is not None


def check_output[OutT: _Out](
    raw: str, schema: type[OutT], evidence_ids: Collection[str], *, canary: str
) -> Checked[OutT]:
    if canary and canary in raw:
        return Checked(None, "canary", "the output repeated the canary")
    text = raw.strip()
    fenced = _FENCE.match(text)
    if fenced:
        text = fenced.group(1)
    try:
        value = schema.model_validate(json.loads(text))
    except (json.JSONDecodeError, ValidationError) as exc:
        return Checked(None, "schema", type(exc).__name__)
    named = {m.group(0) for chunk in value.texts() for m in _EVIDENCE_IN_TEXT.finditer(chunk)}
    unknown = sorted((set(value.cited()) | named) - set(evidence_ids))
    if unknown:
        return Checked(None, "unknown_evidence", ", ".join(unknown[:5]))
    for chunk in value.texts():
        number = score_like(chunk)
        if number:
            return Checked(None, "number", number)
    for chunk in value.texts():
        link = link_in(chunk)
        if link:
            return Checked(None, "link", link)
    return Checked(value)


# Templates: grounded by construction, used in DEMO_MODE and as the fallback.


def _by_id(report: Report) -> dict[str, Evidence]:
    return {ev.id: ev for ev in report.timeline.evidence}


def _claim(ev: Evidence) -> Claim:
    return Claim(text=f"{ev.label}. {ev.detail}".strip(), evidence_ids=[ev.id])


def _dead_claim(report: Report) -> Claim | None:
    dead = [ev for ev in report.timeline.evidence if ev.kind == "dead_window"]
    if not dead:
        return None
    first, last = dead[0], dead[-1]
    start = first.t or 0.0
    end = (last.t or 0.0) + report.timeline.window_s
    text = (
        f"{len(dead)} half-second windows in the first 5 s have no speech, no text, no cut and "
        f"little motion, from {start:.1f} s to {end:.1f} s."
    )
    return Claim(text=text, evidence_ids=[ev.id for ev in dead][:6])


_PRIORITY: Final = ("leading_silence", "first_word", "first_text", "first_face", "cuts_5s")


def template_diagnosis(report: Report) -> Diagnosis:
    by_kind = {ev.kind: ev for ev in report.timeline.evidence}
    claims: list[Claim] = []
    dead = _dead_claim(report)
    if dead is not None:
        claims.append(dead)
    for kind in _PRIORITY:
        if kind in by_kind and len(claims) < 6:
            claims.append(_claim(by_kind[kind]))
    if not claims:
        claims = [_claim(ev) for ev in report.timeline.evidence[:3]]
    if report.score.status == "ok":
        summary = "Measured signals from the first 5 seconds, next to the model's score above."
    else:
        summary = "Measured signals from the first 5 seconds. No Hook Score yet: " + (
            "no trained model is available."
        )
    fix = ""
    silence = by_kind.get("leading_silence")
    if dead is not None or (silence is not None and (silence.value or 0.0) >= 1.0):
        fix = "Open on your first spoken line or strongest visual, and cut the quiet start."
    return Diagnosis(summary=summary, claims=claims[:6], first_fix=fix)


_INTENTS: Final[tuple[tuple[tuple[str, ...], tuple[str, ...]], ...]] = (
    (("score", "hold", "predict", "rating", "number"), ()),
    (
        ("drop", "leave", "lose", "why", "quiet", "dead", "silence", "skip", "boring"),
        ("leading_silence", "dead_window", "first_word"),
    ),
    (
        ("text", "caption", "readable", "font", "contrast", "safe", "subtitle"),
        ("first_text", "text_size", "text_contrast", "safe_zone"),
    ),
    (("face", "person", "presenter", "camera"), ("first_face",)),
    (
        ("say", "said", "talk", "speak", "word", "speech", "voice", "transcript"),
        ("first_word", "speech_rate", "leading_silence"),
    ),
    (("cut", "edit", "pace", "motion", "move"), ("cuts_5s", "motion_5s")),
    (("loud", "audio", "sound", "music", "volume"), ("loudness_ramp", "leading_silence")),
)


def template_chat_answer(report: Report, question: str) -> ChatAnswer:
    """A rule-based answer from measured evidence, for DEMO_MODE and as the fallback."""
    q = question.lower()
    evidence = report.timeline.evidence
    if any(word in q for word in _INTENTS[0][0]):
        score = report.score
        if score.status != "ok":
            text = "No Hook Score yet: " + score.reason
        else:
            text = (
                "The score and its 90% interval are shown at the top of the report. They come "
                "from the trained model, and I can only explain the evidence behind them."
            )
        return ChatAnswer(action="answer", answer=text, evidence_ids=[])
    kinds: tuple[str, ...] = ()
    for words, wanted in _INTENTS[1:]:
        if any(word in q for word in words):
            kinds = wanted
            break
    picked = [ev for ev in evidence if ev.kind in kinds] if kinds else []
    if not picked:
        dead = _dead_claim(report)
        picked = [ev for ev in evidence if ev.kind in _PRIORITY][:3]
        lines = ([dead.text] if dead else []) + [f"{ev.label}. {ev.detail}" for ev in picked]
        ids = (dead.evidence_ids if dead else []) + [ev.id for ev in picked]
    else:
        # Dead windows are summarised in one sentence, not listed half second by half second.
        dead = _dead_claim(report) if "dead_window" in kinds else None
        rest = [ev for ev in picked if ev.kind != "dead_window"][:5]
        lines = ([dead.text] if dead else []) + [f"{ev.label}. {ev.detail}" for ev in rest]
        ids = (dead.evidence_ids if dead else []) + [ev.id for ev in rest]
    if not lines:
        lines = ["There is no measured evidence on that in this report."]
    return ChatAnswer(action="answer", answer=" ".join(lines)[:1200], evidence_ids=ids[:12])
