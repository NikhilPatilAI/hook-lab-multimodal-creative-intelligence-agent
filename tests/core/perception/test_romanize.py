"""Casual Hinglish romanization of Devanagari (schwa deletion, Hinglish spelling habits)."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from hooklab_core.perception.romanize import has_devanagari, romanize


@pytest.mark.parametrize(
    ("hindi", "roman"),
    [
        ("आज हम देखेंगे", "aaj ham dekhenge"),
        ("नमस्ते दोस्तों", "namaste doston"),
        ("क्या बात है", "kya baat hai"),
        ("नहीं", "nahin"),
        ("मैं", "main"),
        ("बहुत अच्छा", "bahut achha"),
        ("अपना", "apna"),
        ("कमला", "kamla"),
        ("समझना", "samajhna"),
        ("ज़िंदगी", "zindagi"),
        ("फ़ोन", "fon"),
        ("हूँ", "hoon"),
        ("तू", "tu"),
        ("सीख", "seekh"),
        ("हिंदी", "hindi"),
        ("संभव", "sambhav"),
        ("न", "na"),
    ],
)
def test_casual_hinglish_spelling(hindi: str, roman: str) -> None:
    assert romanize(hindi) == roman


def test_latin_text_is_unchanged() -> None:
    assert romanize("Stop scrolling! 3 tips") == "Stop scrolling! 3 tips"


def test_mixed_script_line() -> None:
    assert romanize("आज ka video") == "aaj ka video"


def test_danda_and_digits() -> None:
    assert romanize("बहुत अच्छा। ५ टिप्स") == "bahut achha. 5 tips"


def test_detects_devanagari() -> None:
    assert has_devanagari("hello दोस्त")
    assert not has_devanagari("hello friend")


devanagari_text = st.text(
    alphabet=st.sampled_from([chr(c) for c in range(0x0900, 0x0980)] + [" ", "a", "1"]),
    max_size=40,
)


@given(devanagari_text)
def test_no_devanagari_survives(text: str) -> None:
    out = romanize(text)
    assert not has_devanagari(out)
    assert romanize(out) == out
