"""The noises of a story: "Brrr", "Pfff", "Hihihi", "Cot, cot, codet".

espeak-ng spells a noise with no vowel letter by letter ("Pfff" is "p, e, f, f, f"), and reads some others as other words
are written: "hihi" is [ji], and "pouet" has no [t].

Each noise names its entry: ``wikt`` is the French Wiktionnaire (https://fr.wiktionary.org/wiki/ENTRY), and ``tlfi`` is the
Trésor de la langue française informatisé (https://www.cnrtl.fr/definition/ENTRY). A noise with no transcription in either
of them is not here. One that is a held consonant there ("zzz" is [zː], "brrr" is [bʁː]) gets its length mark from
:func:`hold_noises`, as no spelling gives it. espeak-ng never writes such a mark after a consonant.

A noise has no fixed number of letters, and "Brr" and "BRRRRR" are one noise. A word that is drawn out ("Nooon") is no noise,
and it stays as it is: to write it as a word is the work of the program that prepares the text.
"""
import re
from typing import Dict

# The noises, with each letter written once, and the spelling that espeak-ng reads as the noise.
_NOISES: Dict[str, str] = {
    "pf": "pfe",  # wikt « pff » [pf]
    "pft": "pfte",  # tlfi « pft » [pf(t)]
    "br": "bre",  # wikt « brrr » [bʁː]
    "gr": "gre",  # wikt « grrr » [ɡʁː]
    "pst": "pste",  # wikt « pst » [p͡st], tlfi « psst » [pst]
    "hm": "hme",  # wikt « hm » [m]
    "mh": "hme",  # wikt « mmh », a variant of « hum » as « hm » is
    "ts": "tse",  # wikt « tss » [t͡s]
    "chut": "chute",  # wikt « chut » [ʃyt]
    "ah": "ah",  # wikt « ah » [a], [aː]
    "oh": "oh",  # wikt « oh » [o]
    "eh": "hé",  # wikt « eh » [e]
    "argh": "arghe",  # wikt « argh » [aʁɡ]
    "bê": "bêhê",  # wikt « bêê » [bɛ.ɛ]
    "bom": "boom",  # wikt « boom » [bum]
    "euh": "heu",  # tlfi « euh » [ø], [øː]
    "peuh": "peu",  # tlfi « peuh » [pø]
    "meuh": "meu",  # wikt « meuh » [mø]
    "beuh": "beu",  # wikt « beuh » [bø]
    "niark": "gnarque",  # wikt « niark » [ɲaʁk]
    "oups": "oupse",  # wikt « oups » [ups]
    "gloups": "gloupse",  # wikt « gloups » [ɡlups]
    "pouet": "pouète",  # wikt « pouet » [pwɛt]
    "pouët": "pouète",  # wikt « pouët » [pwɛt]
    "cling": "clinng",  # wikt « cling » [kliŋ]
    "coâ": "coua",  # wikt « coâ » [kwa]
    "croa": "croua",  # wikt « croa » [kʁwa]
    "croâ": "croua",  # wikt « croâ » [kʁwa]
    "eurêka": "euréka",  # wikt and tlfi « eurêka » [ø.ʁe.ka]
}
# The noises of one letter. Two of them are something else: "mm" is a unit, "zz" can be a name.
_LONG_NOISES: Dict[str, str] = {
    "m": "hme",  # wikt « mmm », transcribed "mmm"
    "z": "zze",  # wikt « zzz » [zː], tlfi « zzz » [z], "durée à volonté"
    "s": "sse",  # wikt « sss » [sː]
}
# The noises that espeak-ng misreads also with no letter written twice.
_ALWAYS = frozenset("""
pst pft hm argh euh peuh meuh beuh niark oups gloups pouet pouët cling coâ croa croâ eurêka
""".split())
_WORD = re.compile(r"(?<![\w'’@/.])[^\W\d_]+(?![\w@/]|[.'’]\w)")
_SAME = re.compile(r"([^\W\d_])\1+", re.IGNORECASE)
# "ZZZ !" and "MMM…" are noises, and "une note AAA" and "3 mm" are none.
_CRIED = re.compile(r"\s*(?:!|…|\.{2,})")
_VOWEL = re.compile("[aàâeéèêëiîïoôuùûüyœ]", re.IGNORECASE)
# "hihi" is [i.i] and "hi-han" is [i.ɑ̃] (wikt « hihi », « hi-han »). espeak-ng reads the first i as [j], but not in a word alone.
_HI = re.compile(r"(?<![\w'’-])(?:hi+-?)+(?:hi+|ha+n+s?)(?![\w'’])", re.IGNORECASE)
# The cry of the hen, [kɔt kɔt kɔ.dɛt] (wikt « cot cot codet »). "codet" alone is another word, [kɔ.dɛ] (wikt « codet »).
_HEN = re.compile(r"(?<![\w'’-])cot(?:[\s,!….-]*cot)*[\s,!….-]*(?:cot|codet)(?![\w'’])", re.IGNORECASE)
_HEN_WORDS = {"cot": "cotte", "codet": "codette"}
_NO_VOWEL = "pfe|pfte|bre|gre|pste|hme|tse|zze|sse"
_TWICE = re.compile(rf"(?<![\w-])(?:{_NO_VOWEL})(?:-(?:{_NO_VOWEL}))+(?![\w-])")
# The spellings above whose consonant is held, and what espeak-ng gives for them.
_HELD_SPELLING = re.compile(r"(?<!\w)(?:bre|gre|hme|zze|sse)(?!\w)")
_HELD_SOUND = re.compile(r"(?<![\w\u0303-])(bʁ|ɡʁ|m|z|s)z?(?![\w\u0303-])")


def _after_number(text: str, start: int) -> bool:
    """Whether a number comes before *start* on the same line, with any spaces between: the "mm" of "3  mm" is a unit."""
    while start and text[start - 1].isspace() and text[start - 1] != "\n":
        start -= 1
    return start > 0 and text[start - 1].isdecimal()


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
    if once in _LONG_NOISES and (low == "mm" or len(low) > 2 and (cried or len(low) > 3 or not word.isupper())):
        return _LONG_NOISES[once]
    if word.isupper() and len(word) < 5 and not (cried or _VOWEL.search(word)):
        return word  # An abbreviation: "un moteur TTS"
    spelled = _NOISES.get(once, low)
    return word if spelled == low else spelled


def respell_noises(text: str) -> str:
    """*text* with its noises in a spelling that espeak-ng reads as French.

    >>> respell_noises("Brrr, il fait froid !")
    'bre, il fait froid !'
    >>> respell_noises("Louis XIII a une créée de 3 mm.")
    'Louis XIII a une créée de 3 mm.'
    >>> respell_noises("Hihihi ! Cot, cot, codet !")
    'Hi hi hi ! cotte, cotte, codette !'
    """
    text = _HI.sub(lambda cry: re.sub("(?<=i)-?(?=h)", " ", _SAME.sub(r"\1", cry.group()), flags=re.IGNORECASE), text)
    text = _HEN.sub(lambda hen: re.sub("cot|codet", lambda word: _HEN_WORDS[word.group().lower()], hen.group(),
                                       flags=re.IGNORECASE), text)
    return _TWICE.sub(lambda match: match.group().replace("-", " "), _WORD.sub(_said, text))


def hold_noises(text: str, phonemes: str) -> str:
    """*phonemes*, which espeak-ng gave for the respelled *text*, with the length of each held consonant.

    >>> hold_noises("zze, bre !", "zz, bʁ!")
    'zː, bʁː!'
    """
    return _HELD_SOUND.sub(r"\1ː", phonemes) if _HELD_SPELLING.search(text) else phonemes
