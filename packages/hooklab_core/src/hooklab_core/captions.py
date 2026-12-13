"""Caption review (research idea, M9): before Hook Surgeon burns in captions, the creator sees the
words speech recognition was unsure of and fixes them, and a per-workspace dictionary fixes
recurring words (names, brands, Roman Hinglish spellings) by itself.

Only the words' text changes; their timestamps stay the transcript's. A dictionary entry matches
one heard word, ignoring case and the punctuation around it, in Latin or Devanagari script.
Nothing here is written by an LLM: the words are the transcript's or the creator's own.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from hooklab_core.perception.schema import Timeline

LOW_CONFIDENCE: Final = 0.6
"""A word whose recognition probability is below this is shown for review."""
MAX_TERMS: Final = 200
MAX_WORD_CHARS: Final = 40

# Punctuation around a word: neither a word character nor a Devanagari letter or sign (Python's
# \W counts vowel signs and the virama as punctuation), but the danda and double danda are.
_PUNCT = r"[^\w\u0900-\u0963\u0966-\u097f]"
_EDGES = re.compile(rf"^({_PUNCT}*)(.*?)({_PUNCT}*)$", re.DOTALL)


@dataclass(frozen=True, slots=True)
class Term:
    heard: str
    write: str


@dataclass(frozen=True, slots=True)
class CaptionWord:
    index: int
    start: float
    end: float
    heard: str
    text: str
    probability: float | None
    low_confidence: bool
    from_dictionary: bool


def _clean(text: str) -> str:
    return " ".join(text.split())[:MAX_WORD_CHARS]


def normalize_terms(terms: Sequence[Term]) -> list[Term]:
    """Whitespace collapsed, ``heard`` case-folded, empty and repeated entries dropped, capped."""
    out: dict[str, Term] = {}
    for term in terms:
        heard, write = _clean(term.heard).casefold(), _clean(term.write)
        if heard and write and heard not in out:
            out[heard] = Term(heard=heard, write=write)
        if len(out) == MAX_TERMS:
            break
    return list(out.values())


def _apply(word: str, lookup: Mapping[str, str]) -> str | None:
    match = _EDGES.match(word)
    if match is None:  # pragma: no cover (the pattern matches every string)
        return None
    lead, core, trail = match.groups()
    write = lookup.get(core.casefold())
    return None if write is None else f"{lead}{write}{trail}"


def review(timeline: Timeline, terms: Sequence[Term]) -> list[CaptionWord]:
    """Every transcript word with its dictionary spelling and whether it needs a look."""
    if timeline.transcript is None:
        return []
    lookup = {t.heard.casefold(): t.write for t in terms}
    out: list[CaptionWord] = []
    for i, word in enumerate(timeline.transcript.words):
        fixed = _apply(word.text.strip(), lookup)
        unsure = word.probability is not None and word.probability < LOW_CONFIDENCE
        out.append(
            CaptionWord(
                index=i,
                start=word.start,
                end=word.end,
                heard=word.text.strip(),
                text=fixed if fixed is not None else word.text.strip(),
                probability=word.probability,
                low_confidence=unsure and fixed is None,
                from_dictionary=fixed is not None,
            )
        )
    return out


def corrected(timeline: Timeline, terms: Sequence[Term], fixes: Mapping[int, str]) -> Timeline:
    """A copy of ``timeline`` whose words carry the dictionary spellings and then the creator's
    own fixes (by word index; an empty or unknown one is ignored). Timestamps are unchanged."""
    if timeline.transcript is None:
        return timeline
    words = review(timeline, terms)
    texts = [w.text for w in words]
    for index, text in fixes.items():
        clean = _clean(text)
        if 0 <= index < len(texts) and clean:
            texts[index] = clean
    new_words = [
        w.model_copy(update={"text": text})
        for w, text in zip(timeline.transcript.words, texts, strict=True)
    ]
    transcript = timeline.transcript.model_copy(
        update={"words": new_words, "text": " ".join(texts)}
    )
    return timeline.model_copy(update={"transcript": transcript})
