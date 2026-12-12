"""Script Doctor's text side: the hook a script opens with, and the plain features shown next to a
score. English, Roman Hinglish and Devanagari all work."""

from __future__ import annotations

import pytest

from hooklab_core.script.features import (
    FEATURES,
    features,
    hindi_share,
    hook_from_script,
    language,
    scoring_text,
    words,
)


def test_words_keep_devanagari_matras_together() -> None:
    assert words("क्या आपको पता है?") == ["क्या", "आपको", "पता", "है"]
    assert words("Don't scroll, yaar!") == ["Don't", "scroll", "yaar"]


def test_the_hook_is_the_opening_words_cut_at_a_sentence_end_when_one_is_near() -> None:
    script = "Stop wasting money on protein. Here is what actually works for students in hostels."
    assert hook_from_script(script, max_words=12) == "Stop wasting money on protein."
    long = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen"
    assert hook_from_script(long, max_words=12) == (
        "one two three four five six seven eight nine ten eleven twelve"
    )
    assert hook_from_script("  Hi.\n\nMain aaj ek trick batata hoon jo kaam karti hai  ", 12) == (
        "Hi. Main aaj ek trick batata hoon jo kaam karti hai"
    )


def test_an_empty_script_has_no_hook() -> None:
    with pytest.raises(ValueError, match="no words"):
        hook_from_script("  ... !! ", max_words=12)


def test_language_and_scoring_text() -> None:
    assert language("Ye trick try karo") == "roman"
    assert language("ये ट्रिक try करो") == "devanagari"
    # Scored the way perception embeds a clip's opening speech.
    assert scoring_text("Ye trick try karo") == "speech: Ye trick try karo"


@pytest.mark.parametrize(
    ("text", "on"),
    [
        ("Why does your rice always stick?", {"question_early", "addresses_viewer"}),
        ("Kya aap bhi ye galti karte ho?", {"question_early", "addresses_viewer", "warning"}),
        ("क्या आप भी ये गलती करते हो?", {"question_early", "addresses_viewer", "warning"}),
        ("3 mistakes every new runner makes", {"number_early", "warning"}),
        ("Hi guys, welcome back to my channel", {"greeting_start"}),
        ("Namaste doston, aaj hum baat karenge", {"greeting_start"}),
        ("Stop doing this before bed", {"warning"}),
        ("The ocean is wide and blue today", set()),
    ],
)
def test_features(text: str, on: set[str]) -> None:
    got = features(text)
    assert set(got) == set(FEATURES)
    assert {k for k, v in got.items() if v} == on


def test_hindi_share_counts_roman_hindi_and_devanagari() -> None:
    assert hindi_share("This is fully English") == 0.0
    assert hindi_share("Ye trick bahut kaam ki hai") == pytest.approx(5 / 6)
    assert hindi_share("ये trick काम की है") == pytest.approx(4 / 5)
    assert hindi_share("") == 0.0
    # Words that are also everyday English never count as Hindi.
    assert hindi_share("I want to go to the gym with me and do it") == 0.0
