"""Hybrid search over the hook library: pgvector HNSW plus Postgres full-text, fused with reciprocal
rank fusion.

Every function takes a ``Connection``, so evals and tests can load items inside a transaction and
roll it back: nothing synthetic ever stays in the library users see. Library text is untrusted data
(it comes from other people's videos); it is returned as data and never placed in a prompt's
instructions.
"""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Connection, text

from hooklab_core.perception.romanize import has_devanagari, romanize
from hooklab_core.retrieval.embed import TextEmbedder
from hooklab_core.retrieval.schema import HookFeatures, Match

RRF_K: Final = 60
POOL: Final = 50
MAX_QUERY_WORDS: Final = 32
EF_SEARCH: Final = 100
# Measured on the cross-language eval (ADR 0009): at equal weight the word ranking, which matches
# filler words across languages, pulled Recall@3 from 77% to 46%. It stays as a light tiebreaker
# for exact names and places, and as the whole ranking when the embedder is unavailable.
SPARSE_WEIGHT: Final = 0.1
MIN_WORD_LEN: Final = 3
Split = Literal["train", "val", "test"]

# Letters and digits of any script plus the Devanagari block, whose vowel signs are not ``\w``.
_WORD: Final = re.compile(r"[\wऀ-ॿ]+")


def rrf(
    ranked: Iterable[Sequence[str]],
    k: int = RRF_K,
    weights: Sequence[float] | None = None,
) -> list[tuple[str, float]]:
    """Reciprocal rank fusion: each list adds ``weight / (k + rank)`` (rank from 1) to its
    items; every weight is 1 unless ``weights`` says otherwise."""
    scores: dict[str, float] = {}
    for index, items in enumerate(ranked):
        weight = 1.0 if weights is None else weights[index]
        for rank, item in enumerate(items, start=1):
            scores[item] = scores.get(item, 0.0) + weight / (k + rank)
    return sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))


def sparse_query(text_in: str, *, min_len: int = 1) -> str | None:
    """A ``to_tsquery`` string that ORs the text's words. Only word characters survive, so text
    from a video or a creator cannot add tsquery operators."""
    words: list[str] = []
    for match in _WORD.findall(text_in.lower()):
        for word in match.split("_"):
            if len(word) >= min_len and word not in words:
                words.append(word)
    return " | ".join(words[:MAX_QUERY_WORDS]) or None


def query_variants(text_in: str) -> list[str]:
    """The text, plus its romanized form when it has Devanagari. multilingual-e5-small does not
    match Devanagari Hindi to romanized Hinglish on its own (measured in the retrieval eval), so
    the romanized form gets its own dense ranking in the fusion."""
    variants = [text_in]
    if has_devanagari(text_in):
        roman = romanize(text_in).strip()
        if roman and roman != text_in:
            variants.append(roman)
    return variants


def _vector_literal(values: Sequence[float]) -> str:
    return "[" + ",".join(f"{v:.7g}" for v in values) + "]"


class LibraryItemIn(BaseModel):
    """One labelled video for the library, as M3's data job writes it (one JSON object a line)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,31}$")
    source_id: str = Field(min_length=1, max_length=128)
    split: Split
    label: float = Field(ge=0.0, le=1.0)
    hook_text: str = Field(max_length=2000)
    language: str = Field(max_length=16)
    features: HookFeatures


class LibraryFileError(ValueError):
    """A library file line is not valid JSON or not a valid item."""


def read_items(path: Path) -> list[LibraryItemIn]:
    """Every item in a JSON Lines file, validated before anything is written. Blank lines are
    skipped; the first bad line raises with its number."""
    items: list[LibraryItemIn] = []
    with path.open(encoding="utf-8") as fh:
        for number, line in enumerate(fh, start=1):
            if not line.strip():
                continue
            try:
                items.append(LibraryItemIn.model_validate_json(line))
            except ValueError as exc:
                raise LibraryFileError(f"line {number}: {exc}") from exc
    return items


def ingest(conn: Connection, items: Sequence[LibraryItemIn], embedder: TextEmbedder | None) -> int:
    """Insert or update items (keyed by source and source id), then refresh percentiles."""
    if not items:
        return 0
    vectors: list[list[float] | None] = list(
        embedder.embed_passages([i.hook_text for i in items])
        if embedder is not None
        else [None] * len(items)
    )
    for item, vector in zip(items, vectors, strict=True):
        conn.execute(
            text(
                "INSERT INTO hook_library (source, source_id, split, label, hook_text, language, "
                "features, embedding) VALUES (:source, :source_id, :split, :label, :hook_text, "
                ":language, CAST(:features AS jsonb), CAST(:vec AS vector)) "
                "ON CONFLICT (source, source_id) DO UPDATE SET split = EXCLUDED.split, "
                "label = EXCLUDED.label, hook_text = EXCLUDED.hook_text, "
                "language = EXCLUDED.language, features = EXCLUDED.features, "
                "embedding = COALESCE(EXCLUDED.embedding, hook_library.embedding)"
            ),
            {
                **item.model_dump(exclude={"features"}),
                "features": item.features.model_dump_json(),
                "vec": None if vector is None else _vector_literal(vector),
            },
        )
    refresh_percentiles(conn)
    return len(items)


def refresh_percentiles(conn: Connection) -> None:
    """Each item's label as a percentile of the train split's labels (0 to 100)."""
    conn.execute(
        text(
            "UPDATE hook_library AS h SET label_percentile = COALESCE(100.0 * ("
            "SELECT count(*) FROM hook_library t WHERE t.split = 'train' AND t.label < h.label"
            ") / NULLIF((SELECT count(*) FROM hook_library WHERE split = 'train'), 0), 0)"
        )
    )


def library_size(conn: Connection, split: Split = "train") -> int:
    return int(
        conn.execute(
            text("SELECT count(*) FROM hook_library WHERE split = :split"), {"split": split}
        ).scalar_one()
    )


@dataclass(frozen=True)
class Hit:
    id: uuid.UUID
    source: str
    hook_text: str
    label: float
    label_percentile: float
    features: HookFeatures
    match: Match
    score: float


@dataclass(frozen=True)
class SearchResult:
    hits: list[Hit]
    mode: Literal["hybrid", "words", "meaning", "none"]


def dense_ids(
    conn: Connection,
    vector: Sequence[float],
    *,
    split: Split,
    min_percentile: float,
    limit: int = POOL,
    exclude: uuid.UUID | None = None,
) -> list[str]:
    conn.execute(text(f"SET LOCAL hnsw.ef_search = {EF_SEARCH}"))
    rows = conn.execute(
        text(
            "SELECT id FROM hook_library WHERE split = :split AND label_percentile >= :minp "
            "AND embedding IS NOT NULL AND id IS DISTINCT FROM :exclude "
            "ORDER BY embedding <=> CAST(:vec AS vector) LIMIT :limit"
        ),
        {
            "split": split,
            "minp": min_percentile,
            "vec": _vector_literal(vector),
            "limit": limit,
            "exclude": exclude,
        },
    )
    return [str(r[0]) for r in rows]


def sparse_ids(
    conn: Connection,
    query: str,
    *,
    split: Split,
    min_percentile: float,
    limit: int = POOL,
    exclude: uuid.UUID | None = None,
) -> list[str]:
    rows = conn.execute(
        text(
            "SELECT h.id FROM hook_library h, to_tsquery('simple', :q) AS q "
            "WHERE h.split = :split AND h.label_percentile >= :minp AND h.tsv @@ q "
            "AND h.id IS DISTINCT FROM :exclude "
            "ORDER BY ts_rank_cd(h.tsv, q) DESC, h.id LIMIT :limit"
        ),
        {
            "q": query,
            "split": split,
            "minp": min_percentile,
            "limit": limit,
            "exclude": exclude,
        },
    )
    return [str(r[0]) for r in rows]


def hybrid_search(
    conn: Connection,
    text_in: str,
    embedder: TextEmbedder | None,
    *,
    k: int = 3,
    min_percentile: float = 0.0,
    split: Split = "train",
    arms: frozenset[str] = frozenset({"dense", "sparse", "romanized"}),
    exclude: uuid.UUID | None = None,
    sparse_weight: float = SPARSE_WEIGHT,
    min_word_len: int = MIN_WORD_LEN,
) -> SearchResult:
    """The ``k`` best library items for ``text_in``: dense and sparse rankings fused with RRF.
    ``arms`` picks the rankings (``romanized`` adds a dense ranking of the romanized text when
    there is Devanagari). Without an embedder only the sparse arm runs, and ``mode`` says so."""
    dense_lists: list[list[str]] = []
    sparse: list[str] = []
    if embedder is not None and "dense" in arms and text_in.strip():
        variants = query_variants(text_in) if "romanized" in arms else [text_in]
        dense_lists = [
            dense_ids(
                conn,
                embedder.embed(variant),
                split=split,
                min_percentile=min_percentile,
                exclude=exclude,
            )
            for variant in variants
        ]
    dense = [item for lst in dense_lists for item in lst]
    query = sparse_query(text_in, min_len=min_word_len)
    if query is not None and "sparse" in arms:
        sparse = sparse_ids(
            conn, query, split=split, min_percentile=min_percentile, exclude=exclude
        )
    ran_dense = embedder is not None and "dense" in arms
    ran_sparse = "sparse" in arms
    mode: Literal["hybrid", "words", "meaning", "none"] = (
        "hybrid"
        if ran_dense and ran_sparse
        else "meaning"
        if ran_dense
        else "words"
        if ran_sparse
        else "none"
    )
    fused = rrf([*dense_lists, sparse], weights=[1.0] * len(dense_lists) + [sparse_weight])[:k]
    if not fused:
        return SearchResult([], mode)
    rows = conn.execute(
        text(
            "SELECT id, source, hook_text, label, label_percentile, features FROM hook_library "
            "WHERE id = ANY(CAST(:ids AS uuid[]))"
        ),
        {"ids": [item for item, _ in fused]},
    ).all()
    by_id = {str(r[0]): r for r in rows}
    dense_set, sparse_set = set(dense), set(sparse)
    hits: list[Hit] = []
    for item, score in fused:
        row = by_id[item]
        raw = row[5] if isinstance(row[5], dict) else json.loads(row[5])
        match: Match = (
            "both"
            if item in dense_set and item in sparse_set
            else "meaning"
            if item in dense_set
            else "words"
        )
        hits.append(
            Hit(
                id=row[0],
                source=row[1],
                hook_text=row[2],
                label=float(row[3]),
                label_percentile=float(row[4]),
                features=HookFeatures.model_validate(raw),
                match=match,
                score=score,
            )
        )
    return SearchResult(hits, mode)
