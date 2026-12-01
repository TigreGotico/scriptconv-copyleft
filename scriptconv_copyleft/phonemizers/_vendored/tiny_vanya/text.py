"""The Russian front end of Tiny Vanya: eSpeak NG phones with separate stress, word boundaries and pauses.

From tiny_vanya/text.py of Tiny Vanya 0.4.11 (huggingface.co/region23/tiny-vanya,
revision 7addfd545a8c4f17204cdf704f64538ededd68fa), Apache-2.0. Changes: only the
``espeak-ru-dialogs-v2`` path that ``espeak-ru-dizione-v1`` uses is kept; eSpeak NG
runs through espyak; digits are not spelled out (no num2words); the data loads
from ``data/*.json.gz``.
"""

from dataclasses import dataclass
import gzip
import json
from pathlib import Path
import re
import warnings
import threading
import unicodedata

ESPEAK_VOICE = "ru"
SEPARATOR = "_"
PAD, BOS, EOS, SP, UNK = "<pad>", "<bos>", "<eos>", "<sp>", "<unk>"
PUNCTUATION = (",", ".", "?", "!", ";", ":", '"', "'", "(", ")", "—", "…")

# Russian eSpeak labels compatible with the wav2vec2 phoneme recognizer.
# Keep IDs stable: checkpoints store this ordering.
CONSONANTS = tuple(
    "p b t d k ɡ f v s z ʃ ʒ x m n r l ɭ j ts tʃ dʒ ɕ "
    "pʲ bʲ tʲ dʲ kʲ ɡʲ fʲ vʲ sʲ nʲ mʲ rʲ ɭʲ xʲ tʃʲ dʒʲ tsʲ ʒʲ ʂ ʐ tɕ ʑ "
    "h θ ð ŋ ɹ w".split()
)
VOWELS = ('u"', 'ɪ^') + tuple("a ɑ ɐ ə ɛ e i ɪ y ɨ o ɔ ɵ u ʊ ʌ ja ju æ iː uː eɪ aɪ ɔɪ aʊ oʊ əʊ ɑː ɜː ɚ".split())
PHONES = CONSONANTS + VOWELS
SYMBOLS = (PAD, BOS, EOS, SP, UNK) + PUNCTUATION + PHONES
SYMBOL_TO_ID = {symbol: i for i, symbol in enumerate(SYMBOLS)}
PHONE_SET = frozenset(PHONES)
VOWEL_SET = frozenset(VOWELS)

# New phones are appended so every released checkpoint keeps its original IDs.
ENGLISH_VOWELS = tuple("ᵻ ɔː iə oː ɑːɹ ɔːɹ oːɹ ɪɹ ɛɹ ʊɹ aɪɚ aɪə əl".split())
ENGLISH_ADDITIONS = ("ɾ", "ʔ", "n̩") + ENGLISH_VOWELS
BILINGUAL_SYMBOLS = SYMBOLS + ENGLISH_ADDITIONS
BILINGUAL_SYMBOL_TO_ID = {symbol: i for i, symbol in enumerate(BILINGUAL_SYMBOLS)}
BILINGUAL_PHONE_SET = PHONE_SET.union(ENGLISH_ADDITIONS)
BILINGUAL_VOWEL_SET = VOWEL_SET.union(ENGLISH_VOWELS)

FALLBACK = {
    "g": ("ɡ",), "lʲ": ("ɭʲ",), "zʲ": ("z",), "ɫ": ("ɭ",), "ɕː": ("ɕ",),
    "t͡s": ("ts",), "t͡ʃ": ("tʃ",), "t͡ɕ": ("tɕ",), "d͡ʒ": ("dʒ",),
    "jɑ": ("ja",), "je": ("j", "e"), "jɛ": ("j", "ɛ"), "jɪ": ("j", "ɪ"),
    "ji": ("j", "i"), "jo": ("j", "o"), "jɵ": ("j", "ɵ"), "jʊ": ("j", "ʊ"),
    "oː": ("o",), "ɔː": ("ɔ",), "aː": ("ɑː",), "eː": ("e",),
    "ᵻ": ("ɪ",),
}
_QUOTES = str.maketrans({"«": '"', "»": '"', "„": '"', "“": '"', "”": '"', "’": "'",
                        "–": "—", "―": "—", "[": "(", "]": ")", "{": "(", "}": ")"})
_PUNCTUATION = frozenset(PUNCTUATION)
_STRESS = {"ˈ": 1, "ˌ": 2}
_G2P_LOCK = threading.Lock()
_G2P = None
_FLAG = re.compile(r"\([a-z-]+\)")
_DATA = Path(__file__).with_name("data")
_RUSSIAN_VOWELS = "аеёиоуыэюя"
_MARKED_VOWEL = re.compile(r"\+(?=[" + _RUSSIAN_VOWELS + r"])", re.I)
_ACUTE = re.compile(r"([" + _RUSSIAN_VOWELS + r"])\u0301", re.I)


class NothingToPronounce(ValueError):
    """Text has no pronounceable characters."""


@dataclass(frozen=True)
class Phonemized:
    symbols: tuple
    ids: tuple
    stress: tuple
    unknown: tuple
    words: tuple = ()       # v2: (start, end) token span of each written word, in text order
    focus: int = None       # v2: index into ``words`` of the word marked "^" (question focus), if any

    def __len__(self):
        return len(self.ids)


def _load(name):
    with gzip.open(_DATA / f"{name}.json.gz", "rt", encoding="utf-8") as f:
        return json.load(f)


def _espeak(texts):
    """eSpeak NG ru phones of each text: phones joined by SEPARATOR, words by a space, language flags removed."""
    from espyak import G2P
    global _G2P
    if _G2P is None:
        _G2P = G2P(ESPEAK_VOICE)
    return [" ".join(_FLAG.sub("", _G2P.phonemize(text, separator=SEPARATOR)).split()) for text in texts]


def normalize_text(text):
    text = unicodedata.normalize("NFC", text).translate(_QUOTES)
    text = re.sub(r"\.{3,}", "…", text)
    text = re.sub(r"-{2,}|\s-\s", " — ", text)
    return re.sub(r"\s+", " ", text).strip()


def chunks(text):
    start = 0
    for i, char in enumerate(text):
        if char not in _PUNCTUATION:
            continue
        before = text[i - 1] if i else ""
        after = text[i + 1] if i + 1 < len(text) else ""
        if char in ".,:" and before.isdigit() and after.isdigit():
            continue
        if char == "'" and before.isalpha() and after.isalpha():
            continue
        if text[start:i].strip():
            yield False, text[start:i].strip()
        yield True, char
        start = i + 1
    if text[start:].strip():
        yield False, text[start:].strip()


def word_phones(raw_word):
    for unit in raw_word.split(SEPARATOR):
        level = next((_STRESS[c] for c in unit if c in _STRESS), 0)
        phone = "".join(c for c in unit if c not in _STRESS and unicodedata.category(c) != "Cf")
        if not phone:
            continue
        mapped = (phone,) if phone in PHONE_SET else FALLBACK.get(phone)
        carrier = next((i for i, p in enumerate(mapped or ()) if p in VOWEL_SET), 0)
        yield phone, mapped, carrier, level


def word_stress(raw_word):
    vowels = [level if index == carrier else 0 for _, mapped, carrier, level in word_phones(raw_word)
              for index, phone in enumerate(mapped or ()) if phone in VOWEL_SET]
    return len(vowels), next((str(i) for i, stress in enumerate(vowels, 1) if stress == 1), None)


class UnresolvedAccentWarning(UserWarning):
    """A + mark the front end could not apply at synthesis; the word is read with eSpeak's stress."""


class UnsupportedAccent(ValueError):
    """An explicit accent cannot be represented without inventing a pronunciation."""


_V2_WORD = re.compile(r"(?:\+?[а-яёa-z](?:\u0301)?)+(?:-(?:\+?[а-яёa-z](?:\u0301)?)+)*|[0-9]+", re.I)
_V2_SUFFIXES = frozenset(("то", "нибудь", "либо"))


def _v2_parse(word):
    spelling, marks, vowel_index, before = [], [], 0, False
    for char in word.lower():
        if char == "+":
            if before:
                raise UnsupportedAccent(f"повторный знак ударения: {word!r}")
            before = True
        elif char == "\u0301":
            if before or not spelling or spelling[-1] not in _RUSSIAN_VOWELS:
                raise UnsupportedAccent(f"ударение стоит не над гласной: {word!r}")
            marks.append(vowel_index)
        else:
            if before and char not in _RUSSIAN_VOWELS:
                raise UnsupportedAccent(f"знак + стоит не перед гласной: {word!r}")
            spelling.append(char)
            if char in _RUSSIAN_VOWELS:
                vowel_index += 1
                if before:
                    marks.append(vowel_index)
            before = False
    if before or len(marks) != len(set(marks)):
        raise UnsupportedAccent(f"неверная разметка ударения: {word!r}")
    return "".join(spelling), marks


def _v2_remove_stress(raw):
    return raw.translate(str.maketrans("", "", "ˈˌ"))


def _v2_word_stress(raw, expected):
    vowels = [(phone, level if i == carrier else 0)
              for original, mapped, carrier, level in word_phones(raw)
              for i, phone in enumerate(mapped or ()) if phone in VOWEL_SET]
    # eSpeak emits ɪ^ for some soft signs. It is in the model's legacy
    # inventory, but does not correspond to a written Russian vowel.
    without_soft_sign = [(phone, level) for phone, level in vowels if phone != "ɪ^"]
    if len(vowels) != expected and len(without_soft_sign) == expected:
        vowels = without_soft_sign
    return len(vowels), next((str(i) for i, (_, level) in enumerate(vowels, 1) if level == 1), None)


# Moving a stress the user marked with "+" when the table has no such variant (synthesis only): how eSpeak NG ru
# writes each vowel letter by its place to the stress ("S", "P1" first pretonic, "P" earlier, "A" after; "$" word end)
# and the letter before it, learnt from the table (artifacts/restress/learn.py; 99.7 % exact on 2160 table words).
_RESTRESS = {"а|A":"ʌ","а|A$":"a","а|A$|C":"a","а|A$|V":"a","а|A$|Ж":"a","а|A$|Ч":"ʌ","а|A|C":"ʌ","а|A|V":"ʌ","а|A|Ж":"ʌ","а|A|Ч":"ʌ","а|P":"ʌ","а|P1":"a","а|P1|#":"a","а|P1|C":"a","а|P1|V":"a","а|P1|Ж":"a","а|P1|Ч":"a","а|P|#":"a","а|P|C":"ʌ","а|P|V":"ʌ","а|P|Ж":"ʌ","а|P|Ч":"ʌ","а|S":"ɑ","а|S$":"ɑ","а|S$|C":"ɑ","а|S$|V":"ɑ","а|S$|Ж":"ɑ","а|S$|Ч":"ɑ","а|S|#":"ɑ","а|S|C":"ɑ","а|S|V":"ɑ","а|S|Ж":"ɑ","а|S|Ч":"ɑ","е|A":"i","е|A$":"ɪ","е|A$|C":"i","е|A$|V":"ɪ","е|A$|Ж":"y","е|A$|Ч":"i","е|A$|ь":"ɪ","е|A|C":"i","е|A|V":"i","е|A|Ж":"y","е|A|Ч":"i","е|A|ь":"i","е|P":"i","е|P1":"i","е|P1|#":"ɪ","е|P1|C":"i","е|P1|V":"i","е|P1|Ж":"y","е|P1|Ч":"i","е|P1|ь":"i","е|P|#":"ɪ","е|P|C":"i","е|P|V":"i","е|P|Ж":"y","е|P|Ч":"i","е|P|ь":"i","е|S":"e","е|S$":"e","е|S$|C":"e","е|S$|Ж":"ɛ","е|S$|Ч":"e","е|S$|ь":"e","е|S|#":"e","е|S|C":"e","е|S|V":"e","е|S|Ж":"ɛ","е|S|Ч":"e","е|S|ь":"e","и|A":"i","и|A$":"ɪ","и|A$|C":"ɪ","и|A$|V":"ɪ","и|A$|Ж":"y","и|A$|Ч":"ɪ","и|A$|ь":"ɪ","и|A|C":"i","и|A|V":"i","и|A|Ж":"y","и|A|Ч":"i","и|A|ь":"i","и|P":"i","и|P1":"i","и|P1|#":"ɪ","и|P1|C":"i","и|P1|V":"i","и|P1|Ж":"y","и|P1|Ч":"i","и|P|#":"ɪ","и|P|C":"i","и|P|V":"i","и|P|Ж":"y","и|P|Ч":"i","и|S":"i","и|S$":"ɪ","и|S$|C":"ɪ","и|S$|V":"ɪ","и|S$|Ж":"y","и|S$|Ч":"ɪ","и|S$|ь":"ɪ","и|S|#":"ɪ","и|S|C":"i","и|S|V":"i","и|S|Ж":"y","и|S|Ч":"i","и|S|ь":"i","о|A":"ʌ","о|A$":"ʌ","о|A$|C":"ʌ","о|A$|V":"ʌ","о|A$|ь":"ʌ","о|A|C":"ʌ","о|A|V":"ʌ","о|A|Ж":"ʌ","о|P":"ʌ","о|P1":"ʌ","о|P1|#":"ʌ","о|P1|C":"ʌ","о|P1|V":"ʌ","о|P1|Ж":"ʌ","о|P|#":"ʌ","о|P|C":"ʌ","о|P|V":"ʌ","о|P|Ж":"ʌ","о|P|Ч":"ʌ","о|S":"o","о|S$":"o","о|S$|C":"o","о|S$|Ж":"o","о|S$|Ч":"o","о|S|#":"o","о|S|C":"o","о|S|V":"o","о|S|Ж":"o","о|S|Ч":"o","о|S|ь":"ɵ","у|A":"u","у|A$":"u","у|A$|C":"u","у|A$|V":"u","у|A$|Ж":"u","у|A$|Ч":"u","у|A|C":"u","у|A|V":"u","у|A|Ж":"u","у|A|Ч":"u","у|P":"u","у|P1":"u","у|P1|#":"u","у|P1|C":"u","у|P1|V":"u","у|P1|Ж":"u","у|P1|Ч":"u","у|P|#":"u","у|P|C":"u","у|P|V":"u","у|P|Ж":"u","у|P|Ч":"u","у|S":"u","у|S$":"u","у|S$|C":"u","у|S$|Ж":"u","у|S$|Ч":"u","у|S|#":"u","у|S|C":"u","у|S|V":"u","у|S|Ж":"u","у|S|Ч":"u","ы|A":"y","ы|A$":"y","ы|A$|C":"y","ы|A$|Ж":"y","ы|A|C":"y","ы|A|Ж":"y","ы|P":"y","ы|P1":"y","ы|P1|C":"y","ы|P1|Ж":"y","ы|P|C":"y","ы|S":"y","ы|S$":"y","ы|S$|C":"y","ы|S$|Ж":"y","ы|S|C":"y","ы|S|Ж":"y","э|A":"ɛ","э|A$":"ɛ","э|A$|V":"ɛ","э|A|C":"ɛ","э|A|V":"ɛ","э|P":"ɛ","э|P1":"ɛ","э|P1|#":"ɛ","э|P1|C":"ɛ","э|P1|V":"ɛ","э|P|#":"ɛ","э|P|C":"ɛ","э|P|V":"ɛ","э|S":"ɛ","э|S$":"ɛ","э|S$|C":"ɛ","э|S$|V":"ɛ","э|S|#":"ɛ","э|S|C":"ɛ","э|S|V":"ɛ","ю|A":"ju","ю|A$":"ju","ю|A$|C":"u\"","ю|A$|V":"ju","ю|A$|ь":"ju","ю|A|C":"u\"","ю|A|V":"ju","ю|P":"u\"","ю|P1":"u\"","ю|P1|#":"ju","ю|P1|C":"u\"","ю|P1|V":"ju","ю|P1|Ж":"u\"","ю|P1|ь":"ju","ю|P|#":"ju","ю|P|C":"u\"","ю|P|V":"ju","ю|S":"u\"","ю|S$":"u\"","ю|S$|C":"u\"","ю|S$|V":"ju","ю|S$|ь":"ju","ю|S|#":"ju","ю|S|C":"u\"","ю|S|V":"ju","ю|S|Ж":"u\"","ю|S|ь":"ju","я|A":"ja","я|A$":"ʌ","я|A$|C":"ʌ","я|A$|V":"ja","я|A$|Ч":"ʌ","я|A$|ь":"ja","я|A|C":"ʌ","я|A|V":"ja","я|A|ь":"ja","я|P":"ʌ","я|P1":"a","я|P1|#":"ja","я|P1|C":"a","я|P1|V":"ja","я|P1|ь":"ja","я|P|#":"ja","я|P|C":"ʌ","я|S":"ɑ","я|S$":"ɑ","я|S$|C":"ɑ","я|S$|V":"ja","я|S$|ь":"ja","я|S|#":"ja","я|S|C":"ɑ","я|S|V":"ja","я|S|ь":"ja","ё|P":"ʌ","ё|P1":"ʌ","ё|P1|C":"ʌ","ё|P|C":"ʌ","ё|S":"ɵ","ё|S$":"ɵ","ё|S$|V":"ɵ","ё|S$|ь":"ɵ","ё|S|#":"ɵ","ё|S|C":"ɵ","ё|S|V":"ɵ","ё|S|Ж":"o","ё|S|Ч":"ɵ","ё|S|ь":"ɵ"}
_RU_LETTER_VOWELS = "аеёиоуыэюя"


def _restress_keys(spelling, stress):
    keys, k = [], 0
    for j, char in enumerate(spelling):
        if char in _RU_LETTER_VOWELS:
            place = ("S" if k == stress else "P1" if k == stress - 1 else "P" if k < stress else "A") + ("$" if j == len(spelling) - 1 else "")
            before = spelling[j - 1] if j else None
            kind = ("#" if before is None else "V" if before in _RU_LETTER_VOWELS else "ь" if before in "ьъ" else
                    "Ж" if before in "жшц" else "Ч" if before in "чщй" else "C")
            keys.append((f"{char}|{place}|{kind}", f"{char}|{place}"))
            k += 1
    return keys


def _restress(spelling, raw, current, desired):
    """raw with the stress moved from vowel `current` (1-based) to `desired`, or None when the vowels do not line up."""
    units = raw.split(SEPARATOR)
    slots = [i for i, unit in enumerate(units) if unit.lstrip("ˈˌ") in VOWEL_SET]
    old, new = _restress_keys(spelling, int(current) - 1), _restress_keys(spelling, int(desired) - 1)
    if len(slots) != len(new):
        return None
    guess = lambda key: _RESTRESS.get(key[0]) or _RESTRESS.get(key[1])
    for (was, _), key, i in zip(old, new, slots):
        phone, secondary = units[i].lstrip("ˈˌ"), units[i].startswith("ˌ")
        touched = "|S" in was or "|S" in key[0]
        # eSpeak's own exceptions (hard е in loanwords, iotated я/ю) stay where the stress does not reach the vowel
        if was != key[0] and phone not in ("ja", "ju") and (touched or phone == guess((was, was.rsplit("|", 1)[0]))):
            phone = guess(key) or phone
        units[i] = ("ˈ" if "|S" in key[0] else "ˌ" if secondary else "") + phone
    return SEPARATOR.join(units)


def _v2_pronunciation(spelling, marks, raw, table, *, require_stress=False, synthesis=False):
    if len(marks) > 1:
        raise UnsupportedAccent(f"несколько основных ударений: {spelling!r}")
    desired = str(marks[0]) if marks else table["defaults"].get(spelling)
    if desired is None and not require_stress:
        return raw
    expected = sum(char in _RUSSIAN_VOWELS for char in spelling)
    vowels, current = _v2_word_stress(raw, expected)
    if desired is None and expected == 1:
        desired = "1"
    if desired is None:
        if current is not None:
            return raw
        raise UnsupportedAccent(f"не удалось определить ударение основы {spelling!r}")
    if vowels == expected and current == desired:
        return raw
    variant = table["variants"].get(spelling, {}).get(desired) or _stress_variants().get(spelling, {}).get(desired)
    if variant is not None and " " not in variant and word_stress(variant)[1] == desired:
        return variant
    if vowels == expected == 1 and desired == "1":
        units = _v2_remove_stress(raw).split(SEPARATOR)
        for i, unit in enumerate(units):
            if any(phone in VOWEL_SET for phone in (next(word_phones(unit))[1] or ())):
                units[i] = "ˈ" + unit
                return SEPARATOR.join(units)
    if synthesis and (marks or require_stress) and vowels == expected and current is not None:
        if (moved := _restress(spelling, raw, current, desired)) is not None:
            return moved
    if synthesis and marks:
        # A script reading long text should not stop on one word: read it as eSpeak does and say so (01.12).
        warnings.warn(f"ударение не поставлено, слово прочитано как в eSpeak: {spelling!r} (гласная {desired})",
                      UnresolvedAccentWarning, stacklevel=2)
        return raw
    if marks or require_stress:
        raise UnsupportedAccent(f"нет проверенного произношения {spelling!r} с ударением на гласной {desired}")
    return raw


def _v2_compound(word, raw, pronunciations, raw_for, *, corpus_labels):
    parts = word.split("-")
    parsed = [_v2_parse(part) for part in parts]
    spellings = [part[0] for part in parsed]
    if len(parts) == 2 and spellings == ["из", "за"]:
        # A compound preposition is unstressed in running speech.
        if not corpus_labels and any(marks for _, marks in parsed):
            raise UnsupportedAccent("явное ударение на предлоге 'из-за' не поддерживается")
        return _v2_remove_stress(raw)
    suffix = spellings[-1] if len(parts) > 1 and spellings[-1] in _V2_SUFFIXES else None
    prefix = len(parts) > 1 and spellings[0] == "кое"
    if not suffix and not prefix:
        spelling, marks = _v2_parse(word)
        split = None if corpus_labels else _compound_split(spelling, pronunciations)
        head_vowels = sum(ch in _RUSSIAN_VOWELS for ch in split[0]) if split else 0
        if split and (not marks or len(marks) == 1 and marks[0] > head_vowels):
            head, rest = split
            return SEPARATOR.join([_v2_remove_stress(raw_for(head)),
                                   _v2_pronunciation(rest, [m - head_vowels for m in marks], raw_for(rest), pronunciations, synthesis=True)])
        if not corpus_labels and not _v2_known(spelling, pronunciations) and (form := _stress_forms().get(spelling)):
            if not marks or (len(marks) == 1 and word_stress(form)[1] == str(marks[0])):
                return form
        return _v2_pronunciation(spelling, marks, raw, pronunciations, synthesis=not corpus_labels)
    start, end = int(prefix), len(parts) - int(bool(suffix))
    if end - start != 1:
        raise UnsupportedAccent(f"неподдерживаемое дефисное слово: {word!r}")
    base, base_marks = parsed[start]
    if prefix and parsed[0][1]:
        raise UnsupportedAccent(f"основное ударение на приставке кое- не поддерживается: {word!r}")
    if suffix and parsed[-1][1]:
        # Dialogs contains duplicate marks such as чт+о-т+о; the linguistic
        # primary is the stem. Do not silently override an explicit user input.
        if not (corpus_labels and base_marks):
            raise UnsupportedAccent(f"ударение на частице -{suffix} не поддерживается: {word!r}")
    # Preserve the contextual eSpeak output when it already has a single
    # primary stress on the stem, including the requested explicit accent.
    expected = sum(ch in _RUSSIAN_VOWELS for ch in "".join(spellings))
    vowels = [(phone, level if i == carrier else 0)
              for _, mapped, carrier, level in word_phones(raw)
              for i, phone in enumerate(mapped or ()) if phone in VOWEL_SET]
    if len(vowels) != expected:
        filtered = [(phone, level) for phone, level in vowels if phone != "ɪ^"]
        if len(filtered) == expected:
            vowels = filtered
    prefix_count = sum(ch in _RUSSIAN_VOWELS for ch in spellings[0]) if prefix else 0
    base_count = sum(ch in _RUSSIAN_VOWELS for ch in base)
    primary = [i for i, (_, level) in enumerate(vowels, 1) if level == 1]
    if len(vowels) == expected and len(primary) == 1 and prefix_count < primary[0] <= prefix_count + base_count:
        if not base_marks or primary[0] - prefix_count == base_marks[0]:
            return raw
    main = _v2_pronunciation(base, base_marks, raw_for(base), pronunciations, require_stress=True,
                             synthesis=not corpus_labels)
    result = []
    if prefix:
        result.append(_v2_remove_stress(raw_for("кое")))
    result.append(main)
    if suffix:
        # eSpeak normally reduces the vowel of an unstressed -то in compounds.
        result.append("t_ʌ" if suffix == "то" else _v2_remove_stress(raw_for(suffix)))
    return SEPARATOR.join(result)


def _v2_merge_accents(text, accent_text):
    """Transfer accent positions, keeping spelling and punctuation from text."""
    plain_words = list(_V2_WORD.finditer(text))
    marked_words = list(_V2_WORD.finditer(accent_text))
    if len(plain_words) != len(marked_words):
        raise UnsupportedAccent("текст и текст с ударениями не совпадают")
    pieces, end = [], 0
    for plain, marked in zip(plain_words, marked_words):
        spelling, existing = _v2_parse(plain.group())
        annotated, marks = _v2_parse(marked.group())
        if spelling.replace("ё", "е") != annotated.replace("ё", "е"):
            raise UnsupportedAccent("текст и текст с ударениями не совпадают")
        if existing and existing != marks:
            raise UnsupportedAccent(f"конфликт ударений в слове {spelling!r}")
        original_spelling = _MARKED_VOWEL.sub("", _ACUTE.sub(r"\1", plain.group()))
        vowel_index, rebuilt = 0, []
        for char, annotated_char in zip(original_spelling, annotated, strict=True):
            # ё supplied in either source disambiguates an otherwise optional е.
            if char.lower() == "е" and annotated_char == "ё":
                char = "Ё" if char.isupper() else "ё"
            if char.lower() in _RUSSIAN_VOWELS:
                vowel_index += 1
                if vowel_index in marks:
                    rebuilt.append("+")
            rebuilt.append(char)
        pieces.extend((text[end:plain.start()], "".join(rebuilt)))
        end = plain.end()
    pieces.append(text[end:])
    return "".join(pieces)


# Phones eSpeak emits for English and other foreign words that never occur in the Russian training corpus:
# synthesis replaces them with the nearest phones the model learned (Windows -> виндоуз). The stress stays on
# the first vowel of the replacement.
_SPEAKABLE = {
    "eɪ": ("ɛ", "j"), "aɪ": ("a", "j"), "ɔɪ": ("o", "j"), "aʊ": ("a", "u"), "oʊ": ("o", "u"), "əʊ": ("o", "u"),
    "iː": ("i",), "uː": ("u",), "ɑː": ("ɑ",), "ɜː": ("ɵ",), "ɚ": ("ʌ", "r"), "æ": ("ɛ",), "ʊ": ("u",),
    "ɔ": ("o",), "ɐ": ("ʌ",), "ɨ": ("y",), "l": ("ɭ",), "tʃ": ("tʃʲ",), "dʒ": ("d", "ʒ"), "dʒʲ": ("d", "ʒ"),
    "xʲ": ("x",), "tsʲ": ("ts",), "ʒʲ": ("ʒ",), "ʂ": ("ʃ",), "ʐ": ("ʒ",), "tɕ": ("tʃʲ",), "h": ("x",),
    "θ": ("s",), "ð": ("z",), "ŋ": ("n", "ɡ"), "ɹ": ("r",), "w": ("v",),
    # English phones eSpeak emits outside the model's inventory (they were "нет фонем в словаре" before 28.11).
    "ɒ": ("o",), "əl": ("ʌ", "ɭ"), "iə": ("i", "ʌ"), "eə": ("ɛ", "ʌ"), "aɪə": ("a", "j", "ʌ"), "ʊə": ("u", "ʌ"),
    "iːː": ("i",),
}


def _speakable(mapped, carrier):
    out, at = [], 0
    for i, phone in enumerate(mapped):
        replacement = _SPEAKABLE.get(phone, (phone,))
        if i == carrier:
            at = len(out) + next((k for k, p in enumerate(replacement) if p in VOWEL_SET), 0)
        out.extend(replacement)
    return tuple(out), at


# Currency signs before or after an amount: "$906 тысяч" -> "906 тысяч долларов" (eSpeak would read the sign
# first and drop the agreement).
_CURRENCY = {"$": ("доллар", "доллара", "долларов"), "€": ("евро", "евро", "евро"),
             "£": ("фунт", "фунта", "фунтов"), "₽": ("рубль", "рубля", "рублей")}
_MULTIPLIER = {"тыс": ("тысяча", "тысячи", "тысяч"), "тысяч": None, "млн": ("миллион", "миллиона", "миллионов"),
               "миллион": None, "млрд": ("миллиард", "миллиарда", "миллиардов"), "миллиард": None}
_AMOUNT = r"(\d+(?:[  ]\d{3})*(?:[.,]\d+)?)"
_SCALE = r"(?:\s+(тыс\.?|тысяч[аи]?|млн\.?|миллион(?:а|ов)?|млрд\.?|миллиард(?:а|ов)?))?"
_CURRENCY_BEFORE = re.compile(r"([$€£₽])\s?" + _AMOUNT + _SCALE + r"(?![\w])")
_CURRENCY_AFTER = re.compile(_AMOUNT + _SCALE + r"\s?([$€£₽])")


def _plural(number, forms):
    if re.search(r"[.,]", number):
        return forms[1]
    n = int(re.sub(r"\D", "", number) or 0)
    if n % 10 == 1 and n % 100 != 11:
        return forms[0]
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return forms[1]
    return forms[2]


def _spoken_amount(number, scale, sign):
    number = re.sub(r"[  ]", "", number)
    words = [number]
    if scale:
        key = scale.rstrip(".").lower()
        forms = _MULTIPLIER.get(key) or _MULTIPLIER[next(k for k in ("тыс", "млн", "млрд") if _MULTIPLIER[k][2].startswith(key[:4]))]
        words.append(_plural(number, forms))
        words.append(_CURRENCY[sign][2])
    else:
        words.append(_plural(number, _CURRENCY[sign]))
    return " ".join(words)


def _v2_spoken_currency(text):
    text = _CURRENCY_BEFORE.sub(lambda m: _spoken_amount(m[2], m[3], m[1]), text)
    return _CURRENCY_AFTER.sub(lambda m: _spoken_amount(m[1], m[2], m[3]), text)


# Greek letters (α-углерода, β-каротин, π) are read by their Russian names at synthesis; eSpeak would switch language.
_GREEK = {"α": "альфа", "β": "бета", "γ": "гамма", "δ": "дельта", "ε": "эпсилон", "ζ": "дзета", "η": "эта", "θ": "тета", "ι": "йота", "κ": "каппа", "λ": "лямбда", "μ": "мю", "ν": "ню", "ξ": "кси", "ο": "омикрон", "π": "пи", "ρ": "ро", "σ": "сигма", "ς": "сигма", "τ": "тау", "υ": "ипсилон", "φ": "фи", "χ": "хи", "ψ": "пси", "ω": "омега"}



def _v2_spoken_greek(text):
    return re.sub("[" + "".join(_GREEK) + "]", lambda m: _GREEK[m[0]], re.sub("[" + "".join(_GREEK).upper() + "]",
                  lambda m: _GREEK[m[0].lower()], text))


_HOMOGRAPH_DEFAULTS = None


def _homograph_defaults():
    """Stress of words the pronunciation table lists with several stresses but no default, for unmarked
    input: the reading RUAccent chose most often in context across the training texts
    (``homograph_defaults.json``: default vowel, its share, occurrences)."""
    global _HOMOGRAPH_DEFAULTS
    if _HOMOGRAPH_DEFAULTS is None:
        _HOMOGRAPH_DEFAULTS = {word: item["default"] for word, item in
                               _load("homograph_defaults").items()}
    return _HOMOGRAPH_DEFAULTS


def _v2_known(spelling, table):
    return spelling in table["defaults"] or spelling in table["variants"]


# eSpeak stresses the first part of such compounds (видео́играми, а́удиокнига). At synthesis a word the table does not
# know, made of one of these and a word it knows with one stress, is read as the unstressed prefix followed by that
# word (видеои́грами, аудиокни́га); eSpeak cannot move the stress of a word it does not know.
_COMPOUND_PREFIXES = ("видео", "аудио", "радио", "фото", "медиа", "стерео")


def _compound_split(spelling, table):
    """(prefix, word) for a prefix compound outside the table, or None."""
    if _v2_known(spelling, table):
        return None
    for prefix in _COMPOUND_PREFIXES:
        rest = spelling[len(prefix):]
        if spelling.startswith(prefix) and len(rest) >= 3 and rest in table["defaults"]:
            return prefix, rest
    return None


_STRESS_FORMS = None


def _stress_forms():
    """Synthesis-only eSpeak phonemes for word forms outside the table whose eSpeak stress is wrong (саундтрека):
    {word: raw}, compiled with the table's eSpeak sources and RUAccent stress (artifacts/forms/)."""
    global _STRESS_FORMS
    if _STRESS_FORMS is None:
        _STRESS_FORMS = _load("stress_forms")
    return _STRESS_FORMS


_STRESS_VARIANTS = None
_YO_WORDS = None


def _yo_words():
    """Words that exist only with ё, keyed by their е spelling (елку -> ёлку): RUAccent's ё dictionary (MIT), kept
    where eSpeak reads the two spellings differently (artifacts/yo/build.py). Synthesis only."""
    global _YO_WORDS
    if _YO_WORDS is None:
        dotted = _load("yo_words")
        _YO_WORDS = {word.replace("ё", "е"): word for word in dotted}
    return _YO_WORDS


def _stress_variants():
    """Stress options the table lacks for homographs the context classifier handles (замка́, за́мке):
    {word: {stress: raw}}, compiled like the table (artifacts/homographs2/compile_variants.py)."""
    global _STRESS_VARIANTS
    if _STRESS_VARIANTS is None:
        _STRESS_VARIANTS = _load("stress_variants")
    return _STRESS_VARIANTS


_HOMOGRAPH_MODEL = None
_CONTEXT_WORD = re.compile(r"[а-яё]+")


def _homograph_model():
    """Per-word stress classifiers learnt from RUAccent's choices in context (artifacts/homographs/train.py):
    {word: {"classes": [vowel numbers], "weights": {feature: [score per class]}}}."""
    global _HOMOGRAPH_MODEL
    if _HOMOGRAPH_MODEL is None:
        _HOMOGRAPH_MODEL = _load("homograph_model")
    return _HOMOGRAPH_MODEL


def _context_stress(entry, words, i):
    """The stressed vowel number the classifier picks for words[i] (features as in artifacts/homographs/train.py:
    scheme 1 the neighbours and their endings, scheme 2 word beginnings near the word)."""
    features = ["b"]
    scheme = entry.get("scheme", 1)
    for k in (-2, -1, 1, 2):
        j = i + k
        w = words[j] if 0 <= j < len(words) else ("^" if j < 0 else "$")
        if scheme == 1:
            features.append(f"{k}={w}")
            if len(w) > 3:
                features.append(f"{k}s={w[-3:]}")
        else:
            features.append(f"{k}={w[:4]}")
    if scheme == 2:
        features.extend(sorted({f"c={words[j][:4]}" for j in range(max(0, i - 4), min(len(words), i + 5))
                                if j != i and len(words[j]) > 2}))   # sorted: the same sum order as the browser
    scores = [0.0] * len(entry["classes"])
    for f in features:
        for c, value in enumerate(entry["weights"].get(f, ())):
            scores[c] += value
    return entry["classes"][max(range(len(scores)), key=lambda c: (scores[c], -c))]


# eSpeak NG ru writes н and л hard before a consonant and at the end of a word even after ь (день -> dʲen,
# сколько -> skoɭkʌ, банька = банка); the model knows nʲ and ɭʲ from other positions. Synthesis only (30.11): the
# corpus annotation keeps eSpeak's phones, so the front-end fingerprint is unchanged.
_SOFT_NL = {"н": ("n", "nʲ"), "л": ("ɭ", "ɭʲ")}


def _soft_nl(spelling, raw):
    if "ь" not in spelling or len(raw.split()) != 1:
        return raw
    units = raw.split(SEPARATOR)
    letters = spelling.lower()
    for letter, (hard, soft) in _SOFT_NL.items():
        where = [i for i, ch in enumerate(letters) if ch == letter]
        phones = [k for k, unit in enumerate(units) if unit.lstrip("ˈˌ") in (hard, soft)]
        # Letters and phones pair up only when eSpeak kept every one (солнце has a silent л: left alone).
        if len(where) != len(phones):
            continue
        for i, k in zip(where, phones):
            if letters[i + 1:i + 2] == "ь" and units[k].lstrip("ˈˌ") == hard:
                units[k] = units[k][:len(units[k]) - len(hard)] + soft
    return SEPARATOR.join(units)


# «стоит» before an infinitive, a price or «ли»/«того» is сто́ит (стоит указать, стоит денег); the context
# classifier often says стои́т there. Synthesis only (30.11).
_STOIT = re.compile(r"(?<![а-яё+\u0301-])(стоит)(?=\s+(?:ли|того|денег|дорого|дешево|дёшево|копеек|рубл[ейяь]+|доллар[а-яё]*|евро|"
                    r"тысяч[а-яё]*|миллион[а-яё]*|(?:[а-яё]+\s+){0,2}(?!(?:пять|шесть|девять|десять|[а-яё]+дцать)(?![а-яё]))[а-яё]+(?:ть|ти|чь)(?:ся|сь)?)(?![а-яё]))", re.I)

_STOIT_PRICE = re.compile(r"(?<![а-яё])(сколько\s+(?:[а-яё]+\s+)?)(стоит)(?![а-яё+\u0301])", re.I)


def _v2_inference_hints(text, table):
    """Unmarked text only (synthesis, not corpus annotation). Restores ё where the table knows the word
    only with ё (ребенка -> ребёнка) or RUAccent's ё dictionary has it (елку -> ёлку), and marks the usual stress of table homographs that have no default
    (стороны -> сторон+ы). Words the writer marked keep their marks."""
    text = _STOIT.sub(lambda m: m[1][:2] + "+" + m[1][2:], text)
    text = _STOIT_PRICE.sub(lambda m: m[1] + m[2][:2] + "+" + m[2][2:], text)
    homographs, model = _homograph_defaults(), _homograph_model()
    clean = re.sub(r"[+\u0301^]", "", text.lower())
    context = _CONTEXT_WORD.findall(clean)

    def fix(match):
        word = match.group()
        if "+" in word or "\u0301" in word or "-" in word:
            return word
        spelling = word.lower()
        if spelling == "всем" and re.search(r"(?<![\w-])(?:о|обо) \^?$", text[:match.start()], re.I):
            return word[:2] + ("Ё" if word[2].isupper() else "ё") + word[3:]
        if "е" in spelling and not _v2_known(spelling, table):
            for i, char in enumerate(spelling):
                if char == "е" and _v2_known(spelling[:i] + "ё" + spelling[i + 1:], table):
                    word = word[:i] + ("Ё" if word[i].isupper() else "ё") + word[i + 1:]
                    spelling = word.lower()
                    break
            else:
                if (dotted := _yo_words().get(spelling)) is not None:   # ёлку, мёд: words that exist only with ё
                    i = dotted.index("ё")
                    word = word[:i] + ("Ё" if word[i].isupper() else "ё") + word[i + 1:]
                    spelling = dotted
        if spelling in model and "ё" not in spelling:
            # The word's own context decides (за́мок / замо́к); position among the plain Cyrillic words of the text.
            position = len(_CONTEXT_WORD.findall(re.sub(r"[+\u0301^]", "", text[:match.start()].lower())))
            vowel = _context_stress(model[spelling], context, position) if position < len(context) else None
        else:
            vowel = homographs.get(spelling)
            if spelling in table["defaults"]:
                vowel = None
        if vowel is None or "ё" in spelling:
            return word
        count = 0
        for i, char in enumerate(spelling):
            if char in _RUSSIAN_VOWELS:
                count += 1
                if str(count) == vowel:
                    return word[:i] + "+" + word[i:]
        return word

    return _V2_WORD.sub(fix, text)


_DASH_CONJUNCTIONS = frozenset(("а", "и", "но", "да", "или", "же"))


def _short_before_dash(pieces, word_lists, n):
    """A dash right after a single one-syllable word ("Я — врач", "Он — учитель") keeps no pause: after so short
    a subject the user heard the semicolon pause as too long."""
    if n == 0 or pieces[n - 1][0]:
        return False
    words = list(word_lists[n - 1])
    while len(words) > 1 and _v2_parse(words[0])[0] in _DASH_CONJUNCTIONS:     # "а он — учитель"
        words.pop(0)
    return len(words) == 1 and sum(ch in _RUSSIAN_VOWELS for ch in _v2_parse(words[0])[0]) <= 1


def _phonemize_v2(text, accent_text, pronunciations):
    text = normalize_text(text)
    if accent_text is not None:
        marked = _v2_merge_accents(text, normalize_text(accent_text))
    else:
        marked = _v2_inference_hints((_v2_spoken_currency(_v2_spoken_greek(text))), pronunciations)
    focus = None
    if accent_text is None and "^" in marked:
        # "^" before a word marks the focus of a question (intonation.py); it is no sound of its own.
        at = marked.index("^")
        focus = len(_V2_WORD.findall(marked[:at].replace("^", "")))
        marked = marked.replace("^", "")
    pieces = list(chunks(marked))
    word_lists = [_V2_WORD.findall(piece) if not punct else [] for punct, piece in pieces]
    for punct, piece in pieces:
        if not punct and (re.search(r"\+(?![аеёиоуыэюя])", piece, re.I) or
                          re.search(r"(?<![аеёиоуыэюя])\u0301", piece, re.I)):
            raise UnsupportedAccent(f"некорректный знак ударения: {piece!r}")
    spellings = set()
    for words in word_lists:
        for word in words:
            spelling, marks = _v2_parse(word)
            spellings.add(spelling)
            spellings.update(spelling.split("-"))
            if accent_text is None and (split := _compound_split(spelling, pronunciations)):
                spellings.update(split)
    ordered = sorted(spellings)
    segments = [_MARKED_VOWEL.sub("", _ACUTE.sub(r"\1", piece)) for punct, piece in pieces if not punct]
    with _G2P_LOCK:
        raw_segments = iter(_espeak(segments))
        raw_words = _espeak(ordered)
    raw_by_word = dict(zip(ordered, raw_words, strict=True))
    symbols, stresses, unknown, spans = [BOS], [0], [], []
    for n, ((punct, piece), words) in enumerate(zip(pieces, word_lists)):
        if punct:
            if piece == "—" and accent_text is None and not _short_before_dash(pieces, word_lists, n):
                # The teacher read most dashes without a pause and the model learned that; a semicolon is the
                # clause mark it pauses at most reliably (0.3-0.5 s), with no change to the intonation.
                piece = ";"
            if symbols[-1] != piece:
                symbols.append(piece)
                stresses.append(0)
            continue
        contextual = next(raw_segments).split()
        # With numbers and some foreign words eSpeak may return a different
        # number of words. Keep corrections working via per-word fallback.
        if len(contextual) != len(words):
            contextual = [raw_by_word[_v2_parse(word)[0]] for word in words]
        for word, raw in zip(words, contextual):
            spelling, _ = _v2_parse(word)
            if accent_text is not None and "-" not in word:
                _, marks = _v2_parse(word)
                if marks and sum(ch in _RUSSIAN_VOWELS for ch in spelling) == 1:
                    # Dialogs marks essentially all monosyllables, including
                    # clitics. The mark is not a lexical stress distinction.
                    word = spelling
            raw = _v2_compound(word, raw, pronunciations, raw_by_word.__getitem__, corpus_labels=accent_text is not None)
            if accent_text is None:
                raw = _soft_nl(spelling, raw)
            start = len(symbols)
            for raw_word in raw.split():
                if symbols[-1] in PHONE_SET or symbols[-1] == UNK:
                    symbols.append(SP)
                    stresses.append(0)
                for phone, mapped, carrier, level in word_phones(raw_word):
                    if mapped is None and accent_text is None and phone in _SPEAKABLE:
                        replacement = _SPEAKABLE[phone]
                        mapped, carrier = replacement, next((i for i, p in enumerate(replacement) if p in VOWEL_SET), 0)
                    if mapped is None:
                        unknown.append(phone)
                        mapped = (UNK,)
                    elif accent_text is None:
                        mapped, carrier = _speakable(mapped, carrier)
                    symbols.extend(mapped)
                    stresses.extend(level if i == carrier else 0 for i in range(len(mapped)))
            if symbols[start:start + 1] == [SP]:
                start += 1
            spans.append((start, len(symbols)))
    if not any(symbol in PHONE_SET or symbol == UNK for symbol in symbols):
        raise NothingToPronounce("фонемизатор не нашёл произносимых слов")
    symbols.append(EOS)
    stresses.append(0)
    return Phonemized(tuple(symbols), tuple(SYMBOL_TO_ID[p] for p in symbols), tuple(stresses), tuple(unknown),
                      tuple(spans), focus if focus is not None and focus < len(spans) else None)


