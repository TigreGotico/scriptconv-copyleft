"""French spelled the way espeak-ng reads it right.

espeak-ng reads some French words with its English voice ("dos", "rythme"),
some with a wrong rule ("huitième"), and it makes some liaisons that French
forbids and drops some that French demands. Each function here changes the
spelling and never the words, and espeak-ng gives the reading. So the phonemes
stay in the inventory that espeak-ng voices were trained on, and the espyak
port reads the same text.

- :data:`fr_words.tsv` holds the words that are always misread, and
  ``fr_silent.tsv`` the nouns and the plural verbs that espeak-ng links by mistake.
  ``scripts/build_espeak_fr.py`` builds both from Lexique 3.83 (CC BY-SA 4.0).
- The rules below read the words around: homographs and liaison. Each rule names
  its source, and :data:`_SOURCES` tells where to open it.

The target is everyday speech. A liaison that French demands is made, and one
that it forbids is not. Of the optional ones ("facultatives"), some are removed
where everyday speech does not make them: after a plural noun, after a plural
verb in -ent, after a counted unit. ``docs/backends.md`` has the list. Any other optional liaison is left
as espeak-ng reads it.
"""
import functools
import re
from importlib import resources
from typing import Callable, Dict, List, Tuple, Union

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
                 r"aussi)\b)")
_SINGULAR = (r"\b(?:un|le|du|au|ce|mon|ton|son|notre|votre|leur|chaque|aucun|quel|même|premier|dernier|"
             r"prochain|petit|grand|gros|autre|seul|bon|beau|nouveau|vieux|la|une|cette|ma|ta|sa)\s+")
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
_AFTER_NUMBER = (r"(?=\s+(?:et|à|au|aux|en|ici|aussi|avec|après|avant|environ|est|était|ont|avaient|arrivent|"
                 r"arriveront)\b(?!-))")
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
    (_keep_case(r"\b(six|dix)(?!\s+à\s+\1\b)" + _AFTER_NUMBER), lambda m: m.group(1)[:-1] + "ss", "OQLF 23137"),
    (_keep_case(r"\bvingts?(?=\s+(?:ici|aussi)\b)|(?<=quatre[- ])vingts" + _AFTER_NUMBER), "vint", "OQLF 23141"),
    (_keep_case(r"\bcents?" + _AFTER_NUMBER), "san", "Delattre 34"),
    # "neuf" sounds [nœv] before "heures" and "ans" only, and espeak-ng knows it from the plural spelling only.
    (_keep_case(r"\bdix-neuf\s+(heure|an)(?:s?(?=\s+" + _VOWEL + r")|\b)"), r"diz-nœuve \1", "OQLF 23136"),
    (_keep_case(r"(?<!quatre-)\bvingt-neuf\s+(heure|an)(?:s?(?=\s+" + _VOWEL + r")|\b)"), r"vinte-nœuve \1",
     "OQLF 23136"),
    (_keep_case(r"\bneuf\s+(heure|an)(?:s?(?=\s+" + _VOWEL + r")|\b)"), r"nœuve \1", "OQLF 23136"),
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
    # "bon" and the adjectives in a nasal vowel lose it when they link: "bon ami" sounds as "bonne amie"
    # After a verb "bon" links to nothing.
    # "Il est bon élève" has a noun after it, and so has the set phrase "c'est bon enfant".
    (_keep_case("(" + _IS + r")(bon|ancien)\s+" + _LINK_WORD + _NOT_AFTER_ADJECTIVE + _ADVERB), r"\1\2ne ",
     "OQLF 23545; Delattre 28"),
    (_keep_case(r"\b(c['’](?:est|était)\s+bon)\s+(?=enfant\b)"), r"\1ne ", "Wikt bon enfant"),
    (_keep_case(_AFTER_VERB + r"\b(bon)\s+" + _LINK_WORD + _NOT_AFTER_ADJECTIVE), r"\1ne ", "OQLF 23545; Delattre 28"),
    (_keep_case(r"\bbon(?=\s+" + _VOWEL + ")"), "bond", "Martinon 387"),
    (_keep_case(r"\b((?:un|le|mon|ton|son|ce|en|de|du|au|notre|votre|leur|quel|premier|bon)\s+)"
                r"(ancien|certain|plein|prochain|vilain|lointain|vain|humain)\s+" + _LINK_WORD + _NOT_AFTER_ADJECTIVE),
     lambda m: m.group(1) + m.group(2) + ("ne " if m.group(2).lower().endswith("ien") else "e "),
     "OQLF 23545; Martinon 387"),
    (_keep_case(r"\b(proch|cert|vil|loint)ain" + _VERB_OR_LINK_WORD), r"\1in", "Delattre 27; Martinon 387"),
    (_keep_case(r"\bplein" + _VERB_OR_LINK_WORD), "plin", "Delattre 27; Martinon 387"),
    (_keep_case(r"\b(moyen)([\s-]+)(âge|orient)\b"), r"\1ne\2\3", "Wikt moyen âge; OQLF 23545"),
    # "léger" opens and links before its noun: [leʒɛʁ].
    (_keep_case(r"\b((?:un|le|ce|mon|ton|son|en|de|du|au|très|plus|si)\s+)léger\s+" + _LINK_WORD), r"\1légèr ",
     "TLFi dernier; Martinon 359"),
    # A noun or a pronoun makes no liaison with the verb: "le premier est arrivé".
    (_keep_case(r"\b(premi|derni)er" + _VERB_OR_LINK_WORD), r"\1é", "Delattre 27; Martinon 365"),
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
    # "en fait" and "au fait" sound their t, and the verb "il en fait" does not.
    (_keep_case(r"(?<!\bil )(?<!elle )(?<!\bon )(?<!\bqui )(?<!\bça )(?<!cela )(?<!\btu )(?<!\bne )(?<!tout )"
                r"(?<![nmts]['’])\b(en)\s+fait(?=\s*(?:$|[,;:.!?…])|\s+(?:je|tu|il|elle|on|nous|vous|ils|elles|ce|"
                r"c['’]|j['’]|ça)(?:\b|(?<=['’])))"), r"\1 fète", "OQLF 22506"),
    (_keep_case(r"((?:^|[.!?…])\s*au)\s+fait\b(?=\s*[,;:.!?…]|\s+(?:tu|vous|je|il|elle|on|j['’]|c['’]|où|que|"
                r"qu['’]))"), r"\1 fète", "OQLF 22506"),
    (_keep_case(r"^(\s*|.*[.!?,;:]\s*)chut\b"), r"\1chute", "Wikt chut; Martinon 329"),
    # pressent: "il pressent" is pressentir, "ils pressent" and "ceux qui se pressent" are presser.
    (_keep_case(r"\b((?:il|elle|on|qui(?!\s+(?:ne\s+)?s(?:e\b|['’])))\s+(?:" + _CLITICS + r")?)pressent\b"),
     r"\1préssan", "Wikt pressent"),
    # A word in -ent after a pronoun, or in the singular after a plural noun, is a verb with a mute ending:
    # "elles nous content", "les clients affluent". espeak-ng sees the verb only next to ils and elles.
    (_keep_case(r"\b((?:ils|elles)\s+" + _CLITICS + ")" + _VERB_OR_ADJECTIVE + r"\b"), _drop_ent,
     "Wikt président; Wikt content"),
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
def _silent() -> Dict[str, Tuple[str, str]]:
    """The kind and the silent-final spelling of each word that espeak-ng links by mistake."""
    return {word: (kind, spelling) for word, kind, spelling in _read_table("fr_silent.tsv")}


_LINKED_NOUN = _keep_case("(" + _SINGULAR + r")(" + _TOKEN_TEXT + r")(?=\s+" + _VOWEL + ")")
_LINKED_ADJECTIVE = _keep_case("(" + _SINGULAR + r")(" + _TOKEN_TEXT + ")" + _VERB_OR_LINK_WORD)
_LINKED_PLURAL = _keep_case(r"()(?<![-'’\w])(?!(?:arts|ponts)\s+et\b)(" + _TOKEN_TEXT + ")" + _AFTER_PLURAL)
_LINKED_VERB = _keep_case(r"()(?<![-'’\w])(" + _WORD + r"ent)(?=\s+" + _VOWEL + ")")
# A plural noun and the plural verb after it: "les portes ouvrent". The adjectives in -ent do link: "des amis
# excellents". So do "les trains arrivent-ils".
_LINKED_SUBJECT = _keep_case(r"()(?<![-'’\w])(" + _TOKEN_TEXT + r")(?=\s+(?!" + _VERB_OR_ADJECTIVE + r"\b)(?=" + _VOWEL
                             + ")(?P<verb>" + _WORD + r"ent)\b(?!-(?!(?:ils?|elles?)\b)))")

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
_PLURAL_IN_ES = _keep_case(r"(?!(?:\w*[cqtu]?elles|toutes|certaines|quelques)$)[^\W\d_]{3,}es")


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
        return spelling if kind in "NP" else noun
    return _without_mute_s(noun) if _PLURAL_IN_ES.fullmatch(noun) else noun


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
    if _silent().get(match.group("verb").lower(), ("",))[0] != "V":
        return match.group()
    return _unlinked_subject(match.group(2))


def _unlink_name(match: "re.Match[str]") -> str:
    """The family name of :data:`_TITLED_NAME`. A family name is no plural: "De Petits enfants" has none."""
    name = match.group(2).lower()
    return match.group() if name.endswith("s") and name[:-1] in _silent() else _without_final("NAP")(match)


# The words that link by mistake: the pattern, its replacement and its sources. They run in this order.
_LINKED: _Rules = (
    (_LINKED_SUBJECT, _unlink_subject, "OQLF 23550; Delattre 31"),
    (_LINKED_NOUN, _without_final("N"), "OQLF 23552; Delattre 33"),
    (_LINKED_ADJECTIVE, _without_final("NA"), "OQLF 23552; Delattre 33"),
    (_LINKED_PLURAL, _without_final("NP"), "OQLF 23550; Delattre 33"),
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
    for pattern, replacement, _ in _CONTEXT_RULES:
        text = pattern.sub(replacement, text)
    text = _SAINT.sub(lambda m: m.group(1) + m.group(2) + "t"
                      + (_lookup(m.group(3)) or m.group(3)).lower().lstrip("h"), text)
    text = _unlink(text)
    text = _phrases().sub(lambda m: _respell_phrase(m.group(), capitals), text)
    return _TOKEN.sub(lambda m: _respell_token(m.group(), capitals), text)
