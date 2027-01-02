"""The readings of French that espeak-ng gets wrong, and that the respelling corrects.

The expected phonemes are those of espeak-ng 1.52.0 for the respelled text. Each reading was checked
against its source: Lexique 3.83 and the sources of ``sources/espeak_fr_extra.tsv`` for words, and for liaison and
homographs the sources that each rule of ``fr.py`` names.
"""
import re
import shutil
import time
import timeit
import unicodedata
from pathlib import Path

import pytest

from scriptconv_copyleft.espeak_corrections import correct, fr, fr_noises, respell
from scriptconv_copyleft.espeak_corrections.fr import correct_french, respell_french
from scriptconv_copyleft.espeak_corrections.fr_noises import respell_noises
from scriptconv_copyleft.phonemizers.mul import EspeakPhonemizer

SOURCES = Path(__file__).resolve().parent.parent / "sources"
needs_espeak = pytest.mark.skipif(not shutil.which("espeak-ng"), reason="needs the espeak-ng program")


def phonemes(text: str) -> str:
    """What espeak gives for the respelled French *text*, without the marks that no reading here is about."""
    read = EspeakPhonemizer().phonemize_string(respell(text, "fr"), "fr")
    return " ".join(re.sub(r"[ˈˌː\-]", "", read).split())


def corrected(text: str) -> str:
    """What espeak gives for French *text* with both steps, without the marks, and without the spaces between the words."""
    spelled = respell(text, "fr")
    read = EspeakPhonemizer().phonemize_string(spelled, "fr")
    return re.sub(r"[ˈˌː\-\s]", "", correct(spelled, read, "fr"))


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    # Words read with the English voice.
    ("mal au dos", "mal o do"), ("le rythme", "lə ʁitm"), ("la menthe", "la mɑ̃t"), ("le week-end", "lə wikɛnd"),
    ("à Annecy", "a ansi"), ("l'authentique mythe", "lotɑ̃tik mit"), ("LE DOS DE PAUL", "lə do də pɔl"),
    # Words read with a wrong rule.
    ("la huitième", "la yitjɛm"), ("un testament", "œ̃ tɛstamɑ̃"), ("la cheville", "la ʃəvij"),
    ("ils déroulent", "il deʁul"), ("à Reims", "a ʁɛ̃s"), ("du respect", "dy ʁɛspɛ"),
])
def test_a_misread_word_gets_its_dictionary_reading(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    # Lexique has another sound in the plural than in the singular.
    ("des démangeaisons", "de demɑ̃ʒɛzɔ̃"), ("les étrilles", "lez etʁij"), ("les charmilles", "le ʃaʁmij"),
    ("des soins bienfaisants", "de swɛ̃ bjɛ̃fəzɑ̃"), ("les footballeurs", "le futbɔlœʁ"), ("les patriarches", "le patʁiaʁʃ"), ("les joggeurs", "le dʒoɡœʁ"),
    ("deux ziggourats", "dø ziɡuʁat"), ("les gageures", "le ɡaʒyʁ"),
    # The plural -s of a loan is mute.
    ("des cookies", "de kuki"), ("des bugs", "de bœɡ"), ("trois looks", "tʁwa luk"), ("les blinis", "le blini"),
    ("les guérilleros", "le ɡeʁijeʁo"), ("les ladys", "le lɛdi"), ("des insights", "dez insajt"), ("les pesos", "le pezo"),
    ("des punchs", "de pɔ̃ʃ"), ("les hooligans", "le uliɡan"), ("les ranchs", "le ʁɑ̃tʃ"), ("les tankers", "le tɑ̃kɛʁ"),
    ("les logos", "le loɡo"), ("les levers de soleil", "le ləve də solɛj"), ("les hobbies", "le ɔbi"), ("les chilis", "le ʃili"), ("les quadras", "le kwadʁa"), ("dix miles", "di majl"),
    ("deux beagles", "dø biɡœl"), ("les azulejos", "lez azuleʒo"), ("les toundras", "le tundʁa"),
    # These keep their s, or have a sound of their own.
    ("des chips", "de ʃips"), ("des tapas", "de tapas"), ("Los Angeles", "lɔsɑ̃ʒlɛs"), ("Carlos", "kaʁlɔs"), ("Gladys", "ɡladis"),
    ("McDonald's", "makdɔnald"), ("des œufs", "dez ø"), ("les bœufs", "le bø"),
    # A noun in -ers is not the verb in -er.
    ("les posters", "le pɔstɛʁ"), ("des flippers", "de flipœʁ"),
])
def test_a_plural_sounds_as_its_singular(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("il est exempté", "il ɛt ɛɡzɑ̃te"), ("ils sont exemptés", "il sɔ̃t ɛɡzɑ̃te"), ("une exemption", "yn ɛɡzɑ̃psjɔ̃"),
    ("un lion dompté", "œ̃ ljɔ̃ dɔ̃te"), ("des lions domptés", "de ljɔ̃ dɔ̃te"), ("le dompteur", "lə dɔ̃tœʁ"),
    ("ils domptent les lions", "il dɔ̃t le ljɔ̃"), ("un cheval indomptable", "œ̃ ʃəval ɛ̃dɔ̃tabl"),
])
def test_the_p_of_dompter_and_exempter_is_mute(text, expected):
    """TLFi: [dɔ̃te], [ɛɡzɑ̃te]. The p of "exemption" sounds."""
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("les ladies arrivent", "le lɛjdi aʁiv"), ("les ranches ouvrent", "le ʁɑ̃tʃ uvʁ"),
    ("les ladies et les lords", "le lɛjdi e le lɔʁd"), ("les blues et le jazz", "le bluz e lə dʒaz"), ("les homonymes et", "lez omonim e"),
])
def test_a_plural_of_the_table_keeps_its_reading_before_a_verb(text, expected):
    """The rule that takes the mute s off a plural left "ladie", which the table has not."""
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("un fœtus", "œ̃ fetys"), ("un phœnix", "œ̃ feniks"), ("ma belle-sœur", "ma bɛlsœʁ"), ("un bœuf", "œ̃ bœf"),
    ("un hors-d'œuvre", "œ̃ ɔʁdœvʁ"), ("un chef-d'œuvre", "œ̃ ʃɛdœvʁ"), ("des chefs-d’œuvre", "de ʃɛdœvʁ"),
    ("ils manœuvrent", "il manœvʁ"), ("un poumon œdémateux", "œ̃ pumɔ̃ edematø"),
])
def test_a_word_with_a_ligature_sounds_as_it_does_with_two_letters(text, expected):
    """Lexique writes "oe" where a text writes "œ"."""
    assert phonemes(text) == phonemes(text.replace("œ", "oe")) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("les portes ouvertes", "le pɔʁtz uvɛʁt"), ("ils les aiment", "il lez ɛm"), ("elles arrivent", "ɛlz aʁiv"),
    ("allez-y", "alezi"), ("vas-y", "vazi"), ("cent ans", "sɑ̃t ɑ̃"), ("cent euros", "sɑ̃t øʁo"),
    ("comment allez-vous", "kɔmɑ̃ talevu"), ("un léger accent", "œ̃ leʒɛʁ aksɑ̃"), ("Saint-Étienne", "sɛ̃tetjɛn"),
    ("les Champs-Élysées", "le ʃɑ̃zelize"),
    # An adjective in a nasal vowel loses it when it links (OQLF 23545).
    ("un bon ami", "œ̃ bɔn ami"), ("mon ancien ami", "mɔ̃n ɑ̃sjɛn ami"), ("en plein air", "ɑ̃ plɛn ɛʁ"),
    ("au Moyen Âge", "o mwajɛn aʒ"),
])
def test_an_obligatory_liaison_is_made(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Ont-ils un chien", "ɔ̃til œ̃ ʃjɛ̃"), ("le premier est arrivé", "lə pʁəmje ɛt aʁive"),
    ("un pays immense", "œ̃ pɛi imɑ̃s"), ("le bras est cassé", "lə bʁa ɛ kase"), ("Thomas a faim", "tɔma a fɛ̃"),
    ("mesdames et messieurs", "medam e mesjø"), ("les garçons ont faim", "le ɡaʁsɔ̃ ɔ̃ fɛ̃"),
    ("les portes ouvrent", "le pɔʁt uvʁ"), ("les magasins ouvrent à neuf heures", "le maɡazɛ̃ uvʁ a nœv œʁ"),
    ("les voisins arrivent", "le vwazɛ̃ aʁiv"), ("les choses avancent", "le ʃɔz avɑ̃s"),
    ("cent onze", "sɑ̃ ɔ̃z"), ("cent un ans", "sɑ̃ œ̃n ɑ̃"), ("pour cent en tout", "puʁ sɑ̃ ɑ̃ tu"),
    ("c'est bon à savoir", "sɛ bɔ̃ a savwaʁ"), ("Quelqu'un est venu", "kɛlkœ̃ ɛ vəny"),
])
def test_a_forbidden_liaison_is_not_made(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Il est neuf heures vingt à Montréal", "il ɛ nœv œʁ vɛ̃ a mɔ̃ʁeal"),
    ("Il est neuf heure vingt", "il ɛ nœv œʁ vɛ̃"), ("dix-neuf heures et quart", "diznœv œʁ e kaʁ"),
    ("deux heures et demie", "døz œʁ e dəmi"), ("vingt-neuf ans et demi", "vɛ̃tnœv ɑ̃ e dəmi"),
    # A number before a word that it does not count makes no liaison.
    ("un mètre quatre-vingts et plus", "œ̃ mɛtʁ katʁvɛ̃ e plys"), ("trois et demi", "tʁwa e dəmi"),
    ("ils sont trois à table", "il sɔ̃ tʁwa a tabl"), ("six et sept", "sis e sɛt"), ("dix en tout", "dis ɑ̃ tu"),
    ("de dix à douze ans", "də dis a duz ɑ̃"), ("deux cents en tout", "dø sɑ̃ ɑ̃ tu"), ("cent aussi", "sɑ̃ osi"),
    ("un et demi", "œ̃ e dəmi"), ("dix ans ou plus", "diz ɑ̃ u plys"), ("deux à deux", "døz a dø"), ("deux en un", "døz ɑ̃n œ̃"),
    ("deux après-midis", "døz apʁɛmidi"), ("quatre-vingts ans", "katʁvɛ̃z ɑ̃"),
    ("vingt et un ans", "vɛ̃teœ̃n ɑ̃"), ("vingt ans", "vɛ̃t ɑ̃"), ("neuf enfants", "nœf ɑ̃fɑ̃"),
    ("vingt et unième", "vɛ̃teynjɛm"), ("cinq euros et dix centimes", "sɛ̃k øʁo e di sɑ̃tim"),
])
def test_the_time_and_counted_units(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Il est de l'est", "il ɛ də lɛst"), ("Il l'est", "il lɛ"),
    ("un os", "œ̃n ɔs"), ("des os", "dez o"),
    ("mes fils", "me fis"), ("les fils électriques", "le filz elɛktʁik"), ("les fils de Paul", "le fis də pɔl"),
    ("deux plus deux", "dø plys dø"), ("je n'en veux plus", "ʒə nɑ̃ vø ply"), ("en plus", "ɑ̃ plys"),
    ("les personnes de plus de dix ans", "le pɛʁsɔn də ply də diz ɑ̃"), ("Plus une ville est grande", "plyz yn vil ɛ ɡʁɑ̃d"),
    ("une vis", "yn vis"), ("je vis", "ʒə vi"), ("se fier à lui", "sə fje a lyi"), ("il est fier", "il ɛ fjɛʁ"),
    ("un supporter de Lyon", "œ̃ sypɔʁtɛʁ də ljɔ̃"), ("je ne peux pas le supporter", "ʒə nə pø pa lə sypɔʁte"),
    ("en fait, il pleut", "ɑ̃ fɛt il plø"), ("il en fait trop", "il ɑ̃ fɛ tʁo"),
    ("il pressent un danger", "il pʁesɑ̃ œ̃ dɑ̃ʒe"), ("ils pressent le pas", "il pʁɛs lə pa"),
    ("les clients affluent", "le kliɑ̃ afly"), ("un élève négligent", "œ̃n elɛv neɡliʒɑ̃"),
    ("un jean", "œ̃ dʒin"), ("Jean est là", "ʒɑ̃ ɛ la"),
])
def test_a_homograph_follows_the_words_around(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    *((f"vent du {east}", "vɑ̃ dy nɔʁɛst") for east in (
        "nord-est", "Nord-Est", "NORD-EST", "nord est", "nord - est", "nord – est", "nord\u2011est", "nord\u00a0est")),
    ("vent de sud-est", "vɑ̃ də sydɛst"), ("vent est-nord-est", "vɑ̃ ɛstnɔʁɛst"), ("vent est", "vɑ̃ ɛst"),
    ("la côte est", "la kot ɛst"), ("la partie est de la ville", "la paʁti ɛst də la vil"), ("plein est", "plɛ̃ ɛst"),
    ("le secteur est de Montréal", "lə sɛktœʁ ɛst də mɔ̃ʁeal"), ("direction est", "diʁɛksjɔ̃ ɛst"),
    ("boulevard Saint-Joseph Est", "bulvaʁ sɛ̃ʒozɛf ɛst"), ("l'autoroute Est", "lotoʁut ɛst"),
    ("nord, sud, est, ouest", "nɔʁ syd ɛst wɛst"), ("l'est et l'ouest", "lɛst e lwɛst"), ("c'est l'est", "sɛ lɛst"),
    ("l'autoroute 40 Est ferme ce soir", "lotoʁut kaʁɑ̃t ɛst fɛʁm sə swaʁ"), ("Montréal Est dort", "mɔ̃ʁeal ɛst dɔʁ"),
    ("la rue Sherbrooke Est fermée", "la ʁy ʃɛʁbʁuk ɛst fɛʁme"), ("prenez la sortie Est du stade", "pʁəne la sɔʁti ɛst dy stad"),
    ("le boulevard Saint-Joseph Est est fermé", "lə bulvaʁ sɛ̃ʒozɛf ɛst ɛ fɛʁme"), ("il va à Sherbrooke Est demain", "il va a ʃɛʁbʁuk ɛst dəmɛ̃"),
    ("Est", "ɛst"),
])
def test_east_is_read_with_its_last_letters(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    # espeak-ng joins "nord est" and "sud est" everywhere.
    ("le nord est froid", "lə nɔʁ ɛ fʁwa"), ("le sud est magnifique", "lə syd ɛ maɲifik"),
    ("le vent est fort", "lə vɑ̃ ɛ fɔʁ"), ("la côte est belle", "la kot ɛ bɛl"), ("il l'est", "il lɛ"),
    ("la zone est de dix mètres", "la zon ɛ də di mɛtʁ"), ("la sortie est fermée", "la sɔʁti ɛ fɛʁme"),
    ("la partie est de la plus haute importance", "la paʁti ɛ də la ply ot ɛ̃pɔʁtɑ̃s"),
    ("Où Est Charlie", "u ɛ ʃaʁli"), ("la rue Sherbrooke est fermée", "la ʁy ʃɛʁbʁuk ɛ fɛʁme"),
])
def test_the_verb_est_stays_a_verb(text, expected):
    assert phonemes(text) == expected


@pytest.mark.parametrize("text", [
    "Quel Est Le Problème ?", "Jean Est Là", "Jean Est là", "Marie Est à la maison", "Le Chat Est dans la cuisine", "Zoé Est contente", "La route Est fermée", "La ligne Est fermée", "L'autoroute Est bloquée ce soir.",
    "La porte Est très lourde", "La gare Est ouverte", "Où Est Charlie ?", "La sortie est de l'autre côté.",
    "La direction est de la responsabilité du maire.", "La côte est de l'autre côté.",
])
def test_a_title_and_a_subject_keep_the_verb_est(text):
    assert "este" not in respell_french(text)


def test_a_long_run_of_spaces_is_read_fast():
    start = time.perf_counter()
    respell_french("princes" + " " * 20_000 + "xxx")
    assert time.perf_counter() - start < 2


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    # first names and surnames
    ("Anthony", "ɑ̃tɔni"), ("Régis", "ʁeʒis"), ("Mathilde", "matild"), ("Michaël", "mikaɛl"), ("Rémy", "ʁemi"),
    ("Yanis", "janis"), ("Ghislaine", "ɡilɛn"), ("Lucas Lefebvre", "lyka ləfɛvʁ"), ("Monsieur Fernandez", "məsjø fɛʁnɑ̃dɛz"),
    ("Madame Proulx", "madam pʁu"), ("Thérèse Therrien", "teʁɛz tɛʁjɛ̃"), ("Roy", "ʁwa"), ("ANTHONY FLEURY", "ɑ̃tɔni flœʁi"),
    # brands
    ("iPhone", "ajfɔn"), ("Facebook", "fɛsbuk"), ("Boeing", "boiŋ"),
    ("Mitsubishi", "mitsybiʃi"), ("Netflix", "nɛtfliks"),
    # abbreviations that people spell out
    ("la TPE", "la tepeø"), ("le TER", "lə teøɛʁ"), ("le RER", "lə ɛʁøɛʁ"), ("une PME", "yn peɛmø"), ("l'UE", "lyø"), ("l'EPA", "løpea"),
    # places
    ("Anvers", "ɑ̃vɛʁs"), ("Damas", "damas"), ("Boston", "bɔstɔn"), ("La Haye", "laɛ"),
])
def test_names_brands_and_places_sound_as_people_say_them(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Nguyen", "nɡijɛn"), ("un postillon", "œ̃ pɔstijɔ̃"), ("une cuiller", "yn kyijɛʁ"),
    ("la chantilly", "la ʃɑ̃tiji"), ("il faut osciller", "il fot ɔsile"),
])
def test_no_y_sound_is_doubled(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("ils ouvrent à neuf heures", "ilz uvʁ a nœv œʁ"), ("ils jouent ensemble", "il ʒu ɑ̃sɑ̃bl"),
    ("ils parlaient ensemble", "il paʁlɛ ɑ̃sɑ̃bl"), ("les trains partent à midi", "le tʁɛ̃ paʁt a midi"),
    # The auxiliaries link, and so does a verb with its subject after it.
    ("ils ont un chien", "ilz ɔ̃t œ̃ ʃjɛ̃"), ("arrivent-ils", "aʁivtil"),
])
def test_a_plural_verb_does_not_link_its_t(text, expected):
    assert phonemes(text).replace(" ", "") == expected.replace(" ", "")


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("ils ne pouvaient atteindre la ville", "il nə puvɛt atɛ̃dʁ la vil"), ("elles devaient aller au bois", "ɛl dəvɛt ale o bwa"),
    ("ils voulaient entrer", "il vulɛt ɑ̃tʁe"), ("ils pourraient écouter", "il puʁɛt ekute"),
    # The singular links the same way (Delattre, page 32), and a verb before another word than an infinitive does not.
    ("elle voulait atteindre la branche", "ɛl vulɛt atɛ̃dʁ la bʁɑ̃ʃ"), ("ils allaient ensemble", "ilz alɛ ɑ̃sɑ̃bl"),
    ("ils savaient hier", "il savɛ jɛʁ"), ("elles devaient encore une pomme", "ɛl dəvɛ ɑ̃kɔʁ yn pɔm"), ("ils allaient entre les arbres", "ilz alɛ ɑ̃tʁ lez aʁbʁ"), ("ils parlaient avec lui", "il paʁlɛ avɛk lyi"),
])
def test_a_verb_links_to_its_infinitive(text, expected):
    assert phonemes(text).replace(" ", "") == expected.replace(" ", "")


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("vous allez à Paris", "vuz ale a paʁi"), ("allez à table", "ale a tabl"), ("le nez et la bouche", "lə ne e la buʃ"),
])
def test_a_word_in_ez_keeps_its_closed_e(text, expected):
    assert phonemes(text).replace(" ", "") == expected.replace(" ", "")


@pytest.mark.parametrize("text", ["Le damas de la nappe.", "Un lot de cartes.", "Zoé Bérubé est là."])
def test_a_common_word_is_not_taken_for_a_name(text):
    assert respell_french(text) == text


@pytest.mark.parametrize("text", [
    "Un petit ami.", "Un grand homme.", "Nous avons un ami.", "De temps en temps.",
    "Tout à fait.", "Arts et métiers.", "Un moyen efficace.", "Le vent léger apporte la pluie.",
])
def test_what_espeak_reads_right_is_left_alone(text):
    assert respell_french(text) == text


@pytest.mark.parametrize("text", ["", " ", "-", "'", "’", "l'", "d’", "...", "y", "-y", "«\u00a0»", "1 + 1", "\n", "a\u0301"])
def test_odd_text_passes(text):
    assert respell_french(text).replace("'", "’") == text.replace("'", "’")


@pytest.mark.parametrize("text, title", [
    ("NEW YORK", "New York"), ("LOS ANGELES", "Los Angeles"), ("À NEW YORK, DEMAIN", "À New York, demain"),
])
def test_a_phrase_in_capitals_reads_as_in_title_case(text, title):
    assert respell_french(text).lower() == respell_french(title).lower() != title.lower()


@pytest.mark.parametrize("text", ["JEAN EST LÀ", "BEN EST LÀ", "Jean est là"])
def test_a_name_stays_a_name_in_capitals(text):
    assert respell_french(text) == text


@pytest.mark.parametrize("text, expected", [
    ("SAINT-ÉTIENNE", "SAINT-tétienne"), ("SAINT-YVES", "SAINT-tyves"), ("SAINT-HILAIRE", "SAINT-tilaire"),
    ("Saint-Étienne", "Saint-tétienne"),
    # a small letter after it, or no hyphen in capitals: not a name
    ("le saint-empire", "le saint-empire"), ("SAINT ET SAUF", "SAINT ET SAUF"),
])
def test_saint_links_to_a_name_in_capitals_too(text, expected):
    assert respell_french(text) == expected


def test_a_correction_does_not_change_how_the_rest_in_capitals_reads():
    """The context rules write small letters, so whether the text is in capitals is known before them."""
    alone, after = respell_french("LE DOS"), respell_french("VINGT ET UNE HEURES, LE DOS")
    assert alone != "LE DOS" and after.endswith(alone)


@pytest.mark.parametrize("text", ["five o'clock", "no man's land"])
def test_both_apostrophes_find_a_phrase(text):
    assert respell_french(text) == respell_french(text.replace("'", "\u2019")) != text


@pytest.mark.parametrize("unit", ["s'y ", "s'en ", "l'y ", "ne me "])
def test_repeated_clitics_take_linear_time(unit):
    start = time.perf_counter()
    respell_french("ils " + unit * 2000 + "xxx")
    assert time.perf_counter() - start < 5


@pytest.mark.parametrize("unit", ["ne me ", "les les ", "je ne les ", "peut vraiment ", "est pas ", "le supporter et ",
                                  "les petites dents ", "qui émergent ", "en plus d'un "])
def test_a_long_row_of_the_words_of_a_rule_takes_linear_time(unit):
    def seconds(count: int) -> float:
        return min(timeit.repeat(lambda: respell_french(unit * count), number=1, repeat=3))
    # four times the text takes sixteen times as long when the time grows with the square
    assert seconds(6_000) < 9 * seconds(1_500)


@pytest.mark.parametrize("space", [" ", "\n", "\t", "\u00a0"])
def test_any_white_space_tells_a_text_in_capitals_from_an_abbreviation(space):
    assert respell_french(f"LE{space}DOS") == f"LE{space}dau"
    assert respell_french(f"DOS{space}") == f"DOS{space}"


@pytest.mark.parametrize("text, expected", [
    ("Lopes et Dupont.", "lopèsse et Dupon."), ("LOPES ET DUPONT", "lopèsse ET Dupon"),
    ("Notre Damas antique.", "Notre damasse antique."), ("Thomas et Marie", "tomma et Marie"),
    ("les princes et le roi", "les prince et le roi"),
])
def test_a_name_before_a_link_word_keeps_its_own_entry(text, expected):
    assert respell_french(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("François arrive", "fʁɑ̃swa aʁiv"), ("Lopes et Dupont arrivent", "lopɛs e dypɔ̃ aʁiv"), ("Dubois est là", "dybwa ɛ la"),
    ("Jean-François a parlé", "ʒɑ̃fʁɑ̃swa a paʁle"), ("Saint-François est loin", "sɛ̃fʁɑ̃swa ɛ lwɛ̃"), ("FRANÇOIS ARRIVE", "fʁɑ̃swa aʁiv"),
    ("Monsieur Petit est là", "məsjø pəti ɛ la"), ("Zoé Petit arrive demain", "zɔe pəti aʁiv dəmɛ̃"), ("Madame Roux a gagné", "madam ʁu a ɡanje"),
    ("Martinez arrive", "maʁtinɛz aʁiv"), ("Nguyen arrive", "nɡijɛn aʁiv"),
])
def test_a_name_makes_no_liaison(text, expected):
    assert phonemes(text) == expected


@pytest.mark.parametrize("text", [
    "un petit ami", "Un Petit ami", "Petit à petit", "Mon Petit écolier", "Le Grand Arnaud", "Quel Gros avantage", "Deux Petits enfants",
    "De Petits enfants", "Vingt Petits enfants", "Cent Petits enfants", "Certains Petits enfants", "Charmants Petits enfants", "Comme Petit enfant",
])
def test_an_adjective_with_a_capital_keeps_its_liaison(text):
    assert respell_french(text) == text


@pytest.mark.parametrize("text", ["du rock-'n-roll", "du rock-\u2019n-roll", "du rock'n'roll"])
def test_a_hyphen_and_an_apostrophe_can_come_together(text):
    assert respell_french(text) == "du roquènrole"


def test_every_word_of_the_table_is_one_token():
    assert [word for word in fr._words() if " " not in word and not fr._TOKEN.fullmatch(word)] == []


def test_an_abbreviation_is_not_a_word():
    assert respell_french("le BEN et la LED") == "le BEN et la lède"


@needs_espeak
def test_no_word_of_the_table_goes_to_the_english_voice():
    spellings = sorted(set(fr._words().values()))
    printed = EspeakPhonemizer()._run_espeak_command(["-q", "--ipa", "-v", "fr"], input_text=". ".join(spellings))
    assert "(en)" not in printed


@needs_espeak
def test_the_backend_gives_the_phonemes_of_espeak():
    """The corrections are a step that the caller asks for. A voice learned what espeak-ng writes."""
    espeak = EspeakPhonemizer()
    for text in ("vingt et une heures", "Allez-y", "cent ans", "Ont-ils un chien"):
        assert espeak.phonemize_string(text, "fr") == espeak._run_espeak_command(
            ["-q", "-x", "--ipa", "-v", "fr"], input_text=text)


def test_a_mark_after_a_plural_noun_leaves_no_liaison():
    """The backend can drop the comma after the respelling, and espeak-ng then links the two words."""
    assert respell("les princes, et le roi", "fr") == respell("les princes et le roi", "fr").replace(" et", ", et")
    assert respell('les langues "en danger"', "fr") == respell("les langues en danger", "fr").replace("en danger", '"en danger"')
    assert respell("les princes et", "fr") != "les princes et"


def test_only_french_text_is_respelled():
    assert respell("Allez-y", "fr-be") == "Allez-zy"
    assert respell("Allez-y", "en-us") == "Allez-y"
    assert correct("cent ans", "sˈɑ̃ tˈɑ̃", "fr") == "sˈɑ̃ tˈɑ̃"


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    # A number before a noun, alone, and in a date.
    ("dix haricots", "di aʁiko"), ("dix héros", "di eʁo"), ("huit jours", "yi ʒuʁ"), ("huit enfants", "yit ɑ̃fɑ̃"),
    ("il y en a dix de trop", "il i ɑ̃n a dis də tʁo"), ("neuf enfants", "nœf ɑ̃fɑ̃"), ("neuf ans", "nœv ɑ̃"),
    ("Le deux avril", "lə dø avʁil"), ("Trois habitent ici", "tʁwa abit isi"), ("les onze joueurs", "le ɔ̃z ʒwœʁ"),
    ("cinq cents", "sɛ̃ sɑ̃"),
])
def test_a_number_follows_its_place_in_the_sentence(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    # Aspirated, then mute.
    ("les héros", "le eʁo"), ("les haricots", "le aʁiko"), ("un hibou", "œ̃ ibu"), ("en haut", "ɑ̃ o"),
    ("les héroïnes", "lez eʁɔin"), ("les hommes", "lez ɔm"), ("un hôtel", "œ̃n otɛl"), ("les habits", "lez abi"),
])
def test_an_aspirated_h_stops_the_liaison(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("un enfant intelligent", "œ̃n ɑ̃fɑ̃ ɛ̃tɛliʒɑ̃"), ("le loup est là", "lə lu ɛ la"), ("Nantes est belle", "nɑ̃t ɛ bɛl"),
    ("Londres a changé", "lɔ̃dʁ a ʃɑ̃ʒe"), ("un temps affreux", "œ̃ tɑ̃ afʁø"), ("chacun a sa place", "ʃakœ̃ a sa plas"),
    ("tu parles à ta mère", "ty paʁl a ta mɛʁ"),
    # An adjective links before its noun, and not after it or after a verb.
    ("un heureux événement", "œ̃n øʁøz evenmɑ̃"), ("un homme heureux entre", "œ̃n ɔm øʁø ɑ̃tʁ"),
    ("il est heureux ici", "il ɛt øʁø isi"), ("un enfant intelligent arrive", "œ̃n ɑ̃fɑ̃ ɛ̃tɛliʒɑ̃ aʁiv"),
    ("le premier étage", "lə pʁəmjɛʁ etaʒ"), ("le dernier roi", "lə dɛʁnje ʁwa"), ("le divin enfant", "lə divin ɑ̃fɑ̃"),
    ("un soudain éclat", "œ̃ sudɛn ekla"), ("un profond ennui", "œ̃ pʁofɔ̃t ɑ̃nyi"), ("un froid hiver", "œ̃ fʁwat ivɛʁ"),
    ("un méchant homme", "œ̃ meʃɑ̃t ɔm"), ("un excellent élève", "œ̃n ɛksɛlɑ̃t elɛv"), ("un savant aimable", "œ̃ savɑ̃ ɛmabl"),
    ("un lis blanc", "œ̃ lis blɑ̃"), ("je le lis bien", "ʒə lə li bjɛ̃"), ("du marc de café", "dy maʁ də kafe"), ("Marc arrive", "maʁk aʁiv"), ("sens dessus dessous", "sɑ̃ dəsy dəsu"), ("Puissé-je partir", "pyisɛʒ paʁtiʁ"), ("un cassis", "œ̃ kasis"), ("ce dernier étant là", "sə dɛʁnje etɑ̃ la"), ("il finit premier hier", "il fini pʁəmje jɛʁ"), ("un méchant et un gentil", "œ̃ meʃɑ̃ e œ̃ ʒɑ̃ti"), ("un charmant hibou", "œ̃ ʃaʁmɑ̃ ibu"), ("un saint homme", "œ̃ sɛ̃t ɔm"),
    ("un fœtus", "œ̃ fetys"), ("un foetus", "œ̃ fetys"), ("un chef-d'œuvre", "œ̃ ʃɛdœvʁ"), ("un vœu", "œ̃ vø"), ("Œdipe", "edip"),
    ("les Français aiment lire", "le fʁɑ̃sɛ ɛm liʁ"), ("mon premier amour", "mɔ̃ pʁəmjɛʁ amuʁ"),
    ("votre premier ensemble", "votʁ pʁəmjɛʁ ɑ̃sɑ̃bl"), ("jusqu'au dernier homme", "ʒysko dɛʁnjɛʁ ɔm"),
    ("le Français invite sa sœur", "lə fʁɑ̃sɛ ɛ̃vit sa sœʁ"), ("un Anglais élégant", "œ̃n ɑ̃ɡlɛ eleɡɑ̃"),
    ("couronné premier empereur", "kuʁɔne pʁəmjɛʁ ɑ̃pʁœʁ"),
    ("la joie d'un heureux événement", "la ʒwa dœ̃n øʁøz evenmɑ̃"),
    ("en dernier il parle", "ɑ̃ dɛʁnje il paʁl"), ("juste envers eux", "ʒyst ɑ̃vɛʁ ø"),
])
def test_a_singular_noun_a_name_and_a_pronoun_do_not_link(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("notre père", "notʁə pɛʁ"), ("quatre personnes", "katʁə pɛʁsɔn"), ("un autre jour", "œ̃n otʁə ʒuʁ"),
    ("notre ami", "notʁ ami"), ("l'arbre", "laʁbʁ"),
    # The e is said only where it is written.
    ("un contact direct par lettre", "œ̃ kɔ̃takt diʁɛkt paʁ lɛtʁ"), ("l'acte manqué", "laktə mɑ̃ke"),
    ("ce test reste facile", "sə tɛst ʁɛstə fasil"), ("j'accepte votre offre", "ʒaksɛptə votʁ ɔfʁ"),
])
def test_a_mute_e_is_said_between_three_consonants(text, expected):
    assert corrected(text) == expected.replace(" ", "")


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("notre héros", "notʁə eʁo"), ("quatre héros", "katʁə eʁo"), ("un pauvre hère", "œ̃ povʁə ɛʁ"),
    ("l'autre hibou", "lotʁə ibu"), ("une autre haie", "yn otʁə ɛ"), ("votre huitième place", "votʁə yitjɛm plas"),
    ("votre haut-parleur", "votʁə opaʁlœʁ"), ("un artiste hongrois", "œ̃n aʁtistə ɔ̃ɡʁwa"),
    # A mute h, and no h.
    ("votre hôtel", "votʁ otɛl"), ("une autre histoire", "yn otʁ istwaʁ"), ("il entre en hâte", "il ɑ̃tʁ ɑ̃ at"),
    ("la table et le meuble haut", "la tabl e lə møblə o"),
    ("un arbre abattu, un autre hêtre", "œ̃n aʁbʁ abaty œ̃n otʁə ɛtʁ"),
])
def test_a_mute_e_is_said_before_an_aspirated_h(text, expected):
    assert corrected(text) == expected.replace(" ", "")


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    # The e of one word is not the e of another.
    ("il teste enfin ce test facile", "il tɛst ɑ̃fɛ̃ sə tɛst fasil"),
    ("ce test est fini et il teste demain", "sə tɛst ɛ fini e il tɛstə dəmɛ̃"),
    ("la canoéiste de France", "la kanɔeistə də fʁɑ̃s"), ("les autres amis d'un autre jour", "lez otʁz ami dœ̃n otʁə ʒuʁ"),
])
def test_each_word_is_paired_with_its_own_sounds(text, expected):
    assert corrected(text) == expected.replace(" ", "")


@pytest.mark.parametrize("text, expected", [
    ("les nombreux heureux élus", "les nombreux heureux élus"), ("un nouvel heureux événement", "un nouvel heureux événement"),
    ("les heureux arrivants", "les heureux arrivants"), ("un homme heureux arrive", "un homme heureu arrive"),
])
def test_an_adjective_in_a_chain_links_to_its_noun(text, expected):
    assert respell_french(text) == expected


@pytest.mark.parametrize("text, sounds", [("a", "a"), ("notre héros reste devant notre ami ", "notʁ eʁo ʁɛst dəvɑ̃ notʁ ami ")])
def test_a_long_reading_is_corrected_in_linear_time(text, sounds):
    start = time.perf_counter()
    correct_french(text * (40_000 // len(text)), sounds * (40_000 // len(text)))
    assert time.perf_counter() - start < 2


def test_a_mark_after_a_compound_word_does_not_hide_it():
    assert respell_french("Un week-end.") == "Un houiquènde." and respell_french("du rock-'n-roll.") == "du roquènrole."


def test_a_name_in_es_keeps_its_final():
    assert "lossanjelèsse" in respell("Il vit à Los Angeles aujourd'hui.", "fr")


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Vas-y, prends-en un !", "vazi pʁɑ̃zɑ̃ œ̃"), ("Prenez-en un autre", "pʁənezɑ̃ œ̃n otʁ"), ("Donne-m'en un", "dɔnmɑ̃ œ̃"),
    ("Parlez-en à Zoé", "paʁlezɑ̃ a zɔe"), ("Va-t'en au lit", "vatɑ̃ o li"), ("Prends-les avec toi", "pʁɑ̃le avɛk twa"),
    # Before a verb both link, and so does "en" inside a name.
    ("Il en a un", "il ɑ̃n a œ̃"), ("Je les ai", "ʒə lez e"), ("Aix-en-Provence", "ɛksɑ̃pʁovɑ̃s"),
])
def test_a_pronoun_after_an_order_does_not_link(text, expected):
    assert re.sub(r"[.,!?]", "", phonemes(text)).split() == expected.split()


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("vient-il", "vjɛ̃til"), ("répond-elle", "ʁepɔ̃tɛl"), ("dort-il", "dɔʁtil"), ("part-on", "paʁtɔ̃"), ("vint-elle", "vɛ̃tɛl"),
    ("jouent-ils", "ʒutil"), ("oublient-elles", "ublitɛl"), ("s'assied-il", "sasjetil"), ("est-il", "ɛtil"), ("dit-il", "ditil"),
    ("a-t-il", "atil"),
])
def test_a_verb_says_its_t_before_the_pronoun(text, expected):
    assert phonemes(text) == expected


def test_a_chain_of_hyphens_is_not_a_question():
    assert respell_french("found-on-your-network") == "found-on-your-network"


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("ils jouent", "il ʒu"), ("tu joues", "ty ʒu"), ("ils avouent", "ilz avu"), ("l'ouïe fine", "lwi fin"),
    ("le nez en l'air", "lə ne ɑ̃ lɛʁ"), ("le dompteur", "lə dɔ̃tœʁ"),
])
def test_a_word_keeps_its_vowel(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [  # the Wiktionnaire
    ("plus ou moins", "plyz u mwɛ̃"), ("de temps à autre", "də tɑ̃z a otʁ"), ("nuit et jour", "nyit e ʒuʁ"),
    ("tout ou rien", "tut u ʁjɛ̃"), ("de fond en comble", "də fɔ̃t ɑ̃ kɔ̃bl"), ("de pis en pis", "də piz ɑ̃ pi"),
    ("bout à bout", "but a bu"), ("pieds et poings liés", "pjez e pwɛ̃ lje"), ("les uns et les autres", "lez œ̃ e lez otʁ"),
])
def test_a_set_phrase_makes_its_liaison(text, expected):
    assert phonemes(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("Les herbes ondulent.", "Les herbe ondule."),
    ("Les feuilles observent.", "Les feuille observent."),
    ("Les arbres imposent le silence.", "Les arbre impauze le silence."),
    ("Les hautes herbes.", "Les hautes herbes."),
    ("Deux hommes excellents.", "Deux hommes excellents."),
])
def test_a_plural_noun_makes_no_link_with_its_verb(text, expected):
    """The verbs that espeak-ng reads right, and those of the word table, are known as verbs too."""
    assert respell(text, "fr") == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("dans le lointain une petite lumière", "dɑ̃ lə lwɛ̃tɛ̃ yn pətit lymjɛʁ"),
    ("un lointain ami", "œ̃ lwɛ̃tɛn ami"),
    ("le premier avala tout", "lə pʁəmje avala tu"), ("le premier opéra", "lə pʁəmjɛʁ opeʁa"),
    ("le grand ouvrit la porte", "lə ɡʁɑ̃ uvʁi la pɔʁt"), ("un grand homme", "œ̃ ɡʁɑ̃t ɔm"),
    ("le petit entra", "lə pəti ɑ̃tʁa"), ("le petit enfant", "lə pətit ɑ̃fɑ̃"),
    ("le vilain ouvrit la porte", "lə vilɛ̃ uvʁi la pɔʁt"), ("le second arriva", "lə səɡɔ̃ aʁiva"),
])
def test_an_adjective_used_as_a_noun_links_to_nothing(text, expected):
    """Liaison interdite after a singular noun (OQLF 23552; Delattre, page 33): "le premier | entra", but "le premier‿acte"."""
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    # Forbidden in the present after "tu" (OQLF 23552), in the indicative and in the subjunctive.
    ("tu vas à Montréal", "ty va a mɔ̃ʁeal"), ("tu aimes aller au parc", "tyɛm ale o paʁk"), ("tu as un chien", "ty a œ̃ ʃjɛ̃"),
    ("il faut que tu manges avec nous", "il fo kə ty mɑ̃ʒ avɛk nu"), ("tu finis à midi", "ty fini a midi"),
    # "Tu es" links (Delattre, page 32), and the article names no other tense: the verb stays as espeak-ng reads it.
    ("Tu es ici", "ty ɛz isi"), ("Tu marchais avec lui", "ty maʁʃɛ avɛk lyi"),
])
def test_a_verb_in_the_present_after_tu_does_not_link(text, expected):
    assert phonemes(text).replace(" ", "") == expected.replace(" ", "")


@pytest.mark.parametrize("text, spelled", [("Tu vas à Montréal.", "Tu va à Montréal."), ("Tu marchais avec lui.", "Tu marchais avec lui."), ("Tu es ici.", "Tu es ici.")])
def test_only_the_present_after_tu_has_another_spelling(text, spelled):
    assert respell_french(text) == spelled


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    # A noun after "un", and not the number of a date: "le vingt et un avril".
    ("C'était un avril pluvieux", "setɛt œ̃n avʁil plyvjø"), ("un août chaud", "œ̃n ut ʃo"), ("le vingt et un avril", "lə vɛ̃te œ̃ avʁil"),
    # An adjective links to its noun where no determiner stands before: "on lui" is no noun.
    ("On lui chante joyeux anniversaire", "ɔ̃ lyi ʃɑ̃t ʒwajøz anivɛʁsɛʁ"),
    ("du miellat", "dy mjɛla"),
])
def test_the_readings_that_a_review_found_wrong(text, expected):
    assert phonemes(text).replace(" ", "") == expected.replace(" ", "")


@pytest.mark.parametrize("text, read, expected", [
    ("Il habite au nord", "il abˈit o nˈɔʁ", "il abˈi to nˈɔʁ"), ("Puis elle part", "pyˈiz ɛl pˈaʁ", "pyˈi zɛl pˈaʁ"),
    ("Les amis ont un chien", "le-z amˈi ˈɔ̃t œ̃ ʃjˈɛ̃", "le- zamˈi ˈɔ̃ tœ̃ ʃjˈɛ̃"), ("On aime", "ɔ̃n ˈɛm", "ɔ̃ nˈɛm"),
    # Not before a consonant or a mark, and not a sound that is a word of its own.
    ("Il quitte Paris", "il kˈit paʁˈi", "il kˈit paʁˈi"), ("Il quitte, et part", "il kˈit, e pˈaʁ", "il kˈit, e pˈaʁ"),
    ("t a", "t a", "t a"),
])
def test_a_linking_sound_starts_the_next_word(text, read, expected):
    assert correct_french(text, read) == expected


def test_un_after_an_order_is_stressed():
    """Voices trained on espeak-ng say an [n] between the nasal vowels of "prends-en un autre" when "un" has no stress."""
    assert correct("Prends-en un autre.", "pʁˈɑ̃zˈɑ̃ œ̃n ˈotʁ.", "fr") == "pʁˈɑ̃zˈɑ̃ ˈœ̃ nˈotʁ."
    assert correct("Un enfant un peu triste.", "œ̃n ɑ̃fˈɑ̃ œ̃ pˈø tʁˈist.", "fr") == "œ̃ nɑ̃fˈɑ̃ œ̃ pˈø tʁˈist."


@pytest.mark.parametrize("text, read, expected", [
    # No consonant goes over an aspirated h, and the mute e before it is said: "une grande haie" is [yngʁɑ̃dəɛ] (OQLF 22203).
    ("une haie", "yn ˈɛ", "ynə- ˈɛ"),
    ("cette haine", "sɛt ˈɛn", "sɛtə- ˈɛn"),
    ("une grande haie", "yn ɡʁˈɑ̃d ˈɛ", "yn ɡʁˈɑ̃də- ˈɛ"),
    ("Une onzième idée.", "yn ɔ̃zjˈɛm idˈe.", "ynə- ɔ̃zjˈɛm idˈe."),
    ("sept hiboux", "sˈɛt ibˈu", "sˈɛt ibˈu"),
    # The other words of the sentence keep their links, and so does a mute h.
    ("une amie", "yn amˈi", "y namˈi"),
    ("Une huile et une housse.", "yn yˈil e yn ˈus.", "y nyˈil e ynə- ˈus."),
    ("Elle a une haute estime de cet homme.", "ɛl a yn ˈot ɛstˈim də- sɛt ˈɔm.", "ɛl a ynə- ˈo tɛstˈim də- sɛ tˈɔm."),
    ("très haut et loin", "tʁˈɛ ˈot e lwˈɛ̃", "tʁˈɛ ˈo te lwˈɛ̃"),
    ("Un oiseau, une hyène, une hanche et une ombre.", "œ̃n wazˈo, yn jˈɛn, yn ˈɑ̃ʃ e yn ˈɔ̃bʁ.", "œ̃n wazˈo, yn jˈɛn, ynə- ˈɑ̃ʃ e y nˈɔ̃bʁ."),
])
def test_no_consonant_goes_over_an_aspirated_h(text, read, expected):
    """An aspirated h takes no consonant from the word before it."""
    assert correct(text, read, "fr") == expected


def said(text: str) -> str:
    """What espeak gives for French *text* with the corrections, with the stress and on one line."""
    voice = EspeakPhonemizer.get_lang("fr-FR")
    text = respell(text, voice)
    return " ".join(correct(text, EspeakPhonemizer().phonemize_string(text, "fr-FR"), voice).split())


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Pfff !", "pf"), ("Pfft !", "pft"), ("Brrr !", "bʁː"), ("Grrrr !", "ɡʁː"), ("Psst !", "pst"), ("Hmmm…", "mː"), ("Mmm !", "mː"),
    ("Hum…", "ˈœm"), ("Tsss !", "ts"), ("Chuuut !", "ʃˈyt"), ("Aaah !", "ˈa"), ("Oooh !", "ˈo"), ("Euuuh…", "ˈø"),
    ("Argh !", "ˈaʁɡ"),
    ("Cric, crac, croc !", "kʁˈik kʁˈak kʁˈɔk"), ("Chut, chut !", "ʃˈyt ʃˈyt"), ("Dis-lui chut !", "dˈilyˌi ʃˈyt"), ("Il chut du toit.", "il ʃˈy dy- twˈa"), ("Ding dong !", "dˈiŋ dˈɔ̃ɡ"), ("Ben oui.", "bˈɛ̃ wˈi"),
])
def test_a_noise_is_no_spelling(text, expected):
    """A tale is full of them, and espeak-ng says the names of the letters of "Pfff"."""
    voice = EspeakPhonemizer.get_lang("fr-FR")
    text = respell(text, voice)
    assert " ".join(correct(text, EspeakPhonemizer().phonemize_string(text, "fr-FR"), voice).split()) == expected


# ``fr_noises.py`` names the entry of each. espeak-ng writes [nj] for [ɲ], and a closed [o] or [e] where it is open, in every word.
@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("hihi", "ˈi ˈi"), ("Hihihi !", "ˈi ˈi ˈi"), ("hi-hi-hi !", "ˈi ˈi ˈi"), ("HIHI !", "ˈi ˈi"), ("hi, hi !", "ˈi ˈi"),
    ("hi-han !", "ˈi ˈɑ̃"), ("les hi-hans", "le- ˈi ˈɑ̃"), ("Hiii-haaan !", "ˈi ˈɑ̃"),
    ("Niark, niark !", "njˈaʁk njˈaʁk"), ("Oups !", "ˈups"), ("Ouuups !", "ˈups"), ("Gloups !", "ɡlˈups"), ("Eurêka !", "øʁekˈa"),
    ("Euh…", "ˈø"), ("Peuh !", "pˈø"),  # TLFi (https://www.cnrtl.fr), « euh » and « peuh »
    ("Meuh !", "mˈø"), ("MEUUUH !", "mˈø"), ("Beuh !", "bˈø"), ("Bêê !", "bɛˈɛ"), ("Bêêêê !", "bɛˈɛ"), ("Bê !", "bˈɛ"),
    ("Coâ ! Coâ !", "kwˈa kwˈa"), ("croa-croa", "kʁwˈakʁwˈa"), ("Pouet ! Pouet !", "pwˈɛt pwˈɛt"), ("pouët-pouët", "pwˈɛtpwˈɛt"),
    ("Cot, cot, codet !", "kˈɔt kˈɔt kodˈɛt"), ("Cot-cot-codet !", "kˈɔtkˈɔtkodˈɛt"), ("COT COT COT !", "kˈɔt kˈɔt kˈɔt"),
    ("Cling !", "klˈiŋ"), ("Ding, dang, dong !", "dˈiŋ dˈɑ̃ɡ dˈɔ̃ɡ"),
    ("Brr", "bʁː"), ("BRRRRRR !", "bʁː"), ("brrr-brrr", "bʁː bʁː"), ("grrrrr…", "ɡʁː"), ("Zzz… zzz…", "zː zː"), ("ZZZ !", "zː"),
    ("zzzzzzz", "zː"), ("Sss…", "sː"), ("Hm, oui.", "mː wˈi"), ("HMMM !", "mː"), ("Mmmmh !", "mː"), ("Mmm", "mː"), ("MMMM", "mː"), ("tss-tss", "ts ts"),
    ("Le chien fait « grrr » et mord.", "lə- ʃjˈɛ̃ fˈɛ ɡʁː e mˈɔʁ"),
])
def test_an_onomatopoeia_has_its_dictionary_reading(text, expected):
    assert said(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Ha ! Ha ! Ha !", "ˈa ˈa ˈa"), ("ha-ha", "ˈaˈa"), ("Hahaha !", "aaˈa"), ("ho ho ho", "ˈo ˈo ˈo"), ("hé hé", "ˈe ˈe"), ("Hum !", "ˈœm"),
    ("cui-cui", "kyˈikyˈi"), ("Slurp !", "slˈyʁp"), ("un codet", "œ̃ kodˈɛ"), ("un peu", "œ̃ pˈø"),
])
def test_an_onomatopoeia_that_espeak_reads_right_is_left_alone(text, expected):
    """The h of "ha" is not said, as espeak-ng has no [h] in French, and it writes [y] for [ɥ] in every word."""
    assert said(text) == expected


@needs_espeak
@pytest.mark.parametrize("words", ["Il fait Brrr. ", "Psst ! ", "Pfft… ", "Il est là. "])
def test_many_words_that_end_in_no_consonants_do_not_hide_a_mute_e(words):
    """They end in two written consonants and pair with no sound, and a word is looked for near its place only."""
    assert said(words * 81 + "Il reste facile.").endswith("il ʁˈɛstə fasˈil")


@pytest.mark.parametrize("text, sounds, expected", [
    ("İzmir", "izmˈiʁ", "izmˈiʁ"), ("ı", "ˈi", "ˈi"), ("Il va à İzmir, une haie", "il va a izmˈiʁ, yn ˈɛ", "il va a izmˈiʁ, ynə- ˈɛ"),
])
def test_a_turkish_i_is_an_i(text, sounds, expected):
    assert correct_french(text, sounds) == expected


def test_only_a_noise_of_the_text_is_held():
    assert correct_french("bre", "bʁ") == "bʁː"
    assert correct_french("un m, un s", "œ̃ m, œ̃ s") == "œ̃ m, œ̃ s"


@pytest.mark.parametrize("text", [
    "Louis XIII a 3 mm de pluie.", "ZZ Top", "une note AAA", "elle est créée", "la zoologie", "Le chien montre un croc.", "Ben est là.",
    "la page www.exemple.fr", "MM. Dupont et Martin", "5 hm", "Le codet est faux.", "Il a pris la cote.", "Il est à Hihifo.", "les SS !",
    "3  mm !", "3 \u00a0 mm…", "5   hm", "Au XVIIIe siècle", "le XIIIe arrondissement", "IIIe République", "le XVIIIème", "au xviiie siècle",
    "page xviii", "Chapitre viii", "la SSSI", "un moteur TTS", "la SST", "le PST", "l'AAAS", "la CCCP", "taille XXXL",
])
def test_a_text_with_no_noise_is_left_alone(text):
    assert respell_noises(text) == text


@pytest.mark.parametrize("text", ["Nooon !", "Ouiii !", "Alllez !", "Mamaaan !", "Au secouuurs !", "NOOON !"])
def test_a_word_that_is_drawn_out_is_no_noise(text):
    """To write it as a word is the work of the program that prepares the text."""
    assert respell_noises(text) == text


def test_every_noise_names_the_entry_that_gives_its_reading():
    lines = Path(fr_noises.__file__).read_text(encoding="utf-8").splitlines()
    for noise in {**fr_noises._NOISES, **fr_noises._LONG_NOISES}:
        assert any(line.startswith(f'    "{noise}":') and re.search(r"# (?:wikt|tlfi) .*« .+ »", line) for line in lines), noise


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Il était une fois", "il etˈɛ tyn fwˈa"), ("Il était une fois une reine", "il etˈɛ tyn fwˈa yn ʁˈɛn"),
    ("Il y avait une fois un roi", "il i avˈɛ tyn fwˈa œ̃ ʁwˈa"), ("Il était un petit navire", "il etˈɛ tœ̃ pətˈi navˈiʁ"),
])
def test_a_tale_starts_with_its_liaison(text, expected):
    """The verb links to "une", and the singular noun "fois" links to nothing."""
    voice = EspeakPhonemizer.get_lang("fr-FR")
    text = respell(text, voice)
    assert correct(text, EspeakPhonemizer().phonemize_string(text, "fr-FR"), voice).strip() == expected


LINES = "Se trouva fort dépourvue\nQuand la bise fut venue."
READ = "sə tʁuvˈa fˈɔʁ depuʁvˈy kɑ̃ la bˈiz fˈy vənˈy."


def test_a_line_of_verse_keeps_its_syllables():
    assert correct(LINES, READ, "fr", verse=True) == "sə tʁuvˈa fˈɔʁ depuʁvˈy kɑ̃ la bˈizə fˈy vənˈy."


def test_a_text_is_no_verse_by_default():
    """A line break alone tells nothing: many texts are cut in lines."""
    assert correct(LINES, READ, "fr") == READ


def test_the_end_of_a_line_of_verse_takes_no_e():
    assert correct_french("notre table\nnotre ami", "notʁ tabl notʁ ami", verse=True) == "notʁə tabl notʁ ami"
    assert correct_french("notre table\nnotre ami", "notʁ tabl notʁ ami") == "notʁə tablə notʁ ami"
    assert correct_french("La terre\nLa mer", "la tˈɛʁ la mˈɛʁ", verse=True) == "la tˈɛʁ la mˈɛʁ"


def test_the_phonemes_can_be_of_one_sentence_of_the_poem():
    assert correct_french("Il part.\nLa bise fut venue.", "la biz fy vəny.", verse=True) == "la bizə fy vəny."


def test_english_has_no_mute_e_in_verse():
    assert correct("The time they came", "ðə tˈaɪm ðeɪ kˈeɪm", "en-us", verse=True) == "ðə tˈaɪm ðeɪ kˈeɪm"


@needs_espeak
@pytest.mark.parametrize("line, syllables", [
    # A line of Victor Hugo that Martinon counts (page 185), and one of La Fontaine.
    ("Mais ne me dis jamais que je ne t'aime pas", 12),
    ("Quand la bise fut venue", 7),
])
def test_a_line_of_verse_has_the_syllables_of_its_metre(line, syllables):
    spelled = respell(line, "fr")
    read = correct(spelled, EspeakPhonemizer().phonemize_string(spelled, "fr"), "fr", verse=True)
    assert len(re.findall(r"[aeiouyøœɛɔɑə]\u0303?", read)) == syllables, read


def test_a_row_of_marks_before_verse_takes_no_time():
    text = "*" * 40000 + "\nLa bise fut venue."
    start = time.perf_counter()
    assert correct_french(text, "la biz fy vəny.", verse=True) == "la bizə fy vəny."
    assert time.perf_counter() - start < 2


def rows(name: str) -> list:
    """The rows of a file of ``sources/``."""
    lines = (SOURCES / name).read_text(encoding="utf-8").splitlines()
    return [line.split("\t") for line in lines if line and not line.startswith("#")]


@pytest.mark.parametrize("rule", [*fr._CONTEXT_RULES, *fr._LINKED], ids=lambda rule: rule[0].pattern[:40])
def test_every_rule_names_a_source_that_a_reader_can_open(rule):
    """A book is cited with its page, the OQLF with the number of the article, and a dictionary with the entry."""
    for source in rule[2].split("; "):
        name, place = source.split(" ", 1)
        assert name in fr._SOURCES
        assert place.isdigit() or name in ("TLFi", "Wikt")


def test_every_word_of_the_hand_made_list_names_its_source():
    for row in rows("espeak_fr_extra.tsv"):
        assert re.fullmatch(r"(wikt|wp|wikipron|oqlf):\S.*", row[2]), row
    for row in rows("espeak_fr_second.tsv"):
        assert re.fullmatch(r"(wikt|wikipron):\S.*", row[2]), row


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("il recommença derechef", "il ʁəkɔmɑ̃sa dəʁəʃɛf"),  # Wiktionnaire, derechef: [də.ʁə.ʃɛf]
    # Lexique has [ʒakyzi], [fuʁni], [tesɔʁys] and [dekasi]. The second source corrects it.
    ("un jacuzzi", "œ̃ ʒakuzi"), ("le fournil", "lə fuʁnil"), ("un thesaurus", "œ̃ tezoʁys"), ("une peau décatie", "yn po dekati"),
    # The second source has the reading of Lexique too, so it stays.
    ("un déficit", "œ̃ defisit"), ("le fascisme", "lə faʃizm"), ("un tempo", "œ̃ tɛmpo"),
])
def test_a_wrong_reading_of_lexique_is_not_taken(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("les garçons ont faim", "le ɡaʁsɔ̃ ɔ̃ fɛ̃"), ("les langues en danger", "le lɑ̃ɡ ɑ̃ dɑ̃ʒe"), ("les trains arrivent", "le tʁɛ̃ aʁiv"),
    ("ils ouvrent à neuf heures", "ilz uvʁ a nœv œʁ"), ("deux heures et demie", "døz œʁ e dəmi"), ("dix ans ou plus", "diz ɑ̃ u plys"),
    ("tu parles à ta mère", "ty paʁl a ta mɛʁ"),
])
def test_the_optional_liaisons_of_the_docs_are_removed(text, expected):
    """The table in ``docs/backends.md``."""
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("il est arrivé", "il ɛt aʁive"), ("je suis ici", "ʒə syiz isi"),
])
def test_another_optional_liaison_is_left_as_espeak_reads_it(text, expected):
    assert phonemes(text) == expected


@pytest.mark.parametrize("text", ["de\u0301sir", "un de\u0301sir", "le the\u0301a\u0302tre", "la fore\u0302t"])
def test_an_accent_apart_from_its_letter_changes_no_word(text):
    """"de\u0301sir" is "désir", and "sir" alone is another word of the table. With nothing to correct, the text stays."""
    assert respell(text, "fr") == text


@pytest.mark.parametrize("text", ["huitie\u0300me", "le nord est a\u0300 droite", "une e\u0301cole a\u0300 Annecy"])
def test_a_text_with_its_accents_apart_gets_the_same_corrections(text):
    assert respell(text, "fr") == respell(unicodedata.normalize("NFC", text), "fr") != unicodedata.normalize("NFC", text)


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Le nord est à droite", "lə nɔʁ ɛt a dʁwat"), ("le sud est à gauche", "lə syd ɛt a ɡoʃ"),
    ("Tu vois que le nord est à droite", "ty vwa kə lə nɔʁ ɛt a dʁwat"),
    ("vent du nord est", "vɑ̃ dy nɔʁɛst"), ("un vent du nord est à 10 noeuds", "œ̃ vɑ̃ dy nɔʁɛst a di nø"),
    ("dans le nord est à pied", "dɑ̃ lə nɔʁɛst a pje"),
])
def test_the_north_is_the_subject_of_a_place(text, expected):
    """Wiktionnaire, est: [ɛst] is the point of the compass, and [ɛ] is the verb."""
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Il est bon élève", "il ɛ bɔn elɛv"), ("Il est assez bon élève", "il ɛt ase bɔn elɛv"), ("Il n'est pas bon orateur", "il nɛ pa bɔn oʁatœʁ"),
    ("Il est ancien élève", "il ɛt ɑ̃sjɛn elɛv"), ("c'est bon enfant", "sɛ bɔn ɑ̃fɑ̃"), ("Il est bon élément", "il ɛ bɔn elemɑ̃"),
    # No noun comes after these.
    ("C'est bon à savoir", "sɛ bɔ̃ a savwaʁ"), ("Il fait bon ici", "il fɛ bɔ̃ isi"), ("Il est bon évidemment", "il ɛ bɔ̃ evidamɑ̃"),
    ("Il est bon avec eux", "il ɛ bɔ̃ avɛk ø"), ("C'est bon allez-y", "sɛ bɔ̃ alezi"), ("Il fait bon étudier", "il fɛ bɔ̃ etydje"),
])
def test_an_adjective_links_to_its_noun_after_the_verb(text, expected):
    """OQLF 23545 and Delattre 28: the liaison of an adjective and its noun is obligatoire, and the nasal vowel opens."""
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Les clients affluent", "le kliɑ̃ afly"), ("Les clients affluent au magasin", "le kliɑ̃ afly o maɡazɛ̃"),
    ("Les trains arrivent-ils ?", "le tʁɛ̃ aʁivtil"), ("Les ministres ne se parent pas", "le ministʁ nə sə paʁ pa"),
    # The t of the inversion.
    ("Les clients affluent-ils ?", "le kliɑ̃ aflytil"), ("Les parents divergent-ils ?", "le paʁɑ̃ divɛʁʒtil"),
    ("Les routes convergent-elles ici ?", "le ʁut kɔ̃vɛʁʒtɛl isi"), ("Pourquoi affluent-ils ?", "puʁkwa aflytil"),
    ("les présidents", "le pʁezidɑ̃"), ("les parents excellents", "le paʁɑ̃z ɛksɛlɑ̃"),
])
def test_a_verb_that_is_also_an_adjective_follows_the_rules_of_a_verb(text, expected):
    """OQLF 23550: no liaison of a plural noun and its verb. OQLF 22513: the t of the inversion sounds."""
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Je ne les vis pas", "ʒə nə le vi pa"), ("Tu ne les vis pas", "ty nə le vi pa"), ("Je vous les vis faire", "ʒə vu le vi fɛʁ"),
    ("Moi qui les vis partir", "mwa ki le vi paʁtiʁ"), ("les vis", "le vis"), ("Je vois les vis", "ʒə vwa le vis"),
    ("Il ne le pressent pas", "il nə lə pʁesɑ̃ pa"), ("les gens qui se pressent", "le ʒɑ̃ ki sə pʁɛs"),
    ("les gens qui ne se pressent pas", "le ʒɑ̃ ki nə sə pʁɛs pa"), ("la foule de ceux qui s'y pressent", "la ful də sø ki si pʁɛs"),
    ("Personne n'en fait.", "pɛʁsɔn nɑ̃ fɛ"), ("Je crois qu'en fait, il dort", "ʒə kʁwa kɑ̃ fɛt il dɔʁ"),
    ("Je vous les lis.", "ʒə vu le li"), ("Je vous le lis.", "ʒə vu lə li"), ("Je ne les lis pas.", "ʒə nə le li pa"), ("Des lis blancs.", "de lis blɑ̃"),
])
def test_a_verb_is_found_through_its_pronouns(text, expected):
    """Wiktionnaire, vis: [vis] is the noun, and [vi] is the verb. The same for pressent and fait."""
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Je vais le scanner", "ʒə vɛ lə skane"), ("Je ne peux pas le scanner", "ʒə nə pø pa lə skane"), ("Peux-tu me le scanner ?", "pøty mə lə skane"),
    ("Je viens de le scanner", "ʒə vjɛ̃ də lə skane"), ("Il faut les scanner", "il fo le skane"), ("Je dois le scanner de suite", "ʒə dwa lə skane də syit"),
    ("Il faut le boxer", "il fo lə bokse"), ("Il faut le corner", "il fo lə kɔʁne"), ("Je vais le manager", "ʒə vɛ lə manaʒe"), ("Il va driver", "il va dʁajve"),
    ("Il faut le reporter de deux jours", "il fo lə ʁəpɔʁte də dø ʒuʁ"),
    # The nouns.
    ("le scanner est disponible", "lə skanɛʁ ɛ disponibl"), ("Il passe le scanner", "il pas lə skanɛʁ"), ("Je veux le scanner du bureau", "ʒə vø lə skanɛʁ dy byʁo"),
    ("Le boxer aboie", "lə boksɛʁ abwa"), ("Je veux le manager", "ʒə vø lə manadʒœʁ"), ("Où va le boxer ?", "u va lə boksɛʁ"), ("le reporter est là", "lə ʁəpɔʁtɛʁ ɛ la"),
    ("Le boxer et le reporter", "lə boksɛʁ e lə ʁəpɔʁtɛʁ"),
    # The subject comes after the verb in a question.
    ("Comment va le boxer ?", "kɔmɑ̃ va lə boksɛʁ"), ("Que veut le boxer ?", "kə vø lə boksɛʁ"), ("Que veut le supporter ?", "kə vø lə sypɔʁtɛʁ"),
    ("Comment va le manager ?", "kɔmɑ̃ va lə manadʒœʁ"),
    ("Comment peux-tu le boxer ?", "kɔmɑ̃ pøty lə bokse"), ("Comment pouvoir le scanner ?", "kɔmɑ̃ puvwaʁ lə skane"),
    ("Qui veut le boxer ?", "ki vø lə bokse"),
])
def test_an_infinitive_is_no_noun_in_er(text, expected):
    """The Wiktionnaire has both words in each entry: scanner, boxer, corner, manager, driver, supporter, reporter."""
    assert phonemes(text) == expected


def test_a_word_with_an_ending_in_parentheses_is_no_misreading():
    """How to say "grand(e)s" is a choice of the caller, and no source gives one reading of it."""
    assert respell_french("les grand(e)s") == "les grand(e)s"


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Les aiment-ils ?", "lez ɛmtil"), ("Nous aiment-ils ?", "nuz ɛmtil"), ("Vous arrive-t-il de rire ?", "vuz aʁivtil də ʁiʁ"),
    ("Les enfants étudient-ils ?", "lez ɑ̃fɑ̃ etyditil"),
])
def test_a_pronoun_links_to_the_verb_and_a_noun_does_not(text, expected):
    """OQLF 23549: liaison of the pronoun and its verb. OQLF 23550: none of a noun and its verb."""
    assert phonemes(text) == expected


def test_the_phonemes_get_the_same_correction_with_an_accent_apart_from_its_letter():
    assert correct("notre pe\u0300re", "notʁ pˈɛʁ", "fr") == correct("notre père", "notʁ pˈɛʁ", "fr") == "notʁə pˈɛʁ"


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    # A mute h: espeak-ng reads the noun with its own rules, so the word keeps its spelling.
    ("cent habitants", "sɑ̃t abitɑ̃"), ("cent heures", "sɑ̃t œʁ"), ("cent hectares", "sɑ̃t ɛktaʁ"),
    ("cent hommes", "sɑ̃t ɔm"), ("cent hôtels", "sɑ̃t otɛl"), ("cent huîtres", "sɑ̃t yitʁ"), ("cent histoires", "sɑ̃t istwaʁ"),
    ("cent hypothèses", "sɑ̃t ipotɛz"), ("cent hectolitres", "sɑ̃t ɛktolitʁ"), ("cent hameçons", "sɑ̃t amsɔ̃"),
    ("cent habitants ont voté", "sɑ̃t abitɑ̃ ɔ̃ vote"), ("cent ans et demi", "sɑ̃t ɑ̃ e dəmi"),
    # An aspirated h takes no liaison.
    ("cent héros", "sɑ̃ eʁo"), ("cent haricots", "sɑ̃ aʁiko"), ("cent hiboux", "sɑ̃ ibu"), ("cent heurts", "sɑ̃ œʁ"),
])
def test_cent_links_to_a_mute_h_and_to_no_aspirated_one(text, expected):
    """OQLF 23549 and 22203."""
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    # OQLF 23066: the second "plus" of "de plus en plus" is [ply].
    ("J'en veux de plus en plus.", "ʒɑ̃ vø də plyz ɑ̃ ply"), ("de plus en plus de gens", "də plyz ɑ̃ ply də ʒɑ̃"),
    ("en plus de six ans", "ɑ̃ ply də siz ɑ̃"), ("en plus d'une heure", "ɑ̃ ply dyn œʁ"), ("en plus d'une centaine", "ɑ̃ ply dyn sɑ̃tɛn"),
    # Wiktionnaire, en plus de: [ɑ̃ plys də], and plus, "superlatif de beaucoup": [plys].
    ("en plus de l'anglais", "ɑ̃ plys də lɑ̃ɡlɛ"), ("en plus d'un chapeau", "ɑ̃ plys dœ̃ ʃapo"), ("en plus d'une fontaine", "ɑ̃ plys dyn fɔ̃tɛn"),
    ("le plus de livres", "lə plys də livʁ"), ("C'est lui qui travaille le plus.", "sɛ lyi ki tʁavaj lə plys"),
    ("tout au plus", "tut o plys"), ("un jour de plus", "œ̃ ʒuʁ də plys"),
])
def test_plus_follows_its_phrase(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    ("Les petites montagnes émergent", "le pətit mɔ̃taɲ emɛʁʒ"), ("des voix qui émergent", "de vwa ki emɛʁʒ"),
    ("les histoires d'espoir émergent souvent", "lez istwaʁ dɛspwaʁ emɛʁʒ suvɑ̃"),
    ("commencement et fin coïncident", "kɔmɑ̃smɑ̃ e fɛ̃ kɔɛ̃sid"),
    ("un pays émergent", "œ̃ pɛi emɛʁʒɑ̃"), ("les dangers d'un pays émergent", "le dɑ̃ʒe dœ̃ pɛi emɛʁʒɑ̃"),
    ("Tu es négligent", "ty ɛ neɡliʒɑ̃"), ("des cas de comportement négligent", "de ka də kɔ̃pɔʁtəmɑ̃ neɡliʒɑ̃"),
    ("les employés de bureau négligent souvent leur santé", "lez ɑ̃plwaje də byʁo neɡliʒ suvɑ̃ lœʁ sɑ̃te"),
    ("un gros os", "œ̃ ɡʁoz ɔs"), ("le vieux os", "lə vjøz ɔs"), ("de vieux os", "də vjøz o"), ("les gros os", "le ɡʁoz o"),
    ("Le quartier est du genre calme", "lə kaʁtje ɛ dy ʒɑ̃ʁ kalm"), ("Cette région est des plus belles", "sɛt ʁeʒjɔ̃ ɛ de ply bɛl"),
    ("la côte est des États-Unis", "la kot ɛst dez etazyni"), ("la région est du Québec", "la ʁeʒjɔ̃ ɛst dy kebɛk"),
    ("démêler les fils de cette affaire", "demɛle le fil də sɛt afɛʁ"), ("les fils de l'araignée", "le fil də laʁɛnje"),
    ("les fils d'une intrigue", "le fil dyn ɛ̃tʁiɡ"), ("les fils de chaîne", "le fil də ʃɛn"), ("les fils du roi", "le fis dy ʁwa"), ("les fils de Jacob", "le fis də ʒakɔb"),
])
def test_a_right_reading_stays_right(text, expected):
    assert phonemes(text) == expected


@needs_espeak
@pytest.mark.parametrize("text, expected", [
    # Sentences of the French Wikipedia, with the article. Tatoeba has none for these rules.
    ("mort à vingt-neuf ans", "mɔʁ a vɛ̃tnœv ɑ̃"),  # Lazare Hoche
    ("cela peut effrayer mais c'est bon enfant", "səla pøt efʁɛje mɛ sɛ bɔn ɑ̃fɑ̃"),  # Kalymnos
    ("dont un et demi par an a provoqué des dégâts", "dɔ̃ œ̃ e dəmi paʁ ɑ̃ a pʁovoke de deɡa"),  # Tsunami
    ("L'est du département est parcouru", "lɛst dy depaʁtəmɑ̃ ɛ paʁkuʁy"),  # Transports dans le Val-d'Oise
    ("Le nord est à gauche de cette image", "lə nɔʁ ɛt a ɡoʃ də sɛt imaʒ"),  # NGC 454
    ("une direction est-nord-est", "yn diʁɛksjɔ̃ ɛstnɔʁɛst"),  # Route nationale 547
    ("la ville, à sa sortie est, les sites", "la vil a sa sɔʁti ɛst le sit"),  # Doullens
    ("sur le boulevard Saint-Joseph est, toujours à Montréal", "syʁ lə bulvaʁ sɛ̃ʒozɛf ɛst tuʒuʁz a mɔ̃ʁeal"),  # M.-A. Asselin
    ("commun aux longitudes est et ouest", "kɔmœ̃ o lɔ̃ʒitydz ɛst e wɛst"),  # 180e méridien
    ("la nécessité de les scanner", "la nesɛsite də le skane"),  # Bureaucratie
])
def test_the_rules_for_rare_phrases_read_real_sentences(text, expected):
    assert phonemes(text) == expected
