"""Romanize Devanagari the way Hinglish creators type it ("aaj ham dekhenge", "kya", "achha").

Scholarly schemes (ITRANS, IAST) are unreadable for creators, so this is a small rule based
transliterator tuned to casual Hinglish:

* inherent vowel (schwa) deletion: word final (``ham``, ``bahut``) and in the context
  vowel, consonant, _, consonant plus vowel, scanning right to left (``samajhna``, ``kamla``);
  kept after clusters ending in r, y or v (``mitra``, ``soorya``) and after closed syllables
  (``zindagi``);
* long vowels are doubled inside words (``aaj``, ``seekh``, ``door``) and shortened at the end
  (``kya``, ``nahin``, ``tu``);
* anusvara becomes ``m`` before labials and ``n`` elsewhere (``sambhav``, ``hindi``).

Latin text passes through untouched, so code mixed lines keep their English words.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Final

_VIRAMA: Final = "्"
_NUKTA: Final = "़"
_ANUSVARA: Final = "ं"
_CHANDRABINDU: Final = "ँ"
_VISARGA: Final = chr(0x0903)

_CONSONANTS: Final = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h",
    "ळ": "l", "ऩ": "n", "ऱ": "r", "ऴ": "l",
    "क़": "q", "ख़": "kh", "ग़": "gh", "ज़": "z",
    "ड़": "d", "ढ़": "dh", "फ़": "f", "य़": "y",
    "ॸ": "d", "ॹ": "z", "ॺ": "y", "ॻ": "g",
    "ॼ": "j", "ॾ": "d", "ॿ": "b",
}  # fmt: skip
_NUKTA_FORMS: Final = {
    "क": "q", "ख": "kh", "ग": "gh", "ज": "z",
    "ड": "d", "ढ": "dh", "फ": "f", "य": "y",
}  # fmt: skip
_INDEPENDENT_VOWELS: Final = {
    "ऄ": "a", "अ": "a", "आ": "aa", "इ": "i", "ई": "ee",
    "उ": "u", "ऊ": "oo", "ऋ": "ri", "ऌ": "li", "ऍ": "e",
    "ऎ": "e", "ए": "e", "ऐ": "ai", "ऑ": "o", "ऒ": "o",
    "ओ": "o", "औ": "au", "ॠ": "ri", "ॡ": "li", "ॲ": "a",
    "ॳ": "a", "ॴ": "aa", "ॵ": "aa", "ॶ": "u", "ॷ": "oo",
    "ॐ": "om",
}  # fmt: skip
_MATRAS: Final = {
    "ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo",
    "ृ": "ri", "ॄ": "ri", "ॅ": "e", "ॆ": "e", "े": "e",
    "ै": "ai", "ॉ": "o", "ॊ": "o", "ो": "o", "ौ": "au",
    "ॢ": "li", "ॣ": "li", "ऺ": "e", "ऻ": "ee", "ॎ": "e",
    "ॏ": "au", "ॕ": "e", "ॖ": "u", "ॗ": "oo",
}  # fmt: skip
_KEEP_FINAL_SCHWA_AFTER_CLUSTER: Final = frozenset({"r", "y", "v"})
_LABIALS: Final = ("p", "b", "m")

_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_WORD = re.compile(r"[ऀ-ॣॱ-ॿ]+")
_PUNCT_AND_DIGITS: Final = {
    "।": ".",
    "॥": ".",
    "॰": ".",
    **{chr(0x0966 + d): str(d) for d in range(10)},
}


@dataclass(slots=True)
class _Unit:
    """One akshara: an optional consonant, its vowel (None after a virama), any nasal or visarga."""

    cons: str | None
    vowel: str | None
    inherent: bool = False
    coda: str = ""  # "N" anusvara, "C" chandrabindu, "H" visarga


def has_devanagari(text: str) -> bool:
    return _DEVANAGARI.search(text) is not None


def _parse(word: str) -> list[_Unit]:
    units: list[_Unit] = []
    i = 0
    while i < len(word):
        ch = word[i]
        if ch in _CONSONANTS:
            cons = _CONSONANTS[ch]
            if i + 1 < len(word) and word[i + 1] == _NUKTA:
                cons = _NUKTA_FORMS.get(ch, cons)
                i += 1
            unit = _Unit(cons=cons, vowel="a", inherent=True)
            nxt = word[i + 1] if i + 1 < len(word) else ""
            if nxt in _MATRAS:
                unit.vowel, unit.inherent = _MATRAS[nxt], False
                i += 1
            elif nxt == _VIRAMA:
                unit.vowel, unit.inherent = None, False
                i += 1
            units.append(unit)
        elif ch in _INDEPENDENT_VOWELS:
            units.append(_Unit(cons=None, vowel=_INDEPENDENT_VOWELS[ch]))
        elif ch in _MATRAS:  # a stray vowel sign: read it as a vowel
            units.append(_Unit(cons=None, vowel=_MATRAS[ch]))
        elif ch in (_ANUSVARA, _CHANDRABINDU, _VISARGA):
            marker = {_ANUSVARA: "N", _CHANDRABINDU: "C", _VISARGA: "H"}[ch]
            if units:
                units[-1].coda += marker
            else:
                units.append(_Unit(cons=None, vowel=None, coda=marker))
        i += 1
    return units


def _delete_schwas(units: list[_Unit]) -> None:
    last = len(units) - 1
    for idx in range(last, -1, -1):
        u = units[idx]
        if not u.inherent or u.coda or u.cons is None:
            continue
        prev = units[idx - 1] if idx > 0 else None
        if idx == last:
            others = sum(1 for k, x in enumerate(units) if k != idx and x.vowel is not None)
            after_cluster = prev is not None and prev.cons is not None and prev.vowel is None
            if others and not (after_cluster and u.cons in _KEEP_FINAL_SCHWA_AFTER_CLUSTER):
                u.vowel, u.inherent = None, False
            continue
        nxt = units[idx + 1]
        if (
            prev is not None
            and prev.vowel is not None
            and not prev.coda
            and nxt.cons is not None
            and nxt.vowel is not None
        ):
            u.vowel, u.inherent = None, False


def _render(units: list[_Unit]) -> str:
    out: list[str] = []
    last = len(units) - 1
    for k, u in enumerate(units):
        nxt = units[k + 1] if k < last else None
        cons = u.cons or ""
        if cons == "ch" and u.vowel is None and nxt is not None and nxt.cons == "chh":
            cons = ""  # च्छ reads "chh", not "chchh"
        vowel = u.vowel or ""
        if k == last and u.cons is not None and not u.inherent:
            if vowel == "aa" and not u.coda:
                vowel = "a"
            elif vowel == "ee" and u.coda in ("", "N", "C"):
                vowel = "i"
            elif vowel == "oo" and not u.coda:
                vowel = "u"
        coda = ""
        for marker in u.coda:
            if marker == "H":
                coda += "h"
            elif marker == "N" and nxt is not None and (nxt.cons or "").startswith(_LABIALS):
                coda += "m"
            else:
                coda += "n"
        out.append(cons + vowel + coda)
    return "".join(out)


def _romanize_word(word: str) -> str:
    units = _parse(word)
    _delete_schwas(units)
    return _render(units)


def romanize(text: str) -> str:
    """Romanize every Devanagari run in ``text``; leave everything else as it is."""
    if not has_devanagari(text):
        return text
    text = unicodedata.normalize("NFC", text)
    words = _WORD.sub(lambda m: _romanize_word(m.group(0)), text)
    return "".join(_PUNCT_AND_DIGITS.get(ch, "" if "ऀ" <= ch <= "ॿ" else ch) for ch in words)
