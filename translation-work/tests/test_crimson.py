import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from hashlib import sha256

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from build import build, verify
from catalog import SOURCE, SOURCE_BUILD, dialogue_context, translation_catalog
from crimson_ags import PATCH, Script, archive, decode_tra, display_literals, encode_tra, game_header, scripts, room_blocks, room_names
from native_fixture import fixture
from sources import installation, update
from toolkit import apply, load, source_checks
import transactions as txn
from workspace import canonical_json


def source(*items):
    return canonical_json({"schema": 1, "source_build": SOURCE_BUILD,
        "resources": {"game28.dta": "a"*64, "room1.crm": "b"*64},
        "records": [{"key": key, "EN": value, "asset": "room1.crm", "row": i,
                     "context": ctx, "category": "dialogue"}
                    for i, (key, value, ctx) in enumerate(items)]})


class NativeTests(unittest.TestCase):
    def test_real_format_round_trip(self):
        files = archive(fixture())
        self.assertEqual(game_header(files["game28.dta"]), "3.6.1.25")
        blocks = room_blocks(files["room1.crm"])
        self.assertEqual(list(room_names(blocks)), [("hotspot:hFixtureDoor", 1, "Fixture doorway")])
        program, = scripts(blocks[7])
        unit, = display_literals(program)
        self.assertEqual(unit[4], "Example %d")
        sample = {unit[4]: "Ação %d é possível"}
        binary = encode_tra(sample)
        self.assertEqual(decode_tra(binary), sample)
        self.assertEqual(encode_tra(decode_tra(binary)), binary)
        for malformed in (binary[:-1], binary + b"\0", b"bad"):
            with self.assertRaises(ValueError):
                decode_tra(malformed)
        with self.assertRaises(ValueError):
            archive(fixture()[:-1])
        with self.assertRaises(ValueError):
            encode_tra({"Fixture": "é"*1023})
        with self.assertRaises(UnicodeError):
            encode_tra({"Fixture": "日本"})

    def test_audit_finds_managed_string_passed_to_display_wrapper(self):
        line = "To move Nancy, you can click the 'feet' icon on your target destination."
        code = (36, 3573, 6, 3, 40, 34, 3, 6, 3, 0, 64, 3, 34, 3,
                39, 2, 6, 3, 0, 33, 3, 35, 2, 5)
        program = Script(code, {9: 3, 18: 4}, ["MyLateDisplay"], {}, [("room21.asc", 0)], {9: line})
        self.assertEqual(list(display_literals(program)), [])
        unit, = display_literals(program, include_wrappers=True)
        self.assertEqual(unit[1:5], (3573, "MyLateDisplay", "messages", line))

    def test_audit_reads_local_display_calls_from_the_stack(self):
        code = (36, 4650, 6, 3, 40, 29, 3, 6, 3, 0, 64, 3, 29, 3,
                6, 3, 0, 23, 3, 2, 1, 8, 5)
        program = Script(code, {9: 3, 16: 2}, [], {0: "MyLateDisplay$2"},
                         [("GlobalScript.asc", 0)], {9: "Jack is here."})
        self.assertEqual(list(display_literals(program, include_wrappers=True)), [])
        unit, = display_literals(program, include_wrappers=True, include_local=True)
        self.assertEqual(unit[1:5], (4650, "MyLateDisplay", "messages", "Jack is here."))

    def test_cupboard_audit_extracts_only_the_two_display_parameters(self):
        from crimson_ags import CUPBOARD_DISPLAY_ARGUMENTS
        for name, positions in CUPBOARD_DISPLAY_ARGUMENTS.items():
            count = max(positions) + 1
            code = [36, 899]
            fixups, strings = {}, {}
            for index in reversed(range(count)):
                code.extend([6, 3, index])
                fixups[len(code)-1] = 3
                strings[len(code)-1] = f"argument {index}"
                code.extend([64, 3, 34, 3])
            code.extend([39, count, 6, 3, 0])
            fixups[len(code)-1] = 4
            code.extend([33, 3, 35, count, 5])
            program = Script(tuple(code), fixups, [name], {},
                             [("room21.asc", 0)], strings)
            self.assertEqual(list(display_literals(program, include_wrappers=True)), [])
            visible = list(display_literals(program, include_wrappers=True,
                                            include_cupboards=True))
            self.assertEqual([row[4] for row in visible],
                             [f"argument {index}" for index in positions])

    def test_speaker_does_not_set_referent(self):
        context = dialogue_context(("import", "player"), "fixture.asc")
        self.assertEqual(context["speaker"]["gender"], "feminine")
        self.assertEqual(context["referent"]["certainty"], "unknown")
        self.assertEqual(dialogue_context(("import", "cUnknown"), "fixture.asc")
                         ["speaker"]["certainty"], "unknown")


class DiscoveryTests(unittest.TestCase):
    def test_translation_catalog_adds_one_editable_row_per_new_key(self):
        baseline = [{"key": "one", "EN": "Known"}, {"key": "two", "EN": "Known"}]
        extra = [{"key": "three", "EN": "New"}, {"key": "four", "EN": "New"}]
        with patch("catalog.from_installation", side_effect=[
            canonical_json({"records": baseline}),
            canonical_json({"records": [*baseline, *extra]}),
            canonical_json({"records": [*baseline, *extra]}),
            canonical_json({"records": [*baseline, *extra]}),
        ]):
            saved = json.loads(translation_catalog(b"fixture"))
        self.assertEqual(saved["records"], [*baseline, extra[0]])

    def test_no_installation_and_multiple_candidates(self):
        with patch("sources.candidates", return_value=iter(())):
            with self.assertRaisesRegex(ValueError, "--game-root"):
                installation(None)
        with TemporaryDirectory() as folder:
            root = Path(folder)
            from sources import EXE
            paths = [root/"game one",root/"game two"]
            data = b"verified fixture"
            for path in paths:
                path.mkdir()
                (path/EXE).write_bytes(data)
            with patch("sources.PRISTINE", sha256(data).hexdigest()):
                with patch("sources.candidates", return_value=iter(paths)):
                    with self.assertRaisesRegex(ValueError, "única"):
                        installation(None)
                self.assertEqual(installation(paths[0])[1],data)
                with patch("sources.candidates", return_value=iter(paths[1:])):
                    self.assertEqual(installation(None)[0].parent,paths[1].resolve())

    def test_wrong_edition_and_missing_file(self):
        from catalog import from_installation
        with self.assertRaisesRegex(ValueError, "executável não reconhecido"):
            from_installation(b"modified")
        with TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "instalação inválida"):
                installation(Path(folder))


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(prefix="crimson fixture ")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def sync(self, data, *, dry=False):
        before = load(self.root) if (self.root/"translation-work/translations/manifest.json").exists() else None
        if dry:
            return update(self.root, data, before, 2, True)
        with txn.lock(self.root):
            return update(self.root, data, before, 2, False)

    def apply(self, targets):
        manifest, records, _, _ = load(self.root)
        payload = self.root / "payload.json"
        payload.write_bytes(canonical_json({"catalog_sha256": manifest["catalog_sha256"],
            "entries": [{"id": row["id"], "PTBR": value} for row, value in zip(records, targets)]}))
        return apply(self.root, payload)

    def test_gate_and_stale_output(self):
        self.sync(source(("a", "Example %d", {})))
        with self.assertRaisesRegex(ValueError, "pendentes"):
            build(self.root, load, source_checks)
        self.assertFalse((self.root/"PTBR").exists())
        self.apply(["Ação %d"])
        receipt = build(self.root, load, source_checks)
        self.assertEqual(verify(self.root, load, source_checks), receipt)
        binary = self.root / "PTBR" / PATCH
        self.assertEqual(decode_tra(binary.read_bytes()), {"Example %d":"Ação %d"})
        valid = binary.read_bytes()
        binary.write_bytes(valid + b"tampered")
        with self.assertRaisesRegex(ValueError, "alterada"):
            verify(self.root, load, source_checks)
        binary.write_bytes(valid)
        self.sync(source(("a", "New example %d", {})))
        self.assertEqual(binary.read_bytes(), valid)
        with self.assertRaisesRegex(ValueError, "pendentes"):
            verify(self.root, load, source_checks)

    def test_sync_overwritten_en_and_rollback(self):
        first = source(("a","One",{}), ("b","Two",{}), ("c","Three",{}))
        self.sync(first)
        self.apply(["Um", "Dois", "Três"])
        second = source(("c","Three",{}), ("b","Two revised",{}), ("d","Four",{}), ("a","One",{}))
        en = self.root/"EN"/SOURCE
        en.write_bytes(second)
        self.assertEqual(self.sync(second,dry=True)["counts"]["invalidated"],1)
        self.assertEqual(en.read_bytes(),second)
        report = self.sync(second)
        self.assertEqual(report["counts"]["preserved"],2)
        self.assertEqual(report["counts"]["pending"],2)
        self.assertEqual(self.sync(second)["written"],[])
        with txn.lock(self.root):
            txn.rollback(self.root)
        self.assertEqual(en.read_bytes(),first)
        self.assertEqual([row["PTBR"] for row in load(self.root)[1]], ["Um","Dois","Três"])

    def test_incomplete_source_cannot_delete_resource(self):
        initial = json.loads(source(("a","Example",{})))
        initial["resources"]["room2.crm"]="c"*64
        self.sync(canonical_json(initial))
        accepted = (self.root/"EN"/SOURCE).read_bytes()
        with self.assertRaisesRegex(ValueError,"room2.crm"):
            self.sync(source(("a","Example revised",{})))
        self.assertEqual((self.root/"EN"/SOURCE).read_bytes(), accepted)

    def test_duplicate_native_key_requires_consistent_translation(self):
        self.sync(source(("a","Example",{}),("b","Example",{})))
        self.apply(["Origem","Exemplo"])
        with self.assertRaisesRegex(ValueError, "mesma chave"):
            build(self.root,load,source_checks)
        self.assertFalse((self.root/"PTBR").exists())
