# Licence of the fr_*.tsv files

The French readings in `fr_words.tsv`, `fr_silent.tsv`, `fr_verbs.tsv` and
`fr_aspirated.tsv` come from Lexique 3.83, by Boris New,
Christophe Pallier, Ludovic Ferrand and Rafael Matos (http://www.lexique.org),
under the Creative Commons Attribution-ShareAlike 4.0 International licence
(CC BY-SA 4.0): https://creativecommons.org/licenses/by-sa/4.0/

Reference: New, B., Pallier, C., Brysbaert, M., Ferrand, L. (2004). Lexique 2:
A new French lexical database. Behavior Research Methods, Instruments, &
Computers, 36 (3), 516-524.

Changes: `scripts/build_espeak_fr.py` keeps the words that espeak-ng 1.52.0
misreads, and writes each reading as a French spelling that espeak-ng reads
right. A plural that Lexique reads unlike its singular takes the reading of the
singular. The script also tries each row of `sources/espeak_fr_extra.tsv`, and
adds the ones for which it finds such a spelling: 17 of the 1,924 rows have
none, such as "schtroumpf", and are not in the table.

The nouns and plurals at the top of `sources/espeak_fr_extra.tsv` replace wrong
readings of Lexique with those of the French Wiktionnaire and of WikiPron
(https://github.com/CUNY-CL/wikipron, from Wiktionary), CC BY-SA.

Most readings of people and brands in `sources/espeak_fr_extra.tsv` come from
the French Wiktionnaire (https://fr.wiktionary.org), by its contributors, under
CC BY-SA 4.0. Changes: written in the phoneme code of Lexique, one reading for
each name.

The names of `sources/espeak_fr_names.txt` were picked among the most frequent ones in the
"Fichier des noms de famille" and the "Fichier des prénoms" of INSEE, under the
Licence Ouverte 2.0 (https://www.etalab.gouv.fr/licence-ouverte-open-licence).
Only the names are used, and family names of Québec were added.

The marks of `sources/espeak_fr_h.txt`, which say whether the h of a word is
aspirated or mute, come from the French Wiktionnaire, under CC BY-SA 4.0.
Changes: one mark for each family of words, checked against the list of the
Office québécois de la langue française, and the words that dictionaries give
both ways left out.

The four files are under CC BY-SA 4.0. The code that reads them is Apache-2.0.
