"""Check the Chapter 2 display observations and their prior close-up baseline."""

from hashlib import sha256
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from crimson_ags import decode_tra


class ChapterTwoDisplayTests(unittest.TestCase):
    def test_packaged_scenes_keep_the_trowel_state_distinction(self):
        tra = decode_tra((ROOT.parent / "PTBR" / "PTBR.tra").read_bytes())
        trs = {sha256(k.encode("cp1252")).hexdigest(): v for k, v in tra.items()}
        kitchen = trs["0f475857dc55551346e6ff6fdf565cf93f7e7ea7fb898df0d706f2bd7a16adab"]
        found = trs["aae5b93e66fa931a00fc7dafb3638a2ac47d8e1a18bf10c26f4ab83156aa5b2b"]
        taken = trs["4a541c0aa78e2ebc6addec75110fad3a84a13e724f46c9ea6b6aa9c51f4eb784"]
        self.assertEqual(kitchen, "Você abre a porta de saída da cozinha.")
        self.assertIn("exceto a pazinha pendurada num prego", found)
        self.assertNotIn("pazinha", taken)
        for term in ("fertilizante", "pesticidas", "herbicidas", "sementes", "vasos",
                     "borrifador", "regador", "lanterna"):
            self.assertIn(term, found)
            self.assertIn(term, taken)
        self.assertIn("riscos finos no prato", trs["4678a01764f743bbab8110357b113c6b541c87afb160b3c3b1ebccfbf4125429"])
        self.assertIn("amostra do rio", trs["7a3fcecc0de70bb9161ba28519d79a9fd8a0cedca9c90839031eb2ff10d5914f"])


if __name__ == "__main__":
    unittest.main()
