# Licence of fr_words.tsv and fr_silent.tsv

The French readings in these two files come from Lexique 3.83, by Boris New,
Christophe Pallier, Ludovic Ferrand and Rafael Matos (http://www.lexique.org),
under the Creative Commons Attribution-ShareAlike 4.0 International licence
(CC BY-SA 4.0): https://creativecommons.org/licenses/by-sa/4.0/

Reference: New, B., Pallier, C., Brysbaert, M., Ferrand, L. (2004). Lexique 2:
A new French lexical database. Behavior Research Methods, Instruments, &
Computers, 36 (3), 516-524.

Changes: `scripts/build_espeak_fr.py` keeps the words that espeak-ng 1.52.0
misreads, and writes each reading as a French spelling that espeak-ng reads
right. The rows of `sources/espeak_fr_extra.tsv` are added.

Most readings of people and brands in `sources/espeak_fr_extra.tsv` come from
the French Wiktionnaire (https://fr.wiktionary.org), by its contributors, under
CC BY-SA 4.0. Changes: written in the phoneme code of Lexique, one reading for
each name.

The two files are under CC BY-SA 4.0. The code that reads them is Apache-2.0.
