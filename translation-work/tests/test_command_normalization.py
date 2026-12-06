"""Structural regression tests for the exact-command AGS trampoline."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from command_normalization import command_rules, trampoline, ORIGINAL, SITE
from crimson_ags import ARG_COUNTS


class CommandNormalizationTests(unittest.TestCase):
    def test_rule_scope(self):
        rules = command_rules()
        self.assertEqual(rules["abrir a porta oeste"], "open west door")
        self.assertEqual(rules["fechar a porta da esquerda"], "close left door")
        self.assertEqual(rules["abrir a porta da direita"], "open right door")
        self.assertEqual(rules["feche porta a leste"], "close east door")
        self.assertEqual(rules["ir para o sul"], "ww south")
        self.assertEqual(rules["caminhar ao norte"], "ww north")
        self.assertEqual(rules["andar para leste"], "ww east")
        self.assertEqual(rules["va para o oeste"], "ww west")
        self.assertEqual(rules["abrir a porta do lavabo"], "open bathroom door")
        self.assertEqual(rules["abrir as portas de vidro"], "open glass-paned doors")
        self.assertEqual(rules["feche a porta de vidro"], "close glass-paned door")
        self.assertEqual(rules["olhar bau azul"], "look blue trunk")
        self.assertEqual(rules["abrir o bau verde"], "open green trunk")
        self.assertEqual(rules["olhar dentro do bau de viagem azul"], "look in blue trunk")
        self.assertEqual(rules["abrir a porta rosa"], "open boudoir door")
        self.assertEqual(rules["feche a porta rosa"], "close boudoir door")
        self.assertEqual(rules["pegar o mapa da hospedaria"], "take lodge map")
        self.assertEqual(rules["escutar com um copo"], "listen with glass")
        self.assertEqual(rules["puxar a válvula do chuveiro"], "pull shower valve")
        self.assertEqual(rules["despejar água no gelo"], "pour water on ice")
        self.assertEqual(rules["esfregar a amostra do rio na placa de risco"], "rub river sample on plate")
        self.assertEqual(rules["colocar o gelo na caneca"], "put ice in mug")
        self.assertEqual(rules["trancar nessa ao carrinho de mão"], "padlock Nessa to wheelbarrow")
        self.assertNotIn("no", rules)
        self.assertNotIn("não", rules)
        self.assertNotIn("olhar porta azul", rules)
        self.assertNotIn("olhar vidro", rules)
        self.assertNotIn("ir para o quarto", rules)
        self.assertNotIn("abrir a porta", rules)
        self.assertNotIn("open west door", rules)

    def test_emitted_control_flow_and_arguments(self):
        rules = command_rules()
        base, imports, string_start = 300000, 5000, 1000000
        code, blob, fixups = trampoline(base, imports, string_start, rules)
        fixups = dict(fixups)
        # Independent lightweight interpreter of this bounded instruction subset;
        # actual AGS execution is verified separately in gameplay.
        def run(command):
            ax, stack, args, obj, argc, pc = command, [], [], None, 0, 0
            parsed = []
            for _ in range(len(code)):
                op = code[pc]
                n = ARG_COUNTS[op]
                operands = code[pc+1:pc+1+n]
                nxt = pc+n+1
                if op == 6:
                    self.assertEqual(operands[0],3)
                    ax = operands[1]
                    if fixups.get(base+pc+2)==3:
                        start = ax-string_start
                        ax=blob[start:blob.index(b"\0",start)].decode("cp1252")
                elif op==29:
                    stack.append(ax)
                elif op==30:
                    ax=stack.pop()
                elif op==34:
                    args.append(ax)
                elif op==35:
                    del args[-operands[0]:]
                elif op==45:
                    obj=ax
                elif op==39:
                    argc=operands[0]
                elif op==33:
                    self.assertEqual(len(args),argc)
                    if ax==imports:
                        self.assertEqual(args[0],0)
                        ax=int(obj.casefold()!=args[1].casefold())
                    elif ax==89:
                        parsed.append(args[0])
                        ax=0
                    else:
                        self.fail(f"Unexpected call: {ax}")
                    obj=None
                elif op==64:
                    self.assertIsInstance(ax,str)
                elif op==70:
                    if ax: nxt+=operands[0]
                elif op==31:
                    nxt+=operands[0]
                else:
                    self.fail(f"Unexpected opcode: {op}")
                if nxt==SITE+len(ORIGINAL)-base:
                    self.assertEqual(stack,[])
                    self.assertEqual(args,[])
                    self.assertEqual(len(parsed),1)
                    return parsed[0]
                self.assertTrue(0<=nxt<len(code))
                pc=nxt
            self.fail("Trampoline did not return")
        for source,target in rules.items():
            with self.subTest(source=source):
                self.assertEqual(run(source),target)
                self.assertEqual(run(source.upper()),target)
                self.assertEqual(run(source.capitalize()),target)
        for original in ("open west door","abrir a porta","ver tamanhos",
                         "olhar dentro da gaveta","abrir porta oeste agora",
                         "perguntar sobre abrir porta oeste","ir para o quarto","perguntar sobre diamante",
                         "não","no","copo da Margot","testamento falso","palavra desconhecida"):
            self.assertEqual(run(original),original)


if __name__=="__main__":
    unittest.main()
