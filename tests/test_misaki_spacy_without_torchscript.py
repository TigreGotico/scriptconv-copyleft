"""misaki English and Vietnamese load spaCy on a torch without ``torch.jit.script``.

torch 2.16 removes ``torch.jit.script``. misaki's en G2P (also inside the vi G2P)
calls ``spacy.load``, which imports the ``spacy_factories`` entry point of
spacy-curated-transformers. curated-transformers 0.1.x applies
``@torch.jit.script`` to a class at import (``curated_transformers/models/output.py``).

Each test runs in a new interpreter that deletes ``torch.jit.script`` first, so
the test gives the torch 2.16 condition on every torch version. The interpreter
also checks that the wrapper leaves ``torch.jit`` without ``script``.
"""
import subprocess
import sys
import textwrap
import unittest

_SCRIPT = textwrap.dedent("""
    import sys
    import torch.jit
    if hasattr(torch.jit, "script"):
        del torch.jit.script
    from scriptconv.phonemizers import Phonemizer
    from scriptconv.phonemizers.registry import get_phonemizer
    text, lang, kind = sys.argv[1], sys.argv[2], sys.argv[3]
    got = get_phonemizer(getattr(Phonemizer, kind)).phonemize_string(text, lang)
    if lang == "vi":
        from misaki.vi import VIG2P
        expected, _ = VIG2P()(text)
    else:
        from misaki import en
        expected, _ = en.G2P(british=False)(text)
    assert got == expected, (got, expected)
    assert not hasattr(torch.jit, "script")
    print(got)
""")


def _run(text, lang, kind):
    return subprocess.run([sys.executable, "-c", _SCRIPT, text, lang, kind],
                          capture_output=True, text=True, timeout=600)


@unittest.skipIf(sys.version_info >= (3, 13), "misaki declares Requires-Python <3.13")
class TestMisakiWithoutTorchScript(unittest.TestCase):
    def test_english_loads_spacy(self):
        result = _run("I read the book.", "en-US", "MISAKI_EN")
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        self.assertTrue(result.stdout.strip())

    def test_vietnamese_loads_spacy(self):
        result = _run("xin chào", "vi", "MISAKI_VI")
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        self.assertTrue(result.stdout.strip())


if __name__ == "__main__":
    unittest.main()
