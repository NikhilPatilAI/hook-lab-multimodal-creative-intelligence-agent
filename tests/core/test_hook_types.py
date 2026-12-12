"""Hook type tags (research idea, M7): what kind of opening a hook is, and how that kind ranks in
the labelled library, only where enough examples exist."""

from __future__ import annotations

import pytest

from hooklab_core.hook_types import MIN_EXAMPLES, TYPES, Measured, classify, for_text, measure


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Why does nobody talk about this?", {"question", "curiosity"}),
        ("What happens when you freeze a candle", {"question", "you"}),
        ("Kya aapko pata hai ye trick", {"question", "you", "curiosity"}),
        ("क्या आप जानते हैं", {"question", "you"}),
        ("3 ways to cook rice", {"number"}),
        ("Top five places in Goa", {"number"}),
        ("Stop scrolling and watch this", {"command"}),
        ("Ruko zara, dekho ye", {"command"}),
        ("रुको, ये देखो", {"command"}),
        ("I quit my job last week", {"story"}),
        ("Maine apni job chhod di", {"story"}),
        ("मैंने नौकरी छोड़ दी", {"story"}),
        ("The secret nobody tells you", {"curiosity", "you"}),
        ("Sunset over the beach", set()),
    ],
)
def test_classify(text: str, expected: set[str]) -> None:
    assert classify(text) == frozenset(expected)


def test_words_inside_other_words_do_not_count() -> None:
    assert classify("Yourtown bakery, Mystery cake, Stopwatch review") == frozenset()


def test_a_question_mark_anywhere_counts_but_a_number_needs_digits_or_a_count_word() -> None:
    assert "question" in classify("Best pasta ever?")
    assert "number" not in classify("Someone made pasta")
    assert "number" in classify("Pasta in 10 minutes")


def test_every_type_has_an_id_and_a_label() -> None:
    ids = [t.id for t in TYPES]
    assert len(ids) == len(set(ids))
    assert all(t.label for t in TYPES)


def test_measure_finds_a_clear_gap_and_reports_none_for_rare_types() -> None:
    texts = ["Why is this?"] * 60 + ["A quiet beach"] * 60 + ["3 things"] * 5
    labels = [0.8] * 60 + [0.3] * 60 + [0.5] * 5
    measured = {m.type: m for m in measure(texts, labels, n_boot=200, seed=0)}
    q = measured["question"]
    assert q.n_with == 60
    assert q.mean_with == pytest.approx(0.8)
    assert q.diff is not None
    assert q.diff > 0.4
    assert q.ci_low is not None
    assert q.ci_low > 0
    assert q.shown
    rare = measured["number"]
    assert rare.n_with == 5 < MIN_EXAMPLES
    assert rare.diff is None
    assert rare.mean_with is None
    assert not rare.shown


def test_for_text_lists_only_the_hooks_own_types_with_their_measurement() -> None:
    m = Measured("question", 100, 200, 0.6, 0.55, 0.65, 0.1, 0.05, 0.15, True)
    rare = Measured("number", 4, 296, None, None, None, None, None, None, False)
    items = for_text("Why 3 cats?", [m, rare])
    assert [i.type for i in items] == ["question", "number"]
    assert items[0].label
    assert items[0].mean_with == 0.6
    assert items[0].shown
    assert items[1].mean_with is None
    assert for_text("A quiet beach", [m, rare]) == []


def test_measure_checks_lengths() -> None:
    with pytest.raises(ValueError, match="length"):
        measure(["a"], [0.1, 0.2])
