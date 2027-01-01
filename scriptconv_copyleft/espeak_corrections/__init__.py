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
are. They keep to the phonemes that espeak-ng writes for that voice.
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


def correct(text: str, phonemes: str, voice: str) -> str:
    """*phonemes*, which espeak-ng gave for the respelled *text*, with what no spelling can fix.

    *phonemes* can hold the clause symbols of the text.

    >>> correct("my husband, Tom", "maɪ hˈʌsbənd, tˈɑːm", "en-us")
    'maɪ hˈʌzbənd, tˈɑːm'
    >>> correct("notre père", "notʁ pˈɛʁ", "fr")
    'notʁə pˈɛʁ'
    """
    language = voice.split("-")[0].lower()
    if language == "en":
        return correct_english(_composed(text), phonemes, voice)
    if language == "fr":
        return correct_french(_composed(text), phonemes)
    return phonemes
