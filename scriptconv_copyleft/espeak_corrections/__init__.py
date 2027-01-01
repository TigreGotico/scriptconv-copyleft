"""Corrections of what espeak-ng misreads, as a step apart from the espeak backend.

``EspeakPhonemizer`` gives the phonemes of espeak-ng, which voices learned, and
applies nothing of this package. A caller that wants the corrections puts them
around the backend::

    spelled = respell(text, "en-us")
    phonemes = correct(spelled, espeak.phonemize_string(spelled, "en-us"), "en-us")

An option of the text frontend of scriptconv that does this is planned
(TigreGotico/scriptconv#608), and no released version has it.

Both functions take the name of an espeak-ng voice, such as ``fr`` or
``en-us``, and leave the text and the phonemes of any other language as they
are. They keep to the phonemes that espeak-ng writes for that voice, with one
exception: the held consonant of a noise, as [zː] in "Zzz". espeak-ng has
``z`` and ``ː``, and never writes the mark after a consonant. The sequences are
``bʁː``, ``ɡʁː``, ``mː``, ``zː`` and ``sː`` in French, and ``ʃː``, ``mː``,
``zː`` and ``sː`` in English.
"""

import unicodedata

from scriptconv_copyleft.espeak_corrections.en import correct_english, respell_english
from scriptconv_copyleft.espeak_corrections.fr import correct_french, respell_french

__all__ = ["respell", "correct"]


def _composed(text: str) -> str:
    """*text* with each accent in one character with its letter, as the rules and the tables have it."""
    return unicodedata.normalize("NFC", text)


def respell(text: str, voice: str) -> str:
    """*text* spelled so that espeak-ng reads it right with *voice*.

    >>> respell("Il est vingt et une heures trente.", "fr")
    'Il est vingt-et-une heures trente.'
    """
    rules = {"fr": respell_french, "en": respell_english}.get(voice.split("-")[0].lower())
    if rules is None:
        return text
    composed = _composed(text)
    spelled = rules(composed)
    return text if spelled == composed else spelled


def correct(text: str, phonemes: str, voice: str, verse: bool = False) -> str:
    """*phonemes*, which espeak-ng gave for the respelled *text*, with what no spelling can fix.

    *phonemes* can hold the clause symbols of the text. When *verse* is true, a French *text* is a poem, with a line break
    after each line, and the mute e at the end of a word is said where it counts as a syllable of the line. English has no
    such e.

    >>> correct("my husband, Tom", "maɪ hˈʌsbənd, tˈɑːm", "en-us")
    'maɪ hˈʌzbənd, tˈɑːm'
    >>> correct("notre père", "notʁ pˈɛʁ", "fr")
    'notʁə pˈɛʁ'
    >>> correct("La bise fut venue", "la bˈiz fy vənˈy", "fr", verse=True)
    'la bˈizə fy vənˈy'
    """
    language = voice.split("-")[0].lower()
    if language == "en":
        return correct_english(_composed(text), phonemes, voice)
    if language == "fr":
        return correct_french(_composed(text), phonemes, verse)
    return phonemes
