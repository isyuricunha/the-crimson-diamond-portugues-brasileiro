"""Preserve readable evidence and keep every observed caption mandatory."""

from hashlib import sha256
from pathlib import Path
import json
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from crimson_ags import decode_tra


class RemainingDisplayCoverageTests(unittest.TestCase):
    def test_localized_captions_preserve_the_evidence(self):
        entries = decode_tra((ROOT.parent / "PTBR" / "PTBR.tra").read_bytes())
        localized = {sha256(k.encode("cp1252")).hexdigest(): v for k, v in entries.items()}
        cases = {
            "286baf2b388c184466086fee0c8564fc75b7ccad863d92d945b487f63dc2f16b":
                ("vidro rolado", "amostra do rio", "minerais transparentes"),
            "08900c41b79e22f3be65587830894e7c56e6a4a855ad85095cb89edb1b667195":
                ("grafite", "sulcos deixados pela escrita"),
            "9a9ad440f5da952f5ea298078180d1772893c6f52cb144a3d074a82aba6a2707":
                ("pó", "sulcos deixados pela escrita"),
            "8e958419c59219ffd27cf94fe82ab425707af5f3eca33fa8f50870125e15204b":
                ("frasco do estojo", "Margot", "Jack"),
            "cd2665dad14c00e32aadd422f2361073f3676e2b4b5bf512370ba9d7f9a76334":
                ("duas impressões digitais", "parte interna do folheto", "Margot"),
            "6b346c65645158fce65e148c44b1d531fbad0bff7e83afb1069bcd9957648ed3":
                ("copo da Margot", "foi usado há pouco"),
            "7e3e198ea4a97965cc85a154dd8f8d76d77f61436b9e59ed1b6a833e51183f3c":
                ("copo da Margot", "brilhando de tão limpo"),
        }
        for digest, clues in cases.items():
            with self.subTest(digest=digest):
                for clue in clues:
                    self.assertIn(clue, localized[digest])

    def test_unresolved_anchors_do_not_disappear_from_required_coverage(self):
        required = set(json.loads((ROOT / "release-coverage.json").read_bytes())["keys"])
        pending = {
            "05cae2d84bc37640773f32f757b53f3637046b4970929a15a18d95c8f791532e",
            "0f9a4012008329e469e97c43a8d5c0fbf36ffeda17f6c56a642cd6e64a0ebd73",
            "134c2703f571dec5775535d5d96fba6a48c25164acdfe7c6622bcae6d4cb6aae",
            "2008bd2d85b78ee9eceef8bfcc614d0e9b21e32b81ee7a26cce87e8daa6255ff",
            "8d2871811ac42fa0420c2c42dc60ac92162b1b65eadd209e9dbc0d805237995f",
            "9d785edd936f761be3c59a4c6e695f1b275f13527e27c4574af3b1145c4a59e4",
            "b0b674a4dd210d6facb93efda00eff7f7cb3d993d76e909bedd019e813a764e7",
            "b6cf4b97c0ece72a5a5f9f4b6c03ffd78da9a37d95fd91c3ffd38f7d78165d19",
        }
        self.assertTrue(pending.issubset(required))


if __name__ == "__main__":
    unittest.main()
