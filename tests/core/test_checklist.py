"""The measured brand checklist: a rule is shown only when its measured link to Hook Rank has a
95% bootstrap interval that excludes zero."""

from __future__ import annotations

import random
from typing import Any

import pytest

from hooklab_core.checklist import RULES, Measured, evaluate, for_features, measure


def _row(**kw: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "speech_onset_s": None,
        "first_cut_s": None,
        "cuts_in_hook": 0,
        "text_on_screen_s": None,
        "face_in_first_s": False,
        "leading_silence_s": 0.0,
    }
    base.update(kw)
    return base


def test_rules_read_the_measured_features() -> None:
    row = _row(
        speech_onset_s=0.4,
        first_cut_s=2.5,
        cuts_in_hook=1,
        text_on_screen_s=1.4,
        face_in_first_s=True,
        leading_silence_s=0.8,
    )
    assert evaluate(row) == {
        "face_first_second": True,
        "speech_first_second": True,
        "text_first_second": False,
        "no_leading_silence": False,
        "cut_in_hook": True,
        "first_cut_by_2s": False,
    }
    assert evaluate(_row(face_in_first_s=None))["face_first_second"] is None
    assert evaluate(_row())["speech_first_second"] is False  # no speech in 5 s
    assert len(RULES) == 6


def test_only_a_rule_with_a_clear_link_is_shown() -> None:
    rnd = random.Random(7)
    rows, labels = [], []
    for _ in range(400):
        face = rnd.random() < 0.5
        rows.append(_row(face_in_first_s=face, cuts_in_hook=rnd.randint(0, 1)))
        labels.append(min(1.0, max(0.0, 0.5 + (0.1 if face else 0.0) + rnd.gauss(0, 0.05))))
    result = {m.rule: m for m in measure(rows, labels, n_boot=500, seed=0)}
    face = result["face_first_second"]
    assert face.shown
    assert face.ci_low > 0.05
    assert face.diff == pytest.approx(0.1, abs=0.02)
    cut = result["cut_in_hook"]
    assert cut.ci_low < 0 < cut.ci_high
    assert not cut.shown
    assert result["text_first_second"].n_with == 0
    assert not result["text_first_second"].shown


def test_measurement_is_repeatable() -> None:
    rows = [_row(face_in_first_s=i % 2 == 0) for i in range(60)]
    labels = [0.4 + 0.01 * (i % 7) for i in range(60)]
    assert measure(rows, labels, n_boot=200, seed=3) == measure(rows, labels, n_boot=200, seed=3)


def test_a_report_gets_its_rules_with_the_measured_link() -> None:
    measured = [
        Measured("face_first_second", 100, 100, 0.08, 0.04, 0.12, shown=True),
        Measured("cut_in_hook", 100, 100, 0.01, -0.02, 0.03, shown=False),
    ]
    items = for_features(_row(face_in_first_s=False, cuts_in_hook=2), measured)
    by = {i.rule: i for i in items}
    assert by["face_first_second"].passes is False
    assert by["face_first_second"].shown
    assert "Face on screen" in by["face_first_second"].label
    assert by["cut_in_hook"].passes is True
    assert not by["cut_in_hook"].shown
    assert [i.rule for i in items] == ["face_first_second", "cut_in_hook"]
