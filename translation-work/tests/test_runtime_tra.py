"""Exercise the runtime-only translation records without proprietary fixtures."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from build import override_entries
from crimson_ags import decode_tra


class RuntimeTraTests(unittest.TestCase):
    def test_anchor_resolves_with_only_existing_tra(self):
        original = "Fixture runtime-only dialogue."
        key = "sha256:" + sha256(original.encode("cp1252")).hexdigest()
        row = {
            "previous": None, "text": "Texto localizado.", "resource": "room42.crm",
            "section": "room42.asc", "operand": 11,
        }
        profile = json.dumps({key: row}).encode()
        self.assertEqual(override_entries(profile, {original: "old"}), {original: row})
        with self.assertRaisesRegex(ValueError, "ausente"):
            override_entries(profile, {original.upper(): "old"})
        with self.assertRaisesRegex(ValueError, "executável original"):
            override_entries(profile, pristine=b"not the original game")
        with self.assertRaisesRegex(ValueError, "inválida"):
            override_entries(json.dumps({key: row | {"resource": "private.ags"}}).encode())

    def test_release_contains_the_runtime_clue_translations(self):
        source = (ROOT / "tra-overrides.json").read_bytes()
        tra = decode_tra((ROOT.parent / "PTBR" / "PTBR.tra").read_bytes())
        expected = {
            "3dd59979d8a3c220b5074cbd6e8772dd90c55ec98282cd18a8251672edbff69a",
            "984855b3804774a3db63171b2c808031b0786b1e805c0ffbe2f26a873fdda04f",
            "a129ece6bcc87bdb6c4b61f5f5c517179beb7d747d59b7ef50c13a46401b2fbe",
            "e0352c16688c912a989733da803163d25bb6743d831f390008dcc18bce5a72d3",
        }
        matches = {
            sha256(key.encode("cp1252")).hexdigest()
            for key, row in override_entries(source, tra).items()
            if row.get("resource") and tra[key] == row["text"]
        }
        self.assertLessEqual(expected, matches)


if __name__ == "__main__":
    unittest.main()
