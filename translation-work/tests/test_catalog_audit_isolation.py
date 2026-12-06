"""Display audits must not mutate accepted source identity or copy English into batches."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK))
from build import COVERAGE, coverage
from catalog import from_installation, missing_display
from crimson_ags import EXE, DisplayMode, Script, display_literals, script
from native_fixture import fixture
from toolkit import load, main
from workspace import canonical_json

CAPTION = "Synthetic fingerprint caption not in the source catalog."
SPRITE_DECOY = "This first argument must not be audited."
CLOSEUPS = ("ExamineCloseup", "ExamineCloseup2", "ShowInvCloseup", "ExaminePrint")


def append_external_caption(program, name):
    base = len(program.code)
    call = (36, 42, 6, 3, 0, 64, 3, 34, 3, 6, 3, 0, 64, 3, 34, 3,
            39, 2, 6, 3, len(program.imports), 33, 3, 35, 2, 5)
    fixups = program.fixups | {base + 4: 3, base + 11: 3, base + 20: 4}
    strings = program.strings | {base + 4: CAPTION, base + 11: SPRITE_DECOY}
    return Script(program.code + call, fixups, program.imports + [name],
                  program.exports, program.sections, strings)


def cli(root, *args):
    out, err = StringIO(), StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        status = main(args, root)
    return status, out.getvalue(), err.getvalue()


class DisplayAuditIsolationTests(unittest.TestCase):
    def test_all_four_wrappers_are_audit_only_and_capture_argument_one(self):
        program = Script((), {}, [], {}, [("Fixture.asc", 0)], {})
        for wrapper in CLOSEUPS:
            with self.subTest(wrapper=wrapper):
                sample = append_external_caption(program, wrapper)
                for mode in (DisplayMode.DIRECT, DisplayMode.CATALOG_WRAPPERS,
                             DisplayMode.CATALOG_LOCAL, DisplayMode.CATALOG_CUPBOARDS):
                    self.assertEqual(list(display_literals(sample, mode=mode)), [])
                call, = display_literals(sample, mode=DisplayMode.AUDIT)
                self.assertEqual(call[2:5], (wrapper, "messages", CAPTION))
                row = {"asset": "room1.crm", "key": f"Fixture.asc:42:{wrapper}:1", "EN": call[4]}
                self.assertEqual(missing_display([row], {}), {
                    sha256(CAPTION.encode("cp1252")).hexdigest(): [f"room1.crm#{row['key']}"],
                })

    def test_exact_installation_sync_is_stable_and_raw_audit_rows_are_rejected(self):
        raw = fixture()
        with TemporaryDirectory() as directory:
            root = Path(directory)
            game = root / "stock"
            game.mkdir()
            (game / EXE).write_bytes(raw)
            original_source = root / "accepted-fixture.json"
            audit_source = root / "private-audit-fixture.json"

            def parse_room(raw_script, offset):
                compiled, ending = script(raw_script, offset)
                return append_external_caption(compiled, "ShowInvCloseup"), ending

            with (patch("catalog.PRISTINE", sha256(raw).hexdigest()),
                  patch("catalog.inventory_names", return_value=[]),
                  patch("catalog.gui_text", return_value=[]),
                  patch("catalog.script", side_effect=parse_room)):
                original_source.write_bytes(from_installation(raw, mode=DisplayMode.DIRECT))
                status, _, stderr = cli(root, "extract", "--source-file", str(original_source))
                self.assertEqual((status, stderr), (0, ""))

                manifest, rows, _, _ = load(root)
                targets = {"Example %d": "Exemplo %d", "Fixture doorway": "Porta de teste"}
                self.assertEqual(set(targets), {row["EN"] for row in rows})
                payload = root / "translations.json"
                payload.write_bytes(canonical_json({
                    "catalog_sha256": manifest["catalog_sha256"],
                    "entries": [{"id": row["id"], "PTBR": targets[row["EN"]]} for row in rows],
                }))
                self.assertEqual(cli(root, "apply", str(payload))[0], 0)
                self.assertEqual(cli(root, "build")[0], 0)

                tracked = root / "translation-work/translations"
                accepted = {p: p.read_bytes() for p in tracked.iterdir() if p.is_file()}
                status, stdout, stderr = cli(root, "update-sources", "--game-root", str(game), "--dry-run")
                self.assertEqual((status, stderr), (0, ""))
                report = json.loads(stdout)
                self.assertEqual(report["from"], report["to"])
                self.assertEqual(report["counts"]["unchanged"], 2)
                self.assertEqual(report["counts"]["pending"], 0)
                for name in ("entries", "native", "affected_batches"):
                    self.assertEqual(report[name], [])

                status, stdout, stderr = cli(root, "audit-display", "--game-root", str(game))
                self.assertEqual((status, stderr), (1, ""))
                validation = json.loads(stdout)
                key = sha256(CAPTION.encode("cp1252")).hexdigest()
                self.assertEqual(validation["missing"], {key: ["room1.crm#room1.asc:42:ShowInvCloseup:1"]})
                self.assertNotIn(CAPTION, stdout)
                self.assertNotIn(SPRITE_DECOY, stdout)

                old_required = coverage(["Synthetic second requirement"])
                (root / COVERAGE).write_bytes(canonical_json(old_required))
                status, stdout, stderr = cli(root, "release-coverage", "--game-root", str(game))
                self.assertEqual((status, stderr), (0, ""))
                new_required = json.loads(stdout)
                self.assertIn(key, new_required["keys"])
                self.assertTrue(set(old_required["keys"]).issubset(new_required["keys"]))
                (root / COVERAGE).write_bytes(canonical_json(new_required))
                self.assertIn("2 chaves obrigatórias", cli(root, "verify-release")[2])

                audit_source.write_bytes(from_installation(raw, mode=DisplayMode.AUDIT))
                self.assertIn(CAPTION.encode(), audit_source.read_bytes())
                status, stdout, stderr = cli(root, "sync", "--source-file", str(audit_source))
                self.assertEqual(status, 1)
                self.assertIn("entrada exclusiva da auditoria", stderr)
                self.assertNotIn(CAPTION, stdout + stderr)
                self.assertEqual(accepted, {p: p.read_bytes() for p in accepted})
                self.assertTrue(all(CAPTION.encode() not in b for b in accepted.values()))

                batch = next(tracked.glob("batch-*.jsonl"))
                records = [json.loads(row) for row in batch.read_bytes().splitlines()]
                records[0]["key"] = "room1.asc:42:ShowInvCloseup:1"
                batch.write_bytes(b"".join(canonical_json(row) for row in records))
                status, stdout, stderr = cli(root, "check")
                self.assertEqual(status, 1)
                self.assertIn("entrada exclusiva da auditoria", stderr)


@unittest.skipUnless(os.environ.get("CRIMSON_QA_GAME_ROOT"), "original game not supplied")
class VerifiedInstallationIdentityTests(unittest.TestCase):
    def test_current_edition_retains_every_accepted_catalog_id(self):
        root = WORK.parent
        status, stdout, stderr = cli(root, "update-sources", "--game-root",
                                     os.environ["CRIMSON_QA_GAME_ROOT"], "--dry-run")
        self.assertEqual((status, stderr), (0, ""))
        r = json.loads(stdout)
        self.assertEqual(r["to"], "121d581f59100806ee2752fbd410b2e40ac35b5b57624cd5ac738fb568f0d961")
        self.assertEqual(r["from"], r["to"])
        self.assertEqual(r["counts"]["unchanged"], 15604)
        self.assertEqual(r["counts"]["pending"], 0)
        for name in ("entries", "native", "affected_batches"):
            self.assertEqual(r[name], [])

        game = Path(os.environ["CRIMSON_QA_GAME_ROOT"]) / EXE
        audited = json.loads(from_installation(game.read_bytes(), mode=DisplayMode.AUDIT))
        observed = {f"{row['asset']}#{row['key']}": row["EN"] for row in audited["records"]}
        prior_id = "game28.dta#Look_Items_mod.asc:1394:MyLateDisplay:1"
        audit_id = "game28.dta#GlobalScript.asc:10764:ExamineCloseup:1"
        self.assertEqual(observed[prior_id], observed[audit_id])
        _, rows, _, _ = load(root)
        accepted = {row["id"]: row for row in rows}
        self.assertEqual(accepted[prior_id]["EN"], observed[prior_id])
        self.assertTrue(accepted[prior_id]["PTBR"])
        self.assertNotIn(audit_id, accepted)


if __name__ == "__main__":
    unittest.main()
