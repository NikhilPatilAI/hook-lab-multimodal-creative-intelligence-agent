"""Pure retrieval logic: rank fusion, the sparse query builder, the E5 pooling, hook features and
the "why it worked" lines."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from hooklab_core.report import Report
from hooklab_core.retrieval.embed import E5Embedder
from hooklab_core.retrieval.examples import hook_features, query_text, why_it_worked
from hooklab_core.retrieval.schema import HookFeatures
from hooklab_core.retrieval.search import (
    RRF_K,
    LibraryFileError,
    query_variants,
    read_items,
    rrf,
    sparse_query,
)

BASE = Path(__file__).parents[3] / "evals" / "agent_scenarios" / "base_report.json"


@pytest.fixture
def report() -> Report:
    return Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))


# Reciprocal rank fusion.


def test_rrf_rewards_items_both_lists_agree_on() -> None:
    fused = rrf([["a", "b", "c"], ["c", "a", "d"]])
    assert [item for item, _ in fused][:2] == ["a", "c"]
    assert dict(fused)["a"] == pytest.approx(1 / (RRF_K + 1) + 1 / (RRF_K + 2))
    assert dict(fused)["d"] == pytest.approx(1 / (RRF_K + 3))


def test_rrf_of_one_list_keeps_its_order() -> None:
    assert [item for item, _ in rrf([["x", "y", "z"]])] == ["x", "y", "z"]


def test_rrf_of_nothing_is_empty() -> None:
    assert rrf([[], []]) == []


@given(st.lists(st.lists(st.sampled_from("abcdefgh"), unique=True, max_size=8), max_size=3))
def test_rrf_scores_every_item_once_in_descending_order(lists: list[list[str]]) -> None:
    fused = rrf(lists)
    items = [item for item, _ in fused]
    assert sorted(items) == sorted({x for lst in lists for x in lst})
    scores = [score for _, score in fused]
    assert scores == sorted(scores, reverse=True)


# Sparse query: words only, joined with OR, so creator text cannot carry tsquery syntax.


def test_sparse_query_joins_words_with_or() -> None:
    assert sparse_query("Ye galti, aapki DAL kharab!") == "ye | galti | aapki | dal | kharab"


def test_sparse_query_keeps_devanagari_words_whole() -> None:
    assert sparse_query("यह गलती आपकी दाल") == "यह | गलती | आपकी | दाल"


def test_sparse_query_drops_operators_and_duplicates() -> None:
    query = sparse_query("a & b | !c <-> 'd':* (e) a")
    assert query == "a | b | c | d | e"
    assert not set("&!<>():*'") & set(query)


def test_sparse_query_of_no_words_is_none() -> None:
    assert sparse_query("!!! ... ???") is None
    assert sparse_query("") is None


def test_sparse_query_caps_the_number_of_words() -> None:
    query = sparse_query(" ".join(f"w{i}" for i in range(100)))
    assert query is not None
    assert query.count("|") == 31


@given(st.text(max_size=200))
def test_sparse_query_is_only_words_and_bars(text_in: str) -> None:
    query = sparse_query(text_in)
    if query is not None:
        for token in query.split(" | "):
            assert token
            assert all(ch.isalnum() or ch == "_" or "ऀ" <= ch <= "ॿ" for ch in token)


def test_query_variants_add_a_romanized_form_only_for_devanagari() -> None:
    assert query_variants("Ye galti mat karna") == ["Ye galti mat karna"]
    variants = query_variants("यह गलती")
    assert len(variants) == 2
    assert variants[1].isascii()


# E5 embedder with a fake tokenizer and session: prefixes, masked mean pooling, unit length.


class _Encoding:
    def __init__(self, ids: list[int], mask: list[int]) -> None:
        self.ids = ids
        self.attention_mask = mask


class _FakeTokenizer:
    def __init__(self) -> None:
        self.seen: list[str] = []

    def encode_batch(self, texts: list[str]) -> list[_Encoding]:
        self.seen.extend(texts)
        # Two real tokens and one padding token for every text.
        return [_Encoding([5, 6, 1], [1, 1, 0]) for _ in texts]


class _Input:
    def __init__(self, name: str) -> None:
        self.name = name


class _FakeSession:
    def __init__(self) -> None:
        self.fed: dict[str, Any] = {}

    def get_inputs(self) -> list[_Input]:
        return [_Input("input_ids"), _Input("attention_mask"), _Input("token_type_ids")]

    def run(self, _outputs: Any, feed: dict[str, Any]) -> list[Any]:
        self.fed = feed
        batch = feed["input_ids"].shape[0]
        hidden = np.zeros((batch, 3, 4), dtype=np.float32)
        hidden[:, 0] = [1, 0, 0, 0]
        hidden[:, 1] = [3, 0, 0, 0]
        hidden[:, 2] = [0, 100, 0, 0]  # padding: must not count
        return [hidden]


def _embedder() -> tuple[E5Embedder, _FakeTokenizer, _FakeSession]:
    tokenizer, session = _FakeTokenizer(), _FakeSession()
    return E5Embedder(tokenizer=tokenizer, session=session, dim=4), tokenizer, session


def test_e5_prefixes_queries_and_passages() -> None:
    embedder, tokenizer, _ = _embedder()
    embedder.embed("dal recipe")
    embedder.embed_passages(["ek galti", "two"])
    assert tokenizer.seen == ["query: dal recipe", "passage: ek galti", "passage: two"]


def test_e5_mean_pools_over_real_tokens_and_normalises() -> None:
    embedder, _, session = _embedder()
    vector = embedder.embed("x")
    assert vector == pytest.approx([1.0, 0.0, 0.0, 0.0])
    assert math.isclose(sum(v * v for v in vector), 1.0, rel_tol=1e-6)
    assert session.fed["token_type_ids"].tolist() == [[0, 0, 0]]
    assert session.fed["attention_mask"].dtype == np.int64


def test_e5_embeds_no_passages_without_running_the_model() -> None:
    embedder, _, session = _embedder()
    assert embedder.embed_passages([]) == []
    assert session.fed == {}


# Hook features and the query text, read from a real perception timeline.


def test_query_text_uses_the_first_seconds_of_speech_and_screen_text(report: Report) -> None:
    timeline = report.timeline
    text_out = query_text(timeline)
    assert text_out is not None
    early_words = [w.text for w in timeline.transcript.words if w.start < timeline.hook_horizon_s]
    assert early_words
    assert all(word.strip() in text_out for word in early_words[:3])


def test_query_text_is_none_without_speech_or_text(report: Report) -> None:
    timeline = report.timeline.model_copy(update={"transcript": None, "ocr": []})
    assert query_text(timeline) is None


def test_hook_features_are_measured_from_the_timeline(report: Report) -> None:
    timeline = report.timeline
    features = hook_features(timeline)
    assert timeline.transcript is not None
    assert features.speech_onset_s == pytest.approx(timeline.transcript.words[0].start)
    assert features.cuts_in_hook == sum(1 for c in timeline.cuts if c < timeline.hook_horizon_s)
    assert features.leading_silence_s == pytest.approx(timeline.audio.leading_silence_s)


def test_why_it_worked_names_fast_starts_against_the_creators_video() -> None:
    item = HookFeatures(
        speech_onset_s=0.3,
        first_cut_s=0.8,
        cuts_in_hook=3,
        text_on_screen_s=0.0,
        face_in_first_s=True,
        leading_silence_s=0.1,
    )
    mine = HookFeatures(
        speech_onset_s=2.1,
        first_cut_s=None,
        cuts_in_hook=0,
        text_on_screen_s=None,
        face_in_first_s=False,
        leading_silence_s=2.0,
    )
    lines = why_it_worked(item, mine)
    assert "Speech starts at 0.3 s (yours: 2.1 s)." in lines
    assert "First cut at 0.8 s (yours: no cut in the first 5 s)." in lines
    assert "Text on screen from 0.0 s (yours: none in the first 5 s)." in lines
    assert len(lines) <= 3


def test_why_it_worked_says_nothing_it_cannot_measure() -> None:
    unknown = HookFeatures(
        speech_onset_s=None,
        first_cut_s=None,
        cuts_in_hook=0,
        text_on_screen_s=None,
        face_in_first_s=None,
        leading_silence_s=4.0,
    )
    assert why_it_worked(unknown, unknown) == []


# Library files: one JSON object a line, every line validated before anything is written.


def _line(**kw: Any) -> str:
    item = {
        "source": "snapugc",
        "source_id": "v1",
        "split": "train",
        "label": 0.7,
        "hook_text": "Ye ek galti",
        "language": "hinglish",
        "features": {
            "speech_onset_s": 0.2,
            "first_cut_s": None,
            "cuts_in_hook": 0,
            "text_on_screen_s": None,
            "face_in_first_s": None,
            "leading_silence_s": 0.1,
        },
    }
    item.update(kw)
    return json.dumps(item)


def test_read_items_parses_every_line(tmp_path: Path) -> None:
    path = tmp_path / "library.jsonl"
    path.write_text(_line() + "\n\n" + _line(source_id="v2") + "\n", encoding="utf-8")
    assert [i.source_id for i in read_items(path)] == ["v1", "v2"]


def test_read_items_names_the_bad_line(tmp_path: Path) -> None:
    path = tmp_path / "library.jsonl"
    path.write_text(_line() + "\n" + _line(label=1.5) + "\n", encoding="utf-8")
    with pytest.raises(LibraryFileError, match="line 2"):
        read_items(path)


def test_cli_ingest_refuses_a_bad_file_before_touching_the_database(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from hooklab_core.cli import app

    path = tmp_path / "library.jsonl"
    path.write_text("{not json\n", encoding="utf-8")
    result = CliRunner().invoke(app, ["library", "ingest", str(path)])
    assert result.exit_code == 2
    assert "line 1" in result.output
