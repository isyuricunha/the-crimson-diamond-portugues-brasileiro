"""Structural regression tests for the exact-command AGS trampoline."""
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from command_normalization import (
    DEPARTING, GET_ROOM, INTERVIEW_ACTIVE, ORIGINAL, PLAYER, QUIZ_SITE, SITE,
    command_rules, prior_command_rules, quiz_navigation_rules, trampoline,
)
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

    def test_field_rules_are_room_scoped(self):
        rules = command_rules()
        self.assertEqual(rules["abrir porta lateral"], (49, "open side door"))
        self.assertEqual(rules["abrir caixa"], (49, "open tacklebox"))
        self.assertEqual(rules["examinar tronco"], (45, "examine log"))
        self.assertEqual(rules["pedir digital a nessa"], (17, "ask Nessa for fingerprint"))
        self.assertEqual(rules["pedir impressão digital à nessa"], (17, "ask Nessa for fingerprint"))
        self.assertEqual(rules["pedir impressao digital para nessa"], (17, "ask Nessa for fingerprint"))
        for bare in ("caixa", "tronco", "lateral", "open box", "examine log", "open side door",
                     "pedir", "pedir digital", "pedir digital a margot", "ask for fingerprint",
                     "ask nessa for fingerprint"):
            self.assertNotIn(bare, rules)

    def test_chapters_four_and_five_require_the_original_scene(self):
        rules = command_rules()
        cases = {
            "descer escada": (51, "climb down ladder"),
            "desça pela escada": (51, "climb down ladder"),
            "desca a escada": (51, "climb down ladder"),
            "examinar liquido": (45, "examine liquid"),
            "examine o líquido": (45, "examine liquid"),
            "pegar botao": (42, "take button"),
            "pegue o botão": (42, "take button"),
            "examinar parede": (42, "examine wall"),
            "examine a parede": (42, "examine wall"),
        }
        for source, native in cases.items():
            self.assertEqual(rules[source], native)
        for ambiguous in ("descer", "líquido", "botão", "parede", "examinar botão",
                          "pegar o botão do painel", "cheirar simbolo",
                          "climb up ladder"):
            self.assertNotIn(ambiguous, rules)

    def test_mine_and_final_navigation_use_their_own_input_scopes(self):
        normal = command_rules()
        quiz = quiz_navigation_rules()
        self.assertEqual(normal["cavar com pazinha"], (74, "dig with trowel"))
        self.assertEqual(normal["entrar na mina"], (74, "enter mine"))
        self.assertEqual(normal["passar"], (60, "pass", "interview"))
        self.assertEqual(quiz["pular"], (21, "skip"))
        for value in ("no", "pass", "skip", "dormir", "sim", "não",
                      "dig with trowel", "enter mine"):
            self.assertNotIn(value, normal)
            self.assertNotIn(value, quiz)
        self.assertNotIn("pular", normal)
        self.assertNotIn("passar", quiz)

    def test_recover_old_and_new_rules_for_binary_maintenance(self):
        stock = SimpleNamespace(code=(0,) * 100,
                                imports=[PLAYER, GET_ROOM, INTERVIEW_ACTIVE, DEPARTING])
        current_rules = {"abrir porta oeste": "open west door",
                         "abrir caixa": (49, "open tacklebox"),
                         "examinar tronco": (45, "examine log"),
                         "passar": (60, "pass", "interview")}
        for rules in ({"abrir porta oeste": "open west door"}, current_rules):
            with self.subTest(rules=rules):
                tail, blob, fixes = trampoline(len(stock.code), 4, 200, rules, (0, 1),
                                                state_imports=(2, 3))
                code = stock.code + tail
                literals = {}
                for position, kind in fixes:
                    if kind == 3:
                        start = code[position] - 200
                        literals[position] = blob[start:blob.index(b"\0", start)].decode("cp1252")
                current = SimpleNamespace(strings=literals, code=code)
                self.assertEqual(prior_command_rules(stock, current), rules)

    def test_emitted_control_flow_and_arguments(self):
        rules = command_rules()
        base, imports, string_start = 300000, 5000, 1000000
        player_id, room_fn = 995, 812
        interview, departing = 2068, 2053
        current_site = SITE
        code, blob, fixups = trampoline(base, imports, string_start, rules, (player_id, room_fn),
                                        state_imports=(interview, departing))
        fixups = dict(fixups)
        # Independent lightweight interpreter of this bounded instruction subset;
        # actual AGS execution is verified separately in gameplay.
        def run(command, room=12, active=0, leaving=0):
            variables = {interview: active, departing: leaving}
            initial = {2: "original MAR", 4: "original BX", 6: "original OP"}
            regs = {**initial, 3: command}
            player = object() if room is not None else None
            stack, args, argc, pc = [], [], 0, 0
            parsed, reads = [], []
            for _ in range(len(code)):
                op = code[pc]
                n = ARG_COUNTS[op]
                operands = code[pc+1:pc+1+n]
                nxt = pc+n+1
                if op == 6:
                    reg, value = operands
                    if fixups.get(base+pc+2) == 3:
                        start = value - string_start
                        value = blob[start:blob.index(b"\0", start)].decode("cp1252")
                    regs[reg] = value
                elif op == 7:
                    self.assertIn(regs[2], variables)
                    regs[operands[0]] = variables[regs[2]]
                elif op == 15:
                    dst, src = operands
                    regs[dst] = int(regs[dst] == regs[src])
                elif op == 29:
                    stack.append(regs[operands[0]])
                elif op == 30:
                    regs[operands[0]] = stack.pop()
                elif op == 34:
                    args.append(regs[operands[0]])
                elif op==35:
                    del args[-operands[0]:]
                elif op == 45:
                    regs[6] = regs[operands[0]]
                elif op == 48:
                    self.assertEqual(regs[2], player_id)
                    regs[operands[0]] = player
                elif op == 39:
                    argc = operands[0]
                elif op == 33:
                    self.assertEqual(fixups[base+pc-1], 4)
                    self.assertEqual(len(args), argc)
                    external = regs[operands[0]]
                    if external == imports:
                        self.assertEqual(args[0], 0)
                        regs[3] = int(regs[6].casefold() != args[1].casefold())
                    elif external == room_fn:
                        self.assertIsNotNone(player)
                        self.assertIs(regs[6], player)
                        reads.append(room)
                        regs[3] = room
                    elif external == 89:
                        parsed.append(args[0])
                        regs[3] = 0
                    else:
                        self.fail(f"Unexpected call: {external}")
                elif op == 64:
                    self.assertIsInstance(regs[operands[0]], str)
                elif op == 70:
                    if regs[3]:
                        nxt += operands[0]
                elif op == 28:
                    if not regs[3]:
                        nxt += operands[0]
                elif op==31:
                    nxt+=operands[0]
                else:
                    self.fail(f"Unexpected opcode: {op}")
                if nxt == current_site + len(ORIGINAL) - base:
                    self.assertEqual(stack,[])
                    self.assertEqual(args,[])
                    self.assertEqual(len(parsed), 1)
                    self.assertEqual(regs[2], initial[2])
                    self.assertEqual(regs[4], initial[4])
                    self.assertLessEqual(len(reads), 1)
                    return parsed[0]
                self.assertTrue(0<=nxt<len(code))
                pc=nxt
            self.fail("Trampoline did not return")
        for source, target in rules.items():
            with self.subTest(source=source):
                if isinstance(target, tuple):
                    room, native, *state = target
                    active = int(bool(state))
                    self.assertEqual(run(source, room, active), native)
                    self.assertEqual(run(source.upper(), room, active), native)
                    if state:
                        self.assertEqual(run(source, room, 0, 0), source)
                        self.assertEqual(run(source, room, 1, 1), source)
                        self.assertEqual(run(source, room, 2, 0), source)
                        self.assertEqual(run(source, 21, 1, 0), source)
                    for another_room in (11, 42, 45, 51):
                        if another_room != room:
                            self.assertEqual(run(source, another_room), source)
                    self.assertEqual(run(source, None), source)
                else:
                    self.assertEqual(run(source), target)
                    self.assertEqual(run(source.upper()), target)
                    self.assertEqual(run(source.capitalize()), target)
        for original in ("open west door","abrir a porta","ver tamanhos",
                         "olhar dentro da gaveta","abrir porta oeste agora",
                         "perguntar sobre abrir porta oeste","ir para o quarto","perguntar sobre diamante",
                         "não","no","copo da Margot","testamento falso","palavra desconhecida",
                         "OPEN SIDE DOOR", "open box", "open icebox", "open box of flypaper",
                         "EXAMINE LOG", "abrir caixa agora", "abrir a caixa de pesca",
                         "ask for fingerprint", "ask Nessa for fingerprint", "pedir digital a Albert",
                         "perguntar sobre digitais", "pedir ajuda", "pedir digital a nessa agora"):
            self.assertEqual(run(original),original)
        for room, original in ((51, "climb down ladder"), (51, "climb up ladder"),
                               (45, "examine liquid"), (42, "take button"), (42, "examine wall")):
            self.assertEqual(run(original, room), original)
        for answer in ("NO", "no", "PASS", "pass", "NÃO", "não", "NAO", "sim", "skip", "dormir"):
            for state in ((0, 0), (1, 0), (1, 1)):
                self.assertEqual(run(answer, 60, *state), answer)
        self.assertEqual(run("pular", 21), "pular")

        current_site = QUIZ_SITE
        quiz = quiz_navigation_rules()
        code, blob, fixups = trampoline(base, imports, string_start, quiz, (player_id, room_fn),
                                        site=current_site)
        fixups = dict(fixups)
        for text in quiz:
            self.assertEqual(run(text, 21), "skip")
            self.assertEqual(run(text.upper(), 21), "skip")
            self.assertEqual(run(text, 60, 1, 0), text)
        for answer in ("NO", "no", "PASS", "don't know", "não", "passar", "dormir", "sleep", "skip"):
            self.assertEqual(run(answer, 21), answer)


if __name__=="__main__":
    unittest.main()
