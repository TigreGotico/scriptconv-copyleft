"""The readings of English that espeak-ng gets wrong, and that the respelling and the word table correct.

The expected phonemes are those of espeak-ng 1.52.0. Each word of the table names the dictionary entry that gives its
reading, and each family of homographs in ``en.py`` names its entry of the English Wiktionary.
"""
import random
import re
import shutil
import timeit
import unicodedata
from pathlib import Path

import pytest

from scriptconv_copyleft.espeak_corrections import correct, en, en_noises, respell
from scriptconv_copyleft.espeak_corrections.en import correct_english, respell_english
from scriptconv_copyleft.espeak_corrections.en_noises import respell_noises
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
    ("It began to wind around the tower", "wˈaɪnd"), ("The path winds through the wood", "wˈaɪndz"),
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


def test_a_long_word_before_does_not_move_the_correction_to_another_word():
    read = "kˌɑːɹdɪˈoʊlədʒˌɪst\nbˈiː\n"
    assert correct_english("cardiologist. bee. Bae.", read + "bˈiː", "en-us").split()[1:] == ["bˈiː", "bˈeɪ"]
    assert correct_english("cardiologist bee Bae", (read + "bˈiː").replace("\n", " "), "en-us").split()[1:] == ["bˈiː", "bˈeɪ"]


def test_a_word_that_espeak_reads_in_another_way_does_not_change_its_neighbours():
    assert correct_english("Bae bee", "bˈeɪ bˈiː", "en-us") == "bˈeɪ bˈiː"
    joined = "bˈeɪz bˈiː ɪnðə ɡˈɑːɹdən"
    assert correct_english("Bae's bee in the garden", joined, "en-us") == joined
    joined = "ðə bˈiː bˈeɪ sˈɔː ɪnðə ɡˈɑːɹdən dˈaɪd"
    assert correct_english("The bee Bae saw in the garden died", joined, "en-us") == joined
    wrong = joined.replace("bˈeɪ", "bˈiː")
    assert correct_english("The bee Bae saw in the garden died", wrong, "en-us") == joined
    assert correct_english("Bae saw the old bee", "bˈeɪ sˈɔː ðɪ ˈoʊld bˈiː", "en-us") == "bˈeɪ sˈɔː ðɪ ˈoʊld bˈiː"


@pytest.mark.parametrize("read", ["bˈiː", "bˈeɪ"])
def test_words_that_sound_the_same_keep_their_own_reading_among_joined_words(read):
    """Each shuffled text has its known reading. espeak-ng gives "Bae" the *read* one, wrong or already right."""
    known = [("bee", "bˈiː"), ("bee", "bˈiː"), ("Bae", ""), ("in the", "ɪnðə"), ("of the", "ʌvðə"), ("for a", "fɚɹə"), ("saw", "sˈɔː"),
             ("garden", "ɡˈɑːɹdən"), ("died", "dˈaɪd"), ("and", "ænd"), ("beautiful", "bjˈuːɾifəl")]
    shuffle = random.Random(1).shuffle
    for _ in range(500):
        shuffle(known)
        text = " ".join(word for word, _ in known)
        given, right = (" ".join(sound or bae for _, sound in known) for bae in (read, "bˈeɪ"))
        assert correct_english(text, given, "en-us") == right, text


def test_a_number_of_several_readings_keeps_the_place():
    read = "wˈʌn θˈaʊzənd fˈɔːɹhˈʌndɹɪd nˈaɪnti tˈuː maɪ hˈʌsbənd ænd ɪnðə hˈaʊs ʌvðə kˈɪŋ"
    assert correct_english("1492 my husband and in the house of the king", read, "en-us") == read.replace("sb", "zb")


def test_words_that_espeak_writes_together_keep_the_place():
    assert correct_english("in the bee and Bae", "ɪnðə bˈiː ænd bˈiː", "en-us") == "ɪnðə bˈiː ænd bˈeɪ"


@pytest.mark.parametrize("text", [
    "Did he really read the letter yesterday?", "Did the teacher read it yesterday?", "Didn't she ever read it last year?",
    "We must import business rules.", "You shouldn't import rules.", "We could import rules.", "They would import price rules.",
    "I recommend that she read the instructions.", "It is essential that he read this.", "It is important he read this.", "They demanded she read it.",
    "The teacher required that she read it.", "I suggest he read it.", "She suggested he read the book.", "She insisted that he read it.",
    "My doctor suggested that she read the label.", "It is important that the teacher read it.", "Did that teacher read it?",
    "Mary suggested that he read the instructions tomorrow.", "I do not suggest he read this tomorrow.", "It is important Mary read this tomorrow.",
    "It's important he read this tomorrow.", "Did Mary suggest he read it?", "Mary and John suggest he read it.", "Mary insists that John read it.",
])
def test_a_verb_after_an_auxiliary_keeps_its_plain_form(text):
    assert respell_english(text) == text


@pytest.mark.parametrize("text", [
    "She had you read it yesterday.", "I will have you read the text.", "I'll have you read it.", "The teacher had you read it yesterday.",
    "She has you read it every day.", "They have you read it.", "She had the teacher read it yesterday.", "I want to have you read it.",
    "Did she have you read it yesterday?", "What did he have you read?", "Having the students read it yesterday was a good idea.",
    "What did the teacher have you read?", "Why would the teachers have you read it?", "When will my boss have you read it?",
    "What the teacher had you read was long.", "I liked what my boss had you read.", "The teacher never had you read it.", "Zoé had you read it.", "Yesterday the teacher had you read it.", "My old boss has the team read it.",
    "She had the teacher read it.",
    "He had everyone read it.",
    "Has she read-only access to the database?", "She read-only.", "He just read-protected it.", "They just read-protected it.",
])
def test_make_somebody_read_and_a_word_with_a_hyphen_take_the_plain_form(text):
    assert respell_english(text) == text.replace("read", "reed")


@needs_espeak
@pytest.mark.parametrize("text, sound", [
    ("She had you read it.", "ɹiːd"), ("I will have you read the text.", "ɹiːd"), ("What did he have you read?", "ɹiːd"),
    ("She had him read it yesterday.", "ɹiːd"), ("Will you have me read it?", "ɹiːd"), ("Have your son read this.", "ɹiːd"),
    ("They have read-only access.", "ɹiːd"), ("Did he really read the letter?", "ɹiːd"),
    ("Have you read it?", "ɹɛd"), ("What books have you read?", "ɹɛd"), ("Has the teacher read it?", "ɹɛd"), ("I have read it.", "ɹɛd"),
    ("The students have all read it.", "ɹɛd"), ("She read a book yesterday.", "ɹɛd"),
])
def test_read_sounds_right(text, sound):
    read = EspeakPhonemizer().phonemize_string(respell(text, "en-us"), "en-us")
    assert re.findall("ɹ(?:iː|ɛ)d", re.sub("[ˈˌ]", "", read)) == [sound]


@pytest.mark.parametrize("text", ["The section, which has its own read.", "Have your son read this.", "It is a book which has the best read."])
def test_a_noun_and_an_order_stay(text):
    assert respell_english(text) == text


@pytest.mark.parametrize("text", [
    "Have you read it?", "Why have you read it?", "What books have you read?", "And have you read it?", "Had you read it, you would know.",
    "Haven't you read it?", "Why hasn\u2019t she read it?", "Which book had you read yesterday?", "Why had the teacher read it yesterday?",
    "Which of the books have you read?", "How many of my messages have you read?", "Never before had you read such a thing.",
    "Not once have you read the instructions.", "Not only have you read it, you liked it.", "No sooner had you read it than it was gone.",
    "At no time have you read it.", "Hardly had you read it when it was gone.", "Since Monday have you read it?", "In the morning have you read it?",
    "What has the teacher read?", "Has the teacher read it?", "Has anyone read it?", "Hasn't your son ever read it?", "Never have I read such a thing.", "Tell me, have you read it?", "Did it work? Have you read it?", "I know you read it yesterday.",
])
def test_a_question_with_have_takes_the_participle(text):
    assert respell_english(text) == text.replace("read", "red")


@pytest.mark.parametrize("text, expected", [
    ("He really read the letter yesterday.", "He really red the letter yesterday."),
    ("If you can, he read it yesterday.", "If you can, he red it yesterday."),
    ("Have we never read it?", "Have we never red it?"), ("Has she read it?", "Has she red it?"), ("Do you have read-only access?", "Do you have reed-only access?"),
    ("Had the teacher really read it yesterday?", "Had the teacher really red it yesterday?"),
    ("She had him read it yesterday.", "She had him reed it yesterday."), ("They had read it yesterday.", "They had red it yesterday."),
    ("I know that she read it.", "I know that she red it."), ("It is surprising that he read it.", "It is surprising that he red it."),
    ("The data do not suggest he read it.", "The data do not suggest he red it."),
    ("Footage suggests that he read the letter.", "Footage suggests that he red the letter."),
    ("Analysis suggested he read it.", "Analysis suggested he red it."), ("Scans suggest he read it.", "Scans suggest he red it."),
    ("Mary insists that Mary read it yesterday.", "Mary insists that Mary red it yesterday."),
    ("Evidence suggests that he read it.", "Evidence suggests that he red it."),
    ("The important witness read it yesterday.", "The important witness red it yesterday."),
    ("The request he read was long.", "The request he red was long."),
    ("The evidence suggests that he read it.", "The evidence suggests that he red it."),
    ("He insists that he read the message.", "He insists that he red the message."),
    ("I saw that he read it.", "I saw that he red it."), ("As requested she read it aloud.", "As requested she red it aloud."),
    ("The family read it yesterday.", "The family red it yesterday."),
    ("I read the paper; every day is the same.", "I red the paper; every day is the same."),
    ("I read the paper every day, and I read a book.", "I read the paper every day, and I red a book."),
    ("When do we close, and what time does the bank close today?", "When do we close, and what time does the bank cloze today?"),
    ("When does it close? The shop is close.", "When does it cloze? The shop is close."),
])
def test_a_rule_reads_only_its_own_clause(text, expected):
    assert respell_english(text) == expected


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
            # A noise with no vowel, as "shh", has no stress.
            assert right.count("ˈ") == (word not in {"shh", "ssss", "zzzz", "mmmm", "pff", "pfft"}), word


@pytest.mark.parametrize("unit", ["a read ", "read you ", "did he read ", "please very a ", "and I read the book ", "when do we ",
                                  "hm ", "la, ", "mm-", "tra-la "])
def test_a_long_text_takes_linear_time(unit):
    def seconds(length: int) -> float:
        text = unit * (length // len(unit))
        return min(timeit.repeat(lambda: respell_english(text), number=1, repeat=3))
    # four times the text takes sixteen times as long when the time grows with the square
    assert seconds(80_000) < 9 * seconds(20_000)


@pytest.mark.parametrize("words, sounds", [("husband ", "hˈʌsbənd "), ("in the husband ", "ɪnðə hˈʌsbənd "), ("husband. ", "hˈʌsbənd\n"),
                                           ("husband,", "hˈʌsbənd, ")])
def test_a_long_reading_is_corrected_in_linear_time(words, sounds):
    def seconds(count: int) -> float:
        return min(timeit.repeat(lambda: correct_english(words * count, sounds * count, "en-us"), number=1, repeat=3))
    assert correct_english(words * 500, sounds * 500, "en-us") == sounds.replace("s", "z") * 500
    assert seconds(8_000) < 9 * seconds(2_000)


def test_only_english_text_is_respelled():
    assert respell("Close the door", "de") == "Close the door"
    assert respell("Close the door", "en-us") == "cloze the door"
    assert "cloze" not in respell("Close the door", "fr")
    assert correct("my husband", "maɪ hˈʌsbənd", "de") == "maɪ hˈʌsbənd"


@pytest.mark.parametrize("mark", [",", ";", ":", ".", "!", "?"])
def test_a_clause_symbol_can_follow_the_word(mark):
    assert correct_english(f"My husband{mark} now", f"maɪ hˈʌsbənd{mark} nˈaʊ", "en-us") == f"maɪ hˈʌzbənd{mark} nˈaʊ"
    assert correct_english(f"now{mark} husband", f"nˈaʊ{mark}hˈʌsbənd", "en-us") == f"nˈaʊ{mark}hˈʌzbənd"


@needs_espeak
def test_the_backend_gives_the_phonemes_of_espeak():
    """The corrections are a step that the caller asks for. A voice learned what espeak-ng writes."""
    espeak = EspeakPhonemizer()
    for text in ("Close the door", "She read a book", "my husband"):
        assert espeak.phonemize_string(text, "en-us") == espeak._run_espeak_command(
            ["-q", "-x", "--ipa", "-v", "en-us"], input_text=text)


@pytest.mark.parametrize("text, expected", [
    ("It is never used to make bread.", "It is never used to make bread."), ("It was also used to make bread.", "It was also used to make bread."),
    ("I never used to make bread.", "I never yoost to make bread."), ("That is what people used to say.", "That is what people yoost to say."),
    ("This room is also used to have meetings.", "This room is also used to have meetings."),
    ("I never used to have meetings.", "I never yoost to have meetings."),
    ("That is what I always used to say.", "That is what I always yoost to say."),
    ("The town is bigger than it used to be.", "The town is bigger than it yoost to be."),
    ("This used to be my home.", "This yoost to be my home."), ("Chris used to live here.", "Chris yoost to live here."),
    ("The square used to be a park.", "The square yoost to be a park."),
    ("Where the mall is now used to be a field.", "Where the mall is now yoost to be a field."),
    ("Where the mall is now used to have a fountain.", "Where the mall is now yoost to have a fountain."),
    ("Where the bank is now used to live a baker.", "Where the bank is now yoost to live a baker."),
    ("What the mall is now used to be was a field.", "What the mall is now yoost to be was a field."),
    ("A fake name is used to be anonymous.", "A fake name is used to be anonymous."),
    ("Where are you? This mask is used to be unseen.", "Where are you? This mask is used to be unseen."),
    ("This room is now used to have meetings.", "This room is now used to have meetings."),
    ("The room where we met is now used to have meetings.", "The room where we met is now used to have meetings."),
    ("What equipment is used to have video calls?", "What equipment is used to have video calls?"),
    ("Where we met is now used to have meetings.", "Where we met is now used to have meetings."),
    ("The room where we meet is now used to be a shop.", "The room where we meet is now yoost to be a shop."),
    ("What is now a park used to be a lake.", "What is now a park yoost to be a lake."),
])
def test_used_to_is_no_habit_after_be_and_an_adverb(text, expected):
    assert respell_english(text) == expected


def test_every_right_reading_names_its_dictionary_entry():
    """Column 6 is the source of the American reading, and column 7 that of the British one."""
    lines = (Path(en.__file__).parent / "en_words.tsv").read_text(encoding="utf-8").splitlines()
    for line in lines:
        if line.startswith("#"):
            continue
        word, _, american, _, british, american_source, british_source = line.split("\t")
        assert american or british, word
        for reading, source in ((american, american_source), (british, british_source)):
            assert bool(reading) == bool(re.fullmatch(r"(?:cmudict|britfone|wikt|webster1913):\S.*", source)), word


@pytest.mark.parametrize("voice", ["en", "en-gb"])
def test_a_voice_with_other_phonemes_gets_no_word_correction(voice):
    """The docs say so. The homographs are spelled for every English voice."""
    assert correct("my husband", "maɪ hˈʌsbənd", voice) == "maɪ hˈʌsbənd"
    assert respell("Close the door.", voice) == "cloze the door."


def test_err_is_a_word():
    assert respell("To err is human.", "en-us") == "To err is human."


@needs_espeak
@pytest.mark.parametrize("text, lang, expected", [
    ("Kudos.", "en-us", "kˈuːdoʊs"), ("Mugabe.", "en-us", "muːɡˈɑːbeɪ"), ("Vuitton.", "en-gb-x-rp", "vɪtˈɒn"), ("McMahon.", "en-gb-x-rp", "məkmˈɑːn"),
    ("McCarthy.", "en-us", "məkˈɑːɹθi"), ("MacArthur.", "en-us", "məkˈɑːɹθɚ"),
])
def test_a_corrected_word_has_the_reading_of_its_source(text, lang, expected):
    assert phonemes(text, lang) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Shh!", "ʃː"), ("Shhhh, my dear.", "ʃː maɪ dˈɪɹ"), ("Hmmm…", "hˈəm"), ("Mmmm, good.", "mː ɡˈʊd"), ("Mhm.", "əmhˈəm"),
    ("Brrr!", "bˈɜː"), ("Grrr!", "ɡˈɜː"), ("Pssst!", "psst"), ("Pfft!", "pft"), ("Zzz…", "zː"), ("Ssss!", "sː"),
    ("Aaah!", "ˈɑː"), ("Oooh!", "ˈuː"), ("Ohhh!", "ˈoʊ"), ("Ow!", "ˈaʊ"), ("Woof!", "wˈʊf"), ("Hooray!", "hʊɹˈeɪ"),
    ("Boo-hooo!", "bˈuːhˈuː"),
])
def test_a_noise_is_no_spelling(text, expected):
    """A tale is full of them, and espeak-ng says the names of the letters of "Shh"."""
    assert phonemes(text) == expected


# ``en_noises.py`` and ``en_words.tsv`` name the entry of each. "hahaha", "mwahaha" and "tra-la-la" have no transcription, and
# take the sounds of "ha", "mwah" and "la".
@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Hahaha!", "hˈɑːhˈɑːhˈɑː"), ("HAHAHAHA!", "hˈɑːhˈɑːhˈɑːhˈɑː"), ("hahah", "hˈɑːhˈɑː"), ("hohoho", "hˈoʊhˈoʊhˈoʊ"),
    ("Mwahaha!", "mwˈɑː hˈɑː hˈɑː"), ("Mwa-ha-ha!", "mwˈɑː hˈɑːhˈɑː"), ("Muahahaha!", "mwˈɑː hˈɑː hˈɑː hˈɑː"),
    ("Heh.", "hˈɛ"), ("heh-heh", "hˈɛ hˈɛ"), ("Oho!", "ˌoʊhˈoʊ"), ("Ta-da!", "tədˈɑː"), ("TA-DAAA!", "tədˈɑː"), ("Hmph!", "hˈəmf"), ("Harrumph!", "hɚɹˈʌmf"), ("Yippee!", "jɪpˈiː"),
    ("Hm…", "hˈəm"), ("Hm, yes.", "hˈəm jˈɛs"), ("mm-hmm", "əmhˈəm"), ("Mm-hm.", "əmhˈəm"), ("mmhmm", "əmhˈəm"), ("Mm, yes.", "mː jˈɛs"),
    ("MMM!", "mː"), ("Mmm", "mː"), ("MMMM", "mː"), ("Chapter 3\nMm!", "tʃˈæptɚ θɹˈiː mː"), ("ZZZ!", "zː"), ("zzzzzzz", "zː"), ("zzz-zzz", "zː zː"), ("Sss…", "sː"), ("Sh! He sleeps.", "ʃː hiː slˈiːps"), ("SH!", "ʃː"),
    ("La, la, la!", "lˈɑː lˈɑː lˈɑː"), ("la-la-la", "lˈɑːlˈɑːlˈɑː"), ("Tra-la-la!", "tɹˈɑːlˈɑːlˈɑː"), ("tralala", "tɹˈɑːlˈɑːlˈɑː"),
    ("Bow-wow!", "bˈaʊwˈaʊ"), ("bow wow", "bˈaʊwˈaʊ"), ("Tu-whit, tu-whoo!", "tʊwˈɪt tʊwˈuː"), ("To-whit! To-whoooo!", "tʊwˈɪt tʊwˈuː"),
    ("Cuckoo!", "kˈuːkuː"), ("Kerplunk!", "kɚplˈʌŋk"), ("Atishoo!", "ɐtˈɪʃuː"),
])
def test_an_onomatopoeia_has_its_dictionary_reading(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("He went to the store.", "hiː wɛnt tə ðə stˈɔːɹ"), ("hee-hee", "hˈiːhˈiː"), ("hehe", "hiːhˈiː"), ("he-he", "hiːhˈiː"), ("Oh!", "ˈoʊ"),
    ("take a bow", "tˈeɪk ɐ bˈaʊ"), ("La Jolla", "lɐhˈɔɪə"),
])
def test_an_ordinary_word_or_a_right_laugh_is_left_alone(text, expected):
    assert phonemes(text) == expected


@needs_espeak
def test_a_british_onomatopoeia_has_its_own_reading():
    assert phonemes("Cuckoo!", "en-gb") == "kˈʊkuː"
    assert phonemes("Harrumph! Oho!", "en-gb") == "həɹˈʌmf ˌəʊhˈəʊ"


@pytest.mark.parametrize("text", [
    "Henry VIII had 3 mm of rain.", "ZZ Top", "a grade of AAA", "the SSS", "too good", "see www.example.com", "The committee will meet.",
    "HM Treasury", "a path of 5 hm", "from LA, LA is far", "to who", "Tada said so.", "run the sh command", "He, he said, is here.",
    "3  mm!", "3 \u00a0 mm…", "a path of 5   hm", "3  mm hmm", "chapter viii", "page xiii", "the XVIIIth century", "the XXXIInd", "the xxxist",
    "an SSSI", "the ssh key", "an SSH key", "9 am PST", "an HMM", "To err is human.", "the AAAS", "the IEEE", "the CCCP", "size XXXL",
])
def test_a_text_with_no_noise_is_left_alone(text):
    assert respell_noises(text) == text


@pytest.mark.parametrize("text", ["Nooo!", "Yesss!", "Pleeease!", "Sweeeet!", "Hellllo!", "Miiist!", "it is sooo cold"])
def test_a_word_that_is_drawn_out_is_no_noise(text):
    """To write it as a word is the work of the program that prepares the text."""
    assert respell_noises(text) == text


def test_every_noise_names_the_entry_that_gives_its_reading():
    lines = Path(en_noises.__file__).read_text(encoding="utf-8").splitlines()
    table = (Path(en.__file__).parent / "en_words.tsv").read_text(encoding="utf-8")
    for noise, spelled in {**en_noises._NOISES, **en_noises._LONG_NOISES}.items():
        named = any(line.startswith(f'    "{noise}":') and re.search(r"# (?:wikt|cmudict) ", line) for line in lines)
        assert named or f"\n{spelled}\t" in table, noise


@pytest.mark.parametrize("text", ["a cafe\u0301", "an expose\u0301 on lead", "my fiance\u0301e"])
def test_an_accent_apart_from_its_letter_reads_as_one_with_it(text):
    """The letter and its accent are one character in the rules. With nothing to correct, the text stays as it is."""
    composed = unicodedata.normalize("NFC", text)
    assert respell(text, "en-us") == (text if respell(composed, "en-us") == composed else respell(composed, "en-us"))
    assert correct("the saute\u0301 pan of my husband", "ðə sɔːtˈeɪ pˈæn ʌv maɪ hˈʌsbənd", "en-us").endswith("hˈʌzbənd")
