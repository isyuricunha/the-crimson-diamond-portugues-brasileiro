"""Exact PT-BR command normalization for the verified AGS GlobalScript.

Append a small bytecode trampoline at the ordinary parser input only.
No original functions, globals, Said patterns or existing imports move.
"""
from struct import pack, unpack_from
from crimson_ags import script

SITE = 231426
ORIGINAL = (34,3,39,1,6,3,89,33,3,35,1)
COMPARE = "String::CompareTo^2"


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
    return rules


def trampoline(base, compare_import, string_offset, rules):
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
        branch = len(code)
        code.extend((70,0,30,3))
        literal(dest)
        code.extend((64,3))
        exits.append(len(code))
        code.extend((31,0))
        code[branch+1] = len(code)-branch-2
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
    code,blob,fixes=trampoline(c,nimports,s,command_rules() if rules is None else rules)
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
