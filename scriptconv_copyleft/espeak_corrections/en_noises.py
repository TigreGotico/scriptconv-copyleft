"""The noises of a story: "Grrr", "Mmm", "Hahaha", "Bow-wow".

espeak-ng spells a noise with no vowel letter by letter ("Shh" is "s, h, h"). No spelling gives [ʃ], [s] or [z] alone, so
``en_words.tsv`` has those noises, with the dictionary entry of each.

The other noises name their entry here: ``wikt`` is the English Wiktionary (https://en.wiktionary.org/wiki/ENTRY), and
``cmudict`` is CMUdict 0.7b. A noise with no transcription in a dictionary is not here. One that is a held consonant there
("shh" is [ʃː], "zzz" is [zː]) keeps its length mark. espeak-ng never writes such a mark after a consonant.

A noise has no fixed number of letters, and "Grr" and "GRRRRR" are one noise. A word that is drawn out ("Nooo") is no noise,
and it stays as it is: to write it as a word is the work of the program that prepares the text.
"""
import re
from typing import Callable, Dict, List, Tuple, Union

# The noises, with each letter written once, and the spelling that espeak-ng reads, or that the word table has.
_NOISES: Dict[str, str] = {
    "sh": "shh", "hmph": "hmph", "pf": "pff", "pft": "pfft",  # in the word table
    "pst": "psst",  # wikt « psst » /psː(t)/
    "br": "burr",  # wikt « brr » /bɜɹ/
    "gr": "gurr",  # wikt « grr » [ɡɚː]
    "hm": "hmm",  # wikt « hmm » /hm̩/, cmudict HMM
    "mh": "mmmm",  # wikt « mmh », another form of « mmm »
    "ah": "ah",  # wikt « ah » /ɑː/, cmudict AH
    "uh": "uh",  # wikt « uh » /ʌː/, cmudict UH
    "um": "um",  # wikt « um » /ʌm/, cmudict UM
    "aw": "aw",  # wikt « aww » /ɔː/, cmudict AW
    "ow": "ow",  # wikt « ow » /aʊ/, cmudict OW(1)
    "argh": "argh",  # wikt « argh » /ɑːɹɡ/, cmudict ARGH
    "ek": "eek",  # wikt « eek » /iːk/
    "whe": "whee",  # wikt « whee » /wiː/
}
# The noises of one letter. Two of them are something else: "mm" is a unit, "zz" can be a name.
_LONG_NOISES: Dict[str, str] = {"m": "mmmm", "z": "zzzz", "s": "ssss"}  # "SSS" can be an acronym
# The noises that espeak-ng misreads also with no letter written twice.
_ALWAYS = frozenset({"pst", "pft", "hm", "sh"})
_WORD = re.compile(r"(?<![\w'’@/.])[^\W\d_]+(?![\w@/]|[.'’]\w)")
_SAME = re.compile(r"([^\W\d_])\1+", re.IGNORECASE)
# "ZZZ!" and "MMM…" are noises, and "a grade of AAA" and "3 mm" are none.
_CRIED = re.compile(r"\s*(?:!|…|\.{2,})")
_VOWEL = re.compile("[aeiou]", re.IGNORECASE)
# A laugh of three or more, or the "hahah" of two: wikt « ha-ha » /hɑːhɑː/, cmudict HO. espeak-ng says [æ] and [ə] in "hahaha".
_LAUGH = re.compile(r"(ha|ho)\1{2,}h?|(ha)hah")
# wikt « mwah » /mwɑː/, and the "ha" of above.
_EVIL_LAUGH = re.compile(r"m[wu]a(?:ha){2,}h?")
_START, _END = r"(?<![\w'’@/.-])", r"(?![\w'’@/-])"


def _sung(match: "re.Match[str]") -> str:
    """The "la" of a song as [lɑː] (wikt « la »): "la, la, la". "LA" twice can be the city."""
    song = match.group()
    many = len(re.findall("la", song, re.IGNORECASE))
    return song if song.isupper() and many < 3 else re.sub("la+", "lah", song, flags=re.IGNORECASE)


# The noises of more than one word or with a hyphen. espeak-ng says [læ] for "la", [boʊ] for "bow" and the letter m of
# "mm-hmm". Some of these spellings are in the word table, as espeak-ng has no spelling with their stress.
_PHRASES: List[Tuple["re.Pattern[str]", Union[str, Callable[["re.Match[str]"], str]]]] = [
    # wikt « mhm » /m̩ˈhm̩/
    (re.compile(_START + r"(?:m+-?hm+|mm+ hm+)" + _END, re.IGNORECASE),
     lambda match: match.group() if _after_number(match.string, match.start()) else "mhm"),
    (re.compile(_START + r"m[wu]a+h*[\s-]+(?=ha+h?\b)", re.IGNORECASE), "mwah "),
    (re.compile(_START + r"tra((?:[\s-]*la+)+)(?!\w)", re.IGNORECASE),
     lambda match: "tra" + "-lah" * len(re.findall("la", match.group(1), re.IGNORECASE))),
    (re.compile(_START + r"(?:la){3,}(?!\w)", re.IGNORECASE), lambda match: "-".join(["lah"] * (len(match.group()) // 2))),
    (re.compile(_START + r"la+(?:[\s,!…-]+la+)+(?![\w'’])", re.IGNORECASE), _sung),
    (re.compile(_START + r"boo+-hoo+" + _END, re.IGNORECASE), "boo-hoo"),  # wikt « boo-hoo » /ˌbuːˈhuː/
    # The call of the owl: wikt « tuwhit tuwhoo » /tʊˌwɪt tʊˈwuː/
    (re.compile(_START + r"(?:tu[\s-]?|t[eo]-|too[\s-])whit" + _END, re.IGNORECASE), "tuwhit"),
    (re.compile(_START + r"(?:tu[\s-]?|t[eo]-|too[\s-])whoo+" + _END, re.IGNORECASE), "tuwhoo"),
    # Webster's Revised Unabridged Dictionary of 1913 (https://www.gutenberg.org/ebooks/29765), BOWWOW: Bow"wow`. The sounds
    # are those of wikt « bow » /baʊ/ and « wow » /waʊ/.
    (re.compile(_START + r"bow(?=(?:[\s-]?wow)+s?" + _END + r")[\s-]?", re.IGNORECASE), "bough-"),
    # wikt « ta-da » /təˈdɑː/. "Tada" is a family name too.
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
    if low in ("hm", "mm", "sh", "ssh", "pst") and (after_number or word.isupper() and not cried
                                                    or low != "hm" and not (cried or word[0].isupper())):
        return word  # "3 mm", "HM Treasury", "the sh command", "the ssh key", "9 am PST"
    if once in _LONG_NOISES and (low == "mm" or len(low) > 2 and (cried or len(low) > 3 or not word.isupper())):
        return _LONG_NOISES[once]
    if word.isupper() and len(word) < 5 and not (cried or _VOWEL.search(word)):
        return word  # An abbreviation: "an HMM"
    if once == "oh":  # wikt « ooh » /uː/ and « oh » /oʊ/, cmudict OOH
        return "ooh" if low.startswith("oo") else "oh"
    spelled = _NOISES.get(once, low)
    return word if spelled == low else spelled


def respell_noises(text: str) -> str:
    """*text* with its noises in a spelling that espeak-ng, or the word table, reads right.

    >>> respell_noises("Grrr! It is cold!")
    'gurr! It is cold!'
    >>> respell_noises("Henry VIII had 3 mm of rain.")
    'Henry VIII had 3 mm of rain.'
    >>> respell_noises("Hahaha! La, la, la!")
    'ha-ha-ha! lah, lah, lah!'
    """
    for pattern, spelled in _PHRASES:
        text = pattern.sub(spelled, text)
    return _TWICE.sub(lambda match: match.group().replace("-", " "), _WORD.sub(_said, text))
