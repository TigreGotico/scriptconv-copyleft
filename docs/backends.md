# Backend reference

<!-- agent-hint
covers: every backend of this package with its Phonemizer value, class, module, scriptconv extra, languages, alphabets, parameters, licence and first-use downloads
source: scriptconv_copyleft/phonemizers/*.py, scriptconv_copyleft/readings.py, pyproject.toml, scriptconv/phonemizers/registry.py in scriptconv
generated: no
verify: python -m doctest docs/backends.md && python -c "import re,sys; from scriptconv.phonemizers.registry import PHONEMIZER_REGISTRY as R; rows={(v,(m,c,e)) for v,c,m,e in re.findall(r'^\| \`(\w+)\` \| \`(\w+)\` \| \`([\w.]+)\` \| \`([\w-]+)\` \|', open('docs/backends.md').read(), re.M)}; want={(p.value,t) for p,t in R.items() if t[0].startswith('scriptconv_copyleft.')}; sys.exit(rows!=want)"
see: docs/licences.md, docs/backends.md in scriptconv
-->

This page lists every backend that scriptconv-copyleft holds. For each one it
gives the extra to install, the languages, the alphabets, the parameters, the
copyleft item that puts it in this package, and what it downloads on first
use.

## The table

Install a backend with its scriptconv extra, for example
`uv pip install --prerelease=allow "scriptconv[th]"`. The scriptconv extra
installs this package with the extra of the same name, which holds the
dependencies of the backend.

| `Phonemizer` value | Class | Module | scriptconv extra | Languages |
| --- | --- | --- | --- | --- |
| `espeak` | `EspeakPhonemizer` | `scriptconv_copyleft.phonemizers.mul` | `espeak` | the 137 espeak-ng voices in `ESPEAK_LANGS` |
| `espeak_lt_accent` | `EspeakLithuanianAccentPhonemizer` | `scriptconv_copyleft.phonemizers.lt` | `espeak` | `lt` |
| `pawp` | `PawpPhonemizer` | `scriptconv_copyleft.phonemizers.pawp` | `espeak` | `ne`, `en` |
| `transphone` | `TransphonePhonemizer` | `scriptconv_copyleft.phonemizers.mul` | `transphone` | the 7,416 ISO 639-3 codes in `TRANSPHONE_LANGS` |
| `misaki` | `MisakiPhonemizer` | `scriptconv_copyleft.phonemizers.mul` | `misaki` | `en-US`, `en-GB`, `ja`, `zh`, `ko`, `vi` |
| `misaki_en` | `MisakiEnPhonemizer` | `scriptconv_copyleft.phonemizers.mul` | `misaki` | `en-US`, `en-GB` |
| `misaki_ja` | `MisakiJaPhonemizer` | `scriptconv_copyleft.phonemizers.mul` | `misaki` | `ja` |
| `misaki_zh` | `MisakiZhPhonemizer` | `scriptconv_copyleft.phonemizers.mul` | `misaki` | `zh` |
| `misaki_ko` | `MisakiKoPhonemizer` | `scriptconv_copyleft.phonemizers.mul` | `misaki` | `ko` |
| `misaki_vi` | `MisakiViPhonemizer` | `scriptconv_copyleft.phonemizers.mul` | `misaki` | `vi` |
| `cotovia` | `CotoviaPhonemizer` | `scriptconv_copyleft.phonemizers.gl` | `gl` | `gl` |
| `ahotts` | `AhoTTSPhonemizer` | `scriptconv_copyleft.phonemizers.eu` | `eu` | `eu`, `es` |
| `hebrew_ipa` | `HebrewIPAPhonemizer` | `scriptconv_copyleft.phonemizers.he` | `he` | `he` |
| `tltk` | `TLTKPhonemizer` | `scriptconv_copyleft.phonemizers.th` | `th` | `th` |
| `g2pfa` | `PersianPhonemizer` | `scriptconv_copyleft.phonemizers.fa` | `fa` | `fa` |
| `pykakasi` | `PyKakasiPhonemizer` | `scriptconv_copyleft.phonemizers.ja` | `ja-phonemizers` | `ja` |
| `openjtalk_prosody` | `OpenJTalkProsodyPhonemizer` | `scriptconv_copyleft.phonemizers.ja_prosody` | `ja-phonemizers` | `ja` |
| `g2pk` | `G2PKPhonemizer` | `scriptconv_copyleft.phonemizers.ko` | `ko` | `ko` |
| `kog2p` | `KoG2PPhonemizer` | `scriptconv_copyleft.phonemizers.ko` | `ko` | `ko` |

Each backend matches the requested language tag to its own list, so `pt-BR`
or `en-GB` find the nearest voice. The `misaki` and `ko` extras of this package
install their engines on Python 3.12 and older only: misaki declares
`Requires-Python <3.13`, and python-mecab-ko has no wheel for Python 3.13.

## The corrections for espeak

`EspeakPhonemizer` gives the phonemes of espeak-ng, because a voice learned
them. espeak-ng misreads some text, and the package
`scriptconv_copyleft.espeak_corrections` holds the corrections. The backend
never applies them. A caller puts them around the backend: `respell` before
it and `correct` after it. The text frontend of scriptconv does this when it is
asked to, from version 0.0.4a260 on:

```python
from scriptconv.frontend import FrontendConfig, TextFrontend, espeak_corrections
from scriptconv.phonemizers import Phonemizer

frontend = TextFrontend(FrontendConfig("fr-FR", Phonemizer.ESPEAK, corrections=espeak_corrections()))
```

`respell` spells the text so that espeak-ng reads it right, and
`correct` changes the phonemes after. Both take the name of the espeak-ng
voice, and they keep to the phonemes that espeak-ng writes for it, but for the
held consonants of [the noises](#noises-and-exclamations):

```python
>>> from scriptconv_copyleft.espeak_corrections import respell
>>> respell("Allez-y, j'ai mal au dos.", "fr")
"Allez-zy, j'ai mal au dau."
>>> respell("Il est neuf heures vingt à Montréal.", "fr")
'Il est nœuve heures vint à Montréal.'

```

### French

espeak-ng reads some French words with its English voice ("dos", "rythme",
"week-end"), some with a wrong rule ("huitième", "testament"), and it makes
liaisons that French forbids ("Ont-ils‿un chien") and drops some that French
demands ("cent‿ans"). It also makes some optional liaisons that everyday
speech does not make.

The target is everyday speech, and not a careful reading. So `respell` removes
these optional liaisons ("liaisons facultatives"):

| Optional liaison that is removed | Example | Source |
| --- | --- | --- |
| a plural noun and "et", "ou", a preposition or a form of "avoir" or "être" | "les garçons \| ont faim", "les langues \| en danger" | [OQLF 23550](https://vitrinelinguistique.oqlf.gouv.qc.ca/index.php?id=23550) |
| a plural noun and its verb | "les trains \| arrivent" | OQLF 23550 |
| a plural verb in -ent and the word after it, except "ont", "sont" and their like | "ils ouvrent \| à neuf heures" | Delattre, page 32 |
| a counted unit and the word after it | "deux heures \| et demie", "dix ans \| ou plus" | Martinon, page 380 |
| "toutes" and a preposition, "et" or "ou" | "toutes \| ensemble" | Delattre, page 32 |
| "eux" and the word after it, except in "chez eux" | "pour eux \| et nous" | Martinon, page 376 |

Delattre is [Principes de phonétique française](https://archive.org/details/archives_pdelattre)
(1951), and Martinon is
[Comment on prononce le français](https://archive.org/details/commentonprononc00martuoft)
(1913). Any other optional liaison stays as espeak-ng reads it. Each rule of
`fr.py` names its source.

Names of people, brands and places are in the table too: espeak-ng reads
"Anthony" and "Facebook" with its English voice, and "Lefebvre", "Damas" and
"iPhone" with a French rule that does not fit. A row with a capital fits only
the word with its capital, so "damas", the fabric, keeps its own reading.

The rules follow the grammar of the sentence. A determiner, a pronoun or an
adjective links to the next word ("les petits‿enfants", "ils‿ont"), and a noun
or a name in the singular does not ("un enfant | intelligent"). An aspirated h
stops the liaison ("les | héros"), and a mute h does not ("les‿héroïnes"). Six,
huit and dix lose their last sound before a consonant, and a number that ends
the group or names a date keeps it. A pronoun after an order does not link
("prends-en | un", "prends-les | avec toi"), and a verb says its t before its
pronoun ("vient‿il", "répond‿elle"). A verb in the present after "tu" does not
link ("tu vas | à Montréal"), and "tu es" does ("tu es‿ici").

`correct` gives back the mute e that French says between three consonants, or
before an aspirated h: "notre père" is [nɔtʁə pɛʁ], and "notre héros" is
[nɔtʁə eʁo] ([OQLF 24496](https://vitrinelinguistique.oqlf.gouv.qc.ca/index.php?id=24496)).
espeak-ng drops it at the end of every word. `correct` also puts a last [t], [z]
or [n] at the start of the next word when that one starts with a vowel, as in
speech: "habite au" is [abi to] and "puis elle" is [pɥi zɛl] ([OQLF
23541](https://vitrinelinguistique.oqlf.gouv.qc.ca/index.php?id=23541)). Voices
trained on the phonemes of espeak-ng often swallow the sound where espeak-ng
writes it. No consonant goes over an aspirated h: "une haie" is [ynə ɛ]:

```python
>>> from scriptconv_copyleft.espeak_corrections import correct
>>> correct("notre père", "notʁ pˈɛʁ", "fr")
'notʁə pˈɛʁ'
>>> correct("Puis elle part", "pyˈiz ɛl pˈaʁ", "fr")
'pyˈi zɛl pˈaʁ'

```

In a poem each mute e before a consonant is a syllable (Martinon, page 184). Give
`verse=True` and a line break after each line, and `correct` says the
ones at the end of a word, but not at the end of a line. The ones inside a word
("lentement") stay as espeak-ng reads them. It is off by default, because a text
does not tell that it is a poem:

```python
>>> correct("Quand la bise fut venue", "kɑ̃ la bˈiz fˈy vənˈy", "fr", verse=True)
'kɑ̃ la bˈizə fˈy vənˈy'

```

`fr_words.tsv` holds the words, and the rules of `fr.py` read the words around
a homograph or a liaison. `fr_silent.tsv` has the words with a silent final,
`fr_verbs.tsv` the verbs of the present after "tu", and `fr_aspirated.tsv` the
words with an aspirated h. To correct a word, add a row to
`sources/espeak_fr_extra.tsv`, or name a wrong row in
`sources/espeak_fr_reject.txt`, and run `scripts/build_espeak_fr.py` with
[`Lexique383.tsv`](https://www.lexique.org/databases/Lexique383/Lexique383.tsv)
and espeak-ng 1.52.0. The script checks both. A row of `espeak_fr_extra.tsv`
names the dictionary entry that gives its reading: a word without one does not
go in. The reading of Lexique is checked against a second source, the French
Wiktionnaire or WikiPron, in `sources/espeak_fr_second.tsv`. Where the two
differ, the script takes the Wiktionnaire, and writes nothing when espeak-ng
already reads the word as the second source does. The script writes a
pair only when espeak-ng gives the reading asked for. A plural
in -s takes the reading of its singular, because Lexique has some plurals wrong
("cookies" with a [z]). To correct both, add a row for the singular.

### English

espeak-ng picks the reading of a homograph from the word before it, so it
misreads "Close the door", "She read a book" and "Excuse me". `respell` gives
these another spelling. espeak-ng also has a wrong sound in words such as
"husband" and "coup", and a wrong stress in words such as "multiply" and
"trustee". No spelling moves a stress, so `correct` changes the phonemes of
the words in `en_words.tsv`. It knows `en-us` and `en-gb-x-rp`, the voice that
`en-GB` finds. The voices `en` and `en-gb` of espeak-ng get no word correction,
only the homographs: they write other phonemes (`[bˈaθ]` for "bath"), and the
table has none of theirs. Use `en-gb-x-rp` for British English. The tests check the
spellings of the homographs with `en-us`, `en-gb-x-rp` and `en-gb`.

```python
>>> from scriptconv_copyleft.espeak_corrections import correct, respell
>>> respell("Close the door. The shop is close to here.", "en-us")
'cloze the door. The shop is close to here.'
>>> correct("my husband", "maɪ hˈʌsbənd", "en-us")
'maɪ hˈʌzbənd'

```

To correct a word, add a row to `en_words.tsv`: the word, then the reading of
espeak-ng and the right one for each accent, and the dictionary entry that gives
each right one. The header of the file tells which dictionaries. An accent with no
entry in them stays as espeak-ng reads it. The tests check that espeak-ng
still gives the readings of the table.

### Noises and exclamations

espeak-ng spells a noise with no vowel letter by letter ("Zzz", "Hmph"), and
it reads others by the rules of common words ("hihi" as [ji], "la, la" as
[læ]). `respell` knows them in any length ("brr", "BRRRRR!"), with hyphens,
spaces or commas between them ("cot-cot-codet", "Cot, cot, codet !"). The
lists are in `fr_noises.py` and `en_noises.py`, with rows for English in
`en_words.tsv`. Each noise names the dictionary entry that gives its reading:
the French Wiktionnaire or the TLFi for French, and for English the English
Wiktionary, CMUdict or Webster's dictionary of 1913. A noise with no
transcription there stays as espeak-ng reads it ("tadam", "mouahaha", "bzzz").
French laughs have no [h]: the Wiktionnaire gives one for "ha", and espeak-ng
has none in its French.

Both languages leave a word that is drawn out as it is: "Nooon" and "sooo" are
words, not noises. The program that prepares the text has to write them as
"Non" and "so".

`correct` holds a consonant that is long in the dictionary, with the length
mark that espeak-ng writes after vowels. **espeak-ng never writes these
sequences**: `bʁː`, `ɡʁː`, `mː`, `zː` and `sː` in French, and `ʃː`, `mː`, `zː`
and `sː` in English. Each sign is one that espeak-ng uses, but a voice trained on
the phonemes of espeak-ng has never seen the mark after a consonant, and no test
here listens to a voice. Give `correct` the respelled text:

```python
>>> from scriptconv_copyleft.espeak_corrections import correct, respell
>>> respell("Zzz… Hihihi ! Pouet !", "fr")
'zze… Hi hi hi ! pouète !'
>>> correct("zze", "zz", "fr")
'zː'
>>> respell("Bow-wow! La, la, la!", "en-us")
'bough-wow! lah, lah, lah!'

```

## Downloads on first use

Three backends download files the first time they run. The others use data
that their wheels hold.

| Backend | Download | Size on disk | Destination |
| --- | --- | --- | --- |
| `transphone` | the phonepiece model `latest` and the transphone model `042801_base`, from GitHub releases of xinjli | 138 MB and 86 MB | `phonepiece/data/model` and `transphone/data/model` in site-packages |
| `misaki`, `misaki_en` with English, `misaki_vi` | the spaCy model `en_core_web_sm`, through `spacy.cli.download` | 15 MB | site-packages, as a package |
| `g2pk` | the NLTK `cmudict` corpus, when NLTK does not find it | 4.6 MB (the 0.9 MB zip and its 3.7 MB unpacked copy) | `~/nltk_data` |

## espeak

`EspeakPhonemizer` runs the espeak-ng program when it is on `PATH`, and
espyak, the Python port, when it is not. `prefer_espyak=True` runs espyak in
all cases. The output is IPA with stress marks.

```python
>>> from scriptconv.phonemizers import Phonemizer, get_phonemizer
>>> get_phonemizer(Phonemizer.ESPEAK, prefer_espyak=True).phonemize_string("Hello world", "en-GB")
'həlˈəʊ wˈɜːld'

```

`get_lang` maps `en-GB` to the `en-gb-x-rp` voice, `zh` to `cmn`, and
`zh-HK` and `zh-MO` to `yue`.

Licence: espyak is GPL-3.0-or-later, and the espeak-ng program is
GPL-3.0-or-later. Downloads: none.

## espeak_lt_accent

`EspeakLithuanianAccentPhonemizer` gives Lithuanian espeak-ng IPA with the
three pitch accents: `ˈ` for the acute, `ˌ` for the circumflex and `ˋ` for the
short accent. A stress dictionary of 189,262 words places the accent. A word
that is not in the dictionary keeps the stress of espeak-ng.

```python
>>> from scriptconv.phonemizers import Phonemizer, get_phonemizer
>>> get_phonemizer(Phonemizer.ESPEAK_LT_ACCENT).phonemize_string("Laba diena, Lietuva!", "lt")
'l̩ˈaba dʲieˋna, ɭietuˋva!'

```

The parameters `dictionary_path`, `letters_path` and `vocatives_path` replace
the stress dictionary, the letter names and the nouns of direct address. An
empty vocatives file turns off the vocative accent rule. `prefer_espyak`
works as for espeak.

The code and data come from Reginutė by Robertas Tarasevičius
(github.com/RobertasTa/reginute, commit 328d98d). Licence: the module and the
letter and vocative files are GPL-3.0-only. The stress dictionary is
CC-BY-4.0 AND GPL-3.0-only. Downloads: none; the data is in this package.

## pawp

`PawpPhonemizer` gives the Nepali and English IPA of the PAWP-TTS frontend,
for code-mixed Nepali-English text. The backend cuts the text into English,
Nepali and punctuation spans by script. An English word comes from the PAWP
English lexicon, or else from espeak-ng en-us with the PAWP cleanup rules. A
Nepali word comes from the heteronym context rules, the Nepali lexicon of
105,868 words, or the PAWP Nepali rules, in that order. The lexicons load on
first use.

```python
>>> from scriptconv.phonemizers import Phonemizer, get_phonemizer
>>> pawp = get_phonemizer(Phonemizer.PAWP)
>>> pawp.phonemize_string("आज मेरो officeमा meeting छ।", "ne")
'adzʌ mero ˈɑfɪsma mˈiɾɪŋ tsʰʌ.'
>>> pawp.phonemize_tokens("officeमा", "ne")[1]
PawpToken(phone='ɑ', lang='en', stress=1, is_word_start=True, is_word_end=False, is_syllable_start=True, is_phrase_break=False)

```

`phonemize_tokens` gives the PAWP token records, from `<bos>` to `<eos>`, with
`<wb>` at each word boundary. Each record holds the phone, its language
(`en`, `ne` or `shared`), its stress (0, 1 primary, 2 secondary) and four
flags: word start, word end, syllable start and phrase break. A clitic
written against an English word, as in `officeमा`, takes no word boundary.

The text must be normalised: the backend does not read digits or spell out
abbreviations. The vocabulary ids of the PAWP model are not part of the
backend.

The code comes from PAWP-TTS by Firoj Paudel
(github.com/Firojpaudel/PAWP_TTS, commit 4c61307). Licence: the code is
Apache-2.0. The Nepali lexicon and heteronym table are CC-BY-4.0. The English
lexicon is espeak-ng output, so this package treats it as GPL-3.0-or-later.
Downloads: none; the data is in this package.

## Tiny Vanya

`TinyVanyaPhonemizer` in `scriptconv_copyleft.phonemizers.tiny_vanya` gives
the input of the Tiny Vanya Russian voices: the front end
`espeak-ru-dizione-v1`. It has no `Phonemizer` value in scriptconv yet, so
make it from its class. A Russian span is read by eSpeak NG ru through
espyak. Then the Tiny Vanya pronunciation table, the context classifier for
homographs, the restored ё and the list of forms with a wrong eSpeak NG stress
correct the stress. A run of Latin words is read by dizione, the copy in
scriptconv. An all-caps acronym in a Russian sentence becomes its Russian
letter names, and a Roman numeral of I, V, X and L becomes digits.

```python
>>> from scriptconv_copyleft.phonemizers.tiny_vanya import TinyVanyaPhonemizer
>>> vanya = TinyVanyaPhonemizer()
>>> vanya.phonemize_string("Он открыл замок ключом.", "ru")
'ˈon ʌtkrˈyɭ zamˈok kɭʲu"tʃʲˈom'
>>> tokens = vanya.phonemize_tokens("Мама мыла раму.", "ru")
>>> tokens.symbols[:6], tokens.ids[:6], tokens.stress[:6]
(('<bos>', 'm', 'ɑ', 'm', 'a', '<sp>'), (1, 30, 71, 30, 70, 3), (0, 0, 1, 0, 0, 0))

```

`phonemize_tokens` gives the symbols from `<bos>` to `<eos>`, their ids in
the 116 symbols of the Tiny Vanya models (`SYMBOLS`), and the stress of each
symbol (0, 1 primary, 2 secondary). `phonemize_string` writes the phones of
each word with a stress mark before the stressed phone. The phones are the
model labels, so `u"` and `ɪ^` are eSpeak NG names, not IPA. The
`pronunciations` parameter takes the pronunciation table of a model config;
the default is the table of `onnx/m1.json`.

The text must be normalised: the backend does not spell out digits in their
Russian case, and eSpeak NG reads a digit as a nominative cardinal. The
English path needs numpy, as the dizione backend of scriptconv does. Without
numpy, espyak en-us reads the English runs, the phones map to the nearest
model symbols, and a warning tells that the output differs from Tiny Vanya.

The code comes from Tiny Vanya 0.4.11 by region23
(huggingface.co/region23/tiny-vanya, revision 7addfd5). Licence: the code is
Apache-2.0. The pronunciation table and the stress forms are eSpeak NG
output, so this package treats them as GPL-3.0-or-later. The ё list is MIT.
Downloads: none; the data is in this package.

## transphone

`TransphonePhonemizer` gives approximate IPA for the ISO 639-3 codes of
transphone. It has no parameters. It builds one transphone tokenizer for each
language on first use:

```python
>>> from scriptconv.phonemizers import Phonemizer, get_phonemizer
>>> get_phonemizer(Phonemizer.TRANSPHONE).phonemize_string("hello world", "eng")
'hʌlow wɹ̩ld'

```

The `transphone` extra also installs jieba, pypinyin, unidic-lite and pip.
transphone installs a missing package with pip during a call, and the extra
installs those packages first.

Licence: transphone pulls cmudict (GPL-3.0-or-later) and Unidecode
(GPL-2.0-or-later), and phonepiece pulls iso-639 (AGPL-3.0). Downloads: two
models, see [Downloads on first use](#downloads-on-first-use).

## misaki

misaki is the G2P of the Kokoro voices (github.com/hexgrad/misaki).
`MisakiPhonemizer` takes all six languages, and each subclass takes one
language. misaki builds the G2P of a language on first use, which can take
some seconds.

```python
>>> from scriptconv.phonemizers import Alphabet, Phonemizer, get_phonemizer
>>> get_phonemizer(Phonemizer.MISAKI_ZH).phonemize_string("你好", "zh")
'ni↓xau↓'
>>> get_phonemizer(Phonemizer.MISAKI_ZH, alphabet=Alphabet.BOPOMOFO).phonemize_string("你好", "zh")
Warning: en_callable is None, so English may be removed
'ㄋㄧ2ㄏㄠ3'
>>> get_phonemizer(Phonemizer.MISAKI_KO, alphabet=Alphabet.HANGUL).phonemize_string("한국말", "ko")
'한궁말'
>>> get_phonemizer(Phonemizer.MISAKI_JA).phonemize_string("日本語", "ja")
'ɲiʔpoŋɡo'

```

```python
>>> from scriptconv.phonemizers import Phonemizer, get_phonemizer
>>> get_phonemizer(Phonemizer.MISAKI_EN).phonemize_string("Hello world", "en-US")
'həlˈO wˈɜɹld'

```

The alphabets:

- `misaki_zh` writes IPA with tone marks, or bopomofo with tone digits for
  `Alphabet.BOPOMOFO`. misaki prints a warning on standard output when it
  builds the bopomofo G2P.
- `misaki_ko` writes Hangul with the sound changes applied, so it takes only
  `Alphabet.HANGUL`. Pass that alphabet to `get_phonemizer`, because its
  default is IPA.
- `misaki_en` writes the misaki codes: IPA with `A`, `I`, `O`, `Q`, `W`, `Y` for
  diphthongs and `ʤ`, `ʧ` for affricates. It takes `Alphabet.MISAKI`, which
  names those codes, or `Alphabet.IPA`, which gives the same output. Any other
  alphabet raises ValueError. `en-GB` loads the British lexicon of misaki, and
  `en-US` the American one. A word that the lexicon lacks (`Paul`, `résumé`,
  `Kubernetes`) is read by espeak-ng with the `en-gb` or `en-us` voice and
  written in the misaki codes, as the `EspeakFallback` of misaki does; without
  the program, espyak reads it. When neither is installed, the word is silent
  and the log says so once. The unknown-word mark `❓` never reaches the output.
  With `keep_punctuation`, and a scriptconv that has `writes_marks`, misaki reads the whole sentence and its marks stay
  as written, `—`, `…` and brackets included, because the Kokoro voices have a
  symbol for each.
- The other languages write IPA.

The Japanese reader of misaki is cutlet on fugashi. misaki imports the
`pyopenjtalk` module, and the `misaki` extra installs it from
pyopenjtalk-plus, but the cutlet reader does not call it.

For `misaki_vi`, the `misaki` extra installs the `vi` extra of misaki, which
pulls underthesea, and vietnam-number, which the Vietnamese text cleaner of
misaki imports without a declaration.

Licence: misaki is Apache-2.0, but its English module pulls phonemizer-fork
(GPL-3.0-or-later) and espeakng-loader, which bundles libespeak-ng. The
Vietnamese module pulls underthesea (Apache-2.0) and vietnam-number
(GPL-3.0-or-later). Downloads:
the spaCy English model, see
[Downloads on first use](#downloads-on-first-use).

## cotovia

`CotoviaPhonemizer` is Galician G2P through pycotovia, a Python port of the
Cotovía engine. The class default is `Alphabet.COTOVIA`, the native notation
of Cotovía, and `Alphabet.IPA` converts it. `get_phonemizer` gives IPA unless
you pass `alphabet=Alphabet.COTOVIA`. `model="stress"` writes the Cotovía
notation with `^` after each stressed vowel:

```python
>>> from scriptconv.phonemizers import Alphabet, Phonemizer, get_phonemizer
>>> get_phonemizer(Phonemizer.COTOVIA).phonemize_string("Ola mundo", "gl")
'ola mundo'
>>> get_phonemizer(Phonemizer.COTOVIA, alphabet=Alphabet.COTOVIA).phonemize_string("Ola mundo", "gl")
'ola mundo '
>>> get_phonemizer(Phonemizer.COTOVIA, model="stress").phonemize_string("Ola mundo", "gl")
'o^la mu^ndo '

```

Licence: pycotovia is GPL-3.0-or-later. Downloads: none.

## ahotts

`AhoTTSPhonemizer` is Basque and Spanish G2P through ahotts-g2p, a Python
port of the AhoTTS engine. The output is one character for each phoneme. The
`engine` parameter, or `model` in `get_phonemizer`, selects the variant:

| `engine` | Variant |
| --- | --- |
| `modern` | the default; the build of the HiTZ StyleTTS2 Basque voice |
| `classic` | the original AhoTTS engine of the HiTZ VITS voices |
| `northern` | the Northern Basque dialect; Basque only |

```python
>>> from scriptconv.phonemizers import Phonemizer, get_phonemizer
>>> get_phonemizer(Phonemizer.AHOTTS).phonemize_string("Kaixo mundua", "eu")
'kajʃO mundUa'
>>> get_phonemizer(Phonemizer.AHOTTS).phonemize_string("Hola mundo", "es")
'Ola mUndo'

```

The `northern` engine raises `ValueError` for Spanish. Licence: ahotts-g2p is
GPL-3.0-or-later. Downloads: none.

## hebrew_ipa

`HebrewIPAPhonemizer` reads Hebrew text with niqqud and gives Modern Israeli
Hebrew IPA with the stress mark. It adds no niqqud, so text without niqqud
gives consonants without vowels. In scriptconv, the diacritize stage
(Nakdimon or phonikud) runs before it.

```python
>>> from scriptconv.phonemizers import Phonemizer, get_phonemizer
>>> get_phonemizer(Phonemizer.HEBREW_IPA).phonemize_string("שָׁלוֹם עוֹלָם", "he")
'ʃˈalom ʔˈolam'

```

The backend is pure Python and needs no extra of this package. The scriptconv
`he` extra installs this package with phonikud. Licence: the module is
ported from Piper (OHF-Voice/piper1-gpl), so it is GPL-3.0-or-later.
Downloads: none.

## tltk

`TLTKPhonemizer` gives Thai IPA from TLTK, with a tone digit after each
syllable: 1 mid, 2 low, 3 falling, 4 high and 5 rising. TLTK segments the
words. The backend reads numbers itself with unicode-rbnf, so it owns the
`normalize` stage:

```python
>>> from scriptconv.phonemizers import Phonemizer, get_phonemizer
>>> get_phonemizer(Phonemizer.TLTK).phonemize_string("ราคา 25 บาท", "th")
'raː1kʰaː1 jiː3 sip2 haː3 baːt2'

```

Digits that follow a letter with no space, as in `โควิด19` or `A4`, are
dropped with a warning.

Licence: the module is ported from Piper (OHF-Voice/piper1-gpl), so it is
GPL-3.0-or-later. TLTK states BSD-3-Clause in its metadata, but its wheel
ships a GPL-3.0 text, so this package treats it as GPL. TLTK also pulls gensim
(LGPL-2.1-only). Downloads: none.

## g2pfa

`PersianPhonemizer` is Persian G2P through persian_phonemizer, which runs hazm
and a spaCy model that it holds. Building the backend takes some seconds.

```python
>>> from scriptconv.phonemizers import Phonemizer, get_phonemizer
>>> get_phonemizer(Phonemizer.G2PFA).phonemize_string("سلام دنیا", "fa")
'sælɒːme doniːɒː'

```

The class accepts `Alphabet.IPA` and `Alphabet.ERAAB`, but both give IPA
([#15](https://github.com/TigreGotico/scriptconv-copyleft/issues/15)).

Licence: hazm 0.10 and 0.11 require gensim (LGPL-2.1-only), and the extra
admits them with `hazm>=0.10`. Downloads: none.

## pykakasi

`PyKakasiPhonemizer` gives the dictionary reading of Japanese text in Hepburn
romaji, katakana or hiragana. It does not write IPA, so pass an alphabet to
`get_phonemizer`:

```python
>>> from scriptconv.phonemizers import Alphabet, Phonemizer, get_phonemizer
>>> get_phonemizer(Phonemizer.PYKAKASI, alphabet=Alphabet.HEPBURN).phonemize_string("日本語", "ja")
'nihongo'
>>> get_phonemizer(Phonemizer.PYKAKASI, alphabet=Alphabet.KANA).phonemize_string("日本語", "ja")
'ニホンゴ'

```

Licence: pykakasi is GPL-3.0-or-later. Downloads: none.

## openjtalk_prosody

`OpenJTalkProsodyPhonemizer` gives Japanese IPA from OpenJTalk with the
prosody marks of Piper: `↑` accent rise, `↓` accent fall, `#` accent phrase
boundary, `,` pause, and `.` or `?` at the end of a sentence.

```python
>>> from scriptconv.phonemizers import Phonemizer, get_phonemizer
>>> get_phonemizer(Phonemizer.OPENJTALK_PROSODY).phonemize_string("今日は良い天気ですね。", "ja")
'kʲo↓owa#jo↓i#te↓ɴkidesɯne.'

```

`drop_devoiced_vowels=True`, the default, writes a devoiced vowel as its
voiced vowel. The backend runs only when the `pyopenjtalk` module comes from
pyopenjtalk-plus and onnxruntime imports. Other installs give other readings,
so the backend refuses them with `ImportError`.

Licence: the IPA map and the code around it are ported from Piper
(OHF-Voice/piper1-gpl), so the module is GPL-3.0-or-later. pyopenjtalk-plus is
MIT, and its dictionary is BSD-3-Clause. Downloads: none; pyopenjtalk-plus
holds the dictionary.

## g2pk

`G2PKPhonemizer` is Korean G2P through g2pk, which applies the Korean sound
changes in Hangul. `Alphabet.IPA`, the default, converts the Hangul to IPA, and
`Alphabet.HANGUL` keeps it:

```python
>>> from scriptconv.phonemizers import Alphabet, Phonemizer, get_phonemizer
>>> get_phonemizer(Phonemizer.G2PK).phonemize_string("한국말", "ko")
'häŋɡuŋmäl'
>>> get_phonemizer(Phonemizer.G2PK, alphabet=Alphabet.HANGUL).phonemize_string("한국말", "ko")
'한궁말'

```

The parameters `descriptive`, `group_vowels` and `to_syl` go to g2pk and are
`True` by default.

Licence: g2pk is Apache-2.0, but it pulls KoNLPy (GPL-3.0-or-later).
Downloads: the NLTK `cmudict` corpus, see
[Downloads on first use](#downloads-on-first-use).

## kog2p

`KoG2PPhonemizer` is Korean G2P through KoG2P (scarletcho/KoG2P). It uses an
installed `kog2p` distribution when there is one, and the copy in
`scriptconv_copyleft/phonemizers/_vendored/kog2p` when there is not. The output
is Hangul compatibility jamo with the sound changes applied, whatever
alphabet you pass
([#16](https://github.com/TigreGotico/scriptconv-copyleft/issues/16)):

```python
>>> from scriptconv.phonemizers import Phonemizer, get_phonemizer
>>> get_phonemizer(Phonemizer.KOG2PK).phonemize_string("한국말", "ko")
'ㅎㅏㄴㄱㅜㅇㅁㅏㄹ'

```

scriptconv never picks KoG2P for a language. Licence: the KoG2P code is
GPL-3.0-only. Downloads: none.

## Japanese readings

`scriptconv_copyleft.readings` respells Japanese kanji in kana with the
pykakasi dictionary. `scriptconv.readings` gives the same functions, and
imports them from this package on first use. Install them with
`uv pip install --prerelease=allow "scriptconv[ja]"`.

```python
>>> from scriptconv_copyleft.readings import to_hiragana, to_katakana, tokens
>>> to_hiragana("日本語を話す")
'にほんごをはなす'
>>> to_katakana("日本語を話す")
'ニホンゴヲハナス'
>>> list(tokens("日本語"))
[ReadingToken(orig='日本語', hira='にほんご', kana='ニホンゴ')]

```

`to_hiragana(text, keep_katakana=False, segment=False)` keeps katakana words
with `keep_katakana=True`, and `segment=True` puts a space between the tokens
of the dictionary. `to_katakana(text, segment=False)` takes `segment` too. The
scriptconv [readings page](https://github.com/TigreGotico/scriptconv/blob/dev/docs/readings.md)
explains where the readings fit. Licence: pykakasi is GPL-3.0-or-later.

---
[← Prev](how-it-works.md) · [Home](index.md) · [Next →](licences.md)
