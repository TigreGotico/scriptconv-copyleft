"""``TinyVanyaPhonemizer`` gives the model input of the Tiny Vanya front end ``espeak-ru-dizione-v1``.

``data/tiny_vanya_parity.json`` holds the output of Tiny Vanya 0.4.11
(huggingface.co/region23/tiny-vanya, revision 7addfd545a8c4f17204cdf704f64538ededd68fa,
``code/tiny_vanya-0.4.11-py3-none-any.whl``), run in its own venv with its own
dependencies (phonemizer-fork, espeakng-loader with eSpeak NG 1.52.0, dizione):

    tiny_vanya.text.phonemize(text, pronunciations=m1["pronunciations"],
                              frontend_name="espeak-ru-dizione-v1")

where ``m1`` is ``onnx/m1.json`` of that revision. The inputs are 22 written
sentences (stress marks, homographs, ё, acronyms, Roman numerals, English
words) and the 6 sample texts of ``samples/texts.json``. Each row keeps the
``ids`` and ``stress`` streams.
"""
import json
from pathlib import Path

import pytest

from scriptconv_copyleft.phonemizers.tiny_vanya import SYMBOLS, TinyVanyaPhonemizer

ROWS = json.loads((Path(__file__).parent / "data" / "tiny_vanya_parity.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def vanya():
    return TinyVanyaPhonemizer()


def test_the_symbols_are_the_116_of_the_model():
    assert len(SYMBOLS) == 116
    assert SYMBOLS[:5] == ("<pad>", "<bos>", "<eos>", "<sp>", "<unk>")
    assert SYMBOLS[-1] == "əl"


@pytest.mark.parametrize("row", ROWS, ids=[r["text"][:30] for r in ROWS])
def test_matches_tiny_vanya(vanya, row):
    tokens = vanya.phonemize_tokens(row["text"], "ru")
    assert [SYMBOLS[i] for i in tokens.ids] == [SYMBOLS[i] for i in row["ids"]]
    assert list(tokens.stress) == row["stress"]


def test_the_marked_stress_picks_the_homograph(vanya):
    assert vanya.phonemize_string("з+амок", "ru") == "zˈɑmʌk"
    assert vanya.phonemize_string("зам+ок", "ru") == "zamˈok"


def test_an_english_word_is_read_by_dizione(vanya):
    tokens = vanya.phonemize_tokens("Я установил Windows.", "ru")
    assert tokens.symbols[-8:-1] == ("w", "ɪ", "n", "d", "oʊ", "z", ".")


def test_only_russian():
    assert TinyVanyaPhonemizer.get_lang("ru-RU") == "ru"
