"""Fakes for Script Doctor: a hashing text embedder and a text scorer with fixed members."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray

from hooklab_core.script.calibration import Calibration, FeatureLink

DIM = 384


class HashEmbedder:
    """Deterministic, unit-length vectors from word hashes: similar wording, similar vector."""

    dim = DIM

    def _vec(self, text: str) -> list[float]:
        v = np.zeros(DIM, np.float32)
        for word in text.casefold().split():
            h = int(hashlib.sha256(word.strip(".,!?").encode()).hexdigest(), 16)
            v[h % DIM] += 1.0
        n = float(np.linalg.norm(v)) or 1.0
        return [float(x) for x in v / n]

    def embed(self, text_in: str) -> list[float]:
        return self._vec(text_in.removeprefix("query: "))

    def embed_passages(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._vec(t.removeprefix("speech: ")) for t in texts]


class FakeModel:
    """Members score a text by how many cue words it has, each member a little differently."""

    version = "tier1-fake"
    CUES = ("kya", "you", "stop", "3", "why", "aap")

    def __init__(self, embedder: HashEmbedder) -> None:
        self._cue_vecs = np.array([embedder._vec(c) for c in self.CUES])

    def text_member_scores(self, text: NDArray[np.float32]) -> NDArray[np.float32]:
        hits = (text @ self._cue_vecs.T > 0).sum(axis=1).astype(np.float32)
        base = 40.0 + 6.0 * hits
        return np.stack([base, base + 1.0, base - 1.0, base + 0.5]).astype(np.float32)


def calibration(version: str = "tier1-fake") -> Calibration:
    return Calibration(
        model_version=version,
        measured_at="2026-12-12T00:00:00+00:00",
        halfwidth=45.4,
        test_coverage=0.937,
        srocc=0.203,
        margin=2.0,
        hook_words=13,
        train_hooks=737,
        train_devanagari=3,
        train_roman_hinglish=0,
        features={
            "question_early": FeatureLink(n_with=141, diff=7.7, diff_ci_low=2.8, diff_ci_high=13.0),
            "addresses_viewer": FeatureLink(
                n_with=259, diff=2.4, diff_ci_low=-1.9, diff_ci_high=6.5
            ),
            "number_early": FeatureLink(n_with=38, diff=7.4, diff_ci_low=-2.6, diff_ci_high=17.0),
            "warning": FeatureLink(n_with=56, diff=4.1, diff_ci_low=-4.2, diff_ci_high=11.9),
            "greeting_start": FeatureLink(n_with=43, diff=3.4, diff_ci_low=-5.7, diff_ci_high=13.6),
        },
    )


@pytest.fixture
def embedder() -> HashEmbedder:
    return HashEmbedder()


@pytest.fixture
def model(embedder: HashEmbedder) -> FakeModel:
    return FakeModel(embedder)


@pytest.fixture
def calibration_file(tmp_path: Path) -> Path:
    path = tmp_path / "script_doctor.json"
    path.write_text(calibration().model_dump_json(), encoding="utf-8")
    return path
