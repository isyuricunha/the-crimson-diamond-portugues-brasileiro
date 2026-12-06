"""Regression tests for parser vocabulary that spans the investigation and ending."""
import json
from pathlib import Path
from struct import pack
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from crimson_ags import crypt, decode_tra
from parser_vocab import DICTIONARY, add_words, read_words


class ProgressionVocabularyTests(unittest.TestCase):
    def test_distinct_clues_hold_their_native_groups(self):
        cases = {
            "tapestry": ("tapeçaria", "tapecaria"),
            "streak plate": ("placa de traço", "placa de traco"),
            "fingerprint": ("passar pó no", "passar po no"),
            "mouth": ("boca",),
            "decanter": ("decantador", "cacos da garrafa"),
            "glasses": ("copo da margot", "copo de margot"),
            "fly paper": ("papel mata-moscas",),
            "flypaper box": ("caixa de papel mata-moscas", "caixa de papel mata moscas"),
            "fibre": ("fibra de corda", "fibras de corda"),
            "rope": ("corda",),
            "blasting cap": ("espoleta",),
            "wheelbarrow": ("carrinho de mão", "carrinho de mao"),
            "yes": ("sim",),
            "no": ("não", "nao"),
            "skip": ("pular pergunta", "próxima pergunta", "proxima pergunta"),
            "birding": ("observação de aves", "observacao de aves"),
            "cormorants": ("corvos-marinhos", "biguás-de-orelhas", "biguas de orelhas"),
            "friends": ("amigos",),
            "enemies": ("inimigos",),
            "smokehouse": ("defumadouro",),
            "symbol": ("símbolo de hallongrotta", "simbolo de hallongrotta"),
            "button": ("botão de metal", "botao de metal"),
            "shoeprint": ("pegadas da nessa", "pegadas do corvus"),
            "luggage": ("bagagem", "roubo da bagagem"),
            "theft": ("furto",),
            "reports": ("relatórios falsos", "relatorios falsos"),
            "will": ("testamento falso",),
            "bridge": ("sabotagem da ponte",),
            "almonds": ("alergia a amêndoas", "alergia a amendoas"),
        }
        profile = json.loads((ROOT / "parser-vocabulary.json").read_text(encoding="utf-8"))
        synonyms = profile["synonyms"]
        fixture = bytearray(DICTIONARY)
        fixture.extend(pack("<I", len(cases)))
        for group, native in enumerate(cases, 1):
            value = crypt(native.encode("cp1252") + b"\x00", 1)
            fixture.extend(pack("<I", len(value)) + value + pack("<H", group))
        fixture.extend(b"SCOMfixture")
        subset = {"synonyms": {k: synonyms[k] for k in cases}, "verbs_with_articles": {}}
        original, _, _ = read_words(fixture)
        updated = add_words(fixture, subset)
        words, offset, _ = read_words(updated)
        self.assertEqual(updated[offset:], b"SCOMfixture")
        self.assertEqual({k: words[k] for k in original}, original)
        for native, spellings in cases.items():
            for spelling in spellings:
                with self.subTest(native=native, spelling=spelling):
                    self.assertEqual(words[spelling], words[native])
        self.assertEqual(add_words(updated, subset), updated)

    def test_final_prompt_calls_for_supported_portuguese_answers(self):
        tra = decode_tra((ROOT.parent / "PTBR" / "PTBR.tra").read_bytes())
        self.assertEqual(tra["**Type 'YES' or 'NO'**"], "**Digite 'SIM' ou 'NÃO'**")
        self.assertEqual(tra["Examine box of flypaper."], "Examinar caixa mata-moscas.")


if __name__ == "__main__":
    unittest.main()
