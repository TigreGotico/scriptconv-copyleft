"""Compose the Russian front end with dizione for English runs: ``espeak-ru-dizione-v1``.

From tiny_vanya/bilingual.py of Tiny Vanya 0.4.11 (huggingface.co/region23/tiny-vanya,
revision 7addfd545a8c4f17204cdf704f64538ededd68fa), Apache-2.0. Changes: dizione is the
copy in scriptconv (:mod:`scriptconv.phonemizers.dizione`), whose built data is the same
as the ``dizione_data`` of Tiny Vanya; the identity and override hooks are not kept.
"""

from dataclasses import replace
from functools import lru_cache
import gzip
import json
from pathlib import Path
import re
from threading import Lock
import warnings

from .text import (BILINGUAL_PHONE_SET, BILINGUAL_SYMBOL_TO_ID, BOS, EOS, SP, UNK, NothingToPronounce, Phonemized,
                   _phonemize_v2, _v2_merge_accents, chunks, normalize_text, FALLBACK, SEPARATOR, _FLAG, _SPEAKABLE, _STRESS)


# A full stop right after a Latin word stays with it, so dizione reads "vs.", "etc.", "Mr." and "e.g." as words and
# decides itself whether the stop ends a sentence (28.11: «Plants vs. Zombies» was read «ви эс» with a pause).
_LATIN_WORD = r"[A-Za-z]+[0-9]*(?:['/.-][A-Za-z0-9]+)*\.?"
_ENGLISH_RUN = re.compile(rf"(\^?{_LATIN_WORD}(?:\s+\^?{_LATIN_WORD})*)")
_CYRILLIC = re.compile(r"[а-яё]", re.I)
_RUSSIAN_TEXT = re.compile(r"[а-яё0-9]", re.I)
_SPOKEN = BILINGUAL_PHONE_SET | {UNK}
_LOCK = Lock()


class _EspeakEnglish:
    """English runs through espyak en-us when dizione cannot load (it needs numpy).

    Tiny Vanya has no such path. A phone outside the model symbols takes the
    Tiny Vanya fallback or the nearest Russian phones (``_SPEAKABLE``), else ``<unk>``.
    """

    def __init__(self):
        from espyak import G2P
        self._g2p = G2P("en-us")

    def _word(self, raw):
        out = []
        for unit in raw.split(SEPARATOR):
            level = next((_STRESS[c] for c in unit if c in _STRESS), 0)
            phone = "".join(c for c in unit if c not in _STRESS)
            if not phone:
                continue
            mapped = (phone,) if phone in BILINGUAL_PHONE_SET else FALLBACK.get(phone) or _SPEAKABLE.get(phone) or (phone,)
            out.extend((p, level if i == 0 else 0) for i, p in enumerate(mapped))
        return out

    def pieces(self, text):
        for punct, piece in chunks(text):
            if punct:
                yield True, piece
            else:
                raw = _FLAG.sub("", self._g2p.phonemize(piece, separator=SEPARATOR))
                yield False, [self._word(word) for word in raw.split()]


@lru_cache(maxsize=1)
def _english_backend():
    try:
        from scriptconv.phonemizers.dizione import DATA_DIR, DizioneEngine
    except ImportError as error:
        warnings.warn(f"dizione cannot load ({error}); English words are read by espyak en-us, "
                      "which differs from the Tiny Vanya front end", stacklevel=2)
        return _EspeakEnglish()
    return DizioneEngine(DATA_DIR, join_phrases=False)


def _english(text):
    before, marker, after = text.partition("^")
    with _LOCK:
        engine = _english_backend()
        pieces = list(engine.pieces((before + after).replace("^", "")))
        focus = 0
        if marker and before.strip():
            focus = sum(len(words) for punct, words in engine.pieces(before) if not punct)
    symbols, stress, words, unknown = [BOS], [0], [], []
    for punct, piece in pieces:
        if punct:
            if symbols[-1] != piece:
                symbols.append(piece)
                stress.append(0)
            continue
        for word in piece:
            if symbols[-1] in _SPOKEN:
                symbols.append(SP)
                stress.append(0)
            start = len(symbols)
            for phone, level in word:
                if phone not in BILINGUAL_PHONE_SET:
                    unknown.append(phone)
                    phone, level = UNK, 0
                symbols.append(phone)
                stress.append(level)
            if start < len(symbols):
                words.append((start, len(symbols)))
    if not words:
        raise NothingToPronounce("фонемизатор не нашёл произносимых слов")
    return _result(symbols, stress, words, unknown, focus if marker and focus < len(words) else None)


def _result(symbols, stress, words, unknown, focus):
    symbols.append(EOS)
    stress.append(0)
    return Phonemized(tuple(symbols), tuple(BILINGUAL_SYMBOL_TO_ID[s] for s in symbols), tuple(stress),
                      tuple(unknown), tuple(words), focus)


# Latin letters as a Russian speaker names them inside a Russian sentence (user, 27.11: «эй пи ай», «си ай си ди»).
LETTER_NAMES = {"A": "эй", "B": "би", "C": "си", "D": "ди", "E": "и", "F": "эф", "G": "джи", "H": "эйч", "I": "ай",
                "J": "джей", "K": "кей", "L": "эл", "M": "эм", "N": "эн", "O": "оу", "P": "пи", "Q": "кью", "R": "ар",
                "S": "эс", "T": "ти", "U": "ю", "V": "ви", "W": "дабл-ю", "X": "экс", "Y": "уай", "Z": "зед"}
_ACRONYM = re.compile(r"(?<![A-Za-z0-9])[A-Z]{2,6}(?:/[A-Z]{2,6})*(?![A-Za-z0-9])")


_ROMAN = re.compile(r"^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")
_ROMAN_VALUE = {"M": 1000, "D": 500, "C": 100, "L": 50, "X": 10, "V": 5, "I": 1}


def _roman(token):
    if not token or not _ROMAN.match(token):
        return None
    total = 0
    for a, b in zip(token, token[1:] + " "):
        value = _ROMAN_VALUE[a]
        total += -value if b != " " and _ROMAN_VALUE[b] > value else value
    return total


_CAPS_WORDS = None


def _caps_words():
    """All-caps tokens of 4-6 letters read as English words at synthesis (ATLAS, UNIX): caps_words.json from
    artifacts/acronyms/build.py (single-stress words of the dizione lexicon)."""
    global _CAPS_WORDS
    if _CAPS_WORDS is None:
        with gzip.open(Path(__file__).with_name("data") / "caps_words.json.gz", "rt", encoding="utf-8") as f:
            _CAPS_WORDS = frozenset(json.load(f))
    return _CAPS_WORDS


def russian_letter_names(text, words=False):
    """In a sentence with Cyrillic, a Roman numeral becomes digits (XIX → 19) and an all-caps Latin acronym (API,
    CI/CD, USB) becomes its Russian letter names (эй пи ай, си ай си ди, ю эс би); a sentence without Cyrillic is
    left alone, so English text keeps English letter names. The teacher prompt, the annotation and synthesis all read it this way.
    With ``words`` (synthesis, 29.11) a 4-6 letter token the English lexicon reads as a word stays a word (FCS ATLAS)."""
    if not _CYRILLIC.search(text):
        return text
    # A Roman numeral (XIX век, Пьер II) is a number in Russian; eSpeak then reads its digits as a word.
    # Only I, V, X, L: centuries and regnal numbers use them, while CD, CI, MD and the like are acronyms.
    text = re.sub(r"(?<![A-Za-z0-9/])[IVXL]+(?![A-Za-z0-9/])", lambda m: str(_roman(m[0])) if _roman(m[0]) else m[0], text)
    caps = _caps_words() if words else ()

    def spell(m):
        if len(m[0]) >= 4 and m[0].lower() in caps:
            return m[0].lower()
        return " ".join(LETTER_NAMES[ch] for ch in m[0] if ch != "/")
    return _ACRONYM.sub(spell, text)


# A one-letter preposition right before an English word ends its Russian piece, and eSpeak alone would read it as
# a letter name («в Windows» → «вэ»); it is the bare consonant of the following word.
_CLITICS = {"в": ("v",), "к": ("k",), "с": ("s",)}


def _clitic_before_english(part, result):
    words = re.findall(r"[а-яё]+", part.lower())
    if not words or words[-1] not in _CLITICS or not part.rstrip().lower().endswith(words[-1]) or not result.words:
        return result
    start, end = result.words[-1]
    symbols = result.symbols[:start] + _CLITICS[words[-1]] + result.symbols[end:]
    stress = result.stress[:start] + (0,) + result.stress[end:]
    spans = result.words[:-1] + ((start, start + 1),)
    return Phonemized(symbols, tuple(BILINGUAL_SYMBOL_TO_ID[x] for x in symbols), stress, result.unknown, spans, result.focus)


def phonemize_bilingual(text, accent_text, pronunciations):
    text = russian_letter_names(re.sub(r"\^\s+", "^", text), words=accent_text is None)
    if accent_text is not None:
        accent_text = russian_letter_names(accent_text)
    if not _ENGLISH_RUN.search(text):
        return _phonemize_v2(text, accent_text, pronunciations)
    marked = normalize_text(text)
    if accent_text is not None:
        marked = _v2_merge_accents(marked, normalize_text(accent_text)).replace("^", "")
    else:
        marked = re.sub(r"\^\s+", "^", marked)
    if not _CYRILLIC.search(marked):
        return _english(marked)

    symbols, stress, words, unknown, focus = [BOS], [0], [], [], None
    parts = _ENGLISH_RUN.split(marked)
    for index, part in enumerate(parts):
        if index % 2:
            result = _english(part)
            # "Apple Inc. и ...": an abbreviation's stop is no sentence end when the sentence goes on in small letters.
            if (part.endswith(".") and result.symbols[-2] == "." and index + 1 < len(parts)
                    and re.match(r"\s*[а-яёa-z0-9]", parts[index + 1])):
                result = replace(result, symbols=result.symbols[:-2] + result.symbols[-1:], stress=result.stress[:-2] + result.stress[-1:],
                                 ids=result.ids[:-2] + result.ids[-1:])
        elif _RUSSIAN_TEXT.search(part):
            result = _phonemize_v2(part, part if accent_text is not None else None, pronunciations)
            result = _clitic_before_english(part, result)
        else:
            for punct, symbol in chunks(part):
                if punct and symbols[-1] != symbol:
                    symbols.append(symbol)
                    stress.append(0)
            continue
        if symbols[-1] in _SPOKEN and result.symbols[1] in _SPOKEN:
            symbols.append(SP)
            stress.append(0)
        shift = len(symbols) - 1  # Each part carries its own BOS and EOS.
        symbols.extend(result.symbols[1:-1])
        stress.extend(result.stress[1:-1])
        unknown.extend(result.unknown)
        if focus is None and result.focus is not None:
            focus = len(words) + result.focus
        words.extend((start + shift, end + shift) for start, end in result.words)
    return _result(symbols, stress, words, unknown, focus)
