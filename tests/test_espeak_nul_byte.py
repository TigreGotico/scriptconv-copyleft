import pytest

from scriptconv_copyleft.phonemizers.mul import EspeakPhonemizer


@pytest.fixture(scope="module", params=[False, True], ids=["binary", "espyak"])
def espeak(request):
    phonemizer = EspeakPhonemizer(prefer_espyak=request.param)
    if request.param:
        pytest.importorskip("espyak")
    elif not phonemizer._has_binary():
        pytest.skip("espeak-ng binary not installed")
    return phonemizer


@pytest.mark.parametrize("text, lang", [("مرحبا\x00بك", "ar"), ("\x00hello", "en"), ("hello\x00world", "en")])
def test_a_nul_byte_reads_as_a_space(espeak, text, lang):
    assert espeak.phonemize_string(text, lang) == espeak.phonemize_string(text.replace("\x00", " "), lang)
