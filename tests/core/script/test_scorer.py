"""The text scorer: a measured interval, a language warning, and gains only past the margin."""

from __future__ import annotations

from pathlib import Path

import pytest
from tests.core.script.conftest import FakeModel, HashEmbedder, calibration

from hooklab_core.retrieval.embed import EmbedderUnavailable
from hooklab_core.script.calibration import load_calibration
from hooklab_core.script.scorer import TextScorer


def test_calibration_loads_only_for_the_model_it_was_measured_on(calibration_file: Path) -> None:
    assert load_calibration("tier1-fake", calibration_file) is not None
    assert load_calibration("tier1-other", calibration_file) is None
    assert load_calibration("tier1-fake", calibration_file.parent / "missing.json") is None


def test_scores_carry_the_measured_interval(model: FakeModel, embedder: HashEmbedder) -> None:
    scorer = TextScorer(model, embedder, calibration())
    [plain, cued] = scorer.score(["The ocean is wide", "Why do you stop?"])
    assert plain.status == "ok"
    assert cued.percentile is not None
    assert plain.percentile is not None
    assert cued.percentile > plain.percentile
    low, high = cued.interval_90
    assert high - low == pytest.approx(2 * 45.4, abs=0.2) or low == 0.0 or high == 100.0
    assert cued.language_warning is None


def test_hindi_text_gets_an_honest_language_warning(
    model: FakeModel, embedder: HashEmbedder
) -> None:
    scorer = TextScorer(model, embedder, calibration())
    [roman] = scorer.score(["Kya aap bhi ye galti karte ho?"])
    [deva] = scorer.score(["क्या आप भी ये गलती करते हो?"])
    for s in (roman, deva):
        assert s.language_warning is not None
        assert "0 Roman Hinglish" in s.language_warning
        assert "3 in Devanagari" in s.language_warning


def test_without_a_calibration_there_is_no_score(model: FakeModel, embedder: HashEmbedder) -> None:
    scorer = TextScorer(model, embedder, None)
    [s] = scorer.score(["Why do you stop?"])
    assert s.status == "unavailable"
    assert s.percentile is None
    assert "make eval-text" in (s.reason or "")


def test_a_rewrite_beats_the_original_only_when_every_member_gains_past_the_margin(
    model: FakeModel, embedder: HashEmbedder
) -> None:
    scorer = TextScorer(model, embedder, calibration())
    ranked = scorer.rank("The ocean is wide", ["Why do you stop?", "The ocean is big"])
    assert [r.text for r in ranked] == ["Why do you stop?", "The ocean is big"]
    best, same = ranked
    assert best.gain is not None
    assert best.gain_low is not None
    assert best.gain_low == pytest.approx(min(best.member_gains) - 2.0)
    assert best.beats_original
    assert not same.beats_original


def test_rank_refuses_more_than_eight_candidates(model: FakeModel, embedder: HashEmbedder) -> None:
    scorer = TextScorer(model, embedder, calibration())
    with pytest.raises(ValueError, match="at most 8"):
        scorer.rank("hook", [f"rewrite {i}" for i in range(9)])


def test_reasons_name_feature_changes_with_their_measured_link(
    model: FakeModel, embedder: HashEmbedder
) -> None:
    scorer = TextScorer(model, embedder, calibration())
    [r] = scorer.rank("Hi guys, the ocean is wide", ["Why is the ocean so wide?"])
    texts = " ".join(reason.text for reason in r.reasons)
    assert "Asks a question in the first 6 words" in texts
    assert "+7.7" in texts  # the measured train-set difference, quoted as measured
    assert "Drops: Opens with a greeting" in texts
    links = {reason.feature: reason.clear_link for reason in r.reasons}
    assert links["question_early"] is True
    assert links["greeting_start"] is False  # its CI crosses zero: said plainly


def test_a_missing_text_model_degrades_to_no_score(model: FakeModel) -> None:
    class Missing:
        dim = 384

        def embed(self, text_in: str) -> list[float]:
            raise EmbedderUnavailable("gone")

        def embed_passages(self, texts: object) -> list[list[float]]:
            raise EmbedderUnavailable("gone")

    scorer = TextScorer(model, Missing(), calibration())
    [s] = scorer.score(["Why do you stop?"])
    assert s.status == "unavailable"
    assert "E5" in (s.reason or "")
    [r] = scorer.rank("hook", ["Why do you stop?"])
    assert r.score.status == "unavailable"
    assert not r.beats_original
