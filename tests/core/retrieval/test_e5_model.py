"""The real multilingual-e5-small model: loads from the pinned files and matches across languages
and scripts. Downloads about 490 MB on first run."""

from __future__ import annotations

import pytest

from hooklab_core.config import Settings
from hooklab_core.retrieval.embed import load_embedder
from hooklab_core.retrieval.search import query_variants

pytestmark = pytest.mark.slow


def _dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_e5_matches_hindi_to_english_and_hindi_and_romanized_hindi_to_hinglish() -> None:
    embedder = load_embedder(Settings())
    if embedder is None:
        pytest.skip("multilingual-e5-small is not cached and downloads are off")
    hindi = "दाल खराब होने की सबसे बड़ी गलती"
    hinglish, english, other, hindi_twin = embedder.embed_passages(
        [
            "Ye ek galti aapki dal kharab kar rahi hai",
            "This one mistake is ruining your dal",
            "Phone ki battery jaldi khatam hoti hai",
            "यह गलती आपकी दाल खराब कर रही है",
        ]
    )
    query = embedder.embed(hindi)
    assert len(query) == 384
    assert _dot(query, query) == pytest.approx(1.0, abs=1e-5)
    assert _dot(query, english) > _dot(query, other)
    assert _dot(query, hindi_twin) > _dot(query, other)
    # Devanagari to romanized Hinglish is the model's weak spot; the romanized query bridges it.
    roman = embedder.embed(query_variants(hindi)[1])
    assert _dot(roman, hinglish) > _dot(roman, other)
