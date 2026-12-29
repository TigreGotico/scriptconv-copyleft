"""misaki English reads the words its lexicon lacks, and gives the marks of the text to the voice.

Before, misaki had no fallback, so "Paul", "résumé" and "Kubernetes" became "❓", which no voice has in its
vocabulary: the word was silent. The expected readings come from ``EspeakFallback`` of misaki 0.9.4 itself
(phonemizer-fork, espeakng_loader), called on the same words.
"""
import sys
from types import SimpleNamespace

import pytest

from scriptconv.phonemizers import get_phonemizer
from scriptconv.phonemizers.base import BasePhonemizer
from scriptconv_copyleft.phonemizers import mul
from scriptconv_copyleft.phonemizers.mul import EspeakPhonemizer, MisakiEnPhonemizer, _MisakiEspeakFallback

# word: (en-US, en-GB)
UPSTREAM = {
    'Paul': ('pˈɔl', 'pˈɔːl'),
    'Sean': ('ʃˈɔn', 'ʃˈɔːn'),
    'Siobhan': ('ʃɪvˈɔn', 'ʃɪvˈɔːn'),
    'Hermione': ('hɜɹmˈIəni', 'hɜːmˈIəni'),
    'façade': ('fəsˈɑd', 'fəsˈɑːd'),
    'naïve': ('nIˈiv', 'nIˈiːv'),
    'résumé': ('ɹˈɛzumˌA', 'ɹˈɛzuːmˌA'),
    'déjà': ('dˈAʤæ', 'dˈAʤa'),
    'vu': ('vˈu', 'vˈuː'),
    'WiFi': ('wˈI fˌI', 'wˈI fˌI'),
    'Kubernetes': ('kˌubəɹnˈɛTiz', 'kˌuːbənˈɛtiːz'),
    'nginx': ('ˈɛnʤɪn ˌɛks', 'ˈɛnʤɪn ˌɛks'),
    'Moines': ('mˈYnz', 'mˈYnz'),
    'Des': ('dˈɛs', 'dˈɛs'),
    'Niamh': ('nˈIəm', 'nˈIəm'),
    'Zoé': ('zəˈA', 'zəɹˈA'),
    'Bérubé': ('bˌAɹubˈA', 'bˌAɹuːbˈA'),
    'O’Brien’s': ('ObɹˈIənz', 'QbɹˈIənz'),
    'Ghislain': ('ɡˈɪslAn', 'ɡˈɪslAn'),
    'Björk': ('bjˈɜɹk', 'bjˈɜːk'),
    'Thoreau': ('θəɹˈO', 'θəɹˈQ'),
    'rhythmically': ('ɹˈɪðmɪkli', 'ɹˈɪðmɪkli'),
    'Nguyen': ('nˈujɛn', 'nˈuːjɛn'),
    'Loch': ('lˈɑk', 'lˈɒk'),
    'Bach': ('bˈɑk', 'bˈɑːk'),
    'butterfingers': ('bˈʌTəɹfɪŋəɹz', 'bˈʌtəfɪŋəz'),
    'Oiler': ('ˈYləɹ', 'ˈYlə'),
    'Joyful': ('ʤˈYfᵊl', 'ʤˈYfᵊl'),
    'Chirac': ('kˈIɹæk', 'kˈIɹak'),
    'Worcester': ('wˈʊstəɹ', 'wˈʊstə'),
    'Newton’s': ('nˈutənz', 'njˈuːtənz'),
}

needs_binary = pytest.mark.skipif(not EspeakPhonemizer._has_binary(), reason="espeak-ng is not installed")
needs_misaki = pytest.mark.skipif(sys.version_info >= (3, 13), reason="misaki declares Requires-Python <3.13")


def read(word, british):
    return _MisakiEspeakFallback(british)(SimpleNamespace(text=word))


@needs_binary
@pytest.mark.parametrize("word", UPSTREAM)
def test_the_reading_is_the_one_of_upstream(word):
    assert (read(word, False)[0], read(word, True)[0]) == UPSTREAM[word]


def test_espyak_reads_the_words_when_the_program_is_missing(monkeypatch):
    pytest.importorskip("espyak")
    monkeypatch.setattr(EspeakPhonemizer, "_binary_available", False)
    for word in ("Paul", "Hermione", "Joyful", "Thoreau"):
        assert (read(word, False)[0], read(word, True)[0]) == UPSTREAM[word]


def test_no_engine_gives_no_reading_and_one_warning(monkeypatch, caplog):
    def missing(self, word):
        raise ImportError("espyak is required")
    monkeypatch.setattr(_MisakiEspeakFallback, "_espeak", missing)
    fallback = _MisakiEspeakFallback(british=False)
    assert [fallback(SimpleNamespace(text=word)) for word in ("Paul", "Sean")] == [(None, None)] * 2
    assert len(caplog.records) == 1 and "Paul" in caplog.text


@pytest.mark.parametrize("mark, expected", [("—", "—"), ("–", "—"), ("-", "—"), ("…", "…"), ("*", "")])
def test_a_mark_is_not_read_as_a_word(mark, expected):
    assert read(mark, False)[0] == expected


@needs_misaki
class TestSentences:
    @pytest.fixture(scope="class")
    def phonemizer(self):
        return MisakiEnPhonemizer()

    @pytest.mark.parametrize("lang", ["en-US", "en-GB"])
    @pytest.mark.parametrize("text", [
        "Paul, Sean, Siobhan and Hermione saw the façade.",
        "A naïve résumé: déjà vu, WiFi, Kubernetes and nginx in Des Moines.",
        "I'd've gone \u2014 maybe ☺ 日本.",
    ])
    def test_the_unknown_word_mark_never_reaches_a_voice(self, phonemizer, text, lang):
        assert "❓" not in phonemizer.phonemize_string(text, lang)

    def test_an_unknown_word_is_read_in_the_variety_of_the_sentence(self, phonemizer):
        assert phonemizer.phonemize_string("Paul", "en-US") == "pˈɔl"
        assert phonemizer.phonemize_string("Paul", "en-GB") == "pˈɔːl"

    def test_without_an_engine_the_word_is_silent(self, monkeypatch):
        monkeypatch.setattr(_MisakiEspeakFallback, "_espeak", lambda self, word: "")
        assert "❓" not in MisakiEnPhonemizer().phonemize_string("Hello Kubernetes", "en-US")

    @pytest.mark.skipif(not hasattr(BasePhonemizer, "writes_marks"), reason="needs writes_marks of scriptconv")
    def test_the_marks_of_the_text_reach_the_voice(self):
        phonemizer = get_phonemizer("misaki_en", keep_punctuation=True)
        sentence = "Paul (my brother) arrives — well, tomorrow… maybe?"
        (read,) = phonemizer.phonemize(sentence, "en-US")
        assert [s for s in read if s in "(),—…?."] == ["(", ")", "—", ",", "…", "?"]

    def test_without_punctuation_no_mark_reaches_the_voice(self, phonemizer):
        read = phonemizer.phonemize_to_list("Paul (my brother) arrives — well, tomorrow.", "en-US")
        assert not set(read) & set("(),—…?.")

    def test_the_identity_names_the_engine_of_the_unknown_words(self, phonemizer):
        name, release = EspeakPhonemizer()._engine_release()
        assert f"{name}=={release}" in phonemizer.identity("en-US").revision.split(";")
        assert mul.MisakiPhonemizer.engine_distribution == "misaki"

    def test_the_identity_without_a_working_engine_names_misaki_alone(self, monkeypatch, phonemizer):
        def fail(*args, **kwargs):
            raise mul.EspeakError("espeak-ng is gone")

        with_engine = phonemizer.identity("en-US").revision
        # the binary was found once and cannot run any more
        monkeypatch.setattr(EspeakPhonemizer, "_binary_available", True)
        monkeypatch.setattr(EspeakPhonemizer, "_run_espeak_command", fail)
        without = MisakiEnPhonemizer().identity("en-US").revision
        assert "espeak" not in without
        assert with_engine.startswith(without)
