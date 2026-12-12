"""The text side of Script Doctor: a script's hook, the text the scorer sees, plain features.

The features are descriptions, not causes. Each is shown with how it went with the label on the
SnapUGC training hooks (measured by ``ml/train/text_branch.py``); the score itself always comes
from the trained model. Word lists cover English, Roman Hinglish and Devanagari.
"""

from __future__ import annotations

import re
from typing import Final, Literal

from hooklab_core.perception.romanize import has_devanagari
from hooklab_core.perception.schema import Timeline

Language = Literal["roman", "devanagari"]

EARLY_WORDS: Final = 6
HOOK_S: Final = 5.0
# Letters, digits, apostrophes and the Devanagari block (matras and viramas are not \w).
_TOKEN: Final = re.compile(r"[\wऀ-ॣ०-ॿ']+")
_SENTENCE_END: Final = re.compile(r"[.!?।]+")


def _wordset(text: str) -> frozenset[str]:
    return frozenset(text.split())


FEATURES: Final[dict[str, str]] = {
    "question_early": "Asks a question in the first 6 words",
    "addresses_viewer": "Talks to the viewer (you, aap, tum)",
    "number_early": "Has a number in the first 6 words",
    "warning": "Warns or names a mistake (stop, never, galti, mat)",
    "greeting_start": "Opens with a greeting or warm-up (hi guys, namaste, aaj hum)",
}

_QUESTION_WORDS: Final = _wordset(
    "what why how when where who which whose is are do does did can could should would will "
    "kya kyu kyun kyon kaise kaisa kaisi kab kahan kaun kitna kitne kitni "
    "क्या क्यों क्यूँ कैसे कैसा कैसी कब कहाँ कहां कौन कितना कितने कितनी"
)
# Auxiliaries open a question only as the first word ("Is this...", not "this is").
_QUESTION_FIRST_ONLY: Final = _wordset("is are do does did can could should would will")
_VIEWER: Final = _wordset(
    "you your you're youre yours yourself u ur aap aapka aapke aapki aapko tum tumhara tumhare "
    "tumhari tumko tu tera tere teri tujhe आप आपका आपके आपकी आपको तुम तुम्हारा तुम्हारे तुम्हारी "
    "तुमको तू तेरा तेरे तेरी तुझे"
)
_NUMBER_WORDS: Final = _wordset(
    "one two three four five six seven eight nine ten hundred thousand million "
    "ek teen char chaar paanch panch chhe saat aath nau das sau hazaar lakh "
    "एक दो तीन चार पांच पाँच छह सात आठ नौ दस सौ हज़ार हजार लाख"
)
_WARNING: Final = _wordset(
    "stop never don't dont avoid mistake mistakes wrong worst quit warning "
    "galti galtiyan galtiyaan mat kabhi bachna bacho ruko "
    "गलती गलतियाँ गलतियां मत कभी बचो रुको"
)
_GREETING_FIRST: Final = _wordset(
    "hi hello hey hii namaste namaskar welcome so okay ok today guys नमस्ते नमस्कार"
)
_GREETING_PAIRS: Final = frozenset(
    {("aaj", "hum"), ("आज", "हम"), ("what's", "up"), ("whats", "up")}
)
# Words that are also everyday English (the, to, me, do, de, lo) are left out on purpose.
_HINDI_ROMAN: Final = _wordset(
    "hai hain ho hoon hu tha thi nahi nahin na mat kya kyun kyu kaise kab kahan kaun ye yeh "
    "wo woh voh ek se ko ka ki ke mein par pe aur ya bhi toh sirf bas abhi ab phir lekin "
    "magar kuch sab bahut bohot zyada kam accha acha theek yaar bhai behen dost doston dekho "
    "chalo karo karna karte karta karti kar raha rahi rahe gaya gayi hoga hogi hum tum aap mera "
    "meri mere tera teri tere apna apni apne humara hamara kaam log din aaj kal waqt wala wali "
    "wale matlab samjho suno pata jaana jao aao diya liya agar jab tab isliye kyunki "
    "baat bata batao batata batati khana paani ghar paisa paise galti arre haan karein karen "
    "kijiye sakta sakti sakte cheez cheezein yaad rakho rakhna seedhi sidhi bakwaas pakka dhyan "
    "bilkul sach zaroor jaldi waise asli naya nayi sabse pehle baad andar bahar saath bina liye "
    "chahiye chahte milega milta dekhiye socho samajh bolo bolta kehte lagta lagti hota hoti "
    "hote raha gaye ruko"
)


def words(text: str) -> list[str]:
    return _TOKEN.findall(text)


def language(text: str) -> Language:
    return "devanagari" if has_devanagari(text) else "roman"


def hook_from_script(script: str, max_words: int) -> str:
    """The opening of a script that fits the first 5 s: up to ``max_words`` words, ending at the
    last sentence end inside that span when it keeps at least a third of it."""
    text = " ".join(script.split())
    tokens = list(_TOKEN.finditer(text))
    if not tokens:
        raise ValueError("the script has no words")
    if len(tokens) <= max_words:
        return text
    limit = tokens[max_words - 1].end()
    ends = [m.end() for m in _SENTENCE_END.finditer(text) if m.end() <= limit + 1]
    if ends:
        cut = ends[-1]
        if len(_TOKEN.findall(text[:cut])) >= max(1, max_words // 3):
            return text[:cut].strip()
    return text[:limit].strip()


def scoring_text(hook: str) -> str:
    """The text the scorer embeds: a clip's opening speech, as perception formats it."""
    return f"speech: {' '.join(hook.split())}"


def _lower(tokens: list[str]) -> list[str]:
    return [t.casefold() for t in tokens]


def features(hook: str) -> dict[str, bool]:
    tokens = _lower(words(hook))
    early = tokens[:EARLY_WORDS]
    spans = list(_TOKEN.finditer(hook))
    early_end = spans[min(EARLY_WORDS, len(spans)) - 1].end() + 1 if spans else 0
    question = "?" in hook[:early_end] or bool(
        early
        and (
            early[0] in _QUESTION_WORDS
            or any(t in _QUESTION_WORDS - _QUESTION_FIRST_ONLY for t in early)
        )
    )
    first_two = tuple(tokens[:2])
    return {
        "question_early": question,
        "addresses_viewer": any(t in _VIEWER for t in tokens),
        "number_early": any(t.isdigit() or t in _NUMBER_WORDS for t in early),
        "warning": any(t in _WARNING for t in tokens),
        "greeting_start": bool(tokens)
        and (tokens[0] in _GREETING_FIRST or first_two in _GREETING_PAIRS),
    }


def hindi_share(text: str) -> float:
    """Share of words that are Hindi: Devanagari, or Roman Hindi from a fixed word list."""
    tokens = words(text)
    if not tokens:
        return 0.0
    hindi = sum(1 for t in tokens if has_devanagari(t) or t.casefold() in _HINDI_ROMAN)
    return hindi / len(tokens)


def opening_speech(timeline: Timeline) -> str | None:
    """What was said in a video's first 5 s, as the transcript has it."""
    if timeline.transcript is None:
        return None
    spoken = [w.text.strip() for w in timeline.transcript.words if w.start < HOOK_S]
    text = " ".join(w for w in spoken if w)
    return text or None
