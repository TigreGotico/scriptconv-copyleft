"""Corrections of what espeak-ng misreads, as a step apart from the espeak backend.

``EspeakPhonemizer`` gives the phonemes of espeak-ng, which voices learned, and
applies nothing of this package. A caller that wants the corrections puts them
around the backend: the text frontend of scriptconv takes them as
``FrontendConfig(corrections=espeak_corrections())``.

Both functions take the name of an espeak-ng voice, such as ``fr`` or
``en-us``, and leave the text and the phonemes of any other language as they
are. They keep to the phonemes that espeak-ng writes for that voice.
"""
import unicodedata

from scriptconv_copyleft.espeak_corrections.fr import respell_french

__all__ = ["respell", "correct"]


def respell(text: str, voice: str) -> str:
    """*text* spelled so that espeak-ng reads it right with *voice*.

    >>> respell("Il est vingt et une heures trente.", "fr")
    'Il est vingt-et-une heures trente.'
    """
    if voice.split("-")[0].lower() != "fr":
        return text
    # The rules and the tables have each accent in one character with its letter. A text can have it as a second one.
    composed = unicodedata.normalize("NFC", text)
    spelled = respell_french(composed)
    return text if spelled == composed else spelled


def correct(text: str, phonemes: str, voice: str) -> str:
    """*phonemes*, which espeak-ng gave for the respelled *text*, with what no spelling can fix. French needs none."""
    return phonemes
