"""Regression coverage for the exact stock-bound native display release proof."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys
import unittest
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "translation-work"
sys.path.insert(0, str(WORK))
from build import coverage, override_entries, read_coverage
from crimson_ags import decode_tra
from native_neutral_display import DELTA, PATH, plan, release_keys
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

    def test_release_rejects_protected_tra_even_when_no_plan_exists(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            self.assertEqual(release_keys(root, {}, self.keys), set())
            with self.assertRaisesRegex(ValueError, "fonte presente no TRA"):
                release_keys(root, {}, self.keys | {next(iter(self.protected))})

    def test_override_rejects_protected_digest_without_resolving_source(self):
        key = next(iter(self.protected))
        with self.assertRaisesRegex(ValueError, "fonte presente no TRA"):
            override_entries(json.dumps({"sha256:" + key: {}}).encode("utf-8"))

    def test_reissued_build_manifest_does_not_override_native_certificate(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            for name in (PATH, DELTA):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
            plan_with_changed_delta = json.loads((ROOT / PATH).read_bytes())
            plan_with_changed_delta["delta_sha256"] = "1" * 64
            raw = json.dumps(plan_with_changed_delta).encode("utf-8")
            (root / PATH).write_bytes(raw)
            (root / DELTA).write_bytes((ROOT / DELTA).read_bytes())
            changed = self.receipt | {"native_neutral_display_sha256": sha256(raw).hexdigest()}
            with self.assertRaisesRegex(ValueError, "delta de substituição nativa divergente"):
                release_keys(root, changed, self.keys)

    @unittest.skipUnless(os.environ.get("CRIMSON_QA_GAME_ROOT"), "verified stock installation unavailable")
    def test_opt_in_stock_anchors_still_point_to_native_display(self):
        pristine = installation(Path(os.environ["CRIMSON_QA_GAME_ROOT"]))[1]
        self.assertEqual(release_keys(ROOT, self.receipt, self.keys, pristine=pristine), self.protected)


if __name__ == "__main__":
    unittest.main()
