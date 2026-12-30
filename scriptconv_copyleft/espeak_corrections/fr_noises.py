"""The noises of a story, and the words that a voice draws out: "Brrr", "Pfff", "Nooon !".

espeak-ng spells a noise with no vowel letter by letter ("Pfff" is "p, e, f, f, f"), and reads a letter written three times
as English or as several vowels ("Nooon" is [nuːɒn], "Chuuut" is [ʃyyy]).
"""
import re
from typing import Dict

# The noises, with each letter written once, and the spelling that espeak-ng reads as the noise.
_NOISES: Dict[str, str] = {
    "pf": "pfe", "pft": "pfte", "br": "breu", "gr": "greu", "pst": "psite", "hm": "heum", "mh": "heum", "ts": "tse", "ch": "che",
    "bz": "bze", "st": "psite", "chut": "chute", "ah": "ah", "oh": "oh", "eh": "hé", "uh": "euh", "euh": "euh", "arg": "arghe",
    "argh": "arghe", "bê": "bê", "col": "cool", "zom": "zoom", "bom": "boom",
}
# The noises of one letter. Two of them are something else: "mm" is a unit, "zz" can be a name.
_LONG_NOISES: Dict[str, str] = {"m": "heum", "z": "ze", "s": "sse", "f": "pfe"}
_ALWAYS = frozenset({"pst", "pft", "arg", "argh"})
_WORD = re.compile(r"(?<![\w'’@/.])[^\W\d_]+(?![\w@/]|[.'’]\w)")
_ROMAN = re.compile(r"[IVXLCDM]+")
_SAME = re.compile(r"([^\W\d_])\1+", re.IGNORECASE)
_THREE = re.compile(r"([^\W\d_])\1{2,}", re.IGNORECASE)
_VOWELS = "aàâeéèêëiîïoôuùûüyœ"


def _shorter(match: "re.Match[str]") -> str:
    """One letter for a run of three. A consonant between two vowels keeps two: "alllez" is "allez"."""
    letter, word, start, end = match.group(1), match.string, match.start(), match.end()
    between = 0 < start and end < len(word) and word[start - 1].lower() in _VOWELS and word[end].lower() in _VOWELS
    return letter if letter.lower() in _VOWELS or not between else letter * 2


def _said(match: "re.Match[str]") -> str:
    word = match.group()
    low = word.lower()
    once = _SAME.sub(r"\1", low)
    if once == low and once not in _ALWAYS:
        return word
    if low == "www" or (word.isupper() and (_ROMAN.fullmatch(word) or (len(word) < 4 and len(set(word)) == 1))):
        return word  # "Louis XIII", "une note AAA"
    if once in _NOISES:
        return _NOISES[once] if _NOISES[once] != low else word
    if once in _LONG_NOISES and len(low) > 2:
        return _LONG_NOISES[once]
    return _THREE.sub(_shorter, word)


def respell_noises(text: str) -> str:
    """*text* with its noises and its drawn-out words in a spelling that espeak-ng reads as French.

    >>> respell_noises("Brrr, il fait froid ! Nooon !")
    'breu, il fait froid ! Non !'
    >>> respell_noises("Louis XIII a une créée de 3 mm.")
    'Louis XIII a une créée de 3 mm.'
    """
    return _WORD.sub(_said, text)
