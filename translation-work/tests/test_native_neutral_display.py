"""Regression coverage for the exact stock-bound native display release proof."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "translation-work"
sys.path.insert(0, str(WORK))
from build import coverage, read_coverage
from crimson_ags import decode_tra
from native_neutral_display import PATH, plan, release_keys
from sources import installation


class NativeNeutralDisplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt = json.loads((WORK / "build-manifest.json").read_bytes())
        cls.keys = set(coverage(decode_tra((ROOT / "PTBR/PTBR.tra").read_bytes()))["keys"])
        cls.slots = plan((ROOT / PATH).read_bytes())[2]
        cls.protected = {s.key for s in cls.slots}

    def test_release_uses_exact_eight_native_substitutions_without_tra_keys(self):
        required = set(read_coverage(ROOT)["keys"])
        self.assertEqual(sha256((WORK / "release-coverage.json").read_bytes()).hexdigest(),
                         "2bca533637e8e43a6bb0732403ac595e3c7060a70d72a4d8c7ed9f414a455942")
        self.assertEqual(len(self.protected), 8)
        self.assertEqual(required - self.keys, self.protected)
        self.assertEqual(release_keys(ROOT, self.receipt, self.keys), self.protected)

    def test_release_refuses_a_stale_receipt_or_protected_key_in_tra(self):
        with self.assertRaisesRegex(ValueError, "plano nativo divergente"):
            release_keys(ROOT, self.receipt | {"native_neutral_display_sha256": "1" * 64}, self.keys)
        with self.assertRaisesRegex(ValueError, "fonte presente no TRA"):
            release_keys(ROOT, self.receipt, self.keys | {next(iter(self.protected))})

    @unittest.skipUnless(os.environ.get("CRIMSON_QA_GAME_ROOT"), "verified stock installation unavailable")
    def test_opt_in_stock_anchors_still_point_to_native_display(self):
        pristine = installation(Path(os.environ["CRIMSON_QA_GAME_ROOT"]))[1]
        self.assertEqual(release_keys(ROOT, self.receipt, self.keys, pristine=pristine), self.protected)


if __name__ == "__main__":
    unittest.main()
