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
        self.assertGreaterEqual(result["graphic_assets_total"], 13)
        self.assertGreaterEqual(result["observed_in_game"], 3)
        self.assertGreaterEqual(result["asset_only"], 10)
        self.assertEqual(result["graphic_assets_total"],
                         result["observed_in_game"] + result["asset_only"])
        self.assertTrue(any(row["sprite"] == 7907 and "Guest Bedroom 1" in row["EN"]
                            for row in result["entries"]))
        topbar = {7606: "Save Game", 7613: "Save Game",
                  7607: "Load Game", 7609: "Load Game",
                  7602: "Inventory", 7608: "Inventory",
                  7604: "Notebook", 7611: "Notebook"}
        by_sprite = {row["sprite"]: row for row in result["entries"]}
        for sprite, label in topbar.items():
            self.assertEqual(by_sprite[sprite]["EN"], label)
            self.assertIn("gameplay top bar", by_sprite[sprite]["context"])
        self.assertEqual(by_sprite[7608]["evidence"], "gameplay")
        self.assertEqual(result["graphic_assets_applied"], result["graphic_assets_total"])
        self.assertEqual(result["graphic_assets_pending"], 0)
        self.assertEqual(result["text_pending"], 0)
        self.assertGreater(result["localized_gameplay_verified"], 0)
        self.assertIn("Ajuda e atalhos", by_sprite[3722]["PTBR"])
        self.assertTrue(by_sprite[3722]["localized_gameplay_verified"])
        for sprite in range(6117,6125):
            self.assertTrue(by_sprite[sprite]["PTBR"].startswith("Julia Minamata"))
        self.assertEqual(by_sprite[6124]["PTBR"], "Julia Minamata\napresenta")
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
