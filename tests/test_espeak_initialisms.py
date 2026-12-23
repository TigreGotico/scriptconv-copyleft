"""espeak-ng spells an initialism itself, so a normaliser must not write out the letter names before it."""
import pytest

from scriptconv_copyleft.phonemizers.mul import EspeakPhonemizer


@pytest.mark.parametrize("initialism,letters", [("KLM", 3), ("NS", 2), ("NMBS", 4), ("VRT", 3)])
def test_espeak_spells_a_dutch_initialism_with_one_main_stress(initialism, letters):
    espeak = EspeakPhonemizer()
    phonemes = espeak.phonemize_string(initialism, "nl")
    assert phonemes.count("\u02c8") == 1
    assert sum(p in "aeiou\u025b\u0259" for p in phonemes) == letters
    assert espeak.spells_initialisms
