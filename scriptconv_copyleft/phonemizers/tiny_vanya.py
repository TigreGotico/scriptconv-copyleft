"""Russian phonemes from the Tiny Vanya front end ``espeak-ru-dizione-v1``.

The code in ``_vendored/tiny_vanya`` comes from Tiny Vanya 0.4.11 by region23
(huggingface.co/region23/tiny-vanya, revision
7addfd545a8c4f17204cdf704f64538ededd68fa, ``code/tiny_vanya-0.4.11-py3-none-any.whl``),
Apache-2.0. Tiny Vanya derives from tiny-voca by Muhammed Nazeem. ``LICENSE`` and
``NOTICE`` in that directory give the details.

A Russian span is read by eSpeak NG ru (espyak), then the Tiny Vanya stress
table and rules correct the stress: the pronunciation table, the context
classifier for homographs (за́мок, замо́к), the restored ё (елку, ёлку) and the
forms whose eSpeak NG stress is wrong. A run of Latin words is read by dizione,
the copy in scriptconv. An all-caps acronym in a Russian sentence becomes its
Russian letter names (API, эй пи ай), and a Roman numeral of I, V, X and L
becomes digits.

The input must be normalised text: this backend does not spell out digits in
their Russian case, and eSpeak NG reads them as nominative cardinals. Digits
are the job of text2spoken.

The English path uses dizione, which needs numpy. Without numpy, English runs
are read by espyak en-us, mapped to the model symbols, with one warning: that
output is not the Tiny Vanya output.

Data in ``_vendored/tiny_vanya/data``, read on first use:

- ``pronunciations.json.gz``: the ``defaults`` and ``variants`` of the
  ``pronunciations`` table in Tiny Vanya's ``onnx/m1.json``.
- ``stress_forms.json.gz``, ``stress_variants.json.gz``,
  ``homograph_model.json.gz``, ``homograph_defaults.json.gz``,
  ``caps_words.json.gz``: the files of the same name in the Tiny Vanya wheel.
- ``yo_words.json.gz``: from RUAccent's yo_words, MIT.

``data/LICENSE`` gives the licence of each file.
"""

from __future__ import annotations

from functools import cached_property
from typing import Iterator

from scriptconv.phonemizers.base import CLAUSE_PUNCTUATION, BasePhonemizer, Segment, _check_alphabet
from scriptconv.phonemizers.enums import Alphabet

from scriptconv_copyleft.phonemizers._vendored.tiny_vanya import bilingual, text
from scriptconv_copyleft.phonemizers._vendored.tiny_vanya.text import NothingToPronounce, Phonemized

__all__ = ["TinyVanyaPhonemizer", "Phonemized", "SYMBOLS"]

SYMBOLS = text.BILINGUAL_SYMBOLS
"""The 116 symbols of the Tiny Vanya models, in id order."""

_STRESS_MARK = {1: "ˈ", 2: "ˌ"}
_CLAUSE_MARKS = frozenset(CLAUSE_PUNCTUATION.values())
_SENTENCE_MARKS = frozenset(".?!")


class TinyVanyaPhonemizer(BasePhonemizer):
    """The Tiny Vanya Russian front end, with English words read by dizione.

    :meth:`phonemize_tokens` gives the model input of Tiny Vanya: the symbols
    from ``<bos>`` to ``<eos>``, their ids in :data:`SYMBOLS` and the stress
    stream. :meth:`phonemize_string` writes the phones of each word with a
    stress mark before the stressed phone, and a space between words.

    Args:
        alphabet: must be :attr:`Alphabet.IPA`.
        pronunciations: a pronunciation table ``{"defaults": ..., "variants": ...}``,
            as in the ``pronunciations`` of a Tiny Vanya model config. ``None``
            reads the table of ``onnx/m1.json`` that ships with this package.
        tokens: :meth:`phonemize_segments` yields the Tiny Vanya tokens, not
            IPA: one bounded segment per clause, from ``<bos>`` to ``<eos>``,
            with ``ids`` and ``stress`` streams. The stress is 0 (none),
            1 (primary) or 2 (secondary) for each symbol.
    """

    engine_distribution = "espyak"

    def __init__(self, alphabet: Alphabet = Alphabet.IPA, pronunciations: dict | None = None,
                 tokens: bool = False):
        _check_alphabet(self, alphabet, [Alphabet.IPA])
        super().__init__(alphabet)
        self.tokens_mode = tokens
        if pronunciations is not None:
            self.pronunciations = pronunciations

    @cached_property
    def pronunciations(self) -> dict:
        return text._load("pronunciations")

    @classmethod
    def get_lang(cls, target_lang: str) -> str:
        return cls.match_lang(target_lang, ["ru"])

    def phonemize_tokens(self, text: str, lang: str) -> Phonemized:
        """The symbols, ids and stress of *text*, from ``<bos>`` to ``<eos>``.

        Raises ``NothingToPronounce`` (a ``ValueError``) when *text* has no
        word to read.
        """
        self.get_lang(lang)
        return bilingual.phonemize_bilingual(text, None, self.pronunciations)

    def phonemize_string(self, text: str, lang: str) -> str:
        tokens = self.phonemize_tokens(text, lang)
        return " ".join(
            "".join(_STRESS_MARK.get(tokens.stress[i], "") + tokens.symbols[i] for i in range(start, end))
            for start, end in tokens.words)

    def phonemize_segments(self, text: str, lang: str) -> Iterator[Segment]:
        """The segments of *text*; with ``tokens=True``, the tokens of each clause.

        A clause ends after a run of ``, . ? ! ; :`` that follows a sound. Its mark is the first
        mark of the run, and it ends a sentence when the run holds ``.``,
        ``?`` or ``!``. The last clause ends a sentence. The text is read
        whole once; text with no word to read gives no segment.
        """
        if not self.tokens_mode:
            yield from super().phonemize_segments(text, lang)
            return
        try:
            whole = self.phonemize_tokens(text, lang)
        except NothingToPronounce:
            return
        symbols = whole.symbols
        last = len(symbols) - 1
        start = index = 1
        sound = False
        clauses = []
        while index < last:
            if symbols[index] == "<unk>" or symbols[index][0] != "<" and any(c.isalpha() for c in symbols[index]):
                sound = True
            elif sound and symbols[index] in _CLAUSE_MARKS:
                end = index
                while end < last and symbols[end] in _CLAUSE_MARKS:
                    end += 1
                clauses.append([start, end, symbols[index], bool(_SENTENCE_MARKS.intersection(symbols[index:end]))])
                start = index = end + (end < last and symbols[end] == "<sp>")
                sound = False
                continue
            index += 1
        if start < last:
            clauses.append([start, last, None, True])
        if clauses:
            clauses[-1][3] = True
        for start, end, mark, ends_sentence in clauses:
            yield Segment((symbols[0], *symbols[start:end], symbols[-1]), mark, ends_sentence,
                          {"ids": (whole.ids[0], *whole.ids[start:end], whole.ids[-1]),
                           "stress": (0, *whole.stress[start:end], 0)},
                          bounded=True)

    def word_break(self) -> Segment:
        """``<sp>`` with its id with ``tokens=True``, else a space."""
        if self.tokens_mode:
            return Segment(("<sp>",), streams={"ids": (SYMBOLS.index("<sp>"),), "stress": (0,)})
        return super().word_break()
