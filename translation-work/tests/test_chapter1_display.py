"""Exercise the display-only translation jump and packaged PT-BR text."""

from hashlib import sha256
from pathlib import Path
import os
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from chapter1_display import SITES, trampoline
from crimson_ags import ARG_COUNTS, archive, decode_tra, room_blocks, scripts
from sources import installation


class ChapterOneDisplayTests(unittest.TestCase):
    def test_lookup_only_replaces_the_display_argument(self):
        initial, import_id = 22000, 2470
        sites = [row[0] for row in SITES]
        tail, fixups, entry = trampoline(sites, initial, import_id)
        translator = {"demo-cabinet": "o armário", "demo-door": "porta do toucador"}
        for site in sites:
            for label in ("demo-cabinet", "demo-door", "unregistered", "", None):
                with self.subTest(site=site, label=label):
                    steps = []
                    regs = {3: label, 4: "unrelated VM register"}
                    real_stack = ["earlier caller parameter"]
                    original = list(real_stack)
                    pc = site + 2 + entry[site][1]
                    argc = 0
                    while pc != site + 2:
                        self.assertLess(len(steps), 12)
                        steps.append(pc)
                        offset = pc - initial
                        self.assertTrue(0 <= offset < len(tail))
                        op = tail[offset]
                        args = tail[offset + 1:offset + 1 + ARG_COUNTS[op]]
                        next_pc = pc + len(args) + 1
                        if op == 28:
                            if regs[3] is None:
                                next_pc += args[0]
                        elif op == 34:
                            real_stack.append(regs[args[0]])
                        elif op == 35:
                            del real_stack[-args[0]:]
                        elif op == 39:
                            argc = args[0]
                        elif op == 6:
                            self.assertEqual(fixups[pc + 2], 4)
                            regs[args[0]] = args[1]
                        elif op == 33:
                            self.assertEqual((argc, regs[args[0]]), (1, import_id))
                            value = real_stack[-1]
                            self.assertIsNotNone(value)
                            regs[3] = translator.get(value, value)
                        elif op == 31:
                            next_pc += args[0]
                        else:
                            self.fail(f"Unexpected opcode: {op}")
                        pc = next_pc
                    self.assertEqual(real_stack, [*original, translator.get(label, label)])
                    self.assertEqual(regs[4], "unrelated VM register")
        self.assertEqual(len(fixups), 5)

    def test_packaged_captions_and_format_insertion(self):
        tra = decode_tra((ROOT.parent / "PTBR" / "PTBR.tra").read_bytes())
        source_hash = lambda key: sha256(key.encode("cp1252")).hexdigest()
        localized = {source_hash(k): v for k, v in tra.items()}
        intro = "7ced0a47d605d16855356f8c72b275e48921cca535322d90c45927dd8c6e4bd0"
        armario = "928ae8cdaf7937ae8a8b70b6a9e13deeb5c67e7f23a5913272efba40ff7064eb"
        toucador = "d8324800275f22607de41ed776e05bff2cf9982b77c4af81449a986ba947c61a"
        banheiro = "016f9e3ab6a47f96fc7edcd4da9516e58798204d0f8f150ecf8492763607dff1"
        self.assertEqual(localized[intro], "Museu Real do Canadá. Toronto, Ontário.")
        for call, _, fmt in SITES:
            self.assertEqual(localized[fmt].count("%s"), 1)
            if call == 17635:
                self.assertEqual(localized[fmt] % localized[armario], "Você abre o armário.")
            else:
                self.assertIn("(porta do toucador)", localized[fmt] % localized[toucador])
                self.assertIn("(porta do banheiro privativo)", localized[fmt] % localized[banheiro])


    def test_hallway_eavesdropping_uses_the_localized_door_label(self):
        tra = decode_tra((ROOT.parent / "PTBR" / "PTBR.tra").read_bytes())
        localized = {sha256(k.encode("cp1252")).hexdigest(): v for k, v in tra.items()}
        powder_room = "8879fa42af7c3dc6d86bb44b1db75088ceb4d6a4d864a6b86ca0a279c1d5ea3a"
        no_voices = "62bf22173ef36cffbd26c3c40c355587f5b8402762fc4abf90994e94ca611d94"
        self.assertEqual(localized[no_voices] % localized[powder_room],
                         "Mesmo com o copo, você não ouve vozes do outro lado (porta do lavabo).")

    @unittest.skipUnless(os.environ.get("CRIMSON_QA_GAME_ROOT"), "verified stock installation unavailable")
    def test_all_stock_eavesdropping_door_arguments_have_localized_labels(self):
        assets = archive(installation(Path(os.environ["CRIMSON_QA_GAME_ROOT"]))[1])
        tra = decode_tra((ROOT.parent / "PTBR" / "PTBR.tra").read_bytes())
        labels = set()
        calls = 0
        hallway = False
        for asset, data in assets.items():
            if asset != "game28.dta":
                if not re.fullmatch(r"room[0-9]+[.]crm", asset):
                    continue
                data = room_blocks(data).get(7, b"")
            for unit in scripts(data):
                for pc, fixup in unit.fixups.items():
                    if fixup != 4 or unit.imports[unit.code[pc]] not in ("EavesGlass", "EavesGlassNON"):
                        continue
                    calls += 1
                    # This build passes the door label as argument 3 of both
                    # five-argument handlers. The import is 27 words after it.
                    self.assertEqual(unit.code[pc - 4:pc], (39, 5, 6, 3))
                    self.assertEqual(unit.code[pc + 1:pc + 5], (33, 3, 35, 5))
                    operand = pc - 27
                    self.assertEqual(unit.fixups.get(operand), 3)
                    self.assertEqual(unit.code[operand - 2:operand], (6, 3))
                    self.assertEqual(unit.code[operand + 1:operand + 5], (64, 3, 34, 3))
                    source = unit.strings[operand]
                    labels.add(source)
                    digest = sha256(source.encode("cp1252")).hexdigest()
                    self.assertTrue(tra.get(source, "").startswith("porta "), (asset, pc, digest))
                    if asset == "room33.crm" and pc == 1807:
                        self.assertEqual(digest, "8879fa42af7c3dc6d86bb44b1db75088ceb4d6a4d864a6b86ca0a279c1d5ea3a")
                        self.assertEqual(tra[source], "porta do lavabo")
                        hallway = True
        self.assertTrue(hallway)
        self.assertEqual((calls, len(labels)), (53, 21))


if __name__ == "__main__":
    unittest.main()
