"""Structural regressions for chapter-three fingerprint feedback."""

from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from crimson_ags import decode_tra


class ChapterThreeDisplayTests(unittest.TestCase):
    def test_field_captions_and_duplicate_tape_message(self):
        tra = decode_tra((ROOT.parent / "PTBR" / "PTBR.tra").read_bytes())
        by_hash = {sha256(k.encode("cp1252")).hexdigest(): v for k, v in tra.items()}
        profile = json.loads((ROOT / "tra-overrides.json").read_bytes())
        cases = (
            ("b0a2eb99128fd5762efd67ceff9d2e6cc765678bcc81c2db144da463150dbbe5",
             "room21.crm", "vidro da cristaleira"),
            ("541660fb40453135c0cd9ea0f263dd682826b5655db59ed315caa8b07222efbd",
             "room24.crm", "copo da Margot"),
            ("1cada39b1c317ab5908376c2dbfa1a686ee99d1dfe4753443b5a85c32b359bbc",
             "room29.crm", "copo do Albert"),
            ("e96a1c08f86fece820e1da4e4f8b06f6c1db0388ad46bd117229d755a113c2bc",
             "room12.crm", "fita adesiva"),
        )
        for h, room, noun in cases:
            with self.subTest(room=room, evidence=noun):
                self.assertIn(noun, by_hash[h])
                self.assertIn("impressão digital", by_hash[h])
                self.assertEqual(profile["sha256:" + h]["resource"], room)
                self.assertEqual(profile["sha256:" + h]["text"], by_hash[h])
        self.assertIn("coberta de pó", by_hash[cases[-1][0]])

    def test_held_evidence_uses_single_double_and_partial_prints(self):
        tra = decode_tra((ROOT.parent / "PTBR" / "PTBR.tra").read_bytes())
        by_hash = {sha256(k.encode("cp1252")).hexdigest(): v for k, v in tra.items()}
        partial = by_hash["18556f03e7db22a46e9823a9a37f63618cbde63d4e32af229979413e26dc0cd8"]
        double = by_hash["31b7c4d2980986e1f42421c30cb90512001d480bc4e0b852edd9ee62d3fb9713"]
        unpowdered = by_hash["7050290449a9cc3bff3abc78170db9643efae9e53ef8b55b053e32a436160dc4"]
        self.assertIn("digital parcial", partial)
        self.assertIn("amêndoa confeitada", partial)
        self.assertIn("dois pedaços de fita", double)
        self.assertIn("cada impressão digital coberta de pó", double)
        self.assertNotIn("pó", unpowdered)


if __name__ == "__main__":
    unittest.main()
