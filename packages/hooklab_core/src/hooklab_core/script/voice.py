"""Creator Voice: a style profile and a few-shot index built from a creator's own text.

Uploads are past scripts and caption files (.txt, .md, .srt, .vtt). They are untrusted: every
line stays data. Here it is only counted and searched; the rewrite prompt quotes lines inside
datamarked data blocks, never as instructions. The profile is computed by code, so it is the
same every time for the same uploads.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence
from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from hooklab_core.agent.grounding import link_in
from hooklab_core.perception.romanize import has_devanagari
from hooklab_core.retrieval.embed import TextEmbedder
from hooklab_core.script.features import features, hindi_share, words


def _wordset(text: str) -> frozenset[str]:
    return frozenset(text.split())


MAX_DOCS: Final = 20
MAX_DOC_CHARS: Final = 100_000
MAX_LINES: Final = 2_000
MAX_INDEX_LINES: Final = 500
MAX_PHRASES: Final = 8
MAX_VOCABULARY: Final = 20
ALLOWED_SUFFIXES: Final = (".txt", ".md", ".srt", ".vtt")

_TIMESTAMP: Final = re.compile(r"-->")
_TAG: Final = re.compile(r"<[^>]*>|\{[^}]*\}")
_SENTENCE: Final = re.compile(r"[^.!?।]+[.!?।]*")
_NORM: Final = re.compile(r"[^\w\sऀ-ॿ']")
_STOP: Final = _wordset(
    "a an the and or but if so to of in on at by for with from as is are was were be been am i "
    "me my we our you your he she it they them this that these those there here what when how "
    "do does did not no yes just very can will would should could have has had it's i'm "
    "hai hain ho hoon hu tha thi ka ki ke ko se mein me par pe aur ya bhi toh to ye yeh wo woh "
    "is us ek hi na nahi kya ab abhi jo jab tab ne kar karo raha rahi rahe "
)


class VoiceDoc(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str = Field(min_length=1, max_length=200)
    text: str


class VoiceProfile(BaseModel):
    model_config = ConfigDict(frozen=True)

    lines: list[str]
    line_count: int
    word_count: int
    mean_words_per_line: float
    hindi_share: float
    devanagari_share: float
    question_rate: float
    exclaim_rate: float
    addresses_viewer_rate: float
    warning_rate: float
    greeting_rate: float
    signature_phrases: list[str]
    vocabulary: list[str]


class StyleDistance(BaseModel):
    model_config = ConfigDict(frozen=True)

    hindi_share_gap: float
    words_gap: float
    signature_hit: bool


def _clean(line: str) -> str:
    return " ".join(_TAG.sub(" ", line).split())


def _caption_text(text: str) -> list[str]:
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.isdigit() or _TIMESTAMP.search(line):
            continue
        if line.upper().startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            continue
        out.append(line)
    return out


def doc_lines(doc: VoiceDoc) -> list[str]:
    """The sentences of one upload, captions stripped of numbers, timestamps and tags."""
    raw = (
        _caption_text(doc.text)
        if doc.name.lower().endswith((".srt", ".vtt"))
        else doc.text.splitlines()
    )
    out = []
    for line in raw:
        clean = _clean(line)
        for match in _SENTENCE.finditer(clean):
            sentence = match.group(0).strip()
            if words(sentence):
                out.append(sentence)
    return out


_UNSAFE_PHRASE: Final = re.compile(
    r"\d|\b(?:score[sd]?|rating|rated|retention|percentile|percent|hold rate|views?)\b"
    r"|स्कोर|रेटिंग|प्रतिशत",
    re.IGNORECASE,
)


def _norm_tokens(line: str) -> list[str]:
    return _NORM.sub(" ", line).casefold().split()


def _phrases(lines: Sequence[str]) -> list[str]:
    seen: Counter[str] = Counter()
    for line in lines:
        tokens = _norm_tokens(line)
        grams = {
            " ".join(tokens[i : i + n])
            for n in range(2, 5)
            for i in range(len(tokens) - n + 1)
            if not all(t in _STOP for t in tokens[i : i + n])
        }
        seen.update(grams)
    # A phrase can open a template rewrite, so one that carries a number, a score word or a link
    # is never kept: the documents are untrusted, and Hook Lab never shows a score it did not make.
    repeated = {
        g: c
        for g, c in seen.items()
        if c >= 2 and not _UNSAFE_PHRASE.search(g) and link_in(g) is None
    }
    # Keep the longest form: "seedhi baat" goes when "seedhi baat no bakwaas" is as common.
    kept = [
        g
        for g, c in repeated.items()
        if not any(g != h and f" {g} " in f" {h} " and repeated[h] >= c for h in repeated)
    ]
    kept.sort(key=lambda g: (-repeated[g], -len(g.split()), g))
    return kept[:MAX_PHRASES]


def _rate(lines: Sequence[str], name: str) -> float:
    return sum(1 for line in lines if features(line)[name]) / len(lines)


def build_profile(docs: Sequence[VoiceDoc]) -> VoiceProfile:
    if len(docs) > MAX_DOCS:
        raise ValueError(f"at most {MAX_DOCS} documents per voice")
    lines: list[str] = []
    for doc in docs:
        if len(doc.text) > MAX_DOC_CHARS:
            raise ValueError(f"{doc.name} is too long (at most {MAX_DOC_CHARS:,} characters)")
        lines.extend(doc_lines(doc))
    lines = list(dict.fromkeys(lines))[:MAX_LINES]
    if not lines:
        raise ValueError("the documents have no lines of text")
    tokens = [t for line in lines for t in words(line)]
    counts = Counter(t.casefold() for t in tokens)
    vocabulary = [
        w
        for w, c in counts.most_common()
        if c >= 2 and len(w) > 1 and w not in _STOP and not w.isdigit()
    ][:MAX_VOCABULARY]
    joined = " ".join(lines)
    return VoiceProfile(
        lines=lines,
        line_count=len(lines),
        word_count=len(tokens),
        mean_words_per_line=round(len(tokens) / len(lines), 2),
        hindi_share=round(hindi_share(joined), 3),
        devanagari_share=round(sum(1 for t in tokens if has_devanagari(t)) / len(tokens), 3),
        question_rate=round(sum(1 for line in lines if "?" in line) / len(lines), 3),
        exclaim_rate=round(sum(1 for line in lines if "!" in line) / len(lines), 3),
        addresses_viewer_rate=round(_rate(lines, "addresses_viewer"), 3),
        warning_rate=round(_rate(lines, "warning"), 3),
        greeting_rate=round(_rate(lines, "greeting_start"), 3),
        signature_phrases=_phrases(lines),
        vocabulary=vocabulary,
    )


def index_lines(profile: VoiceProfile) -> list[str]:
    """The lines worth retrieving as examples: speakable, 4 to 40 words."""
    return [line for line in profile.lines if 4 <= len(words(line)) <= 40][:MAX_INDEX_LINES]


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def nearest_lines(
    query: str,
    lines: Sequence[str],
    vectors: Sequence[Sequence[float]] | None,
    embedder: TextEmbedder | None,
    *,
    k: int,
) -> list[str]:
    """The creator's lines closest to ``query``: by E5 cosine when embedded, else by shared
    words (so a missing model degrades the examples, never the feature)."""
    if not lines:
        return []
    if vectors is not None and embedder is not None and len(vectors) == len(lines):
        q = embedder.embed(query)
        scored = [(_cosine(q, v), i) for i, v in enumerate(vectors)]
    else:
        qset = set(_norm_tokens(query))
        scored = []
        for i, line in enumerate(lines):
            lset = set(_norm_tokens(line))
            union = qset | lset
            scored.append((len(qset & lset) / len(union) if union else 0.0, i))
    scored.sort(key=lambda s: (-s[0], s[1]))
    return [lines[i] for _s, i in scored[:k]]


def style_distance(text: str, profile: VoiceProfile) -> StyleDistance:
    norm = " " + " ".join(_norm_tokens(text)) + " "
    return StyleDistance(
        hindi_share_gap=round(abs(hindi_share(text) - profile.hindi_share), 3),
        words_gap=round(abs(len(words(text)) - profile.mean_words_per_line), 2),
        signature_hit=any(f" {p} " in norm for p in profile.signature_phrases),
    )
