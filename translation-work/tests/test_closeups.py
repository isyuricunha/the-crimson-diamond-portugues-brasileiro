"""Regression coverage for captions rendered with a magnified item sprite."""

from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from build import override_entries
from crimson_ags import DisplayMode, Script, decode_tra, display_literals


class CloseupTests(unittest.TestCase):
    def test_capture_the_caption_and_not_the_image_id(self):
        caption = "Synthetic close-up caption."
        script = Script(
            (6, 3, 0, 64, 3, 34, 3, 6, 3, 99, 34, 3, 39, 2,
             6, 3, 0, 33, 3, 35, 2, 5),
            {2: 3, 16: 4},
            ["ExamineCloseup"],
            {},
            [("InventoryFixture.asc", 0)],
            {2: caption},
        )
        self.assertEqual(list(display_literals(script)), [])
        self.assertEqual(list(display_literals(script, mode=DisplayMode.AUDIT)),
                         [(17, None, "ExamineCloseup", "messages", caption, None)])

    def test_release_keeps_key_for_critical_magnified_evidence(self):
        targets = {
            "7a3fcecc0de70bb9161ba28519d79a9fd8a0cedca9c90839031eb2ff10d5914f": "amostra do rio",
            "34674cbdbb2866290127f6409b3978b94cdd821835d4ac5699e81e539c98f4cd": "círculo",
            "60152c5b5ce42e6fc91586a8ae2961d76b2831e01af5ffc84712b54f9fc5472f": "garrafa de cristal",
            "c5c729b4e46bfe25519f6b4f2d199e6f2ad7c81103003a5118a4d35a4956705e": "impressão digital de Kimi",
        }
        tra = decode_tra((ROOT.parent / "PTBR" / "PTBR.tra").read_bytes())
        profile = (ROOT / "tra-overrides.json").read_bytes()
        coverage = set(json.loads((ROOT / "release-coverage.json").read_bytes())["keys"])
        by_hash = {sha256(key.encode("cp1252")).hexdigest(): tra.get(key, "")
                   for key in override_entries(profile, tra)}
        for key, clue in targets.items():
            with self.subTest(key=key):
                self.assertIn(key, coverage)
                self.assertIn(clue.casefold(), by_hash[key].casefold())


if __name__ == "__main__":
    unittest.main()
