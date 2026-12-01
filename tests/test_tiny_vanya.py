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


def test_without_numpy_english_falls_back_to_espyak(monkeypatch):
    import builtins
    import warnings

    from scriptconv_copyleft.phonemizers._vendored.tiny_vanya import bilingual

    real_import = builtins.__import__

    def no_dizione(name, *args, **kwargs):
        if name == "scriptconv.phonemizers.dizione":
            raise ImportError("numpy is required for the dizione phonemizer")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_dizione)
    bilingual._english_backend.cache_clear()
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            tokens = TinyVanyaPhonemizer().phonemize_tokens("Я установил Windows и Spotify.", "ru")
        assert sum("espyak en-us" in str(w.message) for w in caught) == 1
    finally:
        bilingual._english_backend.cache_clear()
    assert all(0 <= i < len(SYMBOLS) for i in tokens.ids)
    assert tokens.symbols[0] == "<bos>" and tokens.symbols[-1] == "<eos>"
    assert "<unk>" not in tokens.symbols
    assert "w" in tokens.symbols


def _parity_row(text):
    return next(row for row in ROWS if row["text"] == text)


def test_tokens_mode_yields_the_tiny_vanya_ids_and_stress():
    row = _parity_row("Привет, как дела?")
    whole = TinyVanyaPhonemizer().phonemize_tokens(row["text"], "ru")
    segments = list(TinyVanyaPhonemizer(tokens=True).phonemize_segments(row["text"], "ru"))
    bos, eos = row["ids"][0], row["ids"][-1]
    cut = row["ids"].index(SYMBOLS.index(",")) + 1
    assert [s.streams["ids"] for s in segments] == [
        (bos, *row["ids"][1:cut], eos), (bos, *row["ids"][cut:-1], eos)]
    assert [s.streams["stress"] for s in segments] == [
        (0, *row["stress"][1:cut], 0), (0, *row["stress"][cut:-1], 0)]
    assert [i for s in segments for i in s.streams["ids"][1:-1]] == list(whole.ids[1:-1])
    assert [s.phonemes for s in segments] == [tuple(SYMBOLS[i] for i in s.streams["ids"]) for s in segments]


def test_tokens_mode_frames_each_clause():
    segments = list(TinyVanyaPhonemizer(tokens=True).phonemize_segments("Да, конечно. Нет", "ru"))
    assert [s.phonemes[0] for s in segments] == ["<bos>"] * 3
    assert [s.phonemes[-1] for s in segments] == ["<eos>"] * 3
    assert [s.mark for s in segments] == [",", ".", None]
    assert [s.ends_sentence for s in segments] == [False, True, True]
    assert all(s.bounded for s in segments)
    assert [s.phonemes[-2] for s in segments[:2]] == [",", "."]


def test_without_tokens_the_segments_are_ipa():
    vanya = TinyVanyaPhonemizer()
    segments = list(vanya.phonemize_segments("Привет! Как дела?", "ru"))
    assert ["".join(s.phonemes) for s in segments] == ["prʲivʲˈet", "kˈɑk dʲiɭˈɑ"]
    assert not any(s.bounded for s in segments)


def test_tokens_mode_last_clause_ends_a_sentence():
    segments = list(TinyVanyaPhonemizer(tokens=True).phonemize_segments("Привет,", "ru"))
    assert [(s.mark, s.ends_sentence) for s in segments] == [(",", True)]


def test_tokens_mode_mark_is_the_first_of_the_run():
    segments = list(TinyVanyaPhonemizer(tokens=True).phonemize_segments("Ну... да?!", "ru"))
    assert segments[-1].mark == "?"


def test_tokens_mode_marks_only_give_no_segment():
    assert list(TinyVanyaPhonemizer(tokens=True).phonemize_segments("?!", "ru")) == []


@pytest.mark.parametrize("text, marks", [("! Привет", [None]), ("— Привет, мир!", [",", "!"])])
def test_tokens_mode_leading_marks_stay_with_the_next_clause(text, marks):
    segments = list(TinyVanyaPhonemizer(tokens=True).phonemize_segments(text, "ru"))
    assert [s.mark for s in segments] == marks
    assert all("p" in s.phonemes or "mʲ" in s.phonemes for s in segments)
