"""French spelled the way espeak-ng reads it right.

espeak-ng reads some French words with its English voice ("dos", "rythme"),
some with a wrong rule ("huitième"), and it makes some liaisons that French
forbids and drops some that French demands. Each function here changes the
spelling and never the words, and espeak-ng gives the reading. So the phonemes
stay in the inventory that espeak-ng voices were trained on, and the espyak
port reads the same text.

- :data:`fr_words.tsv` holds the words that are always misread, and
  ``fr_silent.tsv`` the nouns and the plural verbs that espeak-ng links by mistake.
  ``fr_verbs.tsv`` holds the verbs of the present after "tu", and
  ``fr_aspirated.tsv`` the words with an aspirated h.
  ``scripts/build_espeak_fr.py`` builds them from Lexique 3.83 (CC BY-SA 4.0).
- :func:`correct_french` changes the phonemes after: no spelling makes espeak-ng
  say the mute e of "notre père", or put the [t] of "habite au" in its syllable.
- The rules below read the words around: homographs and liaison. Each rule names
  its source, and :data:`_SOURCES` tells where to open it.

The target is everyday speech. A liaison that French demands is made, and one
that it forbids is not. Of the optional ones ("facultatives"), some are removed
where everyday speech does not make them. ``docs/backends.md`` has the list. Any
other optional liaison is left as espeak-ng reads it.
"""
import functools
import re
from importlib import resources
from typing import Any, Callable, Dict, FrozenSet, List, NamedTuple, Optional, Tuple, Union

from scriptconv_copyleft.espeak_corrections.fr_noises import hold_noises, respell_noises

_WORD = r"[^\W\d_]+"
_VOWEL = r"(?=[aâàäeéèêëiîïoôöuûùüyœæh])"
# The words that take no liaison though they start with a vowel sound, and every h that is not in _MUTE_H.
_MUTE_H = (r"(?:hab[ei]\w*|haleines?|hallucin\w*|hameçons?|harmoni\w*|hebdo\w*|hect[ao]\w*|hél(?:ic|i[ou])\w*|"
           r"hell[éè]n\w*|helv[éè]t\w*|hém[aio]\w*|hépat\w*|herb\w*|hér(?:édi|és|éti|it)\w*|herm\w*|héroï\w*|"
           r"hésit\w*|hétéro\w*|heur(?!t)\w*|hexa\w*|hibern\w*|hibiscus|hilar\w*|hipp(?:iq|o)\w*|hirondelles?|"
           r"hirsut\w*|hispan\w*|histo\w+|hiver\w*|holo\w*|hom(?:[éio]|m[ae])\w*|honn[êe]\w*|honor\w*|hôpita\w*|"
           r"hor(?:ai|iz|l|mo|o|r|t)\w*|hosp\w*|host\w*|hôt\w+|huil\w*|huissi\w*|huîtr\w*|"
           r"hum(?:ain|an[eio]|b|eu|i[dl]|o|u)\w*|hy(?!ènes?\b|stéros?\b)\w+)\b")
_NO_LINK = (r"(?!(?:et|ou|où|oui|onz\w+|un|une|à|au|aux|en|est|a|ont|avait|était|égal\w*|"
            r"yaourts?|yachts?|yoga|yens?|ouistitis?|ululement)\b)")
_LINK_WORD = "(?=" + _MUTE_H + r"|" + _NO_LINK + r"[aâàäeéèêëiîïoôöuûùüœæ]\w)"
_VERB_OR_LINK_WORD = (r"(?=\s+(?:et|ou|est|était|a|avait|aura|sera|ont|étaient|avaient|sont|à|au|aux|en|aussi|"
                      r"arrive|arrivait|arrivera|avec)\b)")
# The rules read whole sentences, and espeak-ng can read them without their punctuation. So a mark can stand between.
_AFTER_PLURAL = (r"(?=[,;:\"”»)]*\s+(?:[\"“«(]+\s*)?(?:et|ou|ont|avaient|auront|auraient|étaient|à|au|aux|en|avec|"
                 r"aussi|une?|il|elle|ils|elles|on|y|où|après|avant)\b(?!-))")
_SINGULAR = (r"\b(?:un|le|du|au|ce|mon|ton|son|notre|votre|leur|chaque|aucun|quel|même|premier|dernier|"
             r"prochain|petit|grand|gros|autre|seul|bon|beau|nouveau|vieux|la|une|cette|ma|ta|sa)\s+")
# The verbs of a tale that start with a vowel: "le premier entra", "le grand ouvrit la porte". The nouns in -a are out.
_TOLD_VERB = (r"(?:(?!(?:op[ée]ra|agenda|alinéa|aléa|extra|aura|iota|aréna|alpaga|acacia|anaconda|angora|harmonica|"
              r"hosanna|euréka|impala)\b)(?!h)[aàâeéèêiîoôuœ][^\W\d_]+(?:a|èrent)|ouvrit|offrit|entendit|attendit|"
              r"étendit|éteignit|atteignit|interrompit|accourut|aperçut|obtint|eut|eurent|ouvrait|entrait|allait|"
              r"avançait|attendait|écoutait|habitait|aimait)\b")
# The nouns that a number counts. In speech none of them links: "deux heures et demie", "trois ans après".
_UNIT = (r"(?:heures|minutes|secondes|jours|semaines|ans|années|euros|dollars|francs|centimes|mètres|kilomètres|"
         r"centimètres|millimètres|grammes|kilos|kilogrammes|litres|degrés|pour cents|personnes|fois)")
_NUMBER_WORD = (r"(?:zéro|une?|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|"
                r"seize|vingts?|trente|quarante|cinquante|soixante|cents?|mille)")
# A quantity after "en plus de": "en plus de six ans", "en plus d'une heure", "en plus d'une centaine".
_MORE_THAN = (r"\s*(?:(?:\d+|(?!une?\b)" + _NUMBER_WORD
              + r"|quelques)\b|une?\s+(?:heure|minute|seconde|jour|semaine|mois|an|"
              r"année|siècle|million|milliard|(?:cent|diz|douz|huit|quinz|vingt|trent|quarant|cinquant|soixant)aine)"
              r"\b)")
# The words after a number that it does not count.
_AFTER_NUMBER = (r"(?=\s+(?:et|à|au|aux|en|y|ici|aussi|avec|après|avant|environ|est|était|avril|août|octobre|hier|"
                 r"encore|ensemble|aujourd|autour|[^\W\d_]*(?:[^\W\d_]ent|ont))\b(?!-))")
# "Un" that counts no noun: "chacun à son tour", "un à un".
_AFTER_ONE = r"(?=\s+(?:à|a|ont|avait|aura|est|était|sera|et|en|y|hier|ici|avec)\b(?!-))"
# "En" with one of these verbs makes the number a pronoun: "il y en a deux âgés de plus de 40 ans".
_EN_VERB = (r"\ben\s+(?:a|ai|as|avons|avez|ont|avait|avais|avaient|aura|eut|reste|restait|faut|fallait|veux|veut|"
            r"voudrais|voudrait|prends|prend|connais|connaît|manque|manquait|compte|trouve)\s+(?:déjà\s+|encore\s+)?")
# The verb forms in -ent that are also a noun or an adjective in [ɑ̃].
_VERB_OR_ADJECTIVE = (r"(président|content|excellent|couvent|violent|parent|équivalent|ferment|négligent|émergent|"
                      r"affluent|somnolent|influent|expédient|résident|confluent|divergent|convergent|coïncident)")
_CLITIC = r"(?:(?:ne|se|me|te|le|la|les|nous|vous|lui|leur|y|en)\s+|[nsmtl]['’]\s*)"
_CLITICS = _CLITIC + "+"
# What shows a verb after "les" or "le": its subject or "ne", and only pronouns between: "je ne les vis pas", "je vous
# les lis". A verb has no more than six, and with no limit a long row of them would take time that grows with its
# square.
_FEW_CLITICS = _CLITIC + "{1,6}"
_SUBJECT_AND_CLITICS = r"\b(?:je|tu|ne|qui)\s+" + _FEW_CLITICS
# The verbs that an infinitive follows, with the words that can stand between.
_CAN = (r"(?:vais|vas|va|vont|all(?:ons|ez|ais|ait|aient|er)|ir(?:ai|as|a|ons|ez|ont)|p(?:eux|eut|euvent)|"
        r"pouv\w+|pourr\w+|d(?:ois|oit|oivent)|dev(?:ons|ez|oir|ais|ait|ions|iez|aient|r\w+)|os(?:e|es|ent|er|ez)|"
        r"sa(?:is|it|vez|urais|voir))")
_WANT = r"(?:v(?:eux|eut|eulent)|voul\w+|voudr\w+|fau(?:t|dra|drait)|fallait)"
_BETWEEN = (r"(?:-(?:t-)?(?:je|tu|il|elle|on|nous|vous|ils|elles))?\s+"
            r"(?:(?:pas|plus|jamais|rien|donc|bien|aussi|encore|toujours|vite|juste|tout|peut-être|[^\W\d_]+ment)"
            r"\s+)*")
# The words that are a noun in [ɛʁ] or [œʁ] and a verb in [e]. The last three are people.
_NOUN_OR_VERB = r"(?P<stem>scann|corn|box|support|report|manag|driv|deal)er\b"
# After "le", these show the noun: "je veux le scanner du bureau". In "le scanner de suite" it is the verb.
_OF_THE_NOUN = r"\s+(?:d(?:e(?!\s+(?:suite|nouveau|près|force)\b)|u|es)\b|d['’]|est\b|qui\b)"
# The words after "fils" that show threads: "les fils électriques", "des fils de fer", "les fils de cette affaire".
_THREAD_WORDS = (r"\s+(?:électri\w*|conducteurs?|barbelés?|téléphoniques?|dentaires?|métalliques?|dénudés?|"
                 r"d['’](?:acier|or|argent|alimentation)|de\s+(?:fer|soie|laine|coton|cuivre|nylon|lin|pêche|couleur|"
                 r"trame|chaîne)|(?:du|des|d['’]une?|de\s+(?:la|ma|ta|sa|cette|ce|cet|mon|ton|son|notre|votre|leur|"
                 r"ces|ses)|de(?=\s+l['’])|d(?=['’]))(?:\s+|\s*l?['’])(?:affaire|intrigue|histoire|énigme|enquête|"
                 r"récit|dialogue|conversation|discussion|pensée|araignée|toile|trame|chaîne|tissu|tapis|franges?|"
                 r"marionnettes?|pantin|téléphone|lampe|circuit|réseau|prise|moteur|haut-parleurs?|écouteurs?|vierge))"
                 r"\b")
_EAST_BEFORE = r"(?:\b(?:de|à|vers|dans|depuis|pour|par|jusqu['’]à|plein|côté|c['’]est|c['’]était)\s+)"
# The words that show the verb after "le nord": all but an end, a mark, "de" and a link word.
_VERB_AFTER_EAST = r"(?!\s*(?:$|[.,;:!?)]|(?:du|des|de|et|ou|à)\b|d['’]))"
_SIDE_WORDS = (r"côte|côté|rive|façade|aile|banlieue|zone|région|partie|quartiers?|secteurs?|"
               r"flanc|versant|pointe|moitié|extrémité|frontière")
_SIDES = "(?:" + _SIDE_WORDS + ")"
# These are often the subject of the verb: "la sortie est de l'autre côté", "la direction est de la responsabilité du
# maire".
_OPENINGS = r"(?:direction|sortie|porte|entrée|plein|plin|mur|tribune|voie|bloc|tour|terminal|gare)"
_END_OF_PHRASE = (r"(?:$|[.,;:!?)]|(?:de\s+|d['’])(?-i:[A-ZÀ-Ý])|(?:et|ou)\s+(?:nord|sud|ouest)\b)")
# What follows "du", "des" and "de la" after the verb: "ce quartier est du genre calme", "cette région est des plus
# belles", "la façade est du XVIIIe siècle".
_NOT_A_PLACE = (r"(?:plus|moins|mieux|mêmes?|part|sorte|autre|genre|type|style|domaine|ressort|responsabilité|"
                r"compétence|taille|hauteur|couleur|début|milieu|[xvi]+e)\b")
# After a side stands an end or the place it belongs to. "La zone est de 10 km" and "la côte est de la même hauteur"
# have the verb.
_END_OF_SIDE = (r"(?=\s*(?:" + _END_OF_PHRASE + r"|(?:du|des)\s+(?!" + _NOT_A_PLACE + r")|"
                r"de\s+(?:la\s+|l['’])(?!" + _NOT_A_PLACE + ")))")
_NOT_A_TITLE = "".join(rf"(?<!\b{w}\s)"
                       for w in ("Où", "Qui", "Il", "Elle", "On", "Que", "Tout", "Comment", "Dieu", "Ce", "Quel",
                                 "Quelle"))


_AFTER_VERB = "".join(rf"(?<!\b{w} )" for w in (
    "est", "sont", "était", "sera", "serait", "être", "fait", "faisait", "sent", "sentait", "tient", "semble", "trop",
    "assez", "pour de", "ah", "à quoi"))
# The words after "bon" and "plein" that do not make one group with them.
_BEFORE_NOUN = r"\b((?:un|le|ce|cet|mon|ton|son|notre|votre|leur|quel|du|au|aucun|plus|très|si)\s+)"
_NOT_AFTER_ADJECTIVE = (r"(?!(?:ici|aujourd|avec|alors|aussi|après\b(?!-)|avant|il|ils|elles?|on|arriv\w+|entre|afin|"
                        r"ailleurs|encore|enfin|hier|en)\b)")


# "Il est bon élève": a noun with no article after the verb "être", and "bon" and "ancien" link to it.
_IS = (r"(?<!\bc['’])\b(?:est|était|sera|serait|fut|être|semble|semblait|reste|restait|devient)\s+"
       r"(?:(?:pas|plus|jamais|toujours|encore|vraiment|très|assez|trop|si|aussi|plutôt)\s+){0,2}")
# The adverbs after "il est bon", which are no noun. "Élément" is one.
_ADVERB = (r"(?!(?:ainsi|autant|autour|ensemble|ensuite|envers|hormis|outre|excepté|où|autrefois|[^\W\d_]+(?:ez|ons)|"
           r"(?!(?:élé|instru|ali|argu|entraîne|investisse)ment\b)[^\W\d_]+ment)\b)")


def _keep_case(pattern: str) -> "re.Pattern[str]":
    return re.compile(pattern, re.IGNORECASE)


# What shows the point of the compass in "Est" with its capital: a word for a road, a side or a place before it, or a
# number, or an end or a verb after it.
_PLACE_BEFORE = _keep_case(
    r"\b(?:rues?|boulevards?|boul|bd|avenues?|av|autoroutes?|routes?|chemins?|rangs?|quais?|ponts?|places?|métro|"
    r"lignes?|stations?|arrondissements?|districts?|cantons?|provinces?|territoires?|bâtiments?|ailes?|halls?|vers|"
    r"jusqu['’]à|montréal|québec|europe|afrique|asie|allemagne|berlin|jérusalem|timor|paris|londres|direction|sortie|"
    r"porte|entrée|plein|mur|tribune|voie|bloc|tour|terminal|gare|" + _SIDE_WORDS + r")\b[^.!?;:]*$|\d\s+$|"
    r"\b(?:à|dans|sur|pour|en|depuis)\s+(?-i:[A-ZÀ-Ý])[\w'’-]*\s+$")
_EAST_AFTER = _keep_case(r"\s*(?:$|[.,;:!?)»\"]|(?:est|était|sera|a|ont|et|ou|vers|entre|qui|où)\b)")

# A road or an opening is the subject when its state comes next: "La route Est fermée". With a name between, "Est" ends
# the name of the road.
_ROAD_AND_STATE = _keep_case(
    r"\b(?:rue|boulevard|avenue|autoroute|route|chemin|quai|pont|place|métro|ligne|station|direction|sortie|porte|"
    r"entrée|tribune|voie|tour|gare)s?\s+est\s+(?:(?:très|trop|bien|toujours|encore|déjà|presque|aussi|vraiment)\s+|"
    r"(?:pas|plus|en|trop|longue?|large|belle|beau|droite?|libre|vide|pleine?|dangereu(?:x|se)|calme|difficile)\b|"
    r"[^\W\d_]{3,}(?:é|i|u|ert|it|is)e?s?\b)")


def _east_with_a_capital(match: "re.Match[str]") -> str:
    """"este" for "Est" where the words around show a place, or the verb as it is."""
    before = match.string[max(match.start() - 80, 0):match.start()]
    noun = before.rstrip().rfind(" ") + 1
    if _ROAD_AND_STATE.match(re.sub(r"^[lLdD]['’]", "", before[noun:]) + match.string[match.start():match.end() + 60]):
        return match.group()
    if _PLACE_BEFORE.search(before) or _EAST_AFTER.match(match.string, match.end()):
        return "este"
    return match.group()


def _nord_and_verb(match: "re.Match[str]") -> str:
    """"le nord" and "le sud" before the verb "est": without its last letter espeak-ng does not read "nord-est"."""
    return match.group(1) + match.group(2) + ("" if match.group(2).lower() == "nor" else "de")


def _mute_ent(match: "re.Match[str]", verb: str) -> str:
    """*verb*, which ends the *match*, with a mute e for its -ent. Before "-ils" the t stays: "affluent-ils"."""
    return verb[:-3] + ("e-t" if _INVERTED.match(match.string, match.end()) else "e")


def _drop_ent(match: "re.Match[str]") -> str:
    """The text before the verb, and the verb with a mute e for its -ent."""
    return match.group(1) + _mute_ent(match, match.group(2))


def _drop_ent_after_noun(match: "re.Match[str]") -> str:
    """The same after a plural noun, which makes no liaison with its verb: "les clients affluent"."""
    article, noun, clitics, verb = match.groups()
    if not clitics and _STARTS_WITH_VOWEL.match(verb):
        noun = _unlinked_subject(noun.rstrip()) + noun[len(noun.rstrip()):]
    return article + noun + (clitics or "") + _mute_ent(match, verb)


# A plural subject of the verb, with no noun in the singular masculine and no "être" between: "les histoires d'espoir
# émergent". After "qui" stands the verb too.
_VERB_BEFORE = _keep_case(
    r"(?:\bqui\s+(?:" + _FEW_CLITICS
                          + r")?|\b(?:ils|elles)\s+|\b(?:les|des|ces|mes|tes|ses|nos|vos|leurs|aux|deux|trois|quatre|"
    r"certaine?s|plusieurs|quelques)\s+(?:(?!(?:[dlqu]+['’])?(?:une?|le|ce|cet|au|du|est|es|suis|sont|étai\w+|été|"
    r"être|fut|ser\w+|très|si|trop|assez|aussi)\b)[\w'’-]+\s+){1,8})$")


# "Négliger" has an object. With none after it, "négligent" belongs to the noun in the singular before it: "des cas de
# comportement négligent".
_OF_ONE = _keep_case(r"\b(?:de\s+|d['’])[^\W\d_]+(?<![sx])\s+$")
_NEGLECTED = _keep_case(r"\s+(?:(?:pas|plus|jamais|souvent|parfois|trop|encore|toujours|aussi|donc|[^\W\d_]+ment)\s+)*"
                        r"(?:(?:les?|la|une?|des?|du|leurs?|ce|cet|cette|ces|mon|ma|mes|ton|ta|tes|son|sa|ses|notre|"
                        r"nos|votre|vos|tout|toute|tous|toutes|certaine?s|plusieurs)\b|[ld]['’])")


def _adjective_in_ent(match: "re.Match[str]") -> str:
    """"émergeant" for the adjective "émergent", or the verb as it is."""
    before = match.string[max(match.start() - 120, 0):match.start()]
    verb = _VERB_BEFORE.search(before)
    if verb and match.group(1).lower() == "néglig" and _OF_ONE.search(before):
        verb = _NEGLECTED.match(match.string, match.end())
    return match.group() if verb else match.group(1) + "eant"


# A question with its subject after the verb: "comment va le boxer", "que veut le manager". "Comment pouvoir le boxer"
# and "comment faut-il le boxer" have the infinitive.
_QUESTION_WORD = _keep_case(r"\b(?:où|comment|que|quand|combien|pourquoi)\s+$")
_VERB_AND_LE = _keep_case(r"(?!fa(?:u|ll)|\w+(?:er|oir)\b)[\w\s]+\ble\s+$")


def _infinitive(match: "re.Match[str]") -> str:
    """The verb of :data:`_NOUN_OR_VERB` with the ending é, or the noun as it is."""
    before = match.group()[:match.start("stem") - match.start()]
    stem = match.group("stem")
    if _QUESTION_WORD.search(match.string[max(match.start() - 20, 0):match.start()]) and _VERB_AND_LE.match(before):
        return match.group() if stem.lower() in ("manag", "driv", "deal") else before + stem + "èr"
    if re.search(r"\ble\s+$", before, re.IGNORECASE) and stem.lower() not in ("support", "report"):
        if _NOUN_GOES_ON.match(match.string, match.end()):
            return match.group()
        if stem.lower() in ("manag", "driv", "deal") and match.groupdict().get("want"):
            return match.group()  # "Je veux le manager" asks for the person
    return before + ("dil" if stem.lower() == "deal" else stem) + "é"


_INVERTED = _keep_case(r"-(?:ils?|elles?)\b")
_STARTS_WITH_VOWEL = _keep_case(_VOWEL)
_NOUN_GOES_ON = _keep_case(_OF_THE_NOUN)


# Where to open the sources of the rules. A rule names a source and its place in it: an article of the OQLF, a printed
# page of a book, or an entry of a dictionary.
_SOURCES = {
    "OQLF": "https://vitrinelinguistique.oqlf.gouv.qc.ca/index.php?id={}",  # Banque de dépannage linguistique
    # Principes de phonétique française, 1951, pages 26 to 34
    "Delattre": "https://archive.org/details/archives_pdelattre",
    "Martinon": "https://archive.org/details/commentonprononc00martuoft",  # Comment on prononce le français, 1913
    "TLFi": "https://www.cnrtl.fr/definition/{}",  # Trésor de la langue française informatisé
    "Wikt": "https://fr.wiktionary.org/wiki/{}",  # the French Wiktionnaire
}

# Each rule is a pattern, its replacement and its sources. They run in the order of the groups, before the word table.
_Rules = Tuple[Tuple["re.Pattern[str]", Union[str, Callable], str], ...]

# Numbers, and the words that they count.
_NUMBER_RULES: _Rules = (
    # "vingt et une heures" is one number, and a voice can pause at a space. The hyphens of the 1990 spelling give
    # the phonemes of the three words with no space between them.
    (_keep_case(r"\b(vingt|trente|quarante|cinquante|soixante|septante|huitante|octante|nonante)[\s-]+(et)[\s-]+"
                r"(une?|onze|(?:un|onz)ièmes?)\b"), r"\1-\2-\3", "OQLF 24631"),
    # A numeral links to the noun it counts, and to no word of _AFTER_NUMBER: "trois et demi", "six à table". There
    # "six" and "dix" sound their s. The set phrases "deux à deux" and "deux en un" link, and "vingt et un" has its own
    # rule.
    (_keep_case(r"\b(deux|trois)(?!\s+à\s+\1\b)(?!\s+en\s+un\b)" + _AFTER_NUMBER), lambda m: m.group(1)[:-1],
     "OQLF 23134"),
    (_keep_case("(" + _EN_VERB + r")(deux|trois)(?=\s+(?!autres?\b)" + _VOWEL + ")"), lambda m: m.group()[:-1],
     "OQLF 23134"),
    (_keep_case(r"\b(six|dix)(?!\s+à\s+\1\b)" + _AFTER_NUMBER), lambda m: m.group(1)[:-1] + "sse", "OQLF 23137"),
    (_keep_case(r"\bvingts?(?=\s+(?:ici|aussi)\b)|(?<=quatre[- ])vingts" + _AFTER_NUMBER), "vint", "OQLF 23141"),
    # "quatre-vingt-onze" and "quatre-vingt-un" sound no t, and neither does "vingt" before "septembre".
    (_keep_case(r"(?<=quatre[- ])vingt(?=[- ](?:une?|onz\w+|huit\w*|unièmes?)\b)|\bvingt(?=\s+septembre\b)"), "vint",
     "OQLF 23141"),
    # The q of "cinq" is silent before "cents".
    (_keep_case(r"\bcinq(?=[\s-]+cents?\b)"), "cin", "OQLF 23135"),
    # "vingt hélicoptères": espeak-ng takes some mute h for aspirated ones.
    (_keep_case(r"\b(vingt\s+)(?=" + _MUTE_H + ")h"), r"\1", "OQLF 23141"),
    (_keep_case(r"\bvingt(?!\s+et\s+(?:un|onz))" + _AFTER_NUMBER), "vint", "OQLF 23141"),
    (_keep_case(r"(?<!quatre-)(?<!quatre )\bvingt(?=[- ](?:si|di)sse\b)"), "vinte", "OQLF 23141"),
    (_keep_case(r"\bcents?" + _AFTER_NUMBER), "san", "Delattre 34"),
    # A number that counts nothing sounds its final consonant: "six de pique", "plus que dix-huit dans ce service".
    (_keep_case(r"\b(six|dix|huit)(?=\s+(?:de|du|des|dans|par|pour(?!\s+cent)|qui|que|sont|sur|sous|chez|sans)\b"
                r"|\s+d['’])"), lambda m: {"s": "sisse", "d": "disse", "h": "huite"}[m.group(1)[0].lower()],
     "OQLF 23137; OQLF 23149"),
    # "six" and "dix" lose their x before an aspirated h, and "huit" its t: "six haricots", "dix-huit hiboux".
    (_keep_case(r"\b(si|di)x\s+(?=(h\w+))"),
     lambda m: m.group() if not _is_aspirated(m.group(2)) else m.group(1) + " ", "OQLF 23137"),
    (_keep_case(r"\bhuit\s+(?=(h\w+))"), lambda m: m.group() if not _is_aspirated(m.group(1)) else "hui ",
     "OQLF 23149"),
    (_keep_case(r"\bl['’]un" + _AFTER_ONE), "l'hun", "OQLF 23131; Delattre 28"),
    (_keep_case(r"\bchacun(?=\s+(?:une?|son|sa|ses)\b)"), "chacunt", "Delattre 28; Martinon 390"),
    (_keep_case(r"\b(chac|auc|quelqu['’]|qu['’])un" + _AFTER_ONE), r"\1unt", "Delattre 28; Martinon 390"),
    (_keep_case(r"\bun" + _AFTER_ONE), "hun", "OQLF 23131; Delattre 28"),
    # In a date "un" counts no noun either: "le vingt et un avril". "Un avril pluvieux" has the article, which links.
    (_keep_case(r"(?<=-et-)un(?=\s+(?:avril|août|octobre)\b)"), "hun", "OQLF 23131"),
    # "neuf" sounds [nœv] before "heures", "ans", "hommes" and "autres" only, and espeak-ng knows two of them, from the
    # plural spelling only.
    (_keep_case(r"\bdix-neuf\s+(heure|an|homme|autre)(?:s?(?=\s+" + _VOWEL + r")|(?=s?\b))"), r"diz-nœuve \1",
     "OQLF 23136"),
    (_keep_case(r"(?<!quatre-)\bvingt-neuf\s+(heure|an|homme|autre)(?:s?(?=\s+" + _VOWEL + r")|(?=s?\b))"),
     r"vinte-nœuve \1", "OQLF 23136"),
    (_keep_case(r"\bneuf\s+(heure|an|homme|autre)(?:s?(?=\s+" + _VOWEL + r")|(?=s?\b))"), r"nœuve \1", "OQLF 23136"),
    # A counted unit links to nothing in speech: "deux heures et demie", "cinq euros à payer".
    (_keep_case(r"\b(" + _NUMBER_WORD + r"\s+" + _UNIT + r")(?=\s+" + _VOWEL + ")"), lambda m: m.group(1)[:-1],
     "Martinon 380; Delattre 33"),
    # Liaison obligatoire of a numeral with its noun: "cent ans", "cent habitants". The final e makes the t sound, and
    # the noun stays as it is for the rules and the table below. "pour cent" and "cent un" make none, and so does "cent
    # héros".
    (_keep_case(r"(?<!pour )(?<!pour\u00a0)\b(cent)\s+" + _LINK_WORD), r"\1e ", "OQLF 23549; Martinon 364"),
    # "vingt" links to its noun ("vingt ans") and in "vingt et un", and to no other word after it.
    (_keep_case(r"\bvingt(?=\s+(?:à|au|aux|en|est|était|ou|avec|après|avant|environ|et(?!\s+(?:un|onz)))\b)"), "vint",
     "OQLF 23141"),
    (_keep_case(r"\bun(?=\s+et\s+demie?\b)"), "hun", "OQLF 23131"),
)

# Liaison: the ones that French demands, and the ones that it forbids.
_LIAISON_RULES: _Rules = (
    # "allez-y": espeak-ng spells a final y as the letter name, i grec.
    (_keep_case(r"\b(\w+[^\W\d_])-y\b(?<![tT]-y)(?<=[sSzZ]-y)"), r"\1-zy", "OQLF 22514"),
    # Liaison obligatoire of the set phrase "comment allez-vous", the only one that "comment" makes.
    (_keep_case(r"\b(comment)\s+(all(?:ez|iez|ons|ait))(?=[\s-]+(?:vous|nous|il))"), r"\1 t\2", "Delattre 34"),
    # Liaison interdite after the pronoun "on" that follows its verb: "a-t-on un plan".
    (_keep_case(r"(?<=-)on(?=\s+" + _VOWEL + ")"), "onh", "Delattre 32"),
    # Nor after "en" and "les" that follow an order: "prends-en un", "va-t'en au lit", "prends-les avec toi".
    (_keep_case(r"(?<=[^\W\d_][-\u2011])([mt]['’])?en(?=\s+" + _VOWEL + ")"), lambda m: (m.group(1) or "") + "an",
     "Delattre 32"),
    (_keep_case(r"(?<=[^\W\d_][-\u2011])les(?=\s+" + _VOWEL + ")"), "lé", "Delattre 32"),
    # The t of a verb before its pronoun, which espeak-ng loses in "vient-il", "répond-elle", "part-on" and
    # "jouent-ils".
    (_keep_case(r"(?<=[iuy])ent(?=-(?:ils|elles)\b(?!-))"), "e-t", "OQLF 22513"),
    (_keep_case(r"\b(s['’])?assied(?=-(?:il|elle|on)\b)"), lambda m: (m.group(1) or "") + "assié-t",
     "OQLF 22513; Delattre 32"),
    (_keep_case(r"(?<=[^\W\d_]{2})(?<!\bes)([td])(?=-(?:il|elle|on)\b(?!-))"), r"\1-t", "OQLF 22513; Delattre 32"),
    # The set phrases with a liaison, which a final e makes sound: "mot à mot", "quant à moi", "accent aigu".
    (_keep_case(r"\bplus(?=\s+ou\s+moins\b)"), "pluze", "OQLF 23066"),
    (_keep_case(r"\btemps(?=\s+à\s+autre\b)"), "tanze", "Wikt de temps à autre"),
    (_keep_case(r"\bnuit(?=\s+et\s+jour\b)"), "nuite", "Wikt nuit et jour"),
    (_keep_case(r"\btout(?=\s+ou\s+rien\b)"), "toute", "Wikt tout ou rien"),
    (_keep_case(r"\bfond(?=\s+en\s+comble\b)"), "fonte", "Wikt de fond en comble"),
    (_keep_case(r"\bpot(?=\s+au\s+lait\b)"), "paute", "Wikt pot au lait"),
    (_keep_case(r"\bpieds(?=\s+et\s+poings\b)"), "piéze", "Wikt pieds et poings liés"),
    (_keep_case(r"\bpis(?=\s+en\s+pis\b)"), "pise", "Wikt de pis en pis"),
    (_keep_case(r"\bbout(?=\s+(?:à|en)\s+bout\b)"), "boute", "Wikt bout à bout; Wikt de bout en bout"),
    (_keep_case(r"\b(les\s+)uns(?=\s+et\b)"), r"\1unt", "Wikt les uns et les autres"),
    # "nez" keeps its [e] before a vowel, "ouïe" is [wi], and the p of "dompter" is silent.
    (_keep_case(r"\bnez(?=\s+" + _VOWEL + ")"), "né", "Delattre 34"),
    (_keep_case(r"\bmot\s+à\s+mot\b"), "maute à mot", "Wikt mot à mot"),
    (_keep_case(r"\bquant(?=\s+(?:à|aux?)\b)"), "quante", "OQLF 23549"),
    (_keep_case(r"\b(accent)(?=\s+aigu\b)"), r"\1e", "Wikt accent aigu"),
    (_keep_case(r"\bdroit(?=\s+au\s+(?:but|cœur)\b)"), "droite", "Wikt droit au but"),
    (_keep_case(r"\bpied-à-terre\b"), "piète-à-terre", "Wikt pied-à-terre"),
    (_keep_case(r"\bde\s+pied\s+en\s+cap\b"), "de piète en cap", "Wikt de pied en cap"),
    (_keep_case(r"\bpot-au-feu\b"), "pautofeu", "Wikt pot-au-feu"),
    (_keep_case(r"\bcroc-en-jambe\b"), "crokenjambe", "Wikt croc-en-jambe"),
    (_keep_case(r"\b(d['’]un\s+)bout(?=\s+à\s+l['’]autre\b)"), r"\1boute", "Wikt d’un bout à l’autre"),
    # "long" links with [ɡ], as people say it today; [k] is of the most careful speech.
    (_keep_case(r"\b((?:un|le|ce|mon|ton|son|du|au|de|très|plus|si)\s+long)\s+" + _LINK_WORD + _NOT_AFTER_ADJECTIVE),
     r"\1ue ", "OQLF 23545; Delattre 28"),
    # "envers" and "dehors" link to nothing: "envers eux", "dehors il pleut".
    (_keep_case(r"\b(env|deh)(er|or)s(?=\s+" + _VOWEL + ")"), r"\1\2", "TLFi envers; TLFi dehors"),
    # "hors" and "à travers" link to nothing, and neither do the names "ver à soie", "moulin à eau".
    (_keep_case(r"\bhors(?=\s+" + _VOWEL + ")"), "or", "OQLF 23549; TLFi hors"),
    (_keep_case(r"\b(à\s+)travers(?=\s+" + _VOWEL + ")"), r"\1travère", "OQLF 23552; OQLF 23550"),
    (_keep_case(r"\bvers(?=\s+(?:à\s+soie|luisants?)\b)"), "vère", "Wikt ver à soie"),
    # An adverb links to no pronoun after it: "désormais on lui donnait", "jamais il ne vint".
    (_keep_case(r"\b(désorm|jam)ais(?=\s+(?:ils?|elles?|on)\b)"), r"\1è", "Delattre 33"),
    (_keep_case(r"\btoutes(?=\s+(?:avant|après|ensemble|et|ou|à|en|avec)\b)"), "toute", "Delattre 32"),
    (_keep_case(r"(?<!chez )\beux(?=\s+(?:et|ou|étant|à|au|aux|en|un|une|ils?|elles?|on|avait|avaient|ont|étaient)"
                r"\b)"), "heu", "Delattre 33; Martinon 376"),
    # "bien" links to the word it goes with, "bien écouté", and to no other.
    (_keep_case(r"\bbien(?=\s+(?:et|ou|où|à|au|aux|en|un|une|ils?|elles?|on|avant|après|avec)\b)"), "bienh",
     "Delattre 28"),
    # "bon" and the adjectives in a nasal vowel lose it when they link: "bon ami" sounds as "bonne amie".
    # After a verb "bon" links to nothing.
    # "Il est bon élève" has a noun after it, and so has the set phrase "c'est bon enfant".
    (_keep_case("(" + _IS + r")(bon|ancien)\s+" + _LINK_WORD + _NOT_AFTER_ADJECTIVE + _ADVERB), r"\1\2ne ",
     "OQLF 23545; Delattre 28"),
    (_keep_case(r"\b(c['’](?:est|était)\s+bon)\s+(?=enfant\b)"), r"\1ne ", "Wikt bon enfant"),
    (_keep_case(_AFTER_VERB + r"\b(bon)\s+" + _LINK_WORD + _NOT_AFTER_ADJECTIVE), r"\1ne ", "OQLF 23545; Delattre 28"),
    (_keep_case(r"\bbon(?=\s+" + _VOWEL + ")"), "bond", "Martinon 387"),
    (_keep_case(r"\b((?:(?:un|le|mon|ton|son|ce|en|de|du|au|notre|votre|leur|quel|premier|bon)\s+|[ld]['’]))"
                r"(ancien|certain|plein|prochain|vilain|lointain|vain|humain|soudain|divin)\s+(?!" + _TOLD_VERB + ")"
                + _LINK_WORD + _NOT_AFTER_ADJECTIVE),
     lambda m: m.group(1) + m.group(2) + ("ne " if m.group(2).lower().endswith("ien") else "e "),
     "OQLF 23545; Martinon 387"),
    (_keep_case(r"\b(proch|cert|vil|loint)ain" + _VERB_OR_LINK_WORD), r"\1in", "Delattre 27; Martinon 387"),
    # The noun links to nothing: "dans le lointain une lumière", "le vilain ouvrit la porte", "le petit entra".
    (_keep_case(r"\b(proch|cert|vil|loint)ain(?=\s+(?:une?\b|" + _TOLD_VERB + "))"), r"\1in",
     "Delattre 27; Martinon 367"),
    (_keep_case(r"\b((?:le|les|ce|ces|mon|ton|son|du|au)\s+(?:gran(?=d)|peti(?=t)|gro(?=s)|vieu(?=x)))"
                r"[dtsx](?=\s+" + _TOLD_VERB + ")"), r"\1", "Delattre 27; Martinon 367"),
    (_keep_case(r"\b((?:le|ce)\s+)second(?=\s+" + _TOLD_VERB + ")"), r"\1segon", "Delattre 27; Martinon 367"),
    (_keep_case(r"\bplein" + _VERB_OR_LINK_WORD), "plin", "Delattre 27; Martinon 387"),
    (_keep_case(r"\b(moyen)([\s-]+)(âge|orient)\b"), r"\1ne\2\3", "Wikt moyen âge; OQLF 23545"),
    # "léger" opens and links before its noun: [leʒɛʁ].
    (_keep_case(r"\b((?:un|le|ce|mon|ton|son|en|de|du|au|très|plus|si)\s+)léger\s+" + _LINK_WORD), r"\1légèr ",
     "TLFi dernier; Martinon 359"),
    # A noun or a pronoun makes no liaison with the verb: "le premier est arrivé".
    (_keep_case(r"\b(premi|derni)er" + _VERB_OR_LINK_WORD), r"\1é", "Delattre 27; Martinon 365"),
    (_keep_case(r"\b(premi|derni)er(?=\s+" + _TOLD_VERB + ")"), r"\1é", "Delattre 27; Martinon 365"),
    (_keep_case(r"\b(premi|derni)er(?=\s+(?:ils?|elles?|on|ici|avant(?!-)|après(?!-)|entre|enfin|hier|étant|"
                r"ait|eut|eût|all(?:ait|a)|appel(?:le|a|ait)|accept(?:e|a|ait)|entr(?:a|ait)|ouvr(?:e|it)|utilisé|"
                r"impliquant)\b)"), r"\1é", "Delattre 27; Martinon 365"),
    # Before its noun the e opens, as in the feminine: "premier étage", "dernier homme".
    (_keep_case(r"\b(premi|derni)er\s+" + _LINK_WORD + _NOT_AFTER_ADJECTIVE), r"\1èr ", "TLFi dernier; Martinon 359"),
    (_keep_case(r"\b((?:un|ce|quel|son)\s+singuli)er\s+" + _LINK_WORD + _NOT_AFTER_ADJECTIVE), r"\1èr ",
     "Martinon 359"),
    # "profond ennui" links with [t], and so does "froid" in the two phrases where it stands before its noun.
    (_keep_case(r"\b((?:un|le|ce|mon|ton|son|du|au|de|si|plus)\s+profon)d\s+" + _LINK_WORD + _NOT_AFTER_ADJECTIVE),
     r"\1te ", "OQLF 23545; Delattre 28"),
    # The present participles that stand before their noun link too: "un charmant enfant", "un excellent élève". Three
    # of them are also nouns, which link to nothing: "un savant aimable". So these need one of the nouns of the tales.
    (_keep_case(_BEFORE_NOUN + r"((?:charm|excell|puiss|vaill|brill|import|impos|élég|étonn|amus|ard|réc|fréqu|viol|"
                r"touch|éclat|raviss|abond)[ae]nt)\s+" + _LINK_WORD + _NOT_AFTER_ADJECTIVE), r"\1\2e ",
     "OQLF 23549; Delattre 29"),
    (_keep_case(_BEFORE_NOUN
                + r"(sav|méch|innoc|sain)(ant|ent|t)(?=\s+(?:homme|enfant|animal|ours|ogre|oiseau|esprit|ami|"
                r"époux|empereur|endroit|évêque|ermite|office|apôtre|ange|âne|artisan|abbé|usage|agneau)\b)"),
     r"\1\2\3e", "OQLF 23549; Delattre 29"),
    (_keep_case(r"\b(froi)d(?=\s+(?:accueil|hiver)\b)"), r"\1te", "OQLF 23545; Delattre 28"),
    # Liaison interdite after a pronoun that follows its verb: "ont-ils un chien".
    (_keep_case(r"(-(?:t-)?(?:il|elle))s(?=\s+\w)"), r"\1", "Delattre 32"),
)

# est, the point of the compass: [ɛst], and not the verb [ɛ].
_EAST_RULES: _Rules = (
    (_keep_case(r"(" + _EAST_BEFORE + r"l['’])est\b(?!-)"), r"\1este", "Wikt est"),
    (re.compile(r"\b([lL]['’])Est\b(?!-)"), r"\1este", "Wikt est"),
    (_keep_case(r"(\b(?:ouest|nord|sud)\s*(?:,|et|ou|comme)\s+l['’])est\b(?!-)"), r"\1este", "Wikt est"),
    (_keep_case(r"\b(l['’])est(?=\s*(?:,|et|ou)\s+(?:l['’]ouest|(?:le|du|au)\s+(?:nord|sud))\b)"), r"\1este",
     "Wikt est"),
    (_keep_case(r"^(\s*l['’])est\b(?!-|\s+(?:pas|plus|aussi|encore|déjà|toujours|vraiment)\b)"), r"\1este",
     "Wikt est"),
    # "nord-est" also with spaces around the hyphen or a no-break space. "Le nord est froid" has the verb.
    (_keep_case(r"\b(le\s+)(nor|su)d(?=\s+est\b" + _VERB_AFTER_EAST + ")"), _nord_and_verb,
     "Wikt nord-est; OQLF 23556"),
    # "Le nord" that starts a clause is the subject of "est à": "le nord est à droite". "Vent du nord est" has none.
    (_keep_case(r"((?:^|[.!?;:,(«\"]|\b(?:que|et|où|mais|car|si|quand|donc|comme)\b)\s*le\s+)(nor|su)"
                r"d(?=\s+est\s+à\b)"),
     _nord_and_verb, "Wikt est; OQLF 23556"),
    (_keep_case(r"\b(nord|sud)(?:\s*[-\u2010\u2011\u2013]\s*|\s+)est\b(?!-ce)"), r"\1-este",
     "Wikt nord-est; OQLF 23556"),
    (_keep_case(r"\best(?=[-\u2010\u2011\u2013](?:nord|sud)\b)"), "este", "Wikt nord-est; OQLF 23556"),
    (re.compile(r"(?<=\w)-Est\b"), "-este", "Wikt est"),
    # A capital inside a sentence: "le boulevard Saint-Joseph Est", "l'autoroute 40 Est". A title has a capital on the
    # word after it too, and there it is the verb: "Où Est Charlie", "Jean Est Là". So is "Jean Est là".
    (re.compile(_NOT_A_TITLE + r"(?<=[\w,]\s)Est\b(?!-|\s+[A-ZÀ-Ý])"), _east_with_a_capital, "Wikt est"),
    # A side of a place: "la côte est", "la partie est de la ville", "direction est".
    (_keep_case(r"(?<!\boù )(?<!\boù la )(?<!\boù le )\b(" + _SIDES + r"\s+)est\b" + _END_OF_SIDE), r"\1este",
     "Wikt est"),
    (_keep_case(r"(?<!\boù )(?<!\boù la )(?<!\boù le )\b(" + _OPENINGS + r"\s+)est\b(?=\s*" + _END_OF_PHRASE + ")"),
     r"\1este", "Wikt est"),
    (_keep_case(r"\b((?:rue|boulevard|avenue|autoroute|chemin|route)\s+(?:[\w’'-]+\s+){1,3})est\b(?=\s*(?:$|"
                r"[.,;:!?)]))"),
     r"\1este", "Wikt est"),
    (_keep_case(r"((?:^|[.,;:])\s*(?:vents?|cap)\s+)est\b(?!-)"), r"\1este", "Wikt est"),
    # A list of the points, and the word alone: "nord, sud, est, ouest", "Vent : est."
    (_keep_case(r"(\b(?:nord|sud|ouest)\s*(?:,|et|ou)\s+)est\b(?=\s*(?:$|[.,;:!?)]|(?:et|ou|à)\b))"), r"\1este",
     "Wikt est"),
    (_keep_case(r"\best(?=\s*(?:,|et|ou)\s+(?:nord|sud|ouest)\b)"), "este", "Wikt est"),
    (_keep_case(r"((?:^|:)\W{0,5})est(?=\s*(?:$|[.,;!?)]))"), r"\1este", "Wikt est"),
)

# Words whose reading follows the words around.
_HOMOGRAPH_RULES: _Rules = (
    # espeak-ng loses the vowel of "tu joues" and "ils avouent", and keeps it in "il joue".
    (_keep_case(r"(?<=[^\W\d_]ou)e(?:s|nt)\b(?!-)"), "e", "Wikt avouer"),
    (_keep_case(r"\b(l['’]|in)?ouïe?s?\b(?!-)"), lambda m: (m.group(1) or "") + "oui", "Wikt ouïe; Wikt inouï"),
    (_keep_case(r"\b(in)?dompt(?=[eéèai])"), lambda m: (m.group(1) or "") + "dont", "TLFi dompter"),
    # "grand'mère" and "grand'faim", the old spelling of "grand-mère".
    (_keep_case(r"\bgrand['’](?=[^\W\d_]{3})"), "grand-", "Wikt grand’mère"),
    # espeak-ng reads the group as one word with no schwa.
    (_keep_case(r"\btout(?=\s+le\s+monde\b)"), "tou", "Wikt tout le monde"),
    # "tous" is [tu] before a number.
    (_keep_case(r"\btous(?=\s+(?:les\s+)?(?:deux|trois|quatre)\b)"), "tou", "Wikt tous deux; Wikt tous les deux"),
    # "en fait" and "au fait" sound their t, and the verb "il en fait" does not.
    (_keep_case(r"(?<!\bil )(?<!elle )(?<!\bon )(?<!\bqui )(?<!\bça )(?<!cela )(?<!\btu )(?<!\bne )(?<!tout )"
                r"(?<![nmts]['’])\b(en)\s+fait(?=\s*(?:$|[,;:.!?…])|\s+(?:je|tu|il|elle|on|nous|vous|ils|elles|ce|"
                r"c['’]|j['’]|ça)(?:\b|(?<=['’])))"), r"\1 fète", "OQLF 22506"),
    (_keep_case(r"((?:^|[.!?…])\s*au)\s+fait\b(?=\s*[,;:.!?…]|\s+(?:tu|vous|je|il|elle|on|j['’]|c['’]|où|que|"
                r"qu['’]))"), r"\1 fète", "OQLF 22506"),
    # "chut" is the call for silence and sounds its t. In "il chut" it is the past of "choir", and the t is silent.
    (_keep_case(r"(?<!\bil )(?<!elle )(?<!\bon )(?<!\bqui )\bchut\b"), "chute", "Wikt chut; Martinon 329"),
    # "Cric, crac, croc" is a noise with its last c, and the "croc" of a dog has none.
    (_keep_case(r"(?<=\bcrac)([\s,!-]+)croc\b"), r"\1crok", "OQLF 24048"),
    (_keep_case(r"\bhum\b"), "heum", "Wikt hum"),
    # "Ben oui" is "eh bien, oui" said fast, and Ben is a first name.
    (re.compile(r"\bben\b|(?<![^\s\"«(—–])Ben(?=\s+(?:oui|non|ouais|si|voyons|quoi|dis|ça|alors|tiens|voilà)\b)"),
     "bain", "Wikt ben"),
    # pressent: "il pressent" is pressentir, "ils pressent" and "ceux qui se pressent" are presser.
    (_keep_case(r"\b((?:il|elle|on|qui(?!\s+(?:ne\s+)?s(?:e\b|['’])))\s+(?:" + _CLITICS + r")?)pressent\b"),
     r"\1préssan", "Wikt pressent"),
    # "marc de café" is [maʁ], and the name Marc is [maʁk].
    (re.compile(r"\bmarc\b"), "mar", "OQLF 24045"),
    # "sens dessus dessous" is [sɑ̃], and "é" before "je" is open: "dussé-je", "puissé-je".
    (_keep_case(r"\bsens(?=\s+dessus\s+dessous\b)"), "sans", "Wikt sens dessus dessous"),
    (_keep_case(r"(?<=[^\W\d_])é(?=-je\b)"), "è", "OQLF 23655"),
    # The flower sounds its s, and "je lis" does not. "Je le lis" and "tu les lis" are the verb.
    (_keep_case(_SUBJECT_AND_CLITICS + r"lis\b|(?<!\bme )(?<!\bte )"
                r"\b(?P<article>(?:un|le|les|des|du|ces|trois|sept|fleurs?\s+de)\s+(?:beaux?\s+|grands?\s+)?)lis\b"),
     lambda m: m.group("article") + "lisse" if m.group("article") else m.group(), "Wikt lis; Wikt fleur de lis"),
    # A word in -ent after a pronoun, or in the singular after a plural noun, is a verb with a mute ending:
    # "elles nous content", "les clients affluent". espeak-ng sees the verb only next to ils and elles.
    (_keep_case(r"\b((?:ils|elles)\s+(?:" + _CLITICS + ")?)" + _VERB_OR_ADJECTIVE + r"\b"), _drop_ent,
     "Wikt président; Wikt content"),
    (_keep_case(r"\b((?:ils|elles)\s+(?:" + _CLITICS + r")?)convient\b"), r"\1convie", "Wikt convient"),
    (_keep_case(r"\b((?:les|des|ces|mes|tes|ses|nos|vos|leurs)\s+(?:[^\W\d_]+[sx]\s+)?)([^\W\d_]+[sx]\s+)("
                + _FEW_CLITICS + ")?"
                + _VERB_OR_ADJECTIVE + r"\b"), _drop_ent_after_noun,
     "Wikt président; Wikt content; OQLF 23550; Delattre 31"),
    # Before "-ils" and "-elles" it is the verb, and its t sounds: "pourquoi affluent-ils".
    (_keep_case("()" + _VERB_OR_ADJECTIVE + r"(?=-(?:ils?|elles?)\b)"), _drop_ent, "OQLF 22513; Delattre 32"),
    # espeak-ng reads three of them as a verb everywhere. The adjective stands with a noun in the singular or after
    # "être": "un pays émergent". A plural subject, or "qui", shows the verb: "des voix qui émergent".
    (_keep_case(r"\b(néglig|émerg)ent\b"), _adjective_in_ent, "Wikt négligent; Wikt émergent"),
    (_keep_case(r"\b((?:une?|le|du|au|ce)\s+[^\W\d_]+\s+coïncid)ent\b"), r"\1ant", "Wikt coïncident"),
    # os: [ɔs] in the singular, [o] in the plural. "Un gros os" is one, and "de gros os" are more.
    (_keep_case(r"\b((?:(?:des|les|mes|tes|ses|nos|vos|leurs|ces|aux|deux|trois|quelques)\s+(?:(?:vieux|gros)\s+)?|"
                r"de\s+(?:vieux|gros)\s+|petits\s+))os\b"), r"\1eaux", "OQLF 23067; Wikt os"),
    # fils, the sons: after a possessive or a number, or with "de" and no word of thread after it. Else threads.
    (_keep_case(r"\b((?:mes|tes|ses|nos|vos|leurs|deux|trois|quatre)\s+)fils\b(?!" + _THREAD_WORDS + r")"), r"\1fisse",
     "Wikt fils"),
    (_keep_case(r"\b((?:les|ces|aux)\s+)fils(?!" + _THREAD_WORDS
                + r")(?=\s+(?:d(?:e|u|es)\b|d['’]|et\s+(?:les\s+)?filles))"),
     r"\1fisse", "Wikt fils"),
    # plus: the s sounds between two numbers, and where "plus" means more at the end of a group or with "le": "j'en ai
    # le plus", "le plus de livres". The second one of "de plus en plus" is [ply], and "en plus de six ans" means more
    # than six.
    (_keep_case(r"\b(" + _NUMBER_WORD + r"\s+)plus(?=\s+" + _NUMBER_WORD + r"\b)"), r"\1plusse", "OQLF 23066"),
    (_keep_case(r"^(\s*)plus(?=\s+(?!une?\b)" + _NUMBER_WORD + r"\b)"), r"\1plusse", "OQLF 23066"),
    (_keep_case(r"(?<!\bplus\s)\b((?:en|au|de|le|et|ou)\s+)plus(?=\s*(?:$|[.,;:!?…)»\"]))"), r"\1plusse",
     "OQLF 23066; Wikt plus; Wikt en plus; Wikt de plus; Wikt au plus; Wikt tout au plus"),
    # "Elle en veut plus": more. With "ne" it is no more: "elle n'en veut plus".
    (_keep_case(r"(?<!n['’])(?<!ne )(?<!n['’]y )\b(en\s+(?:veut|veux|voulons|voulez|veulent|voudrais|faut|faudra|"
                r"faudrait|prends|prend|donne|mets|met|mange|demande)\s+)plus(?=\s*(?:$|[.,;:!?…)»\"]))"), r"\1plusse",
     "OQLF 23066"),
    (_keep_case(r"(?<!\bplus\s)\b(en\s+)plus(?=\s+(?:de\b|du\b|des\b|d['’])(?!" + _MORE_THAN + "))"), r"\1plusse",
     "Wikt en plus de"),
    (_keep_case(r"\b((?:au|le)\s+)plus(?=\s+(?:de\b|du\b|des\b|d['’]))"), r"\1plusse", "Wikt plus; Wikt au plus"),
    # vis: a screw, or a form of vivre and voir.
    (_keep_case(_SUBJECT_AND_CLITICS + r"vis\b|\b(?P<article>(?:une|des|les|ces|cette|de)\s+)vis\b(?!-)"),
     lambda m: m.group("article") + "visse" if m.group("article") else m.group(), "Wikt vis"),
    # fier: the verb, or the adjective.
    (_keep_case(r"\b((?:se|me|te|y|s['’]y|m['’]y|t['’]y|nous|vous)\s+)fier\b"), r"\1fié", "Wikt se fier"),
    # jet: a spray or a throw is [ʒɛ], as espeak-ng reads it, and the plane is [dʒɛt].
    (_keep_case(r"\bjets?\b(?!\s+d(?:e\b|['’]|es\b|u\b))(?=\s+(?:privés?|suprasoniques?|commercia\w+|militaires?|"
                r"lags?)\b)"),
     "djète", "Wikt jet"),
    # The infinitive, with or without its pronoun: "je vais le scanner", "il faut le boxer", "de le reporter", "les
    # scanner".
    (_keep_case(r"(?:\b(?:" + _CAN + "|(?P<want>" + _WANT + "))" + _BETWEEN + "(?:" + _FEW_CLITICS
                + r")?|\b(?:de|à|me|te|se)\s+le\s+)"
                + _NOUN_OR_VERB), _infinitive,
     "Wikt scanner; Wikt boxer; Wikt corner; Wikt supporter; Wikt reporter; Wikt manager; Wikt driver; Wikt dealer"),
    (_keep_case(r"\b((?:les?\s+|la\s+|l['’]y\s+)(?<!le )scann)er\b"), r"\1é", "Wikt scanner"),
    (_keep_case(r"\b((?:un|le|du|au|ce|mon|ton|son)\s+(?:scann|corn|box))er\b"), r"\1èr",
     "Wikt scanner; Wikt corner; Wikt boxer"),
    # A supporter, a reporter: nouns in [ɛʁ]. "le supporter" is most often the verb with its pronoun.
    (_keep_case(r"\b((?:un|du|au|ce|mon|ton|son|chaque|jeune|grand|ancien|fidèle)\s+(?:support|report))er\b"), r"\1èr",
     "Wikt supporter; Wikt reporter"),
    (_keep_case(r"((?:^|[.!?;:]|\bque|\bet)\s*le\s+(?:support|report))er\b"), r"\1èr",
     "Wikt supporter; Wikt reporter"),
    (_keep_case(r"\b(le\s+report)er(?=\s+(?:a|est|et|était|avait|de|du)\b)"), r"\1èr", "Wikt reporter"),
)

_CONTEXT_RULES: _Rules = _NUMBER_RULES + _LIAISON_RULES + _EAST_RULES + _HOMOGRAPH_RULES

_TOKEN_TEXT = _WORD + r"(?:-" + _WORD + ")*"
# A hyphen and an apostrophe can come together: "rock-'n-roll".
_TOKEN = re.compile(_WORD + r"(?:(?:-['’]|[-'’])" + _WORD + r")*")
_PART = re.compile(_WORD)


def _read_table(name: str) -> List[List[str]]:
    """The rows of a table. It writes "oe", and a text can also write "œ": "foetus" and "fœtus" are one word."""
    text = resources.files(__package__).joinpath(name).read_text(encoding="utf-8")
    rows = [line.split("\t") for line in text.splitlines() if line and not line.startswith("#")]
    return rows + [[cell.replace("oe", "œ") for cell in row] for row in rows if "oe" in row[0]]


@functools.lru_cache(maxsize=None)
def _words() -> Dict[str, str]:
    """The respelling of each word that espeak-ng always misreads."""
    return {word: spelling for word, spelling in _read_table("fr_words.tsv")}


@functools.lru_cache(maxsize=None)
def _phrases() -> "re.Pattern[str]":
    """The entries of :func:`_words` with a space in them, longest first."""
    phrases = sorted((w for w in _words() if " " in w), key=len, reverse=True)
    patterns = (re.escape(p).replace(r"\ ", r"\s+").replace("'", "['\u2019]") for p in phrases)
    return re.compile(r"\b(?:" + "|".join(patterns) + r")\b", re.IGNORECASE)


@functools.lru_cache(maxsize=None)
def _verbs() -> Dict[str, str]:
    """The present forms in -s after "tu", with a spelling that espeak-ng does not link and that keeps their vowel."""
    return {word: spelling for word, spelling in _read_table("fr_verbs.tsv")}


@functools.lru_cache(maxsize=None)
def _aspirated() -> FrozenSet[str]:
    """The words that start with an aspirated h."""
    return frozenset(row[0] for row in _read_table("fr_aspirated.tsv"))


def _is_aspirated(word: str) -> bool:
    """Whether *word* starts with an aspirated h."""
    return word.lower() in _aspirated()


# Liaison interdite after a verb in -s of the second person, in the present of the indicative and of the subjunctive
# (OQLF 23552): "tu vas à Montréal", "tu aimes aller", "tu as un chien". The table has these forms only, so "tu
# marchais" and "tu veux" stay as espeak-ng reads them. "Tu es" links (Martinon 373; Delattre 32): "tu es ici" is [ty
# ɛz isi]. The pronouns before the verb keep their own liaison.
_YOU_VERB = _keep_case(r"\b(tu\s+(?:" + _CLITICS + r")?)(?!es\b)(" + _WORD + r"s)(?=\s+" + _VOWEL + ")")


def _unlink_you(match: "re.Match[str]") -> str:
    """The verb after "tu" in a spelling that makes no liaison."""
    word = match.group(2).lower()
    return match.group(1) + ("a" if word == "as" else _verbs().get(word, match.group(2)))


@functools.lru_cache(maxsize=None)
def _silent() -> Dict[str, Tuple[str, str]]:
    """The kind and the silent-final spelling of each word that espeak-ng links by mistake."""
    return {word: (kind, spelling) for word, kind, spelling in _read_table("fr_silent.tsv")}


_LINKED_NOUN = _keep_case("(" + _SINGULAR + r")(" + _TOKEN_TEXT + r")(?=\s+" + _VOWEL + ")")
_LINKED_ADJECTIVE = _keep_case("(" + _SINGULAR + r")(" + _TOKEN_TEXT + ")" + _VERB_OR_LINK_WORD)
# An adjective links only to its noun, which comes after it: "un heureux événement", "un très heureux événement". After
# its noun or a verb it does not: "un homme heureux arrive", "il est heureux ici".
_BEFORE_ADJECTIVE = (r"(?:un|une|le|la|les|l|d|du|des|de|au|aux|ce|cet|ces|mon|ton|son|mes|tes|ses|notre|votre|leur|"
                     r"nos|vos|leurs|quel|quels|chaque|aucun|quelques|plusieurs|certains|deux|trois|quatre|cinq|six|"
                     r"sept|huit|neuf|dix|et|ou|en|à|par|sans|avec|comme|très|trop|si|plus|moins|aussi|assez|bien|"
                     r"fort|peu|tout|tellement|vraiment|petits?|grands?|gros|beaux?|bons?|jeunes?|vieux|nouveaux?|"
                     r"autres?|premiers?|derniers?|seuls?|vrais?|faux|même|mêmes|pauvres?|ancien|anciens|tel|tels|"
                     r"nouvel|bel|vieil|nombreux|nombreuses|divers|diverses|différents|différentes|multiples|rares|"
                     r"principaux|principales)")
# The noun before the adjective has its determiner: "un homme heureux arrive". In "on lui chante joyeux anniversaire"
# it has none, and the adjective comes before its noun.
_DETERMINER = (r"(?:un|une|le|la|les|du|des|au|aux|ce|cet|cette|ces|mon|ma|ton|ta|son|sa|mes|tes|ses|notre|votre|leur|"
               r"nos|vos|leurs|quel|quelle|quels|quelles|chaque|aucun|aucune|quelques|plusieurs|certains|certaines|"
               r"deux|trois|quatre|cinq|six|sept|huit|neuf|dix)")
_LINKED_POSTPOSED = _keep_case(r"(?<![-'’\w])((?:" + _DETERMINER + r"\s+(?:[dl]['’])?|[dl]['’])(?!" + _BEFORE_ADJECTIVE
                               + r"\s)[^\W\d_][-\w]*\s+)((?!premier|dernier)" + _TOKEN_TEXT + r")(?=\s+" + _VOWEL
                               + ")")
# With a capital, the word is a person and not an adjective: "le Français invite".
_LINKED_PEOPLE = re.compile(r"(\b(?:[Ll]e|[Uu]n|[Cc]e|[Ll]es|[Dd]es|[Cc]es|[Aa]u|[Aa]ux|[Dd]u|[Dd]eux|[Tt]rois)\s+)"
                            r"([A-ZÉ][a-zà-öø-ÿœ-]+[ao]is)(?=\s+"
                            + _VOWEL + ")")
_LINKED_BEFORE_VERB = _keep_case(r"()(?<![-'’\w])(" + _TOKEN_TEXT
                                 + r")(?=\s+(?:et|ou|est|était|a|avait|aura|sera|ont|étaient|avaient|"
                                 r"sont|à|au|aux|en|aussi|avec|ici|hier|aujourd|encore|alors|une?|il|elle|ils|elles|"
                                 r"on|y|où|après|avant|arriv(?:e|es|ent|a|ait|aient|era|eront|erait|èrent)|"
                                 r"attend(?:|s|ent|it|ait|aient|ra|ront|rait|irent)|aim(?:e|ait|a)|ador(?:e|ait)|"
                                 r"habit(?:e|ait|a)|écout(?:e|ait|a)|expliqu(?:e|ent|a|ait|aient|era|èrent)|ajout(?:e|"
                                 r"ait|a)|appel(?:le|lent|a|ait|aient|lera|èrent))\b(?!-))")
_LINKED_PLURAL = _keep_case(r"()(?<![-'’\w])(?!(?:arts|ponts)\s+et\b)(" + _TOKEN_TEXT + ")" + _AFTER_PLURAL)
_LINKED_AFTER_PLURAL = _keep_case(r"\b((?:les|des|ces|mes|tes|ses|nos|vos|leurs|quelques|plusieurs|aux|deux|trois)\s+)"
                                  r"("
                                  + _TOKEN_TEXT + ")" + _AFTER_PLURAL)
# A verb of will, duty or movement links to its infinitive in careful reading, in the plural as in the singular:
# "ils pouvaient atteindre" as "il pouvait atteindre" (Delattre 32; Martinon 364).
_BEFORE_INFINITIVE = (r"(?:(?:pouv|voul|dev|all|sav|os|sembl)aient|(?:pour|voud|dev|sau)raient)\s+(?:y\s+)?"
                      r"(?=" + _VOWEL + r")(?!(?:hier|encore|entre|autre|outre|arrière)\b)(?:[^\W\d_]{2,}(?:er|ir|re|"
                                        r"oir))\b")
_LINKED_VERB = _keep_case(r"()(?<![-'’\w])(?!" + _BEFORE_INFINITIVE + ")(" + _WORD + r"ent)(?=\s+" + _VOWEL + ")")
# A plural noun and the plural verb after it: "les portes ouvrent". The adjectives in -ent do link: "des amis
# excellents". So do "les trains arrivent-ils" and "les enfants étudie-t-ils", as a rule above spells it.
_LINKED_SUBJECT = _keep_case(r"()(?<![-'’\w])(" + _TOKEN_TEXT + r")(?=\s+(?!" + _VERB_OR_ADJECTIVE + r"\b)(?=" + _VOWEL
                             + ")(?P<verb>" + _WORD
                             + r"(?:(?:ent|ront)\b(?!-(?!(?:ils?|elles?)\b))|e(?=-t-(?:ils?|elles?)\b))))")

# A name that is also a common word, after a title or a first name: "Monsieur Petit est là", "Zoé Leblanc".
_NAME_BEFORE = (r"(?<![-'’\w])(?:[Mm]onsieur|[Mm]adame|[Mm]ademoiselle|[Dd]octeur|[Mm]aître|[Pp]rofesseur|MM?\.|Mmes?|"
                r"Mlles?|Dre?|Pr|(?!(?:Les?|La|Une?|De|Des|Du|Ces?|Cette|Cet|Mon|Ton|Son|Mes|Tes|Ses|Nos|Vos|Notre|"
                r"Votre|Leurs?|Quels?|Quelles?|Très|Plus|Trop|Si|Bien|Assez|Moins|Aux?|En|Dans|Sans|Pour|Par|Avec|"
                r"Sous|Sur|Chez|Deux|Trois|Quatre|Cinq|Six|Sept|Huit|Neuf|Dix|Onze|Douze|Treize|Quatorze|Quinze|Seize|"
                r"Vingt|Trente|Quarante|Cinquante|Soixante|Cent|Mille|Certaine?s?|Divers|Différents|Comme|Entre|"
                r"Contre|Vers|Après|Avant|Depuis|Pendant|Selon|Malgré|Même|Encore|Toujours|Jamais|Que|Qui|Quand|Dont|"
                r"Voici|Voilà|Sont|Est|Était|Ni|Hors|Dès|Lors|Beaucoup|Peu|Combien|Tant|Tellement|Vraiment|Aussi|Ici|"
                r"Puis|Alors|Aucune?|Chaque|Quelques?|Plusieurs|Mais|Et|Ou|Car|Donc|Tout|Tous|Toutes?|Autres?|"
                r"Premiers?|Faux|Vrais?|Beaux?|Gros|Petits?|Grands?|Vieux|Nouveaux?|Jeux|Champs|États|Nations)\s)"
                r"[A-ZÀÂÉÈÊËÎÏÔÖÛÙÜÇŒ][a-zà-öø-ÿœ]+(?:-[A-ZÉ][a-zà-öø-ÿœ]+)?)\s+")
_TITLED_NAME = re.compile("(" + _NAME_BEFORE + ")(" + r"[A-ZÀÂÉÈÊËÎÏÔÖÛÙÜÇŒ][a-zà-öø-ÿœ]+" + r")(?=\s+" + _VOWEL
                          + ")(?!\\s+[A-ZÉ])")

# A plural that the table lacks, as "choses", whose singular is the same without its s. No pronoun: "elles arrivent".
_PLURAL_IN_ES = _keep_case(r"(?!(?:\w*[cqtu]?elles|toutes|certaines|quelques|mes|tes|ses|les|des|ces)$)[^\W\d_]{3,}es")


def _has_name_entry(word: str) -> bool:
    """Whether the word table has an entry for *word* as a name, with its capital: "Lopes", and "LOPES"."""
    return word != word.lower() and (word in _words() or (word.isupper() and word.capitalize() in _words()))


def _without_mute_s(plural: str) -> str:
    """A *plural* in -es without its s. One that the word table spells without its s stays for the table: "ladies"."""
    spelling = _words().get(plural.lower(), plural)
    return spelling[:-1] if spelling.endswith("es") else plural


def _unlinked_subject(noun: str) -> str:
    """A plural *noun* before its verb, in a spelling with no liaison. A name of the word table stays as it is."""
    if _has_name_entry(noun):
        return noun
    kind, spelling = _silent().get(noun.lower(), ("", ""))
    if kind:
        return spelling if kind in "NPJ" else noun
    return _without_mute_s(noun) if _PLURAL_IN_ES.fullmatch(noun) and noun.islower() else noun


def _without_final(kinds: str) -> Callable[["re.Match[str]"], str]:
    """The replacement that spells a word of one of the *kinds* of ``fr_silent.tsv`` without its silent final.

    A name of the word table stays as it is, because its entry has its own final: "Lopes" is no plural.
    """
    def spell(match: "re.Match[str]") -> str:
        kind, spelling = _silent().get(match.group(2).lower(), ("", ""))
        if not kind or kind not in kinds or _has_name_entry(match.group(2)):
            return match.group()
        return match.group(1) + spelling
    return spell


def _unlink_subject(match: "re.Match[str]") -> str:
    """The plural noun of :data:`_LINKED_SUBJECT`, where a plural verb comes next."""
    verb = match.group("verb").lower()
    # Before "-t-ils" it can be nothing but a verb: "les clients afflue-t-ils".
    if _silent().get(verb, ("",))[0] != "V" and not verb.endswith(("ront", "e")):
        return match.group()
    return _unlinked_subject(match.group(2))


def _unlink_plural(match: "re.Match[str]") -> str:
    """The plural noun of :data:`_LINKED_PLURAL`. A word with a capital can be a name: "Los Angeles"."""
    noun = match.group(2)
    if noun.islower() and noun not in _silent() and _PLURAL_IN_ES.fullmatch(noun) and not _has_name_entry(noun):
        return _without_mute_s(noun)
    return _without_final("NP")(match)


def _unlink_name(match: "re.Match[str]") -> str:
    """The family name of :data:`_TITLED_NAME`. A family name is no plural: "De Petits enfants" has none."""
    name = match.group(2).lower()
    return match.group() if name.endswith("s") and name[:-1] in _silent() else _without_final("NAPJ")(match)


# The words that link by mistake: the pattern, its replacement and its sources. They run in this order.
_LINKED: _Rules = (
    (_LINKED_SUBJECT, _unlink_subject, "OQLF 23550; Delattre 31"),
    (_LINKED_NOUN, _without_final("N"), "OQLF 23552; Delattre 33"),
    (_LINKED_ADJECTIVE, _without_final("NA"), "OQLF 23552; Delattre 33"),
    (_LINKED_POSTPOSED, _without_final("J"), "Delattre 33"),
    (_LINKED_BEFORE_VERB, _without_final("J"), "Delattre 27; Delattre 33"),
    (_LINKED_PEOPLE, _without_final("J"), "OQLF 23552"),
    (_LINKED_AFTER_PLURAL, _without_final("NAPJ"), "OQLF 23550; Delattre 33"),
    (_LINKED_PLURAL, _unlink_plural, "OQLF 23550; Delattre 33"),
    (_LINKED_VERB, _without_final("V"), "Delattre 32; Martinon 364"),
    (_TITLED_NAME, _unlink_name, "Delattre 31; Martinon 373"),
)


def _unlink(text: str) -> str:
    """*text* with the nouns and the verbs that make no liaison spelled without their silent final."""
    for pattern, replacement, _ in _LINKED:
        text = pattern.sub(replacement, text)
    return text


def _lookup(word: str, capitals: bool = False) -> str:
    """The respelling of one word, or ``""``.

    An entry with a capital fits only that spelling, and an entry in lower case fits any case. A word of
    three capitals or fewer is an abbreviation, so it fits only an entry in capitals, unless the whole text
    is in *capitals*.
    """
    table = _words()
    if word in table:
        return table[word]
    if word.isupper() and len(word) <= 3 and not capitals:
        return ""
    if word.isupper():
        # "NEW YORK" is the entry "New York", and "JEAN" is the name
        titled = " ".join(part.capitalize() for part in word.split(" "))
        if titled in table:
            return table[titled]
        if titled in _NAMES:
            return ""
    if word in _NAMES:
        return ""
    return table.get(word.lower(), "")


# Names that are written as a word of the table and read as espeak-ng reads them.
_NAMES = frozenset({"Ben", "Jean"})


# "saint" links to the name after it: Saint-Étienne, Saint-Ouen, Saint-Hyacinthe (Martinon 368; Wikt Saint-Étienne).
# The capital after it tells a name from the adjective: "le saint empire" stays. In "SAINT ET SAUF" it tells nothing,
# so capitals need the hyphen.
_SAINT = re.compile(r"\b(?=[Ss]aint|SAINT-)((?i:saint))([- ])((?:[AEIOUÀÂÉÈÊÎÔŒ]|Y(?i:ves|rieix)|"
                    r"H(?i:ilaire|onor|ubert|ippolyt|erblain|yacinth|enri|élier))[^\W\d_]*)")


def _respell_token(token: str, capitals: bool) -> str:
    """One word, with its elided clitics and its hyphens, read from the table."""
    token = token.replace("\u2019", "'")
    whole = _lookup(token, capitals)
    if whole:
        return whole
    head, mark, tail = token.rpartition("'")
    found = _lookup(tail, capitals)
    if found:
        return head + mark + found
    return head + mark + _PART.sub(lambda m: _lookup(m.group(), capitals) or m.group(), tail)


def _respell_phrase(phrase: str, capitals: bool) -> str:
    """The spelling that espeak reads right for a *phrase* of the table, with any spaces and either apostrophe."""
    return _lookup(re.sub(r"\s+", " ", phrase).replace("\u2019", "'"), capitals) or phrase


def respell_french(text: str) -> str:
    """*text* spelled so that espeak-ng reads each word and each liaison as French does.

    >>> respell_french("Allez-y, j'ai mal au dos.")
    "Allez-zy, j'ai mal au dau."
    >>> respell_french("Ont-ils cent ans ?")
    'Ont-il cente ans ?'
    >>> respell_french("Il est vingt et une heures trente.")
    'Il est vingt-et-une heures trente.'
    """
    # The rules write lower case, so the text tells before them whether it is all in capitals.
    capitals = text.isupper() and len(text.split()) > 1
    text = respell_noises(text)
    for pattern, replacement, _ in _CONTEXT_RULES:
        text = pattern.sub(replacement, text)
    text = _SAINT.sub(lambda m: m.group(1) + m.group(2) + "t"
                      + (_lookup(m.group(3)) or m.group(3)).lower().lstrip("h"), text)
    text = _YOU_VERB.sub(_unlink_you, text)
    text = _unlink(text)
    text = _phrases().sub(lambda m: _respell_phrase(m.group(), capitals), text)
    return _TOKEN.sub(lambda m: _respell_token(m.group(), capitals), text)


# A mute e is said where it keeps three consonants apart: "prenez votre temps" is [pʁəne vɔtʁə tɑ̃] (OQLF 24496,
# « Prononciation du e muet »). espeak-ng drops it at the end of every word. The words that end in a stop or a
# fricative and a liquid, or in [st], [sk], [kt] or [pt], need it before a consonant, and a glide is none: "notre
# oiseau" is [nɔtʁwazo]. Before an aspirated h the e is said too: "notre héros" is [nɔtʁə eʁo], and "notre ami" is
# [nɔtʁami].
_SAID_END = re.compile(r"([pbtdkɡfv][ʁl]|s[tk]|[kp]t)([əz])?([,;:.!?…»)\"]*)$")
_CONSONANTS = "pbtdkɡfvszʃʒmnɲlʁ"
_VOWEL_SOUND = re.compile("[aeiouyøœɛɔɑə]")
# French joins the last consonant of a word to the vowel of the next one: "habite au" is [a.bi.to], "puis elle" is
# [pɥi.zɛl] (OQLF 23541 for a liaison; Delattre 26 for a consonant that is always said). espeak-ng writes it at the end
# of its word, where voices trained on its phonemes often swallow a [t] or an [n] and say a weak [z].
_LINKED_SOUND = re.compile(r"(?<=[^\s\d,;:.!?…ˈˌ])(-?)([" + _CONSONANTS + r"]) (?=[ˈˌ]?[aeiouyøœɛɔɑ])")
# "Prends-en un autre" has no link, and voices trained on espeak-ng say an [n] between the two nasal vowels, unless the
# second one is stressed.
_ORDER_EN_UN = re.compile(r"[-'’][ae]n un\b", re.IGNORECASE)
_NASALS_APART = re.compile(r"ɑ̃ (?=œ̃)")
_WRITTEN_WORD = re.compile(r"(?:\b([^\W\d_]|qu)['’])?\b([^\W\d_]+)(?![-'’\w])", re.IGNORECASE)
_WRITTEN_LIQUID = re.compile(r"([bcdfgkpqtvhu])([rl])(?:e|es|ent)$")
# The words written with one of these ends, with the mute e ("reste", "acte", "texte") or with none ("test",
# "contact").
_WRITTEN_STOP = re.compile(r"((s|x)(?:t|k|c|qu)|[ck]t|pt)(e|es|ent|s)?$")
_FIRST_SOUNDS = {"c": "ksʃt", "ç": "s", "g": "ɡʒ", "q": "k", "k": "k", "j": "ʒd", "r": "ʁ", "s": "sʃz", "t": "t",
                 "d": "d",
                 "b": "b", "p": "pf", "f": "f", "v": "v", "l": "l", "m": "m", "n": "n", "w": "wv", "x": "ksɡz",
                 "z": "z",
                 "a": "aɑoɔɛe", "à": "a", "e": "eɛəɑœøy", "é": "e", "è": "ɛ", "ê": "ɛ", "i": "iɛj", "o": "oɔuwɑ",
                 "u": "yœ"}
_STOP_SOUNDS = {"b": "bp", "c": "k", "d": "d", "f": "f", "g": "ɡ", "k": "k", "p": "p", "q": "k", "t": "t", "v": "v",
                "h": "tfk", "u": "k"}
# The sounds that a vowel letter can give, alone or with the letters after it: "eau", "eu", "en", "oi", "ui".
_VOWEL_SOUNDS = {"a": "aɑoɔɛe", "à": "a", "â": "aɑ", "e": "eɛəɑœøoyi", "é": "eɛ", "è": "ɛe", "ê": "ɛe", "ë": "ɛe",
                 "i": "iɛjy",
                 "î": "i", "ï": "i", "o": "oɔuwɑaœø", "ô": "oɔ", "œ": "œøe", "u": "yœiuɔ", "û": "yu", "y": "iɛ",
                 "ı": "iɛjy"}  # Turkish
# The words that start with the sound of a vowel, and those sounds. "Hier", "oiseau", "yeux" and "ouest" start
# with a glide.
_WRITTEN_START = re.compile(r"(?<![^\s\"«“(—–-])h*(?!i[aeéèêo]|y[aeèo]|oi|oy|ou[aeéè][^\W\d_]|oui(?!ll))"
                            r"([aàâeéèêëiîïoôœuûy]+)([^\W\d_]?)[^\W\d_]*", re.IGNORECASE)
_VOWEL_START = re.compile(r"(?<!\S)[ˈˌ]?([aeiouyøœɛɔɑ])(\u0303)?ː?([^\W\d_aeiouyøœɛɔɑəˈˌ]?)")
_NEXT_SOUNDS = {"c": "ksʃ", "ç": "s", "g": "ɡʒ", "q": "k", "j": "ʒ", "r": "ʁ", "s": "szʃ", "t": "ts", "p": "pf",
                "x": "ksɡz", "z": "zs", "l": "lj", "n": "nɲ\u0303", "w": "wv", "h": "", "b": "bp", "d": "d", "f": "f",
                "k": "k", "m": "m\u0303", "v": "v"}
_MUTE_BEFORE = re.compile(r"[^\W\d_]*[bcdfghjklmnpqrstuvxzç](?:e|es)\s+$", re.IGNORECASE)
_WORD_IN_H = re.compile(r"\s+(h[^\W\d_]*)", re.IGNORECASE)
_LAST_WRITTEN_VOWEL = re.compile(r"(?:(?<=[qg])u(?=[aàâeéèêiîoô]))?([aàâeéèêëiîïoôœuûy]+)[^aàâeéèêëiîïoôœuûy]*$")
_ANY_VOWEL = re.compile("[aeiouyœæıàáâäãåèéêëìíîïòóôöõøùúûüýÿ]")
_LONGEST_WORD = 40
_BAND = 40
"""How far a word of the text can be from the place that its sounds have among the others."""


@functools.lru_cache(maxsize=None)
def _final_e_of_espeak() -> FrozenSet[str]:
    """The respellings that end in an e which the word itself has not: "este" for "Est", "tauste" for "toast"."""
    return frozenset({"este"}
                     | {part for word, spelling in _words().items() if spelling.endswith("e") and word[-1:] not in "es"
                                 for part in re.split(r"[-'’ ]", spelling.lower())[-1:]} - {"flasque"})


@functools.lru_cache(maxsize=None)
def _aspirated_as_respelled() -> FrozenSet[str]:
    """The words with an aspirated h as :func:`respell_french` leaves them: "héro" for "héros"."""
    words = {word for word in _aspirated() if word[:1] == "h"} | {"huitième", "huitièmes"}  # "et" is in the table too
    respelled = {_words()[word].lower() for word in words if word in _words()}
    shorter = {word[:-1] for word in words if word[-1:] in "sxtd"}
    # Before a vowel a verb loses its ending: "hachè" for "hachaient" in "ils hachaient et".
    before_a_vowel = re.findall(r"\bune (h\S*) et\b",
                                respell_french(". ".join(f"une {word} et" for word in sorted(words))))
    return frozenset(words | shorter | {word for word in respelled if word[:1] == "h"}
                     | {word.lower() for word in before_a_vowel})


class _WrittenEnd(NamedTuple):
    """A word of the text that ends in two consonants, with or without a mute e."""

    first: str
    """The sounds that its first letter can give."""
    vowels: str
    """The sounds that its last vowels before the end can give. Empty when it has none."""
    ends: FrozenSet[str]
    """The two sounds that its end can give."""
    mute: bool
    """Whether it is written with a mute e."""
    before_h: bool
    """Whether an aspirated h comes next."""
    ends_line: bool
    """Whether it is the last word of a line of verse."""


def _written_ends(text: str, verse: bool) -> List[_WrittenEnd]:
    """The words of *text*, which can be *verse*, that end in two consonants, in their order."""
    found = []
    for match in _WRITTEN_WORD.finditer(text):
        word = match.group(2).lower()
        liquid, stop = _WRITTEN_LIQUID.search(word), _WRITTEN_STOP.search(word)
        if liquid:
            start, mute = liquid.start(), True
            ends = frozenset(sound
                             + ("ʁ" if liquid.group(2) == "r" else "l") for sound in _STOP_SOUNDS[liquid.group(1)])
        elif stop:
            end = stop.group(1)
            start = stop.start()
            ends = frozenset({("s" if stop.group(2) else "p" if end == "pt" else "k")
                              + ("k" if end.endswith(("k", "c", "qu")) else "t")})
            mute = stop.group(3) in ("e", "es", "ent") and word[:stop.end(1)] + "e" not in _final_e_of_espeak()
        else:
            continue
        if word == "est" or not _ANY_VOWEL.search(word[:start]):
            # "est" ends in a vowel sound, and "bre" and "pste", the noises, have none: they pair with no sounds.
            continue
        vowels = _LAST_WRITTEN_VOWEL.search(word[:start])
        after = _WORD_IN_H.match(text, match.end())
        letter = (match.group(1) or word)[0].lower()
        found.append(_WrittenEnd(_FIRST_SOUNDS.get(letter, "aeiouyøœɛɔɑəwj"),
                                 "".join(_VOWEL_SOUNDS[letter] for letter in vowels.group(1)) if vowels else "", ends,
                                 mute, after is not None and after.group(1).lower() in _aspirated_as_respelled(),
                                 verse and _ENDS_LINE.match(text, match.end()) is not None))
    return found


class _HeardEnd(NamedTuple):
    """The sounds of a word that ends in two consonants."""

    first: str
    vowel: str
    end: str

    def fits(self, word: _WrittenEnd) -> bool:
        """Whether *word* can have these sounds."""
        return self.end in word.ends and self.first in word.first and (not word.vowels or self.vowel in word.vowels)


class _WrittenStart(NamedTuple):
    """A word of the text that starts with a vowel or with an h."""

    vowels: str
    """The sounds that its first vowels can give."""
    after: str
    """The sounds that the consonant after them can give. Empty when it has none."""
    aspirated: bool
    """Whether its h is aspirated."""
    after_mute: bool
    """Whether the word before it is written with a mute e."""


class _HeardStart(NamedTuple):
    """The first sounds of a word that starts with a vowel."""

    vowel: str
    after: str
    """The consonant after the vowel, or the tilde of a nasal vowel. Empty before a vowel and at the end."""

    def fits(self, word: _WrittenStart) -> bool:
        """Whether *word* can have these sounds. A consonant can be silent."""
        return self.vowel in word.vowels and (not self.after or not word.after or self.after in word.after
                                              or self.after in "wjɥ")


def _paired(heard: List[Any], written: List[Any]) -> List[Any]:
    """The word of the text of each of *heard*, or None: the pairs in order that are the most."""
    many, words = len(heard), len(written)
    lows = [max(0, index * words // max(many, 1) - _BAND) for index in range(many)] + [max(0, words - _BAND)]
    # best[i][j - lows[i]]: how many pairs heard[i:] and written[j:] can make.
    best: List[List[int]] = [[] for _ in heard] + [[0] * (min(words, lows[-1] + 2 * _BAND) - lows[-1] + 1)]

    def pairs(index: int, at: int) -> int:
        row, place = best[index], max(at - lows[index], 0)
        return row[place] if place < len(row) else 0

    for index in range(many - 1, -1, -1):
        low, high = lows[index], min(words, lows[index] + 2 * _BAND)
        row = best[index] = [0] * (high - low + 1)
        for at in range(high, low - 1, -1):
            most = max(pairs(index + 1, at), row[at + 1 - low] if at < high else 0)
            if at < words and heard[index].fits(written[at]):
                most = max(most, 1 + pairs(index + 1, at + 1))
            row[at - low] = most
    found: List[Optional[_WrittenEnd]] = []
    at = 0
    for index, sound in enumerate(heard):
        at = max(at, lows[index])
        while at < words and not (sound.fits(written[at]) and pairs(index, at) == 1 + pairs(index + 1, at + 1)) \
                and pairs(index, at) == pairs(index, at + 1) and pairs(index, at) > pairs(index + 1, at):
            at += 1
        paired = at < words and sound.fits(written[at]) and pairs(index, at) == 1 + pairs(index + 1, at + 1)
        found.append(written[at] if paired else None)
        at += paired
    return found


def _said_between_consonants(text: str, phonemes: str, verse: bool = False) -> str:
    """*phonemes* with the mute e that parts three consonants, or two and an aspirated h.

    Each word that ends in two consonants is looked for in the text, also where nothing is added: the e of "teste" in
    "il teste enfin ce test facile" is not the one of "test".

    >>> _said_between_consonants("notre ami et notre héros", "notʁ amˈi e notʁ eʁˈo")
    'notʁ amˈi e notʁə eʁˈo'
    """
    sounds = list(re.finditer(r"\S+", phonemes))
    ends = []
    for index, sound in enumerate(sounds):
        end = _SAID_END.search(sound.group())
        vowels = _VOWEL_SOUND.findall(sound.group()[:end.start()]) if end else []
        if vowels:
            ends.append((index, end, _HeardEnd(sound.group().lstrip("ˈˌ")[:1], vowels[-1], end.group(1))))
    pieces, done = [], 0
    for (index, end, heard), word in zip(ends, _paired([heard for _, _, heard in ends], _written_ends(text, verse))):
        stop = sounds[index].end()
        if end.group(2) or end.group(3) or index + 1 == len(sounds) or phonemes[stop:sounds[index + 1].start()] != " ":
            continue
        if word is None and heard.end[-1] in "tk" or word is not None and (not word.mute or word.ends_line):
            continue
        after = sounds[index + 1].group().lstrip("ˈˌ")[:1]
        if after in _CONSONANTS or (word is not None and word.before_h):
            pieces += [phonemes[done:stop], "ə"]
            done = stop
    return "".join(pieces) + phonemes[done:]


def _aspirated_places(text: str, phonemes: str) -> Dict[int, bool]:
    """Where a word with an aspirated h starts in *phonemes*, and whether the word before it is written with a mute e.

    >>> _aspirated_places("une amie et une haie", "yn amˈi e yn ˈɛ")
    {13: True}
    """
    written = []
    for match in _WRITTEN_START.finditer(text):
        # "İ" is two characters in lower case: an i, and a dot that has no sound.
        word, vowels, after = match.group().lower(), match.group(1).lower(), match.group(2).lower()
        aspirated = word[0] == "h" and word in _aspirated_as_respelled() or word.startswith("onz")
        mute = aspirated and _MUTE_BEFORE.search(text, max(0, match.start() - _LONGEST_WORD), match.start())
        written.append(_WrittenStart("".join(_VOWEL_SOUNDS.get(letter, "") for letter in vowels),
                                     _NEXT_SOUNDS.get(after, after), aspirated, bool(mute)))
    if not any(word.aspirated for word in written):
        return {}
    sounds = list(_VOWEL_START.finditer(phonemes))
    pairs = _paired([_HeardStart(sound.group(1), sound.group(2) or sound.group(3)) for sound in sounds], written)
    return {sound.start(): word.after_mute
            for sound, word in zip(sounds, pairs) if word is not None and word.aspirated}


def _linked(text: str, phonemes: str) -> str:
    """*phonemes* with each last [t], [z] or [n] at the start of the next word, when that one starts with a vowel.

    An aspirated h takes no consonant, and the mute e before it is said (OQLF 22203): "une amie"
    is [y nami], and "une grande haie" is [yn ɡʁɑ̃də ɛ]. The hyphen is the one that espeak-ng writes after a word
    without stress, as in [lə-]: with it, voices say this e shorter and cleaner.
    """
    aspirated = _aspirated_places(text, phonemes)

    def link(match: "re.Match[str]") -> str:
        """The consonant at its place between the two words."""
        mute = aspirated.get(match.end())
        if mute is None:
            return f"{match.group(1)} {match.group(2)}" if match.group(2) in "tzn" else match.group()
        return match.group().rstrip() + ("ə- " if mute else " ")

    return _LINKED_SOUND.sub(link, phonemes)


def correct_french(text: str, phonemes: str, verse: bool = False) -> str:
    """*phonemes*, which espeak-ng gave for *text*, with the mute e that parts three consonants.

    >>> correct_french("L'arbre vert, l'autre, juste ciel", "lˈaʁbʁ vˈɛʁ, lˈotʁ, ʒˈyst sjˈɛl")
    'lˈaʁbʁə vˈɛʁ, lˈotʁ, ʒˈystə sjˈɛl'
    >>> correct_french("un test facile, il reste deux jours", "œ̃ tˈɛst fasˈil, il ʁˈɛst dˈø ʒˈuʁ")
    'œ̃ tˈɛst fasˈil, il ʁˈɛstə dˈø ʒˈuʁ'

    When *verse* is true, *text* is a poem with a line break after each line. There the mute e at the end
    of a word is said before a consonant, but not at the end of a line.

    >>> correct_french("La bise fut venue\\nEt la terre dormait", "la bˈiz fy vənˈy e la tˈɛʁ dɔʁmˈɛ", verse=True)
    'la bˈizə fy vənˈy e la tˈɛʁə dɔʁmˈɛ'

    A last [t], [z] or [n] is the start of the next word when that one starts with a vowel, as in speech.

    >>> correct_french("Il habite au nord. Puis elle part.", "il abˈit o nˈɔʁ. pyˈiz ɛl pˈaʁ.")
    'il abˈi to nˈɔʁ. pyˈi zɛl pˈaʁ.'

    >>> correct_french("Une amie dans une haie.", "yn amˈi dɑ̃z yn ˈɛ.")
    'y namˈi dɑ̃ zynə- ˈɛ.'

    An order that ends in "en" makes no link with "un", which is stressed.

    >>> correct_french("Prends-en un autre.", "pʁˈɑ̃zˈɑ̃ œ̃n ˈotʁ.")
    'pʁˈɑ̃zˈɑ̃ ˈœ̃ nˈotʁ.'
    """
    phonemes = hold_noises(text, phonemes)
    if verse:
        phonemes = _said_in_verse(text, phonemes)
    if _ORDER_EN_UN.search(text):
        phonemes = _NASALS_APART.sub("ɑ̃ ˈ", phonemes)
    return _linked(text, _said_between_consonants(text, phonemes, verse))


# In a line of verse each mute e before a consonant is a syllable: "Sombres jours ! l'empereur revenait lentement" has
# twelve (Martinon 184). Only the e at the end of a word is given back, so "lentement" keeps the two syllables of
# espeak-ng. The last word of a line keeps its mute e mute.
_VERSE_CLAUSE = re.compile(r"[,;:.!?…—–]+(?=\W|$)")
_VERSE_TOKEN = re.compile(r"\S+")
_ENDS_LINE = re.compile(r"[^\w\n]*(?:\n|$)")
_WRITTEN_E = re.compile(r"([^\W\d_])(?:e|es|ent)$", re.IGNORECASE)
# The sounds that a letter before the final e can give. A word whose sound has another one was not found at its place.
_LAST_SOUNDS = {"r": "ʁ", "l": "lj", "n": "nɲ", "m": "m", "s": "sz", "z": "z", "t": "ts", "d": "d", "p": "p", "b": "b",
                "v": "v", "f": "f", "g": "ʒ", "c": "s", "u": "kɡ", "x": "ks", "h": "ʃfk", "ç": "s", "k": "k", "j": "ʒ"}
_CONSONANT_START = re.compile(r"[ˈˌ]?[pbtdkɡfvszʃʒmnɲlʁ]")


def _verse_clauses(text: str) -> List[List[Tuple[str, bool]]]:
    """The words of each clause of the verse *text*, and whether each is the last one of its line."""
    clauses, start = [], 0
    for end, following in [end.span() for end in _VERSE_CLAUSE.finditer(text)] + [(len(text), len(text))]:
        words = [(word.group(), _ENDS_LINE.match(text, word.end()) is not None)
                 for word in _VERSE_TOKEN.finditer(text, start, end) if re.search(r"\w", word.group())]
        if words:
            clauses.append(words)
        start = following
    return clauses


def _said_in_verse(text: str, phonemes: str) -> str:
    """*phonemes* of the verse *text* with its mute e's, in each clause whose words and sounds are as many."""
    parts = re.split(r"([,;:.!?…]+\s*)", phonemes)
    spoken = [index for index in range(0, len(parts), 2) if parts[index].strip()]
    written = _verse_clauses(text)
    sizes, counts = [len(parts[i].split()) for i in spoken], [len(words) for words in written]
    if not sizes or len(counts) < len(sizes):
        return phonemes
    # The phonemes can be of one sentence of the text: the place where most clauses have the same number of words.
    at = max(range(len(counts) - len(sizes) + 1), key=lambda i: sum(a == b for a, b in zip(sizes, counts[i:])))
    for index, words in zip(spoken, written[at:]):
        sounds = re.split(r"(\s+)", parts[index])
        places = [place for place, sound in enumerate(sounds) if sound.strip()]
        if len(places) != len(words):
            continue
        for (word, ends_line), place, following in zip(words, places, places[1:]):
            mute = None if ends_line else _WRITTEN_E.search(word)
            if (mute and sounds[place][-1] in _LAST_SOUNDS.get(mute.group(1).lower(), "")
                    and _CONSONANT_START.match(sounds[following])):
                sounds[place] += "ə"
        parts[index] = "".join(sounds)
    return "".join(parts)
