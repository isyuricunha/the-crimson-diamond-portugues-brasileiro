"""Check the field fixes against the committed TRA and graphics inventory."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "translation-work"
sys.path.insert(0, str(WORK))
from crimson_ags import decode_tra
from graphics_catalog import graphics_pending


class Chapters67DisplayTests(unittest.TestCase):
    def test_native_display_keys_match_committed_ptbr(self):
        actual = {
            sha256(source.encode("cp1252")).hexdigest(): text
            for source, text in decode_tra((ROOT / "PTBR/PTBR.tra").read_bytes()).items()
        }
        expected = {
            # An existing display-only lookup handles the room 37 door label.
            "a11ca65701c5cdc768818611ec45ce87779b5218bb8cf423d3955bc1e4e07961":
                "porta do quarto do Albert",
            "db6d5d64f773076813cfc912a55a27831b66c671b4b9f3276326c58d05b29835":
                "Você abre a porta da cocheira.",
            "7017e2ff0d8c0e30e457acc30c0e53ff00ee30eb784bf27ad02593a661e2f3a7":
                "Você abre a porta que dá para a sala de jantar.",
            "8d669e2d72fa6b65298d0ff90ff9236e0737f24ba030b9edb94cc1664c0035d4":
                "Digite SAIR ou clique no botão Sair para encerrar o exame.",
            "9bee9abeb9d7f599fe8b362b95b696495818b5982b2fc32cf18778eba0058309":
                "Quer ler algumas reflexões que podem ajudar? SIM ou NÃO?",
            "f123301209a9f163374909f355833f0ea736a5d393cfd495808a58c6815b0586":
                "Se não tiver certeza, pode responder NÃO ou PASSAR.",
            "09125d67fade655ba6a836109682ee8fd8d168949f443f21cd6a2a6858970e33":
                "*SIM ou NÃO sobre a*",
        }
        for digest, text in expected.items():
            with self.subTest(digest=digest):
                self.assertEqual(actual[digest], text)

    def test_epilogue_entries_are_anchor_only_and_in_output(self):
        record = json.loads((WORK / "tra-overrides.json").read_bytes())
        epilogue = {k: v for k, v in record.items()
                    if v.get("section") == "FirstLookPortrait_mod.asc"}
        self.assertEqual(len(epilogue), 140)
        actual = {
            "sha256:" + sha256(source.encode("cp1252")).hexdigest(): text
            for source, text in decode_tra((ROOT / "PTBR/PTBR.tra").read_bytes()).items()
        }
        for digest, row in epilogue.items():
            self.assertRegex(digest, r"^sha256:[0-9a-f]{64}$")
            self.assertEqual(row["resource"], "game28.dta")
            self.assertIsNone(row["previous"])
            self.assertEqual(actual[digest], row["text"])
        self.assertTrue(any(k.startswith("sha256:705e881d") for k in epilogue))

    def test_quiz_graphic_separates_field_and_candidate_evidence(self):
        result = graphics_pending(ROOT)
        footer, = (row for row in result["entries"] if row["sprite"] == 7929)
        self.assertNotIn("EN", footer)
        self.assertRegex(footer["source_text_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(footer["PTBR"], "PULAR: próxima. DORMIR: encerrar.")
        self.assertEqual(footer["evidence"], "gameplay")
        self.assertIs(footer["localized_gameplay_verified"], False)
        self.assertEqual(result["graphic_assets_pending"], 0)


if __name__ == "__main__":
    unittest.main()
