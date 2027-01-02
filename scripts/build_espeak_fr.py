"""Build the ``fr_*.tsv`` tables, the French readings that espeak-ng gets wrong.

espeak-ng reads some French words with its English voice ("dos", "rythme",
"menthe") and some with a wrong French rule ("huitième", "testament"). This
script compares espeak-ng with Lexique 3.83 (New, Pallier, Ferrand and Matos;
CC BY-SA 4.0, http://www.lexique.org) word by word. For each word that differs
it searches a French spelling that espeak-ng reads as Lexique does, and it
writes the pair only when espeak-ng itself confirms the reading.

    curl -LO https://www.lexique.org/databases/Lexique383/Lexique383.tsv
    python scripts/build_espeak_fr.py Lexique383.tsv

The script checks that the file is the one of :data:`LEXIQUE_SHA256`. It needs the espeak-ng program, and the tables are
of the version :data:`ESPEAK_NG`: another one can read a word in another way, so the script stops. Not written:

- words that differ in a way that a French speaker makes without a choice, and
  that espeak-ng makes in every such word: the voicing of b in "absolu" or of
  s in "tourisme", an open or closed e and o, a silent schwa;
- the rows of ``sources/espeak_fr_reject.txt``, in ``fr_words.tsv``. They keep the reading of espeak-ng, and
  ``fr_silent.tsv`` still has them, because a liaison is wrong with any reading: "les lords et les ladies";
- words below :data:`MIN_FREQUENCY`, except words read with the English
  voice and verbs in -ent read with a nasal vowel.

Lexique has a wrong reading for some plurals: "étrilles" [etʁil], "cookies" [kukiz]. The plural -s is mute, so a plural
takes the reading of its singular (:func:`plurals_as_singulars`).

Lexique also has wrong readings of its own: "miellat" [mjelat]. So each reading is checked against a second source, the
French Wiktionnaire or WikiPron, in ``sources/espeak_fr_second.tsv`` (:func:`misread`).

``sources/espeak_fr_extra.tsv`` adds words that Lexique lacks, in its phoneme code, each with its source.
"""
import argparse
import collections
import csv
import difflib
import hashlib
import itertools
import re
import subprocess
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "scriptconv_copyleft" / "espeak_corrections"
SOURCES = ROOT / "sources"
LEXIQUE_SHA256 = "637ba37a767a66679c48371d673ece50cbf541b49a4e40e598963d4f3fbce52b"
"""The sha256 of ``Lexique383.tsv`` from https://www.lexique.org/databases/Lexique383/Lexique383.tsv."""
ESPEAK_NG = "1.52.0"
"""The eSpeak NG version that the tables are built with."""
MIN_FREQUENCY = 0.0
"""Occurrences per million words, films plus books."""

SOUNDED_FINAL = frozenset({"fils", "est", "tout"})
"""Words with a final that sounds in one reading, or that are most often another word."""
SILENT_BY_HAND = {"pays": "pèhi", "arrière-pays": "arrière-pèhi", "mois": "moua", "premier": "premié", "dernier": "dernié",
                  "avant-dernier": "avant-dernié"}
"""Spellings that no rule of :func:`silent_finals` finds."""
PLURALS_WITH_THEIR_OWN_SOUND = frozenset({"boeufs", "oeufs", "laos", "mes", "news", "peps", "tapas"})
"""Words in -s that do not sound as the word without it: bœuf [bœf], bœufs [bø]. "tapas" and "news" keep their s, and
"Laos" is a country."""

NOT_ADJECTIVES = frozenset({"fait", "trait", "tout-fait", "amont"})
"""Words that Lexique also has as an adjective, and that are most often another word."""

# The Lexique phoneme code in the IPA that espeak-ng writes, and in a broad form without vowel quality.
IPA = {"a": "a", "i": "i", "y": "y", "u": "u", "o": "o", "O": "ɔ", "e": "e", "E": "ɛ", "°": "ə", "2": "ø",
       "9": "œ", "3": "ə", "5": "ɛ̃", "1": "œ̃", "@": "ɑ̃", "§": "ɔ̃", "j": "j", "8": "y", "w": "w", "p": "p",
       "b": "b", "t": "t", "d": "d", "k": "k", "g": "ɡ", "f": "f", "v": "v", "s": "s", "z": "z", "S": "ʃ",
       "Z": "ʒ", "m": "m", "n": "n", "N": "ɲ", "l": "l", "R": "ʁ", "x": "ʁ", "G": "ŋ"}
VOWELS = "aiyuoOeE°2931@5§"
_IPA_VOWEL = "aiyuoɔeɛəøœɑ"


def espeak(texts: List[str], lang: str = "fr") -> List[str]:
    """The IPA that espeak-ng gives for each text, read alone."""
    out: List[str] = []
    for start in range(0, len(texts), 2000):
        batch = texts[start:start + 2000]
        printed = subprocess.run(["espeak-ng", "-q", "--ipa", "-v", lang, "--stdin"],
                                 input="\n\n".join(t + "." for t in batch) + "\n",
                                 capture_output=True, text=True, check=True).stdout
        lines = [line.strip() for line in printed.split("\n") if line.strip()]
        if len(lines) != len(batch):
            lines = [subprocess.run(["espeak-ng", "-q", "--ipa", "-v", lang, t], capture_output=True, text=True,
                                    check=True).stdout.strip().replace("\n", " ") for t in batch]
        out += lines
    return out


def plain(ipa: str) -> str:
    """*ipa* without stress, length, spaces and language tags, with one symbol per sound."""
    ipa = re.sub(r"\((en|fr)\)|[ˈˌː\- ]", "", ipa)
    ipa = ipa.replace("ɥ", "y").replace("nj", "ɲ").replace("ɲj", "ɲ").replace("ij", "j")
    return re.sub(r"(.)\1", r"\1", ipa)


def target(code: str) -> str:
    """The plain IPA of a reading in the Lexique phoneme code."""
    return plain("".join(IPA.get(c, c) for c in code))


def broad(ipa: str) -> str:
    """Plain *ipa* without the differences that make no error: vowel quality, schwa, brun and brin."""
    for old, new in (("ɛ̃", "5"), ("œ̃", "5"), ("ɔ̃", "§"), ("ɑ̃", "@"), ("ɔ", "o"), ("ɛ", "e"), ("ø", "œ"),
                     ("ə", ""), ("œ", "œ"), ("ɲ", "ni"), ("j", "i"), ("w", "u"), ("ɑ", "a")):
        ipa = ipa.replace(old, new)
    return re.sub(r"(.)\1", r"\1", ipa)


def assimilated(ipa: str) -> str:
    """Broad *ipa* with the voicing that a neighbour consonant sets written one way."""
    ipa = re.sub(r"p(?=[stʃ])", "b", broad(ipa).replace("œ", ""))
    return re.sub(r"z(?=[bdɡvmʒl])", "s", ipa)


def one_nasal(ipa: str) -> str:
    """*ipa* with [n] for [ŋ] before [k] or [ɡ]. Before them the two symbols write one sound."""
    return re.sub("ŋ(?=[kɡ])", "n", ipa)


def same(one: str, other: str) -> bool:
    """Whether two readings in plain IPA differ only in what makes no error."""
    return assimilated(one_nasal(one)) == assimilated(one_nasal(other))


def _spellings(code: str, i: int) -> List[str]:
    """The French spellings of the sound at *i* of *code*, the most regular first."""
    c, before, after = code[i], code[i - 1:i], code[i + 1:i + 2]
    last = not after
    before_vowel, after_vowel = after != "" and after in VOWELS + "j8w", before != "" and before in VOWELS
    front = after != "" and after in "iyeE59j°2"
    labial = after != "" and after in "pbm"
    e = "e" if last else ""
    if c in "nmtdpbfv":
        doubled = [c + c] if c in "nmt" and not (after_vowel and before in "5@§1") else []
        return [s + e for s in [c] + doubled] + ([c + "es", c + "he"] if last and c != "f" else ["ffe"] if last else [])
    table = {
        "a": ["a", "â"],
        "i": ["ï", "i"] if after_vowel else ["i", "y", "ie", "ï"] if last else ["i", "y", "ï"],
        "y": ["u", "û"], "u": ["ou"], "O": ["o"], "8": ["u"], "S": ["ch" + e], "N": ["gn" + e],
        "G": ["nn", "n", "nng", "ng"] if after in ("k", "g") else ["nng", "ng"],
        "o": ["o", "au", "eau", "ot"] if last else ["o", "au", "ô", "eau"],
        "e": ["é", "er"] if last else ["é"],
        "E": ["aie", "ê", "et", "ai"] if last else ["è", "ê", "ai"],
        "°": ["e", "eu", "", "é"], "3": ["e", "eu", "", "é"], "2": ["eu", "œu", "e"], "9": ["eu", "œu", "e"],
        "5": ["im", "ain"] if labial else ["in", "ain", "ein", "ym"], "1": ["un", "in"],
        "@": ["am", "em"] if labial else ["an", "ant", "ent"] if last else ["an", "en"],
        "§": ["om"] if labial else ["on"],
        "j": ["ille", "il", "ye", "y", "ï", "lle", "hille", "llye"] if last else ["ill", "y"] if before == "i" else ["y", "i", "ill", "ï"],
        "w": ["OI", "ou", "w"] if after == "a" else ["ou", "w"],
        "k": ["que"] if last else ["qu", "k"] if front else ["c", "k", "qu"],
        "g": ["gue"] if last else ["gu", "g"] if front else ["g"],
        "s": ["sse", "ce", "s"] if last else (["ss", "c"] if front else ["ss", "ç"]) if after_vowel and before_vowel
        else ["s"],
        "z": ["ze", "se"] if last else ["z", "s"], "Z": ["ge"] if last else ["j", "g"],
        "R": ["r", "re", "rre"] if last else ["r", "rr"], "l": ["le", "lle"] if last else ["l", "ll"]}
    return table.get(c) or table["R"]


def candidates(code: str, limit: int = 400) -> List[str]:
    """Spellings of *code* to try, the most regular first."""
    sounds = [_spellings(code, i) for i in range(len(code))]
    picks = itertools.islice(itertools.product(*(range(len(s)) for s in sounds)), 200_000)
    found: Dict[str, None] = {}
    for pick in sorted(picks, key=sum)[:limit]:
        text, skip = "", False
        for i, k in enumerate(pick):
            if skip:
                skip = False
            elif sounds[i][k] == "OI":  # "oi" writes [wa], two sounds
                text, skip = text + "oi", True
            else:
                text += sounds[i][k]
        found[text] = None
    return list(found)


def respellings(readings: Dict[str, str], given: Dict[str, str], rounds: int = 80) -> Dict[str, str]:
    """A spelling for each word of *readings* that espeak-ng reads as its Lexique code, where one exists.

    *given* holds the spellings to try first.
    """
    options = {word: ([given[word]] if word in given else []) + candidates(code) for word, code in readings.items()}
    exact = {word: one_nasal(target(code)) for word, code in readings.items()}
    best: Dict[str, Tuple[int, str]] = {}
    for n in range(rounds):
        todo = [w for w in readings if best.get(w, (9, ""))[0] and n < len(options[w])]
        for word, ipa in zip(todo, espeak([options[w][n] for w in todo])):
            # plain() writes a double sound once, and "iy" before a vowel is [jj].
            if "(en)" in ipa or re.search("j[ˈˌ]?j", ipa):
                continue
            read = one_nasal(plain(ipa))
            miss = 0 if read == exact[word] else 1 if broad(read) == broad(exact[word]) else 9
            if miss < best.get(word, (9, ""))[0]:
                best[word] = (miss, options[word][n])
    return {word: spelling for word, (_, spelling) in best.items()}


def lexique(path: Path) -> Dict[str, dict]:
    """Per word of Lexique: its frequency, its readings by frequency and its word classes."""
    words: Dict[str, dict] = collections.defaultdict(
        lambda: {"freq": 0.0, "codes": collections.Counter(), "classes": set(), "rows": [], "lemmas": set(),
                 "persons": set()})
    with path.open(encoding="utf-8") as rows:
        for row in csv.DictReader(rows, delimiter="\t", quoting=csv.QUOTE_NONE):
            entry, freq = words[row["ortho"]], float(row["freqfilms2"]) + float(row["freqlivres"])
            entry["freq"] += freq
            entry["codes"][row["phon"]] += freq + 1e-6
            entry["classes"].add(row["cgram"])
            entry["rows"].append((row["cgram"], row["nombre"]))
            entry["lemmas"].add(row["lemme"])
            entry["persons"].update(tense for tense in row["infover"].split(";") if tense)
    for word, entry in words.items():
        # Lexique has [sj] in some words of its [tj] families: "châtié" beside "châtier", and "ratières".
        family = [code for lemma in entry["lemmas"] if lemma in words for code in words[lemma]["codes"]]
        if "ti" in word and ("tièr" in word or (family and all("tj" in code for code in family))):
            entry["codes"] = collections.Counter({code.replace("sj", "tj"): n for code, n in entry["codes"].items()})
    return words


def singulars(words: Dict[str, dict]) -> Dict[str, str]:
    """The singular of each noun or adjective of *words* that is a plural in -s with a mute s: "hobbies" has "hobby".

    "chips" and "thermos" are no plurals of "chip" and "thermo": Lexique gives them a lemma of their own.
    """
    found = {}
    for word, entry in words.items():
        if word.endswith("s") and word not in PLURALS_WITH_THEIR_OWN_SOUND \
                and any(number == "p" and c in ("NOM", "ADJ") for c, number in entry["rows"]):
            for single in (word[:-1], re.sub("ies$", "y", word)):
                if single != word and single in words and entry["lemmas"] & words[single]["lemmas"]:
                    found.setdefault(word, single)
    return found


def plurals_as_singulars(words: Dict[str, dict], extra: Dict[str, str], reject: set) -> Dict[str, str]:
    """Give each plural that Lexique reads unlike its singular the reading of the singular, and return those plurals.

    *extra* holds the readings that replace those of Lexique, and *reject* the words whose reading of Lexique is not used,
    so their plural does not take it. A singular never changes. A noun in -ers does not take the reading of a verb in
    -er: "posters", "poster". A plural that is also a verb keeps its own reading too: "dominions".
    """
    changed = {}
    for plural, single in singulars(words).items():
        if single in reject and single not in extra:
            continue
        entry = words[plural]
        codes = [extra[single]] if single in extra else [code for code, _ in words[single]["codes"].most_common()]
        if plural.endswith("ers"):
            codes = [code for code in codes if not code.endswith("e")]
        if not codes or {assimilated(target(c)) for c in codes} & {assimilated(target(c)) for c in entry["codes"]}:
            continue
        kept = entry["codes"] if entry["classes"] - {"NOM", "ADJ"} else {}
        entry["codes"] = collections.Counter({**kept, codes[0]: entry["freq"] + 1})
        changed[plural] = single
    return changed


def spelled_as_singulars(plurals: Dict[str, str], codes: Dict[str, str], spelled: Dict[str, str]) -> Dict[str, str]:
    """The spelling of the singular for each of *plurals* that espeak-ng reads right with it.

    *plurals* holds the singular of each plural, *codes* the readings and *spelled* the respellings found.
    """
    words = [w for w in plurals if w in codes]
    texts = [spelled.get(plurals[w], plurals[w]) for w in words]
    return {word: text for word, text, ipa in zip(words, texts, espeak(texts))
            if "(en)" not in ipa and assimilated(plain(ipa)) == assimilated(target(codes[word]))}


def no_link(word: str, spelling: str) -> str:
    """*spelling*, with an h where *word* takes no elision and no liaison: English loans in h and w, and "huit"."""
    aspirated = word[0] == "w" or word.startswith("huit") or (word[0] == "h" and not re.match(
        r"h(yp|él|om[éo]|al[ot]|ét|or[lo]|ist|um|ar(mon|pa)|ab|éb|er[bm])", word))
    return "h" + spelling if aspirated and spelling[0] not in "h" and spelling[0] in "aâeéèêiïoôuûyœ" else spelling


EXTRA_SOURCE = re.compile(r"(?:wikt|wp|wikipron|oqlf):\S.*")
"""The source of a row of ``sources/espeak_fr_extra.tsv``. Its header tells where to open each."""


def read_extra() -> Tuple[Dict[str, str], Dict[str, str]]:
    """The readings of ``sources/espeak_fr_extra.tsv``, and the spellings that it gives itself. A row names its source."""
    lines = (SOURCES / "espeak_fr_extra.tsv").read_text(encoding="utf-8").splitlines()
    rows = [line.split("\t") for line in lines if line and not line.startswith("#")]
    for row in rows:
        if len(row) < 3 or not EXTRA_SOURCE.fullmatch(row[2]):
            raise ValueError(f"sources/espeak_fr_extra.tsv: {row[0]!r} has no source")
    return {row[0]: row[1] for row in rows}, {row[0]: row[3] for row in rows if len(row) > 3}


def read_second() -> Dict[str, Tuple[List[str], str]]:
    """The readings of ``sources/espeak_fr_second.tsv``, in the Lexique phoneme code, and the source of each row."""
    lines = (SOURCES / "espeak_fr_second.tsv").read_text(encoding="utf-8").splitlines()
    return {row[0]: (row[1].split(), row[2]) for row in (line.split("\t") for line in lines if not line.startswith("#"))}


def read_reject() -> set:
    """The words of ``sources/espeak_fr_reject.txt``."""
    lines = (SOURCES / "espeak_fr_reject.txt").read_text(encoding="utf-8").splitlines()
    return {word for line in lines if not line.startswith("#") for word in line.split()}


def misread(words: Dict[str, dict], second: Dict[str, Tuple[List[str], str]], changed: Dict[str, str]) -> Dict[str, str]:
    """The words that espeak-ng reads unlike every Lexique reading, with the most frequent reading.

    *second* holds the readings of a second source. A reading of Lexique that it has too is taken. Where it agrees with
    espeak-ng and not with Lexique, the word is not misread: "fournil". Where it agrees with neither, a reading of the
    French Wiktionnaire replaces the one of Lexique, the nearest first: "thesaurus". WikiPron does not replace it alone: it
    takes the English Wiktionary, where a template can write the reading from the letters: "crooner" [kʁune]. The
    verbs in -ent are not checked, because the second source can have the adjective: "gondolent". The plurals of *changed*
    have the reading of their singular, and are checked against the second source of that singular: "pesos", "peso".
    """
    forms = [w for w in words if len(w) > 1 and not w.endswith("'") and not re.search(r" (?:d|l|qu)$", w)]
    found = {}
    for word, ipa in zip(forms, espeak(forms)):
        entry = words[word]
        english = "(en)" in ipa
        if not english and assimilated(plain(ipa)) in {assimilated(target(c)) for c in entry["codes"]}:
            continue
        silent_verb = word.endswith("ent") and entry["classes"] <= {"VER", "AUX"}
        if not (english or silent_verb or entry["freq"] >= MIN_FREQUENCY):
            continue
        code = entry["codes"].most_common(1)[0][0]
        others, source = ([], "") if silent_verb else second.get(changed.get(word, word), ([], ""))
        if not any(same(target(code), target(other)) for other in others):
            if not english and any(same(plain(ipa), target(other)) for other in others):
                continue
            if source.startswith("wikt:"):
                code = max(others, key=lambda other: difflib.SequenceMatcher(None, code, other).ratio())
        found[word] = code
    return found


def silent_finals(words: Dict[str, dict], spelled: Dict[str, str]) -> Dict[str, Tuple[str, str]]:
    """Nouns and adjectives whose silent final espeak-ng links, spelled without the final.

    French links no singular noun to the word after it (OQLF, « Contextes de liaisons interdites »,
    https://vitrinelinguistique.oqlf.gouv.qc.ca/index.php?id=23552; Delattre, Principes de phonétique française, 1951,
    page 33), and no adjective to "et", "ou" or a verb. A plural noun links to an adjective in careful
    speech, and not to "et" or "ou". The kinds are N, a singular noun; P, a plural; J, an adjective, which
    links only before its noun; A, any other word.
    *spelled* holds the
    respellings of the words that espeak-ng misreads.
    """
    out: Dict[str, Tuple[str, str]] = {}
    pool = [w for w, e in words.items() if e["freq"] >= 0.1 and w[-1:] in "sxztdpr" and len(w) > 2 and " " not in w
            and {c for c, _ in e["rows"]} & {"NOM", "ADJ"}]
    pool = [w for w in pool if w not in SOUNDED_FINAL]
    texts = [spelled.get(w, w) for w in pool]
    linked = espeak([f"{t} énorme" for t in texts])
    alone = espeak(texts)
    hits = []
    for word, together, single in zip(pool, linked, alone):
        a, b = plain(together), plain(single)
        if a.endswith("enɔʁm") and a[:-5] != b and a[:-6] == b and "(en)" not in together:
            hits.append((word, b))
    kinds: Dict[str, str] = {}
    trials: List[Tuple[str, str, str]] = []
    for word, reading in hits:
        rows = words[word]["rows"]
        plural = (all(n == "p" for c, n in rows if c in ("NOM", "ADJ"))
                  and all(c in ("NOM", "ADJ", "VER") for c, _ in rows))
        # A word that is also an adjective, an adverb or a determiner links before a noun: "un petit ami".
        classes = {c for c, _ in rows}
        kinds[word] = ("P" if plural else "N" if classes <= {"NOM", "VER", "ONO"} else
                       "J" if classes <= {"ADJ", "NOM", "VER", "ONO"} and ("ADJ", "p") not in rows and word not in NOT_ADJECTIVES
                       else "A")
        stem = spelled.get(word, word)[:-1]
        tries = [SILENT_BY_HAND[word]] if word in SILENT_BY_HAND else [
            stem, stem[:-1], stem + "e", stem.replace("ay", "èh"), stem.replace("oi", "oua"), stem[:-1] + "e",
            re.sub("er$", "é", stem), re.sub("ez$", "é", word), stem[:-1] + "t", stem + "h", stem + "d",
            re.sub("gent$", "geant", word), re.sub("ent$", "ant", word)]
        trials += [(word, reading, t) for t in dict.fromkeys(tries) if len(t) > 1 and t not in spelled]
    best: Dict[str, Tuple[bool, str]] = {}
    for (word, reading, spelling), single, together in zip(
            trials, espeak([t for _, _, t in trials]), espeak([f"beau {t} énorme" for _, _, t in trials])):
        if broad(plain(single)) == broad(reading) and broad(plain(together)) == broad("bo" + reading + "enɔʁm"):
            inexact = not (plain(single) == reading and "ˈ" in together.split()[1])
            if word not in best or (best[word][0] and not inexact):
                best[word] = (inexact, spelling)
    for word, (_, spelling) in best.items():
        out[word] = (kinds[word], spelling)
    return out


def read_names() -> List[str]:
    """The names of ``sources/espeak_fr_names.txt``."""
    lines = (SOURCES / "espeak_fr_names.txt").read_text(encoding="utf-8").splitlines()
    return [name for line in lines if not line.startswith("#") for name in line.split()]


def unlinked_names(names: List[str], spelled: Dict[str, str]) -> Dict[str, str]:
    """Each name that espeak-ng links to the word after it, spelled so that it keeps its reading and does not link.

    A name makes no liaison (Delattre, Principes de phonétique française, 1951, page 31): "François | arrive",
    "Dupont | est là". *spelled* holds the respellings of the words
    that espeak-ng misreads.
    """
    after = ("énorme", "arrive", "est là")
    ends = [plain(ipa) for ipa in espeak(list(after))]

    def free(spellings: List[str], readings: List[str]) -> List[bool]:
        together = [[plain(ipa) for ipa in espeak([f"{s} {word}" for s in spellings])] for word in after]
        return [all(plain(reading + end) == said[i] for end, said in zip(ends, together))
                for i, reading in enumerate(readings)]

    bases = [spelled.get(name, name) for name in names]
    readings = [plain(ipa) for ipa in espeak(bases)]
    trials: List[Tuple[str, str, str]] = []
    for name, base, reading, right in zip(names, bases, readings, free(bases, readings)):
        if right:
            continue
        stem = base[:-1]
        tries = [stem, stem[:-1], stem + "e", re.sub("oi$", "oua", stem), re.sub("e$", "é", stem), re.sub("ai$", "è", stem),
                 re.sub("[aeo]u$", "o", stem), re.sub("eau$", "o", stem), stem + "h", stem[:-1] + "e", stem[:-1] + "t",
                 re.sub("on$", "om", stem), re.sub("e$", "ai", stem), re.sub("ui$", "uy", stem), re.sub("i$", "y", stem)]
        trials += [(name, reading, t) for t in dict.fromkeys(tries) if len(t) > 1]
    spellings = [spelling for _, _, spelling in trials]
    out: Dict[str, str] = {}
    for (name, reading, spelling), ipa, right in zip(trials, espeak(spellings), free(spellings, [r for _, r, _ in trials])):
        if right and "(en)" not in ipa and plain(ipa) == reading:
            out.setdefault(name, spelling)
    return out


def read_h() -> Tuple[set, set]:
    """The lemmas of ``sources/espeak_fr_h.txt`` that start with an aspirated h, and those with a mute h."""
    aspirated, mute = (SOURCES / "espeak_fr_h.txt").read_text(encoding="utf-8").split("# aspirated\n")[1].split("# mute\n")
    return set(aspirated.split()), set(mute.split())


def linked_by_h(words: Dict[str, dict], spelled: Dict[str, str]) -> Tuple[Dict[str, str], List[str]]:
    """The words in h whose liaison espeak-ng gets wrong, respelled, and all the words with an aspirated h.

    "les hormones" links and "les hameaux" does not. A mute h goes away, and an aspirated h is written twice.
    """
    aspirated, mute = read_h()
    forms = {w: bool(e["lemmas"] & aspirated) for w, e in words.items()
             if w[0] == "h" and " " not in w and len(e["lemmas"] & (aspirated | mute)) == len(e["lemmas"])}
    forms.update({w: True for w in aspirated if w not in forms})
    forms.update({w: False for w in mute if w in words})  # "héroïne" is mute, and its lemma in Lexique is "héros"
    out: Dict[str, str] = {}
    names = list(forms)
    now = [spelled.get(w, w) for w in names]
    alone, linked = espeak(now), espeak([f"les {t}" for t in now])
    trials = []
    for word, text, single, together in zip(names, now, alone, linked):
        links = plain(together) == "lez" + plain(single)
        if links == forms[word]:
            trials.append((word, "h" + text if forms[word] else text.lstrip("h"), plain(single)))
    singles, groups = espeak([t for _, t, _ in trials]), espeak([f"les {t}" for _, t, _ in trials])
    for (word, text, reading), single, together in zip(trials, singles, groups):
        if plain(single) == reading and plain(together) == ("le" if forms[word] else "lez") + reading:
            out[word] = text
    return out, sorted(w for w, h in forms.items() if h and "-" not in w)


def last_vowel(ipa: str) -> str:
    """The last vowel of plain *ipa*, with its tilde."""
    return re.findall("[" + _IPA_VOWEL + "]\u0303?", ipa)[-1]


def second_persons(words: Dict[str, dict], spelled: Dict[str, str]) -> Dict[str, str]:
    """Verbs in -s after "tu" in the present, spelled without it: "tu aimes aller" has no liaison.

    The Banque de dépannage linguistique gives this liaison as interdite for the present of the indicative and of the
    subjunctive (https://vitrinelinguistique.oqlf.gouv.qc.ca/index.php?id=23552). A spelling must keep the vowel of
    Lexique at the end of the verb: [ɛ] and [e] are two vowels there.
    """
    pool = [w for w, e in words.items() if w[-1] == "s" and e["freq"] >= 0.05 and " " not in w and len(w) > 2
            and e["persons"] & {"ind:pre:2s", "sub:pre:2s"}]
    best: Dict[str, Tuple[int, str]] = {}

    def attempt(options: Dict[str, List[str]]) -> None:
        trials = [(word, words[word]["codes"].most_common(1)[0][0], t) for word, tries in options.items()
                  for t in dict.fromkeys(tries) if len(t) > 1]
        texts = [t for _, _, t in trials]
        for (word, code, spelling), group, other in zip(
                trials, espeak([f"tu {t} aller" for t in texts]), espeak([f"tu {t} un" for t in texts])):
            reading = target(code)
            if "(en)" in group + other or broad(plain(group)) != broad("ty" + reading + "ale") or \
                    broad(plain(other)) != broad("ty" + reading + "œ̃"):
                continue
            exact = plain("ty" + reading + "ale")
            if last_vowel(plain(group)[:-3]) != last_vowel(exact[:-3]):
                continue
            miss = int(plain(group) != exact)
            if word not in best or miss < best[word][0]:
                best[word] = (miss, spelling)

    bases = {word: spelled.get(word, word) for word in pool}
    attempt({word: [base[:-1], base[:-1] + "e", base[:-2]] for word, base in bases.items()})
    attempt({word: candidates(words[word]["codes"].most_common(1)[0][0], 24) for word in pool if word not in best})
    return {word: spelling for word, (_, spelling) in best.items()}


def silent_verbs(words: Dict[str, dict], spelled: Dict[str, str]) -> Dict[str, Tuple[str, str]]:
    """Plural verbs in -ent whose t espeak-ng links, spelled without it: "ouvrent à" is [uvʁ a].

    This liaison is facultative (Delattre, Principes de phonétique française, 1951, page 32). espeak-ng writes [uvʁt a], a
    group that careful speech has neither, as it says a schwa there, and it loses the vowel of "jouent à". The auxiliaries keep their liaison.
    The kind is V. A plural verb that espeak-ng reads right keeps its own spelling, because the rule for the noun before it
    needs to know the verb: "les herbes dansent". One that no spelling reads right keeps the one of ``fr_words.tsv``.
    """
    pool = [w for w, e in words.items() if w.endswith("ent") and len(w) > 4 and e["classes"] == {"VER"}
            and e["freq"] >= 0.05 and " " not in w]
    trials = []
    for word in pool:
        reading = target(words[word]["codes"].most_common(1)[0][0])
        base = spelled.get(word, word)
        if not base.endswith("ent"):
            stems = [base]  # "ondule" for "ondulent"
        elif base.endswith("aient"):
            stems = [base[:-5] + "ait", base[:-5] + "ais", base[:-5] + "è"]
        else:
            stems = [base[:-3] + "e"]
        # "partent à" is [paʁt t a], and plain() writes a double sound once, so there the word itself proves nothing.
        own = [] if reading.endswith("t") else [word]
        trials += [(word, reading, t) for t in own + [t for t in (*stems, base[:-3], base[:-3] + "es") if t not in spelled or t == base]]
    best: Dict[str, str] = {}
    singles, groups = espeak([t for _, _, t in trials]), espeak([f"Paul {t} énorme" for _, _, t in trials])
    for (word, reading, spelling), single, together in zip(trials, singles, groups):
        fits = (assimilated(plain(single)) == assimilated(reading) or spelling == word) and \
            assimilated(plain(together)) == assimilated("pɔl" + reading + "enɔʁm") and \
            (spelling == word or plain(single).endswith("j") == reading.endswith("j"))  # assimilated() has one symbol for [i] and [j]
        if fits and "(en)" not in single + together:
            best.setdefault(word, spelling)
    # "vient" and "sent" end in a nasal vowel: they are no plural.
    plural = {word for word, reading, _ in trials if not reading.endswith("̃")}
    best = {**{word: spelled.get(word, word) for word in plural}, **best}
    return {word: ("V", spelling) for word, spelling in best.items() if spelling != word or word in plural}


def write(path: Path, header: Iterable[str], rows: Iterable[Tuple[str, ...]]) -> None:
    """Write a TSV file with comment lines at its top."""
    lines = [f"# {line}" for line in header] + ["\t".join(row) for row in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    """Build both tables."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("lexique", type=Path, help="Lexique383.tsv")
    path = parser.parse_args().lexique
    if hashlib.sha256(path.read_bytes()).hexdigest() != LEXIQUE_SHA256:
        parser.error(f"{path} is not the Lexique383.tsv that the tables come from")
    version = subprocess.run(["espeak-ng", "--version"], capture_output=True, text=True, check=True).stdout
    if f" {ESPEAK_NG} " not in version:
        parser.error(f"the tables are of eSpeak NG {ESPEAK_NG}, and this is {version.strip()}")
    words = lexique(path)
    (extra, given), reject = read_extra(), read_reject()
    changed = plurals_as_singulars(words, extra, reject)
    codes = {w: c for w, c in misread(words, read_second(), changed).items() if w not in reject and w not in extra}
    codes.update(extra)
    plain_spelled = respellings(codes, given)
    unspelled = {word: single for word, single in singulars(words).items() if word not in plain_spelled}
    plain_spelled.update(spelled_as_singulars(
        {word: single for word, single in {**unspelled, **changed}.items() if word not in given}, codes, plain_spelled))
    spelled = {w: no_link(w.lower(), s) for w, s in plain_spelled.items()}
    for word, ipa in zip(spelled, espeak(list(spelled.values()))):
        if "(en)" in ipa:  # the h can bring the English voice back
            spelled[word] = plain_spelled[word]
    missing = sorted(set(codes) - set(spelled))
    credit = ("Built by scripts/build_espeak_fr.py. Do not edit.",
              "Readings from Lexique 3.83 (New, Pallier, Ferrand, Matos), CC BY-SA 4.0, http://www.lexique.org;",
              "changed: respelled for espeak-ng, with the rows of sources/espeak_fr_extra.tsv added, and checked against",
              "sources/espeak_fr_second.tsv: the French Wiktionnaire and WikiPron, CC BY-SA 4.0, https://fr.wiktionary.org.",
              f"Lexique383.tsv sha256 {LEXIQUE_SHA256}, eSpeak NG {ESPEAK_NG}.")
    names = read_names()
    unlinked = unlinked_names(names, spelled)
    by_h, aspirated = linked_by_h(words, spelled)
    spelled.update(by_h)
    write(DATA / "fr_words.tsv", credit, sorted({**spelled, **unlinked}.items()))
    write(DATA / "fr_aspirated.tsv", credit, ((word,) for word in aspirated))
    silent = {**silent_verbs(words, spelled), **silent_finals(words, spelled)}
    persons = second_persons(words, spelled)
    write(DATA / "fr_verbs.tsv", credit, sorted(persons.items()))
    write(DATA / "fr_silent.tsv", credit, sorted((w, k, s) for w, (k, s) in silent.items()))
    print(f"{len(spelled)} respellings, {len(silent)} silent finals, {len(missing)} without a spelling")
    print(f"{len(changed)} plurals with the reading of their singular")
    print(f"{len(by_h)} words in h, {len(aspirated)} aspirated, {len(persons)} verbs after tu")
    print(f"{len(unlinked)} names that do not link, of {len(names)}")
    print("no spelling:", ", ".join(w for w in missing if words.get(w, {"freq": 9})["freq"] >= 1))


if __name__ == "__main__":
    main()
