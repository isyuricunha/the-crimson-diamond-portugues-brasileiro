"""Exercise the display-only translation jump and packaged PT-BR text."""

from hashlib import sha256
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from chapter1_display import SITES, trampoline
from crimson_ags import ARG_COUNTS, decode_tra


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


if __name__ == "__main__":
    unittest.main()
