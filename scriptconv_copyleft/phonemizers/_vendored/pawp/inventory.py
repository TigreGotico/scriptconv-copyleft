"""Unified English-Nepali phonological inventory and its IPA tokenizer.

Vendored from PAWP-TTS by Firoj Paudel, Apache-2.0 (see LICENSE and NOTICE here):
https://github.com/Firojpaudel/PAWP_TTS/blob/4c61307ecefeb1ea42452f2575fc3f80514c5742/src/pawp_tts/domain/phonology/inventory.py
Changed: the symbol ids and the articulatory feature table are left out.
"""

from __future__ import annotations

PUNCTUATION_TOKENS: tuple[str, ...] = (",", ".", "?", "!", ":", "-")

SUPRASEGMENTALS: tuple[str, ...] = ("ˈ", "ˌ", "ː", "̃", "̤")

# Unified IPA symbols preserving distinct English and Nepali contrasts:
# - Nepali dental stops (t̪, t̪ʰ, d̪, d̪ʱ) vs. English alveolar stops (t, d) vs. retroflex (ʈ, ʈʰ, ɖ, ɖʱ)
# - Nepali alveolar affricates (ts, tsʰ, dz, dzʱ) vs. English postalveolar affricates (tʃ, dʒ)
# - Nepali retroflex flaps (ɽ, ɽʱ), glottal fricative (ɦ), inherent vowel (ʌ)
CONSONANT_SYMBOLS: tuple[str, ...] = (
    "k",
    "kʰ",
    "ɡ",
    "ɡʱ",
    "t̪",
    "t̪ʰ",
    "d̪",
    "d̪ʱ",
    "ʈ",
    "ʈʰ",
    "ɖ",
    "ɖʱ",
    "p",
    "pʰ",
    "b",
    "bʱ",
    "t",
    "d",
    "ts",
    "tsʰ",
    "dz",
    "dzʱ",
    "tʃ",
    "dʒ",
    "ŋ",
    "ɲ",
    "ɳ",
    "n̪",
    "n",
    "m",
    "ɽ",
    "ɽʱ",
    "r",
    "ɾ",
    "ɹ",
    "l",
    "ʋ",
    "w",
    "j",
    "s",
    "z",
    "ʃ",
    "ʒ",
    "f",
    "v",
    "θ",
    "ð",
    "ɦ",
    "h",
)

VOWEL_SYMBOLS: tuple[str, ...] = (
    "i",
    "ɪ",
    "e",
    "ɛ",
    "æ",
    "a",
    "ɑ",
    "ʌ",
    "ə",
    "ɔ",
    "o",
    "ʊ",
    "u",
    "ɜ",
    "aɪ",
    "aʊ",
    "eɪ",
    "oʊ",
    "ɔɪ",
    "ɪə",
    "eə",
    "ʊə",
    "ʌɪ",
    "ʌʊ",
)

# Longest-first greedy tokenizer order for multi-character IPA symbols (affricates, aspirates, diphthongs)
_SORTED_IPA_SYMBOLS: tuple[str, ...] = tuple(
    sorted(
        PUNCTUATION_TOKENS + SUPRASEGMENTALS + CONSONANT_SYMBOLS + VOWEL_SYMBOLS,
        key=len,
        reverse=True,
    )
)


def parse_ipa_string(ipa: str) -> tuple[str, ...]:
    """Tokenize a raw IPA string greedily into unified inventory symbols."""
    tokens: list[str] = []
    i = 0
    n = len(ipa)
    while i < n:
        ch = ipa[i]
        if ch.isspace():
            i += 1
            continue
        matched: str | None = None
        for sym in _SORTED_IPA_SYMBOLS:
            if ipa.startswith(sym, i):
                matched = sym
                break
        if matched is not None:
            tokens.append(matched)
            i += len(matched)
        else:
            # Handle common IPA aliases cleanly
            if ch == "g":
                if i + 1 < n and ipa[i + 1] == "ʱ":
                    tokens.append("ɡʱ")
                    i += 2
                else:
                    tokens.append("ɡ")
                    i += 1
            elif ch == "ɾ":
                tokens.append("ɾ")
                i += 1
            else:
                i += 1
    return tuple(tokens)
