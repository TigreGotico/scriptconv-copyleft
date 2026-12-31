"""The noises of a story, and the words that a voice draws out: "Grrr", "Mmm", "Hahaha", "Nooo!".

espeak-ng spells a noise with no vowel letter by letter ("Shh" is "s, h, h"), and reads a letter written three times as
several vowels ("Nooo" is [nuːoʊ]). No spelling gives [ʃ], [s] or [z] alone, so ``en_words.tsv`` has those noises.

The readings are those of the English Wiktionary (https://en.wiktionary.org), the CMU Pronouncing Dictionary and the
dictionary of misaki. A noise that is a held consonant there ("shh" is [ʃː], "zzz" is [zː]) keeps its length mark.
"""
import re
from typing import Callable, Dict, List, Tuple, Union

# The noises, with each letter written once, and the spelling that espeak-ng reads, or that the word table has.
_NOISES: Dict[str, str] = {
    "sh": "shh", "br": "burr", "gr": "gurr", "hm": "hmm", "mh": "mmmm", "hmph": "hmph", "bz": "buzz",
    "pf": "pff", "pft": "pfft", "pst": "psst",
    "ah": "ah", "eh": "eh", "uh": "uh", "um": "um", "er": "er", "ew": "ew", "aw": "aw", "ow": "ow", "argh": "argh", "arg": "argh",
    "hey": "hey", "ek": "eek", "whe": "whee", "whoa": "whoa",
}
# The noises of one letter. Two of them are something else: "mm" is a unit, "zz" can be a name.
_LONG_NOISES: Dict[str, str] = {"m": "mmmm", "z": "zzzz", "s": "ssss"}  # "SSS" can be an acronym
_ALWAYS = frozenset({"pst", "pft", "hm", "sh"})
# The words with a double vowel that people draw out: "sweeet" is "sweet", and "nooo" is "no".
_DOUBLE = frozenset(re.sub(r"(.)\1+", r"\1", word) for word in """
good sweet soon cool boo moo too food wood room boom zoom vroom see free three
tree sleep deep keep need feel week green whee woo hoo look book moon spoon fool
school tooth poor door floor blood sheep creepy spooky yoo loony goose moose balloon kangaroo meeting
meet feet weed seed speech creep sweep street agree peep cheep hooray gee eek beep steep
queen smooth scoop hoot shoo tattoo asleep indeed bleed breeze freeze cheese sneeze
achoo atishoo cuckoo peekaboo phooey yahoo yippee yoohoo
""".split())
# The words that end in a double s.
_DOUBLE_S = frozenset("hiss kiss miss pass press guess bless dress loss boss less unless princess mess grass glass class cross stress fuss".split())
_WORD = re.compile(r"(?<![\w'’@/.])[^\W\d_]+(?![\w@/]|[.'’]\w)")
# Capitals, and a well-formed number in any case with its ordinal ending: "XVIII", "xviii", "XVIIIth".
# A word of m alone is a noise.
_CAPITAL_ROMAN = re.compile(r"(?!M+$)[IVXLCDM]+")
_ROMAN = re.compile(r"(?!m+$)(?=[mdclxvi])m{0,3}(?:cm|cd|d?c{0,3})(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})"
                    r"(?:th|rd|(?<!iii)(?:st|nd))?", re.IGNORECASE)
# "SSSI", "AAAS". In four capitals of a word that is drawn out, as "NOOO", the long letter is seldom the first one.
_ACRONYM = re.compile(r"([A-Z])\1\1(?!\1)[A-Z]|IEEE")
_SAME = re.compile(r"([^\W\d_])\1+", re.IGNORECASE)
_THREE = re.compile(r"([^\W\d_])\1{2,}", re.IGNORECASE)
_VOWELS = "aeiouy"
# "ZZZ!" and "MMM…" are noises, and "a grade of AAA" and "3 mm" are none.
_CRIED = re.compile(r"\s*(?:!|…|\.{2,})")
# A laugh of three or more, or the "hahah" of two. espeak-ng says [æ] and [ə] in "hahaha", and reads "ha-ha-ha" right.
_LAUGH = re.compile(r"(ha|ho|he)\1{2,}h?|(ha)hah")
_EVIL_LAUGH = re.compile(r"m[wu]a(?:ha){2,}h?")
_START, _END = r"(?<![\w'’@/.-])", r"(?![\w'’@/-])"


def _sung(match: "re.Match[str]") -> str:
    """The "la" of a song as [lɑː]: "la, la, la". "LA" twice can be the city."""
    song = match.group()
    many = len(re.findall("la", song, re.IGNORECASE))
    return song if song.isupper() and many < 3 else re.sub("la+", "lah", song, flags=re.IGNORECASE)


# The noises of more than one word or with a hyphen. espeak-ng says [læ] for "la", [boʊ] for "bow" and the letter m of
# "mm-hmm". Some of these spellings are in the word table, as espeak-ng has no spelling with their stress.
_PHRASES: List[Tuple["re.Pattern[str]", Union[str, Callable[["re.Match[str]"], str]]]] = [
    (re.compile(_START + r"(?:m+-?hm+|mm+ hm+)" + _END, re.IGNORECASE),
     lambda match: match.group() if _after_number(match.string, match.start()) else "mhm"),
    (re.compile(_START + r"m[wu]a+h*[\s-]+(?=ha+h?\b)", re.IGNORECASE), "mwah "),
    (re.compile(_START + r"tra((?:[\s-]*la+)+)(?!\w)", re.IGNORECASE),
     lambda match: "tra" + "-lah" * len(re.findall("la", match.group(1), re.IGNORECASE))),
    (re.compile(_START + r"(?:la){3,}(?!\w)", re.IGNORECASE), lambda match: "-".join(["lah"] * (len(match.group()) // 2))),
    (re.compile(_START + r"la+(?:[\s,!…-]+la+)+(?![\w'’])", re.IGNORECASE), _sung),
    (re.compile(_START + r"(?:tu[\s-]?|t[eo]-|too[\s-])whit" + _END, re.IGNORECASE), "tuwhit"),
    (re.compile(_START + r"(?:tu[\s-]?|t[eo]-|too[\s-])whoo+" + _END, re.IGNORECASE), "tuwhoo"),
    (re.compile(_START + r"bow(?=(?:[\s-]?wow)+s?" + _END + r")[\s-]?", re.IGNORECASE), "bough-"),
    # "Tada" is a family name too.
    (re.compile(_START + r"(?:ta-da+h*|(?-i:tada+h*)|ta ?da+h*(?=\s*[!…]))" + _END, re.IGNORECASE), "tadaah"),
    (re.compile(_START + r"ker-plunk" + _END, re.IGNORECASE), "kerplunk"),
]
# The word table knows a noise that is a word alone: "shh-shh" is two.
_TWICE = re.compile(r"(?<![\w-])(?:{0})(?:-(?:{0}))+(?![\w-])".format("shh|ssss|zzzz|mmmm|hmm|hmph|mhm|pff|pfft|psst|heh"), re.IGNORECASE)


def _after_number(text: str, start: int) -> bool:
    """Whether a number comes before *start* on the same line, with any spaces between: the "mm" of "3  mm" is a unit."""
    while start and text[start - 1].isspace() and text[start - 1] != "\n":
        start -= 1
    return start > 0 and text[start - 1].isdecimal()


def _shorter(match: "re.Match[str]") -> str:
    """The run of a letter, as short as the word has it: one vowel, and two l, f or z at the end."""
    letter, word, start, end = match.group(1), match.string, match.start(), match.end()
    if letter.lower() in _VOWELS:
        return letter * 2 if _SAME.sub(r"\1", word.lower()) in _DOUBLE else letter
    after_vowel = 0 < start and word[start - 1].lower() in _VOWELS
    if end == len(word):
        if letter.lower() == "s":
            return letter * 2 if (word[:start] + "ss").lower() in _DOUBLE_S else letter
        return letter * 2 if after_vowel and letter.lower() in "lfz" else letter
    return letter * 2 if after_vowel and word[end].lower() in _VOWELS else letter


def _said(match: "re.Match[str]") -> str:
    word = match.group()
    low = word.lower()
    once = _SAME.sub(r"\1", low)
    if _LAUGH.fullmatch(once):
        return "-".join([once[:2]] * (len(once) // 2))
    if _EVIL_LAUGH.fullmatch(once):
        return "mwah" + " ha" * ((len(once) - 3) // 2)
    if once == low and once not in _ALWAYS:
        return word
    cried = _CRIED.match(match.string, match.end()) is not None
    after_number = _after_number(match.string, match.start())
    if low in ("hm", "mm", "sh") and (after_number or word.isupper() and not cried
                                      or low != "hm" and not (cried or word[0].isupper())):
        return word  # "3 mm", "HM Treasury", "the sh command"
    if once in _LONG_NOISES and (cried and len(low) > 2 or low == "mm"):
        return _LONG_NOISES[once]
    if low == "www" or (word.isupper() and (_CAPITAL_ROMAN.fullmatch(word) or (len(word) < 4 and len(set(word)) == 1))):
        return word  # "Henry VIII", "a grade of AAA"
    if once == "oh":
        return "ooh" if low.startswith("oo") else "oh"
    if once in _NOISES and _NOISES[once] != low:
        return _NOISES[once]
    if once in _LONG_NOISES and len(low) > 2:
        return _LONG_NOISES[once]
    if _ROMAN.fullmatch(word) or _ACRONYM.fullmatch(word):
        return word  # "chapter viii", "the XVIIIth century", "the AAAS"
    return _THREE.sub(_shorter, word)


def respell_noises(text: str) -> str:
    """*text* with its noises and its drawn-out words in a spelling that espeak-ng, or the word table, reads right.

    >>> respell_noises("Grrr! Nooo, it is sooo cold!")
    'gurr! No, it is so cold!'
    >>> respell_noises("Henry VIII had 3 mm of rain.")
    'Henry VIII had 3 mm of rain.'
    >>> respell_noises("Hahaha! La, la, la!")
    'ha-ha-ha! lah, lah, lah!'
    """
    for pattern, spelled in _PHRASES:
        text = pattern.sub(spelled, text)
    return _TWICE.sub(lambda match: match.group().replace("-", " "), _WORD.sub(_said, text))
