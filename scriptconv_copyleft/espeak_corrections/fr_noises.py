"""The noises of a story, and the words that a voice draws out: "Brrr", "Pfff", "Nooon !".

espeak-ng spells a noise with no vowel letter by letter ("Pfff" is "p, e, f, f, f"), and reads a letter written three times
as English or as several vowels ("Nooon" is [nuːɒn], "Chuuut" is [ʃyyy]). It also reads some noises as other words are
written: "hihi" is [ji], and "pouet" has no [t].

The readings are those of the French Wiktionnaire (https://fr.wiktionary.org) and of the Trésor de la langue française
informatisé (TLFi, https://www.cnrtl.fr). A noise that is a held consonant there ("zzz" is [zː], "brrr" is [bʁː]) gets its
length mark from :func:`hold_noises`, as no spelling gives it.
"""
import re
from typing import Dict

# The noises, with each letter written once, and the spelling that espeak-ng reads as the noise.
_NOISES: Dict[str, str] = {
    "pf": "pfe", "pft": "pfte", "br": "bre", "gr": "gre", "pst": "pste", "hm": "hme", "mh": "hme", "ts": "tse", "ch": "che",
    "bz": "bze", "st": "psite", "chut": "chute", "ah": "ah", "oh": "oh", "eh": "hé", "uh": "heu", "arg": "arghe",
    "argh": "arghe", "bê": "bêhê", "col": "cool", "zom": "zoom", "bom": "boom",
    # TLFi, « euh », « peuh »: [ø], [pø]. Wiktionnaire, « meuh », « beuh »: [mø], [bø].
    "euh": "heu", "peuh": "peu", "meuh": "meu", "beuh": "beu",
    # Wiktionnaire: [ɲaʁk], [ups], [ɡlups], [pwɛt], [kliŋ], [kwa], [kʁwa], [ø.ʁe.ka].
    "niark": "gnarque", "gniark": "gnarque", "oups": "oupse", "gloups": "gloupse", "pouet": "pouète", "pouët": "pouète",
    "cling": "clinng", "coâ": "coua", "croa": "croua", "croâ": "croua", "eurêka": "euréka",
}
# The noises of one letter. Two of them are something else: "mm" is a unit, "zz" can be a name.
_LONG_NOISES: Dict[str, str] = {"m": "hme", "z": "zze", "s": "sse", "f": "pfe"}
# The noises that espeak-ng misreads also with no letter written twice.
_ALWAYS = frozenset("""
pst pft hm arg argh euh peuh meuh beuh niark gniark oups gloups pouet pouët cling coâ croa croâ eurêka
""".split())
_WORD = re.compile(r"(?<![\w'’@/.])[^\W\d_]+(?![\w@/]|[.'’]\w)")
# Capitals, and a well-formed number in any case with its ordinal ending: "XVIII", "xviii", "XVIIIe".
# A word of m alone is a noise.
_CAPITAL_ROMAN = re.compile(r"(?!M+$)[IVXLCDM]+")
_ROMAN = re.compile(r"(?!m+$)(?=[mdclxvi])m{0,3}(?:cm|cd|d?c{0,3})(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})"
                    r"(?:es?|[eè]?mes?)?", re.IGNORECASE)
# "SSSI", "AAAS". In four capitals of a word that is drawn out, as "NOOO", the long letter is seldom the first one.
_ACRONYM = re.compile(r"([A-Z])\1\1(?!\1)[A-Z]|IEEE")
_SAME = re.compile(r"([^\W\d_])\1+", re.IGNORECASE)
_THREE = re.compile(r"([^\W\d_])\1{2,}", re.IGNORECASE)
_VOWELS = "aàâeéèêëiîïoôuùûüyœ"
# "ZZZ !" and "MMM…" are noises, and "une note AAA" and "3 mm" are none.
_CRIED = re.compile(r"\s*(?:!|…|\.{2,})")
# "hihi" is [i.i] and "hi-han" is [i.ɑ̃] (Wiktionnaire). espeak-ng reads the first i as [j], but not in a word alone.
_HI = re.compile(r"(?<![\w'’-])(?:hi+-?)+(?:hi+|ha+n+s?)(?![\w'’])", re.IGNORECASE)
# The cry of the hen, [kɔt kɔt kɔ.dɛt] (Wiktionnaire). "codet" alone is another word, [kɔ.dɛ].
_HEN = re.compile(r"(?<![\w'’-])cot(?:[\s,!….-]*cot)*[\s,!….-]*(?:cot|codet)(?![\w'’])", re.IGNORECASE)
_HEN_WORDS = {"cot": "cotte", "codet": "codette"}
_NO_VOWEL = "pfe|pfte|bre|gre|pste|hme|tse|che|bze|zze|sse"
_TWICE = re.compile(rf"(?<![\w-])(?:{_NO_VOWEL})(?:-(?:{_NO_VOWEL}))+(?![\w-])")
# The spellings above whose consonant is held, and what espeak-ng gives for them.
_HELD_SPELLING = re.compile(r"(?<!\w)(?:bre|gre|hme|zze|sse)(?!\w)")
_HELD_SOUND = re.compile(r"(?<![\w\u0303-])(bʁ|ɡʁ|m|z|s)z?(?![\w\u0303-])")


def _after_number(text: str, start: int) -> bool:
    """Whether a number comes before *start* on the same line, with any spaces between: the "mm" of "3  mm" is a unit."""
    while start and text[start - 1].isspace() and text[start - 1] != "\n":
        start -= 1
    return start > 0 and text[start - 1].isdecimal()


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
    cried = _CRIED.match(match.string, match.end()) is not None
    after_number = _after_number(match.string, match.start())
    if low in ("hm", "mm") and (after_number or word.isupper() and not cried
                                or low == "mm" and not (cried or word == "Mm")):
        return word  # "3 mm", "MM. Dupont et Martin"
    if once in _LONG_NOISES and (cried and len(low) > 2 or low == "mm"):
        return _LONG_NOISES[once]
    if low == "www" or (word.isupper() and (_CAPITAL_ROMAN.fullmatch(word) or (len(word) < 4 and len(set(word)) == 1))):
        return word  # "Louis XIII", "une note AAA"
    if once in _NOISES:
        return _NOISES[once] if _NOISES[once] != low else word
    if once in _LONG_NOISES and len(low) > 2:
        return _LONG_NOISES[once]
    if _ROMAN.fullmatch(word) or _ACRONYM.fullmatch(word):
        return word  # "le XVIIIe siècle", "page xviii", "la SSSI"
    return _THREE.sub(_shorter, word)


def respell_noises(text: str) -> str:
    """*text* with its noises and its drawn-out words in a spelling that espeak-ng reads as French.

    >>> respell_noises("Brrr, il fait froid ! Nooon !")
    'bre, il fait froid ! Non !'
    >>> respell_noises("Louis XIII a une créée de 3 mm.")
    'Louis XIII a une créée de 3 mm.'
    >>> respell_noises("Hihihi ! Cot, cot, codet !")
    'Hi hi hi ! cotte, cotte, codette !'
    """
    text = _HI.sub(lambda cry: re.sub("(?<=i)-?(?=h)", " ", cry.group(), flags=re.IGNORECASE), text)
    text = _HEN.sub(lambda hen: re.sub("cot|codet", lambda word: _HEN_WORDS[word.group().lower()], hen.group(), flags=re.IGNORECASE), text)
    return _TWICE.sub(lambda match: match.group().replace("-", " "), _WORD.sub(_said, text))


def hold_noises(text: str, phonemes: str) -> str:
    """*phonemes*, which espeak-ng gave for the respelled *text*, with the length of each held consonant.

    >>> hold_noises("zze, bre !", "zz, bʁ!")
    'zː, bʁː!'
    """
    return _HELD_SOUND.sub(r"\1ː", phonemes) if _HELD_SPELLING.search(text) else phonemes
