"""Tests for graphical localization backlog, separate from TRA coverage."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from graphics_catalog import PATH, graphics_pending


class GraphicsCatalogTests(unittest.TestCase):
    def test_real_catalog_distinguishes_gameplay_and_asset_evidence(self):
        root = Path(__file__).resolve().parents[2]
        result = graphics_pending(root)
        self.assertGreaterEqual(result["graphic_assets_pending"], 13)
        self.assertGreaterEqual(result["observed_in_game"], 3)
        self.assertGreaterEqual(result["asset_only"], 10)
        self.assertEqual(result["graphic_assets_pending"],
                         result["observed_in_game"] + result["asset_only"])
        self.assertTrue(any(row["sprite"] == 7907 and "Guest Bedroom 1" in row["EN"]
                            for row in result["entries"]))
        self.assertFalse(result["source_verified"])

    def test_duplicate_and_unverified_source_rejected(self):
        root = Path(__file__).resolve().parents[2]
        doc = json.loads((root / PATH).read_bytes())
        with TemporaryDirectory() as folder:
            path = Path(folder)
            target = path / PATH
            target.parent.mkdir()
            doc["entries"].append(doc["entries"][0])
            target.write_text(json.dumps(doc), encoding="utf-8")
            with self.assertRaises(ValueError):
                graphics_pending(path)
        with self.assertRaises(ValueError):
            graphics_pending(root, b"not the original")


if __name__ == "__main__":
    unittest.main()
