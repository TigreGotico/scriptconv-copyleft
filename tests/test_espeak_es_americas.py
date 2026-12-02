"""Spanish of the Americas reads with the espeak-ng voice es-419 (seseo), not Castilian es."""
import shutil

import pytest

from scriptconv.phonemizers.enums import Phonemizer
from scriptconv.phonemizers.registry import get_phonemizer

from scriptconv_copyleft.phonemizers.mul import EspeakPhonemizer

AMERICAS = ["es-CO", "es-MX", "es-AR", "es-US", "es_cl", "ES-PR"]


@pytest.mark.parametrize("tag", AMERICAS)
def test_americas_tag_resolves_to_es_419(tag):
    assert EspeakPhonemizer.get_lang(tag) == "es-419"


@pytest.mark.parametrize("tag", ["es-ES", "es", "es-GQ"])
def test_european_and_african_tags_stay_castilian(tag):
    assert EspeakPhonemizer.get_lang(tag) == "es"


@pytest.mark.skipif(shutil.which("espeak-ng") is None, reason="needs the espeak-ng binary")
@pytest.mark.parametrize("tag", ["es-CO", "es-MX", "es-AR", "es-US"])
def test_americas_tag_has_no_theta(tag):
    ph = get_phonemizer(Phonemizer.ESPEAK)
    assert ph.phonemize_string("cielo azul zapato", tag) == "sjˈelo asˈul sapˈato"
    assert ph.identity(tag).lang == "es-419"


@pytest.mark.skipif(shutil.which("espeak-ng") is None, reason="needs the espeak-ng binary")
def test_es_es_keeps_theta():
    ph = get_phonemizer(Phonemizer.ESPEAK)
    assert ph.phonemize_string("cielo azul zapato", "es-ES") == "θjˈelo aθˈul θapˈato"
    assert ph.identity("es-ES").lang == "es"
