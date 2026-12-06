"""Exact PT-BR command normalization for the verified AGS GlobalScript.

Append a small bytecode trampoline at the ordinary parser input only.
No original functions, globals, Said patterns or existing imports move.
"""
from struct import pack, unpack_from
from crimson_ags import script

SITE = 231426
ORIGINAL = (34,3,39,1,6,3,89,33,3,35,1)
COMPARE = "String::CompareTo^2"
PLAYER = "player"
GET_ROOM = "Character::get_Room"
ROOM_LITERAL = 24


def command_rules():
    rules = {}
    for verb, native in (("abrir","open"),("abra","open"),
                         ("fechar","close"),("feche","close")):
        for target, forms in (
            ("west",("oeste","a oeste","do oeste")),
            ("east",("leste","a leste","do leste")),
            ("left",("esquerda","da esquerda")),
            ("right",("direita","da direita"))):
            for noun in ("porta","a porta"):
                for form in forms:
                    rules[f"{verb} {noun} {form}"] = f"{native} {target} door"
    # Exact directional movement: WW, not the ordinary GO word group.
    # Do not rewrite unrelated "ir para..." commands.
    for direction, native in (("norte","north"),("sul","south"),
                              ("leste","east"),("oeste","west")):
        for verb in ("ir","andar","caminhar","va"):
            for connector in (" "," para "," para o "," ao "):
                rules[f"{verb}{connector}{direction}"] = f"ww {native}"
    # Named door: preserve the native object's word order.
    for verb, native in (("abrir","open"),("abra","open"),
                         ("fechar","close"),("feche","close")):
        for noun in ("porta","a porta"):
            for room in ("lavabo","banheiro"):
                rules[f"{verb} {noun} do {room}"] = f"{native} bathroom door"
    # Portuguese noun/adjective order differs from the native glass-door phrase.
    # Match only the complete known command; other uses of vidro stay untouched.
    for verb, native in (("abrir","open"),("abra","open"),
                         ("fechar","close"),("feche","close")):
        for noun, target in (("porta","door"),("a porta","door"),
                             ("portas","doors"),("as portas","doors")):
            rules[f"{verb} {noun} de vidro"] = f"{native} glass-paned {target}"
    # Colour adjectives follow the noun in PT-BR. Keep each target distinct.
    for colour, native_colour in (("azul","blue"),("verde","green")):
        for verb, native in (("olhar","look"),("ver","look"),
                             ("examinar","examine"),("revistar","search"),
                             ("abrir","open"),("abra","open"),
                             ("fechar","close"),("feche","close"),
                             ("destrancar","unlock")):
            for noun in ("bau","o bau","bau de viagem","o bau de viagem"):
                rules[f"{verb} {noun} {colour}"] = f"{native} {native_colour} trunk"
        for noun in ("bau","o bau","bau de viagem","o bau de viagem"):
            rules[f"olhar dentro do {noun.removeprefix('o ')} {colour}"] = f"look in {native_colour} trunk"
    # Pink is not a native dictionary word. Use the actual boudoir handler.
    for verb, native in (("abrir","open"),("abra","open"),
                         ("fechar","close"),("feche","close")):
        for noun in ("porta","a porta"):
            rules[f"{verb} {noun} rosa"] = f"{native} boudoir door"
    # Keep meaningful Portuguese prepositions scoped to the complete phrase.
    # In the native dictionary, "no" must keep its English negative answer.
    for phrase in ("mapa da hospedaria", "mapa da pousada"):
        for verb in ("pegar", "pegue"):
            for article in ("", "o "):
                rules[f"{verb} {article}{phrase}"] = "take lodge map"
    for verb in ("escutar", "ouvir", "ouça", "ouca"):
        for drinkware in ("copo", "o copo", "um copo"):
            rules[f"{verb} com {drinkware}"] = "listen with glass"
    for verb in ("puxar", "puxe"):
        for noun in ("válvula", "valvula"):
            for article in ("", "a "):
                rules[f"{verb} {article}{noun} do chuveiro"] = "pull shower valve"
    for verb in ("despejar", "despeje", "derramar"):
        for water in ("água", "agua"):
            for article in ("", "a "):
                rules[f"{verb} {article}{water} no gelo"] = "pour water on ice"
    for verb in ("cavar", "cave"):
        for target in ("margem do rio", "beira do rio"):
            for preposition in ("na ", "a ", ""):
                rules[f"{verb} {preposition}{target}"] = "dig riverbank"
    for category, native in (
        ("do rio", "river"),
        ("do penhasco", "cliff"),
        ("glacial", "glacial"),
        ("da rocha glacial", "glacial"),
    ):
        for article in ("", "a "):
            for verb, dest in (
                ("olhar", "look"), ("examinar", "examine"),
            ):
                rules[f"{verb} {article}amostra {category}"] = f"{dest} {native} sample"
            for plate in ("no prato", "na placa de risco", "na placa de traço", "na placa de traco"):
                rules[f"esfregar {article}amostra {category} {plate}"] = f"rub {native} sample on plate"
    for verb in ("bater", "acertar"):
        for pocket in ("caçapa", "cacapa"):
            for article in ("", "a "):
                rules[f"{verb} {article}bola na {pocket}"] = "hit ball into pocket"
    for verb in ("colocar", "pôr", "por"):
        for article in ("", "o "):
            rules[f"{verb} {article}gelo na caneca"] = "put ice in mug"
    for verb in ("esconder", "esconder-se"):
        rules[f"{verb} na canoa"] = "hide in canoe"
    for verb in ("pegar", "pegue"):
        for noun in ("de entulho", "de escombros"):
            for article in ("", "a "):
                rules[f"{verb} {article}amostra {noun}"] = "take rubble sample"
    for hand in ("mão", "mao"):
        for connection in ("ao", "no"):
            rules[f"trancar nessa {connection} carrinho de {hand}"] = "padlock Nessa to wheelbarrow"
    # Bare "box" and "side door" can resolve to other objects elsewhere.
    # Use the same native fishing-box branch as OPEN BOX, but spell out the
    # target to avoid a collision with the flypaper box in the inventory.
    for verb in ("abrir", "abra"):
        for noun in ("porta lateral", "a porta lateral"):
            rules[f"{verb} {noun}"] = (49, "open side door")
        for noun in ("caixa", "a caixa"):
            rules[f"{verb} {noun}"] = (49, "open tacklebox")
    for verb in ("examinar", "examine"):
        for noun in ("tronco", "o tronco", "tronco podre", "o tronco podre"):
            rules[f"{verb} {noun}"] = (45, "examine log")
    # The named and unnamed English requests share Nessa's native branch.
    # Do not make "pedir" a global synonym for ASK or change other speakers.
    for connector in ("a", "à", "para"):
        for verb in ("pedir", "peça", "peca"):
            rules[f"{verb} digital {connector} nessa"] = (17, "ask Nessa for fingerprint")
        for noun in ("a digital", "impressão digital", "impressao digital"):
            rules[f"pedir {noun} {connector} nessa"] = (17, "ask Nessa for fingerprint")
    # Keep the loft direction and the three evidence interactions local.
    # The original room handlers still decide whether each action can proceed.
    for verb in ("descer", "desça", "desca"):
        for noun in ("escada", "a escada", "pela escada"):
            rules[f"{verb} {noun}"] = (51, "climb down ladder")
    for verb in ("examinar", "examine"):
        for noun in ("líquido", "liquido", "o líquido", "o liquido"):
            rules[f"{verb} {noun}"] = (45, "examine liquid")
        for noun in ("parede", "a parede"):
            rules[f"{verb} {noun}"] = (42, "examine wall")
    for verb in ("pegar", "pegue"):
        for noun in ("botão", "botao", "o botão", "o botao"):
            rules[f"{verb} {noun}"] = (42, "take button")
    return rules


def room_guard(player_import, room_getter, room):
    """Leave AX equal to 1 only in the intended room; preserve other registers."""
    return (29, 2, 29, 6, 29, 4,       # save MAR, OP and BX
            6, 2, player_import, 48, 3,
            28, 15,                  # null player: jump to register restoration
            45, 3, 39, 0, 6, 3, room_getter, 33, 3,
            6, 4, room, 15, 3, 4,
            30, 4, 30, 6, 30, 2)


def prior_command_rules(stock, current):
    """Recover prior room scopes before demanding a byte-identical replay."""
    positions = sorted(p for p in current.strings if p >= len(stock.code))
    if not positions or len(positions) % 2:
        raise ValueError("unrecognized existing parser normalization")
    player_import, room_getter = (stock.imports.index(n) for n in (PLAYER, GET_ROOM))
    probe = room_guard(player_import, room_getter, 1)
    result = {}
    for source_pos, dest_pos in zip(positions[::2], positions[1::2]):
        start = dest_pos - len(probe) - 6
        source, dest = current.strings[source_pos], current.strings[dest_pos]
        part = current.code[start:dest_pos - 6]
        if start >= len(stock.code) and len(part) == len(probe):
            room = part[ROOM_LITERAL]
            if (part == room_guard(player_import, room_getter, room)
                    and current.code[dest_pos - 6] == 28):
                dest = (room, dest)
        if source in result:
            raise ValueError("duplicate existing exact commands")
        result[source] = dest
    return result


def trampoline(base, compare_import, string_offset, rules, scoped_imports=None):
    code, blob, fixes = [], bytearray(), []
    exits = []
    def literal(value):
        address = string_offset + len(blob)
        blob.extend(value.encode("cp1252")+b"\0")
        fixes.append((base+len(code)+2,3))
        code.extend((6,3,address))
    for source, dest in rules.items():
        # Keep the input on the VM stack while CompareTo consumes AX.
        code.extend((29,3,6,3,0,34,3))
        literal(source)
        code.extend((34,3,30,3,29,3,45,3,39,2))
        fixes.append((base+len(code)+2,4))
        code.extend((6,3,compare_import,33,3,35,2))
        misses = [len(code)]
        code.extend((70, 0))
        if isinstance(dest, tuple):
            room, dest = dest
            if scoped_imports is None or type(room) is not int or not 0 <= room <= 999:
                raise ValueError("invalid scoped command")
            fixup_start = base + len(code)
            fixes.extend(((fixup_start + 8, 4), (fixup_start + 19, 4)))
            code.extend(room_guard(*scoped_imports, room))
            misses.append(len(code))
            code.extend((28, 0))
        code.extend((30, 3))
        literal(dest)
        code.extend((64,3))
        exits.append(len(code))
        code.extend((31,0))
        for branch in misses:
            code[branch + 1] = len(code) - branch - 2
        code.extend((30,3))
    tail = len(code)
    for p in exits:
        code[p+1] = tail-p-2
    fixes.append((base+len(code)+6,4))
    code.extend(ORIGINAL)
    code.extend((31,SITE+len(ORIGINAL)-(base+len(code)+2)))
    return tuple(code),bytes(blob),fixes


def script_edits(data, start, rules=None):
    old,end = script(data,start)
    if old.sections != [("GlobalScript.asc",0)] or old.code[SITE:SITE+len(ORIGINAL)] != ORIGINAL:
        raise ValueError("unexpected parser call site")
    if old.imports[89] != "Parser::ParseText^1" or old.fixups.get(SITE+6)!=4:
        raise ValueError("unexpected parser import")
    g,c,s = unpack_from("<III",data,start+8)
    if c!=len(old.code) or COMPARE in old.imports:
        raise ValueError("unexpected script layout")
    code_start = start+20+g
    blob_start = code_start+c*4
    count_pos = blob_start+s
    count = unpack_from("<I",data,count_pos)[0]
    types_pos = count_pos+4
    offsets_pos = types_pos+count
    imports_pos = offsets_pos+count*4
    nimports = unpack_from("<I",data,imports_pos)[0]
    if nimports!=len(old.imports):
        raise ValueError("import count mismatch")
    import_end=imports_pos+4
    for _ in range(nimports):
        import_end=data.index(b"\0",import_end)+1
    if rules is None:
        rules = command_rules()
    scoped_imports = None
    if any(isinstance(dest, tuple) for dest in rules.values()):
        scoped_imports = tuple(old.imports.index(n) for n in (PLAYER, GET_ROOM))
    code,blob,fixes=trampoline(c,nimports,s,rules,scoped_imports)
    edits=[
        (start+12,start+20,pack("<II",c+len(code),s+len(blob))),
        (code_start+SITE*4,code_start+(SITE+2)*4,pack("<ii",31,c-SITE-2)),
        (blob_start,blob_start,pack(f"<{len(code)}i",*code)),
        (count_pos,count_pos,blob),
        (count_pos,count_pos+4,pack("<I",count+len(fixes))),
        (offsets_pos,offsets_pos,bytes(kind for _,kind in fixes)),
        (imports_pos,imports_pos,pack(f"<{len(fixes)}I",*(pos for pos,_ in fixes))),
        (imports_pos,imports_pos+4,pack("<I",nimports+1)),
        (import_end,import_end,COMPARE.encode("ascii")+b"\0"),
    ]
    # Use stable ordering for two insertions at a boundary.
    return edits,end,old


def apply_script_edits(data, edits):
    parts=[]; end=0
    for a,b,chunk in sorted(edits,key=lambda v:(v[0],v[1])):
        if not end<=a<=b<=len(data):
            raise ValueError("overlapping script edits")
        parts.extend((data[end:a],chunk));end=b
    parts.append(data[end:])
    return b"".join(parts)
