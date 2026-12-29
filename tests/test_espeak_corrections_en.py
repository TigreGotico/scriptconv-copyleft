"""The readings of English that espeak-ng gets wrong, and that the respelling and the word table correct.

The expected phonemes are those of espeak-ng 1.52.0. Each word was checked against the CMU Pronouncing
Dictionary and the dictionary of misaki, and it is in the table only when espeak-ng differs from both.
"""
import re
import shutil
import timeit

import pytest

from scriptconv_copyleft.espeak_corrections import correct, en, respell
from scriptconv_copyleft.espeak_corrections.en import correct_english, respell_english
from scriptconv_copyleft.phonemizers.mul import EspeakPhonemizer

needs_espeak = pytest.mark.skipif(not shutil.which("espeak-ng"), reason="needs the espeak-ng program")


def phonemes(text: str, lang: str = "en-us") -> str:
    """What espeak gives for English *text* with the corrections, on one line."""
    voice = EspeakPhonemizer.get_lang(lang)
    text = respell(text, voice)
    return " ".join(correct(text, EspeakPhonemizer().phonemize_string(text, lang), voice).split())


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Close the door", "klˈoʊz"), ("What time does the store close?", "klˈoʊz"), ("Excuse me", "ɛkskjˈuːz"),
    ("Could you excuse us?", "ɛkskjˈuːz"), ("Use it now", "jˈuːz"), ("Many people use the app", "jˈuːz"),
    ("I read a menu", "ɹˈɛd"), ("We read the letter and left", "ɹˈɛd"),
    ("Prices increase every year", "ɪŋkɹˈiːs"), ("The prices will increase", "ɪŋkɹˈiːs"),
    ("Taxes decrease with age", "dᵻkɹˈiːs"), ("Import taxes rose", "ˈɪmpɔːɹt"), ("An import ban", "ˈɪmpɔːɹt"),
    ("She read a book", "ɹˈɛd"), ("I read it yesterday", "ɹˈɛd"), ("Emily read the letter", "ɹˈɛd"),
    ("I used to live here", "jˈuːst"), ("I am used to it", "jˈuːst"), ("This garden used to be nice", "jˈuːst"),
    ("Present the results", "pɹɪzˈɛnt"), ("Record the song", "ɹᵻkˈɔːɹd"), ("Increase the volume", "ɪŋkɹˈiːs"),
    ("Separate the eggs", "sˈɛpɐɹˌeɪt"), ("Students graduate in June", "ɡɹˈædʒuːˌeɪt"), ("He is an advocate", "ˈædvəkɪt"),
    ("Fresh produce", "pɹˈoʊduːs"), ("A lead pipe", "lˈɛd"), ("Wind the clock", "wˈaɪnd"), ("She wound up in Texas", "wˈaʊnd"),
    ("Tear the paper", "tˈɛɹ"), ("Normal wear and tear", "tˈɛɹ"), ("Take a bow", "bˈaʊ"), ("He dove into the water", "dˈoʊv"),
    ("In minute detail", "maɪnˈuːt"), ("She is content with life", "kəntˈɛnt"), ("Polish your shoes", "pˈɑːlɪʃ"),
    ("Send me your resume.", "ɹˈɛzuːmˌeɪ"), ("I caught a sea bass", "bˈæs"), ("Tom caught a very large bass", "bˈæs"), ("We flew to Nice", "nˈiːs"),
])
def test_a_homograph_gets_the_reading_of_its_context(text, expected):
    assert expected in phonemes(text).split()


@pytest.mark.parametrize("text", [
    "The shop is close to here.", "That was a close call.", "Close to the river, there is a house.",
    "Did he read the book?", "Let her read it.", "She can read.", "I read a lot every day.", "I read the news every day.", "I read books.", "When I read a book, I relax.",
    "Should we read the rules?", "I read the paper in the morning.", "A sales increase in May.", "This is the news increase.",
    "We import goods.", "They import business machines.", "The import failed.", "Please read the text.",
    "It is no use.", "The use of force.", "It is used to make bread.", "A knife is used to cut it.", "Methods used to bring change.",
    "The present is here.", "A new record.", "An increase of ten percent.", "A separate room.",
    "The wind is strong.", "A deep wound.", "A tear in her eye.", "That video made me tear up a little.", "I tear up when I hear it.",
    "Bow and arrow.", "He wore a bow tie.", "A white dove.", "A minute ago.", "All these last-minute changes.",
    "The content of the page.", "The person or object to carry.", "They advocate change.", "Producers of organic food.",
    "The lead singer left.", "It can lead to stress.", "I like Polish food.", "The bass guitar.", "He caught the bass line.", "A nice day.",
    "Resume the music.", "I refuse to go.", "We produce milk.",
])
def test_a_text_that_espeak_reads_right_is_left_alone(text):
    assert respell_english(text) == text


@needs_espeak
@pytest.mark.parametrize("lang, text, expected", [
    ("en-us", "my husband", "hˈʌzbənd"), ("en-us", "a military coup", "kˈuː"), ("en-us", "the scissors", "sˈɪzɚz"),
    ("en-us", "multiply it", "mˈʌltɪplˌaɪ"), ("en-us", "the trustee", "tɹʌstˈiː"), ("en-us", "a kangaroo", "kˌæŋɡɚɹˈuː"),
    ("en-us", "my upbringing", "ˈʌpbɹɪŋɪŋ"),
    ("en-gb", "my husband", "hˈʌzbənd"), ("en-gb", "a military coup", "kˈuː"), ("en-gb", "the scissors", "sˈɪzəz"),
    ("en-gb", "a pair of trousers", "tɹˈaʊzəz"), ("en-gb", "a raspberry", "ɹˈɑːzbəɹɪ"),
])
def test_a_misread_word_gets_its_dictionary_reading(lang, text, expected):
    assert expected in phonemes(text, lang).split()


@needs_espeak
def test_a_word_keeps_its_ending_and_its_linking_r():
    assert "wˈɪŋɚɹ" in phonemes("the winger is here").split()
    assert "hˈʌzbəndz" in phonemes("my husband's car").split()
    assert "nˈɔːzɪəz" in phonemes("nausea's end", "en-gb").split()


def test_the_correction_changes_the_reading_nearest_to_the_word():
    assert correct_english("The bee and Bae", "ðə bˈiː ænd bˈiː", "en-us") == "ðə bˈiː ænd bˈeɪ"
    assert correct_english("Bae and the bee", "bˈiː ænd ðə bˈiː", "en-us") == "bˈeɪ ænd ðə bˈiː"


def test_a_reading_or_an_accent_out_of_the_table_is_left_alone():
    assert correct_english("my husband", "maɪ hˈʌzbənd", "en-us") == "maɪ hˈʌzbənd"
    assert correct_english("my husband", "maɪ hˈʌsbənd", "en-gb-scotland") == "maɪ hˈʌsbənd"


@needs_espeak
def test_british_speech_keeps_the_readings_that_differ_from_american():
    assert "sˈɛsəl" in phonemes("Cecil", "en-gb").split()
    assert "sˈiːsəl" in phonemes("Cecil", "en-us").split()


@needs_espeak
@pytest.mark.parametrize("lang", ["en-us", "en-gb-x-rp"])
def test_every_row_of_the_table_has_the_reading_that_espeak_gives(lang):
    """A row that no longer matches espeak-ng does nothing, so this test finds it."""
    readings = en._readings(lang)
    words = sorted(readings)
    read = EspeakPhonemizer()._run_espeak_command(["-q", "--ipa", "-v", lang], input_text="\n\n".join(f"{w}." for w in words))
    lines = [line.strip() for line in read.split("\n") if line.strip()]
    assert len(lines) == len(words)
    assert [w for w, line in zip(words, lines) if not readings[w][0].fullmatch(line)] == []


def test_every_row_of_the_table_keeps_to_the_phonemes_of_espeak():
    allowed = set("abdefhijklmnopstuvwzæðŋɐɑɒɔəɚɛɜɡɪɹɾʃʊʌʒʔˈˌːθᵻ̩")
    for lang in ("en-us", "en-gb-x-rp"):
        for word, (_, right) in en._readings(lang).items():
            assert not set(right) - allowed, word
            assert right.count("ˈ") == 1, word


@pytest.mark.parametrize("unit", ["a read ", "read you ", "did he read ", "please very a "])
def test_a_long_text_takes_linear_time(unit):
    def seconds(length: int) -> float:
        text = unit * (length // len(unit))
        return min(timeit.repeat(lambda: respell_english(text), number=1, repeat=3))
    # four times the text takes sixteen times as long when the time grows with the square
    assert seconds(80_000) < 9 * seconds(20_000)


def test_only_english_text_is_respelled():
    assert respell("Close the door", "de") == "Close the door"
    assert respell("Close the door", "en-us") == "cloze the door"
    assert "cloze" not in respell("Close the door", "fr")
    assert correct("my husband", "maɪ hˈʌsbənd", "de") == "maɪ hˈʌsbənd"


@pytest.mark.parametrize("mark", [",", ";", ":", ".", "!", "?"])
def test_a_clause_symbol_can_follow_the_word(mark):
    assert correct_english(f"My husband{mark} now", f"maɪ hˈʌsbənd{mark} nˈaʊ", "en-us") == f"maɪ hˈʌzbənd{mark} nˈaʊ"


@needs_espeak
def test_the_backend_gives_the_phonemes_of_espeak():
    """The corrections are a step that the caller asks for. A voice learned what espeak-ng writes."""
    espeak = EspeakPhonemizer()
    for text in ("Close the door", "She read a book", "my husband"):
        assert espeak.phonemize_string(text, "en-us") == espeak._run_espeak_command(
            ["-q", "-x", "--ipa", "-v", "en-us"], input_text=text)
