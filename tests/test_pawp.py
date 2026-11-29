"""``pawp`` gives the tokens of the PAWP-TTS frontend.

The parity reference in ``data/pawp_parity.jsonl.gz`` is the output of
PAWP-TTS (github.com/Firojpaudel/PAWP_TTS, 4c61307ecefeb1ea42452f2575fc3f80514c5742),
run from that checkout with its English and Nepali normalisers replaced by the
identity, because this backend reads normalised text:

    PhonemizeUtteranceUseCase(EnglishEspeakG2PAdapter(), NepaliRuleG2PAdapter()).execute(text).tokens

The inputs are every heteronym and its example sentence, 2,000 Nepali and
2,000 English lexicon headwords (``random.Random(20261129).sample``), the
sentences of ``data/evaluation/codemix_v1.jsonl`` and the inputs of the
upstream tests. Each row is ``[kind, text, tokens]``. A token is
``symbol|LSFFFF``: L is the language (e, n, s for shared), S the stress, and
the four flags are word start, word end, syllable start and phrase break.
The reference called the espeak-ng 1.52.0 library; this backend calls the
espeak-ng 1.52.0 binary.
"""
import gzip
import json
from pathlib import Path

import pytest

from scriptconv.phonemizers import Phonemizer
from scriptconv.phonemizers.registry import get_phonemizer_class
from scriptconv_copyleft.phonemizers.pawp import PawpPhonemizer, PawpToken

DATA = Path(__file__).parent / "data"
LANG = {"e": "en", "n": "ne", "s": "shared"}


def _rows():
    with gzip.open(DATA / "pawp_parity.jsonl.gz", "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def _token(encoded: str) -> PawpToken:
    phone, _, code = encoded.rpartition("|")
    return PawpToken(phone, LANG[code[0]], int(code[1]), *(c == "1" for c in code[2:]))


ROWS = _rows()
KINDS = sorted({kind for kind, _, _ in ROWS})


@pytest.fixture(scope="module")
def phonemizer():
    return PawpPhonemizer()


def test_the_reference_holds_every_sample():
    counts = {kind: sum(1 for k, _, _ in ROWS if k == kind) for kind in KINDS}
    assert counts == {"codemix_v1": 160, "en_lexicon": 2000, "heteronym": 76,
                      "heteronym_sentence": 152, "ne_lexicon": 2000, "upstream_tests": 65}


@pytest.mark.parametrize("kind", KINDS)
def test_matches_pawp(phonemizer, kind):
    differ = [text for k, text, tokens in ROWS if k == kind
              and phonemizer.phonemize_tokens(text, "ne") != [_token(t) for t in tokens.split(" ")]]
    assert differ == []


def test_the_string_joins_the_symbols_of_each_word(phonemizer):
    # officeमा is one word to PAWP: the clitic takes no word boundary
    assert phonemizer.phonemize_string("आज मेरो officeमा meeting छ।", "ne") == "adzʌ mero ˈɑfɪsma mˈiɾɪŋ tsʰʌ."


def test_a_heteronym_reads_its_context(phonemizer):
    # दिन is "day" after an adjective and the infinitive "to give" before सक्नु
    assert phonemizer.phonemize_string("राम्रो दिन हो", "ne") == "ramro d̪in̪ ɦo"
    assert phonemizer.phonemize_string("किताब दिन सक्छ", "ne") == "kit̪ab d̪in̪ʌ sʌktsʰʌ"


def test_the_registry_resolves_the_class():
    assert get_phonemizer_class(Phonemizer.PAWP) is PawpPhonemizer
