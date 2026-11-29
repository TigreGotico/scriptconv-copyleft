"""Language-routed G2P and token assembly of the PAWP-TTS frontend.

Vendored from PAWP-TTS by Firoj Paudel, Apache-2.0 (see LICENSE and NOTICE here),
commit 4c61307ecefeb1ea42452f2575fc3f80514c5742:
https://github.com/Firojpaudel/PAWP_TTS/blob/4c61307ecefeb1ea42452f2575fc3f80514c5742/src/pawp_tts/application/frontend_service.py
https://github.com/Firojpaudel/PAWP_TTS/blob/4c61307ecefeb1ea42452f2575fc3f80514c5742/src/pawp_tts/infrastructure/frontend/english_adapter.py
https://github.com/Firojpaudel/PAWP_TTS/blob/4c61307ecefeb1ea42452f2575fc3f80514c5742/src/pawp_tts/infrastructure/frontend/nepali_adapter.py
Changed: the English and Nepali text normalisers are left out, so a span goes
to G2P as it is written. The tokens carry no vocabulary id. The lexicons are
read from gzip files on first use. eSpeak runs through a callable that the
caller gives, in place of the libespeak-ng binding. The override lexicons are
left out.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from scriptconv_copyleft.phonemizers._vendored.pawp.codemix import (
    LanguageCode,
    sanitize_prompt,
    segment_language_spans,
)
from scriptconv_copyleft.phonemizers._vendored.pawp.inventory import parse_ipa_string
from scriptconv_copyleft.phonemizers._vendored.pawp.nepali_rules import word_to_nepali_ipa

DATA_DIR = Path(__file__).parent / "data"

_PUNCT_BREAKS = frozenset({",", ".", "?", "!", ":"})

_IPA_NORMALIZATION_RULES: tuple[tuple[str, str], ...] = (
    ("_", ""),
    ("‍", ""),
    ("͡", ""),  # tie bar if emitted
    ("ɚɹ", "əɹ"),
    ("ɚ", "əɹ"),
    ("ɐ", "ə"),
    ("ᵻ", "ɪ"),
    ("ʔ", "t"),
    ("n̩", "ən"),
    ("l̩", "əl"),
    ("m̩", "əm"),
    ("̩", ""),
    # Strip English tense-vowel length marks so `ː` stays exclusive to Nepali gemination / /ɦ/-deletion
    ("ɜː", "ɜ"),
    ("ɑː", "ɑ"),
    ("iː", "i"),
    ("uː", "u"),
    ("ɔː", "ɔ"),
    ("oː", "o"),
    ("æː", "æ"),
    ("ɛː", "ɛ"),
)


@dataclass(frozen=True)
class PhonemeToken:
    """Unified phonological token emitted by the deterministic bilingual frontend."""

    symbol: str
    language: LanguageCode
    stress: int = 0
    is_word_start: bool = False
    is_word_end: bool = False
    is_syllable_start: bool = False
    is_phrase_break: bool = False


def _read_tsv(name: str) -> list[dict[str, str]]:
    with gzip.open(DATA_DIR / name, "rt", encoding="utf-8") as f:
        return list(csv.DictReader(io.StringIO(f.read()), delimiter="\t"))


@cache
def ne_lexicon() -> dict[str, tuple[str, ...]]:
    return {row["word"]: tuple(row["ipa"].split()) for row in _read_tsv("ne_lexicon.tsv.gz")}


@cache
def ne_heteronym_words() -> frozenset[str]:
    return frozenset(w for row in _read_tsv("ne_heteronyms.tsv.gz") if (w := row.get("word", "").strip()))


@cache
def en_lexicon() -> dict[str, tuple[str, ...]]:
    with gzip.open(DATA_DIR / "en_fast_lexicon.json.gz", "rt", encoding="utf-8") as f:
        return {str(word): tuple(str(s) for s in syms) for word, syms in json.load(f).items()}


def clean_espeak_ipa(raw: str) -> tuple[str, ...]:
    cleaned = raw.strip()
    for old, new in _IPA_NORMALIZATION_RULES:
        cleaned = cleaned.replace(old, new)
    return parse_ipa_string(cleaned)


def english_word(word: str, espeak: Callable[[str], str]) -> tuple[str, ...]:
    """Lexicon entry of *word* (as written, then lower case), else cleaned eSpeak en-us IPA."""
    clean = word.strip()
    if not clean:
        return ()
    lexicon = en_lexicon()
    if clean in lexicon:
        return lexicon[clean]
    if clean.lower() in lexicon:
        return lexicon[clean.lower()]
    return clean_espeak_ipa(espeak(clean))


def nepali_word(
    word: str,
    prev_word: str | None = None,
    next_word: str | None = None,
    next_next_word: str | None = None,
) -> tuple[str, ...]:
    """Heteronym rules, then the lexicon, then the rules, for one Devanagari word in context."""
    clean = re.sub(r"[^ऀ-ॿ]", "", word)
    if not clean:
        return ()
    if clean in ne_heteronym_words() or clean not in ne_lexicon():
        return word_to_nepali_ipa(
            clean,
            prev_word=prev_word,
            next_word=next_word,
            override_lexicon={},
            next_next_word=next_next_word,
        )
    return ne_lexicon()[clean]


def _spans(text: str, espeak: Callable[[str], str]):
    """Each span of *text* as (language, attached to the span before, G2P symbols of each word).

    A SHARED span gives its punctuation marks, one per "word".
    """
    sanitized = sanitize_prompt(text)
    raw_spans = segment_language_spans(sanitized)
    for idx, span in enumerate(raw_spans):
        if span.language == LanguageCode.SHARED:
            yield span.language, False, [(ch,) for ch in span.text if ch in _PUNCT_BREAKS or ch == "-"]
            continue

        # Detect tight clitics (`officeमा`) or tight inter-script hyphens (`check-गरिदिनुहोस्`)
        prev_span = raw_spans[idx - 1] if idx > 0 else None
        is_attached_to_prev = prev_span is not None and (
            span.start_idx == prev_span.end_idx
            or (
                prev_span.language in {LanguageCode.EN, LanguageCode.NE}
                and prev_span.language != span.language
                and sanitized[prev_span.end_idx : span.start_idx] in {"-", "–", "—"}
            )
        )
        words = span.text.split()
        if span.language == LanguageCode.EN:
            symbols = [english_word(word, espeak) for word in words]
        else:
            symbols = [
                nepali_word(
                    word,
                    words[w_idx - 1] if w_idx > 0 else None,
                    words[w_idx + 1] if w_idx + 1 < len(words) else None,
                    words[w_idx + 2] if w_idx + 2 < len(words) else None,
                )
                for w_idx, word in enumerate(words)
            ]
        yield span.language, is_attached_to_prev, symbols


def phonemize_utterance(text: str, espeak: Callable[[str], str]) -> list[PhonemeToken]:
    """The token sequence of *text*, from ``<bos>`` to ``<eos>``."""
    tokens = [PhonemeToken("<bos>", LanguageCode.SHARED, is_word_start=True, is_word_end=True)]
    for language, is_attached_to_prev, words in _spans(text, espeak):
        if language == LanguageCode.SHARED:
            tokens.extend(
                PhonemeToken(ch, language, is_phrase_break=ch in _PUNCT_BREAKS) for (ch,) in words
            )
            continue
        for w_idx, symbols in enumerate(words):
            need_wb = (
                w_idx > 0 or (len(tokens) > 1 and not tokens[-1].is_phrase_break)
            ) and not (w_idx == 0 and is_attached_to_prev)
            if need_wb:
                tokens.append(PhonemeToken("<wb>", language))
            _append_word_tokens(tokens, symbols, language)
    tokens.append(PhonemeToken("<eos>", LanguageCode.SHARED, is_phrase_break=True))
    return tokens


def word_symbols(text: str, espeak: Callable[[str], str]) -> list[tuple[bool, tuple[str, ...]]]:
    """The G2P symbols of each word of *text*, stress marks included, and each punctuation mark.

    Each comes with True when it joins the word before it with no word boundary.
    """
    return [
        (language == LanguageCode.SHARED or (w_idx == 0 and attached), symbols)
        for language, attached, words in _spans(text, espeak)
        for w_idx, symbols in enumerate(words)
    ]


def _append_word_tokens(
    out: list[PhonemeToken],
    symbols: tuple[str, ...],
    language: LanguageCode,
) -> None:
    current_stress = 0
    filtered = [s for s in symbols if s]
    non_stress = [s for s in filtered if s not in {"ˈ", "ˌ"}]
    emitted_count = 0
    for sym in filtered:
        if sym == "ˈ":
            current_stress = 1
            continue
        if sym == "ˌ":
            current_stress = 2
            continue
        is_first = emitted_count == 0
        is_last = emitted_count == len(non_stress) - 1
        out.append(
            PhonemeToken(
                symbol=sym,
                language=language,
                stress=current_stress,
                is_word_start=is_first,
                is_word_end=is_last,
                is_syllable_start=is_first,
                is_phrase_break=sym in _PUNCT_BREAKS,
            )
        )
        emitted_count += 1
        if sym not in {"ː", "̃", "̤"}:
            current_stress = 0
