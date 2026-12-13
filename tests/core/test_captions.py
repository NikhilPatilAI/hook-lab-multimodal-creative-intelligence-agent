"""Caption review (research idea, M9): unsure ASR words, a creator dictionary, and fixes."""

from __future__ import annotations

from tests.core.server.timeline_factory import make_timeline

from hooklab_core.captions import (
    LOW_CONFIDENCE,
    MAX_TERMS,
    Term,
    corrected,
    normalize_terms,
    review,
)
from hooklab_core.perception.schema import Timeline, Transcript, Word


def _timeline(words: list[tuple[str, float]]) -> Timeline:
    base = make_timeline()
    transcript = Transcript(
        engine="faster-whisper",
        model="small",
        language="hi",
        language_probability=0.9,
        text=" ".join(w for w, _ in words),
        romanized=None,
        words=[
            Word(text=w, start=i * 0.5, end=i * 0.5 + 0.4, probability=p)
            for i, (w, p) in enumerate(words)
        ],
    )
    return base.model_copy(update={"transcript": transcript})


WORDS = [("Namaste", 0.95), ("doston,", 0.9), ("aaj", 0.97), ("hum", 0.4), ("Hooklab", 0.3),
         ("try", 0.92), ("karenge.", 0.55)]  # fmt: skip


def test_unsure_words_are_flagged_below_the_threshold() -> None:
    words = review(_timeline(WORDS), [])
    assert [w.index for w in words if w.low_confidence] == [3, 4, 6]
    assert all(w.probability is not None for w in words)
    assert words[4].text == "Hooklab"
    assert words[4].heard == "Hooklab"
    assert LOW_CONFIDENCE == 0.6


def test_the_dictionary_fixes_whole_words_and_keeps_punctuation() -> None:
    terms = [Term(heard="hooklab", write="Hook Lab"), Term(heard="doston", write="dosto")]
    words = review(_timeline(WORDS), terms)
    assert words[4].text == "Hook Lab"
    assert words[4].from_dictionary
    assert not words[4].low_confidence  # the creator already spelled it
    assert words[1].text == "dosto,"
    assert words[0].text == "Namaste"
    assert not words[0].from_dictionary


def test_the_dictionary_works_in_devanagari_too() -> None:
    tl = _timeline([("नमस्ते", 0.9), ("हुकलैब", 0.3)])
    words = review(tl, [Term(heard="हुकलैब", write="Hook Lab")])
    assert words[1].text == "Hook Lab"


def test_fixes_and_dictionary_produce_a_corrected_timeline() -> None:
    tl = _timeline(WORDS)
    out = corrected(
        tl, [Term(heard="hooklab", write="Hook Lab")], {3: "hum  ", 6: "karenge!", 99: "x"}
    )
    assert out.transcript is not None
    texts = [w.text for w in out.transcript.words]
    assert texts == ["Namaste", "doston,", "aaj", "hum", "Hook Lab", "try", "karenge!"]
    assert out.transcript.text == " ".join(texts)
    assert [w.start for w in out.transcript.words] == [w.start for w in tl.transcript.words]  # type: ignore[union-attr]
    assert tl.transcript is not None
    assert tl.transcript.words[4].text == "Hooklab"  # the original is untouched


def test_an_empty_fix_keeps_the_word_and_a_long_fix_is_cut() -> None:
    out = corrected(_timeline(WORDS), [], {0: "   ", 1: "y" * 100})
    assert out.transcript is not None
    assert out.transcript.words[0].text == "Namaste"
    assert len(out.transcript.words[1].text) == 40


def test_terms_are_cleaned_deduplicated_and_capped() -> None:
    terms = normalize_terms(
        [Term(heard="  Hook   lab ", write=" Hook Lab "), Term(heard="hook lab", write="dup"),
         Term(heard="", write="x"), Term(heard="x", write="   ")]
        + [Term(heard=f"w{i}", write="v") for i in range(300)]
    )  # fmt: skip
    assert terms[0] == Term(heard="hook lab", write="Hook Lab")
    assert all(t.heard and t.write for t in terms)
    assert len(terms) == MAX_TERMS
    assert len({t.heard for t in terms}) == len(terms)


def test_a_two_word_term_matches_one_heard_word_only() -> None:
    words = review(_timeline(WORDS), normalize_terms([Term(heard="Hook lab", write="X")]))
    assert all(not w.from_dictionary for w in words)


def test_no_transcript_means_nothing_to_review() -> None:
    tl = make_timeline().model_copy(update={"transcript": None})
    assert review(tl, []) == []
    assert corrected(tl, [], {0: "x"}) == tl


def test_a_devanagari_word_ending_in_a_vowel_sign_keeps_it_and_the_danda_is_punctuation() -> None:
    tl = _timeline([("नमस्ते।", 0.9), ("दोस्तो", 0.3)])
    words = review(tl, [Term(heard="नमस्ते", write="Namaste")])
    assert words[0].text == "Namaste।"
    assert words[1].text == "दोस्तो"
