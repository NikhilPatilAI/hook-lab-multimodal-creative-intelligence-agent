"""The hook library in Postgres: ingest, percentiles, both search arms, fusion, the high-retention
filter, split isolation, injection-proof sparse queries and report examples."""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from hooklab_core.report import Report
from hooklab_core.retrieval.examples import find_examples
from hooklab_core.retrieval.schema import HookFeatures
from hooklab_core.retrieval.search import LibraryItemIn, hybrid_search, ingest

pytestmark = pytest.mark.integration

BASE = Path(__file__).parents[1].parent / "evals" / "agent_scenarios" / "base_report.json"
FAST = HookFeatures(
    speech_onset_s=0.2,
    first_cut_s=0.9,
    cuts_in_hook=3,
    text_on_screen_s=0.0,
    face_in_first_s=True,
    leading_silence_s=0.1,
)

# A toy embedder over a fixed vocabulary of topics: enough to test the dense arm in SQL without the
# real model (which has its own test).
TOPICS = ("dal", "cricket", "phone", "gym", "makeup", "exam")


class TopicEmbedder:
    dim = 384

    def _vec(self, text_in: str) -> list[float]:
        lowered = text_in.lower()
        vec = [1.0 if topic in lowered else 0.0 for topic in TOPICS] + [0.01] * (384 - 6)
        norm = math.sqrt(sum(v * v for v in vec))
        return [v / norm for v in vec]

    def embed(self, text_in: str) -> list[float]:
        return self._vec(text_in)

    def embed_passages(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]


def _item(source_id: str, hook: str, label: float, split: str = "train") -> LibraryItemIn:
    return LibraryItemIn(
        source="testset",
        source_id=source_id,
        split=split,  # type: ignore[arg-type]
        label=label,
        hook_text=hook,
        language="hinglish",
        features=FAST,
    )


ITEMS = [
    _item("1", "Ye ek galti aapki dal kharab kar rahi hai", 0.91),
    _item("2", "Dal mein tadka kab lagana chahiye", 0.85),
    _item("3", "Cricket bat ka sabse bada myth", 0.80),
    _item("4", "Phone ki battery ka asli dushman", 0.40),
    _item("5", "Gym mein ye mat karna", 0.30),
    _item("6", "Makeup ka ek trick jo koi nahi batata", 0.75),
    _item("7", "यह गलती आपकी दाल खराब कर रही है", 0.88),
    _item("8", "Dal recipe from the test split", 0.99, split="test"),
]


@pytest.fixture
def library(pg_engine: Engine) -> Engine:
    with pg_engine.begin() as conn:
        assert ingest(conn, ITEMS, TopicEmbedder()) == len(ITEMS)
    return pg_engine


def test_percentiles_rank_labels_within_the_train_split(library: Engine) -> None:
    with library.connect() as conn:
        rows = dict(
            conn.execute(text("SELECT source_id, label_percentile FROM hook_library")).all()
        )
    assert rows["5"] == 0.0  # lowest train label
    assert rows["1"] == pytest.approx(100.0 * 6 / 7)
    assert rows["8"] == 100.0  # test item, above every train label


def test_ingest_is_an_upsert(library: Engine) -> None:
    with library.begin() as conn:
        ingest(conn, [_item("1", "Ye ek galti aapki dal kharab kar rahi hai", 0.10)], None)
        label, embedded = conn.execute(
            text("SELECT label, embedding IS NOT NULL FROM hook_library WHERE source_id = '1'")
        ).one()
        count = conn.execute(text("SELECT count(*) FROM hook_library")).scalar_one()
    assert label == pytest.approx(0.10)
    assert embedded  # a re-ingest without an embedder keeps the stored vector
    assert count == len(ITEMS)


def test_hybrid_search_puts_items_both_arms_agree_on_first(library: Engine) -> None:
    with library.connect() as conn:
        result = hybrid_search(conn, "cricket myth", TopicEmbedder(), k=3)
    assert result.mode == "hybrid"
    assert result.hits[0].hook_text == "Cricket bat ka sabse bada myth"
    assert result.hits[0].match == "both"
    assert result.hits[0].features == FAST
    assert {h.match for h in result.hits[1:]} == {"meaning"}


def test_dense_arm_matches_across_scripts(library: Engine) -> None:
    with library.connect() as conn:
        result = hybrid_search(conn, "dal", TopicEmbedder(), k=5, arms=frozenset({"dense"}))
    texts = [h.hook_text for h in result.hits]
    assert result.mode == "meaning"
    assert {
        "Ye ek galti aapki dal kharab kar rahi hai",
        "Dal mein tadka kab lagana chahiye",
    } <= set(texts[:2])


def test_sparse_arm_matches_devanagari_words(library: Engine) -> None:
    with library.connect() as conn:
        result = hybrid_search(conn, "गलती दाल", None, k=3)
    assert result.mode == "words"
    assert [h.hook_text for h in result.hits] == ["यह गलती आपकी दाल खराब कर रही है"]


def test_high_retention_filter_and_split_isolation(library: Engine) -> None:
    with library.connect() as conn:
        result = hybrid_search(conn, "dal phone gym", TopicEmbedder(), k=10, min_percentile=50.0)
    texts = {h.hook_text for h in result.hits}
    assert "Phone ki battery ka asli dushman" not in texts
    assert "Gym mein ye mat karna" not in texts
    assert "Dal recipe from the test split" not in texts
    assert all(h.label_percentile >= 50.0 for h in result.hits)


def test_tsquery_operators_in_creator_text_are_inert(library: Engine) -> None:
    with library.connect() as conn:
        result = hybrid_search(conn, "dal' | !(x) & <-> :* ;DROP TABLE hook_library;--", None)
        assert conn.execute(text("SELECT count(*) FROM hook_library")).scalar_one() == len(ITEMS)
    assert result.hits


def test_find_examples_on_a_real_report(library: Engine) -> None:
    report = Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))
    timeline = report.timeline
    words = timeline.transcript.words if timeline.transcript else []
    hinglish = [w.model_copy(update={"text": "dal"}) for w in words[:1]] + list(words[1:])
    transcript = timeline.transcript.model_copy(update={"words": hinglish})  # type: ignore[union-attr]
    timeline = timeline.model_copy(update={"transcript": transcript})
    examples = find_examples(library, timeline, TopicEmbedder(), min_percentile=60.0)
    assert examples.status == "ok"
    assert 1 <= len(examples.items) <= 3
    first = examples.items[0]
    assert "dal" in first.hook_text.lower()
    assert first.why
    assert first.why[0].startswith("Speech starts at 0.2 s")


def test_find_examples_says_when_the_library_is_empty(pg_engine: Engine) -> None:
    report = Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))
    examples = find_examples(pg_engine, report.timeline, None, min_percentile=60.0)
    assert examples.status == "unavailable"
    assert "library is empty" in examples.reason
    assert examples.items == []


def test_an_empty_library_never_loads_the_text_model(pg_engine: Engine) -> None:
    # The model is about 850 MB in memory; a lookup that cannot match anything must not load it.
    report = Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))
    loads: list[int] = []

    def factory() -> TopicEmbedder:
        loads.append(1)
        return TopicEmbedder()

    examples = find_examples(pg_engine, report.timeline, factory, min_percentile=60.0)
    assert examples.status == "unavailable"
    assert loads == []


def test_a_model_factory_is_used_once_the_library_has_items(library: Engine) -> None:
    report = Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))
    timeline = report.timeline
    words = timeline.transcript.words if timeline.transcript else []
    hinglish = [w.model_copy(update={"text": "dal"}) for w in words[:1]] + list(words[1:])
    transcript = timeline.transcript.model_copy(update={"words": hinglish})  # type: ignore[union-attr]
    timeline = timeline.model_copy(update={"transcript": transcript})
    loads: list[int] = []

    def factory() -> TopicEmbedder:
        loads.append(1)
        return TopicEmbedder()

    examples = find_examples(library, timeline, factory, min_percentile=60.0)
    assert examples.status == "ok"
    assert examples.mode in ("hybrid", "meaning")
    assert loads == [1]
