"""Script service helpers that need no database."""

from __future__ import annotations

from hooklab_core.script.service import blind_pair


def test_the_blind_test_pairs_the_best_line_only_the_voice_wrote() -> None:
    voiced = [
        "Kya aapko pata hai? Goa sasta hai",
        "Arre yaar, Goa sasta hai",
        "Ruko. Goa sasta hai",
    ]
    plain = ["Kya aapko pata hai? Goa sasta hai", "Ruko. Goa sasta hai"]
    assert blind_pair(voiced, plain) == (
        "Arre yaar, Goa sasta hai",
        "Kya aapko pata hai? Goa sasta hai",
    )


def test_no_pair_when_the_voice_wrote_nothing_new() -> None:
    assert blind_pair(["A line", "b LINE"], ["a line", "B line"]) is None
    assert blind_pair([], ["a"]) is None
    assert blind_pair(["a"], []) is None
