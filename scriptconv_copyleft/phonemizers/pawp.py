"""Nepali and English IPA from the PAWP-TTS frontend.

The code in ``_vendored/pawp`` comes from PAWP-TTS by Firoj Paudel
(github.com/Firojpaudel/PAWP_TTS, commit 4c61307ecefeb1ea42452f2575fc3f80514c5742),
Apache-2.0. Each vendored file names its source path.

The text is cut into English, Nepali and shared (punctuation) spans by
script. An English word is read from the PAWP English lexicon, else from
espeak-ng en-us through this package's espeak wrapper, and then the PAWP
cleanup rules map the espeak-ng IPA to the PAWP inventory. A Nepali word is
read by the heteronym context rules when it is a heteronym, else from the
Nepali lexicon, else by the PAWP Nepali rules.

The input must be normalised text: this backend does not read digits, and
it does not spell out abbreviations.

Data in ``_vendored/pawp/data``, read on first use:

- ``ne_lexicon.tsv.gz``: the word and ipa columns of PAWP's
  ``ne_lexicon_v1/ne_lexicon.tsv``, CC-BY-4.0.
- ``ne_heteronyms.tsv.gz``: PAWP's ``ne_lexicon_v1/ne_heteronyms.tsv``, CC-BY-4.0.
- ``en_fast_lexicon.json.gz``: PAWP's ``en_fast_lexicon.json``, espeak-ng
  en-us output, treated as GPL-3.0-or-later. ``data/LICENSE`` gives the details.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

from scriptconv.phonemizers.base import BasePhonemizer, _check_alphabet
from scriptconv.phonemizers.enums import Alphabet

from scriptconv_copyleft.phonemizers._vendored.pawp import frontend
from scriptconv_copyleft.phonemizers.mul import EspeakPhonemizer

ESPEAK_VOICE = "en-us"


@dataclass(frozen=True)
class PawpToken:
    """One token of the PAWP frontend: a phone, or ``<bos>``, ``<eos>``, ``<wb>`` or a punctuation mark."""

    phone: str
    lang: str  # "en", "ne" or "shared"
    stress: int  # 0 none, 1 primary, 2 secondary
    is_word_start: bool
    is_word_end: bool
    is_syllable_start: bool
    is_phrase_break: bool


class PawpPhonemizer(BasePhonemizer):
    """The PAWP-TTS Nepali-English frontend, with a language for each token."""

    engine_distribution = "espeak-ng"

    def __init__(self, alphabet: Alphabet = Alphabet.IPA):
        _check_alphabet(self, alphabet, [Alphabet.IPA])
        super().__init__(alphabet)

    @cached_property
    def _espeak(self) -> EspeakPhonemizer:
        return EspeakPhonemizer()

    def _espeak_ipa(self, word: str) -> str:
        return self._espeak.phonemize_string(word, ESPEAK_VOICE)

    @classmethod
    def get_lang(cls, target_lang: str) -> str:
        return cls.match_lang(target_lang, ["ne", "en"])

    def phonemize_string(self, text: str, lang: str) -> str:
        """The symbols of each word joined, with a space at each word boundary of the tokens.

        A punctuation mark, and a word that PAWP attaches to the word before
        it (officeमा), follow with no space.
        """
        self.get_lang(lang)
        out = ""
        for attached, symbols in frontend.word_symbols(text, self._espeak_ipa):
            word = "".join(symbols)
            if word:
                out += word if attached or not out else " " + word
        return out

    def phonemize_tokens(self, text: str, lang: str) -> list[PawpToken]:
        """The token records of PAWP for *text*, from ``<bos>`` to ``<eos>``."""
        self.get_lang(lang)
        return [
            PawpToken(t.symbol, t.language.value, t.stress, t.is_word_start, t.is_word_end,
                      t.is_syllable_start, t.is_phrase_break)
            for t in frontend.phonemize_utterance(text, self._espeak_ipa)
        ]
