"""Read-only AGS 3.6.1 CLIB/SCOM reader and deterministic TRA codec."""

from enum import Enum
from dataclasses import dataclass
from struct import pack, unpack
from pathlib import PurePosixPath

TITLE = "The Crimson Diamond"
UID = 53402823
EXE = "The Crimson Diamond - Full Game.exe"
PATCH = "PTBR.tra"
SIGNATURE = b"CLIB\x1a\x1e\0"
FOOTER = b"CLIB\x01\x02\x03\x04SIGE"
GAME_HEADER = b"Adventure Creator Game File v2"
TRA = b"AGSTranslation\0"
KEY = b"Avis Durgan"
ENCODING = "cp1252"


@dataclass
class Reader:
    data: bytes
    pos: int = 0

    def take(self, size):
        if size < 0 or self.pos + size > len(self.data):
            raise ValueError("truncated AGS data")
        start = self.pos
        self.pos += size
        return self.data[start:self.pos]

    def number(self, fmt="i"):
        return unpack("<" + fmt, self.take({"i": 4, "I": 4, "Q": 8}[fmt]))[0]

    def cstring(self):
        end = self.data.find(b"\0", self.pos, min(self.pos + 4096, len(self.data)))
        if end == -1:
            raise ValueError("unterminated AGS name")
        return self.take(end - self.pos + 1)[:-1]

    def count(self, limit=1_000_000):
        size = self.number()
        if not 0 <= size <= limit:
            raise ValueError(f"invalid AGS count: {size}")
        return size


def archive_extents(data):
    end = len(data)
    if data.endswith(FOOTER):
        end -= len(FOOTER) + 8
        start = unpack("<Q", data[end:end + 8])[0]
    else:
        start = 0
    r = Reader(data, start)
    if r.take(7) != SIGNATURE:
        raise ValueError("expected AGS CLIB v30")
    r.take(4)
    if r.count(1) != 1 or not r.cstring():
        raise ValueError("expected a single-file CLIB")
    entries = []
    names = set()
    for _ in range(r.count(100_000)):
        name = r.cstring().decode("ascii")
        path = PurePosixPath(name)
        if (path.name != name or name in {".", ".."} or "\\" in name
                or ":" in name or name.casefold() in names):
            raise ValueError(f"unsafe or duplicate CLIB asset: {name}")
        names.add(name.casefold())
        if r.take(1) != b"\0":
            raise ValueError("external CLIB asset")
        entries.append((name, start + r.number("Q"), r.number("Q")))
    last = r.pos
    for name, offset, size in sorted(entries, key=lambda entry: entry[1]):
        if offset < last or offset + size > end:
            raise ValueError(f"invalid CLIB extent: {name}")
        last = offset + size
    return {name: (offset, size) for name, offset, size in entries}


def archive(data):
    return {name: data[offset:offset + size]
            for name, (offset, size) in archive_extents(data).items()}


def game_header(data):
    r = Reader(data)
    if r.take(len(GAME_HEADER)) != GAME_HEADER:
        raise ValueError("invalid AGS game header")
    version = r.number()
    engine = r.take(r.count(32)).decode("ascii")
    capabilities = [r.take(r.count(256)) for _ in range(r.count(100))]
    title = r.take(50).split(b"\0", 1)[0].decode(ENCODING)
    if title != TITLE or version != 3060114 or engine != "3.6.1.25" or capabilities:
        raise ValueError(f"unsupported game metadata: {title!r}, {engine!r}, {version}")
    return engine


@dataclass
class Script:
    code: tuple
    fixups: dict
    imports: list
    exports: dict
    sections: list
    strings: dict


def script(data, pos):
    r = Reader(data, pos)
    if r.take(4) != b"SCOM" or r.number() != 90:
        raise ValueError("unsupported SCOM version")
    global_size, code_size, string_size = (r.count(20_000_000) for _ in range(3))
    r.take(global_size)
    code = unpack(f"<{code_size}i", r.take(code_size * 4))
    blob = r.take(string_size)
    count = r.count()
    types = r.take(count)
    positions = unpack(f"<{count}I", r.take(4 * count))
    fixups = {offset: kind for offset, kind in zip(positions, types) if kind != 5}
    imports = [r.cstring().decode("ascii") for _ in range(r.count())]
    exports = {}
    for _ in range(r.count()):
        name = r.cstring().decode("ascii")
        address = r.number("I")
        if address >> 24 == 1:
            exports[address & 0xffffff] = name
    sections = [(r.cstring().decode("ascii"), r.number()) for _ in range(r.count())]
    if r.number("I") != 0xbeefcafe:
        raise ValueError("invalid SCOM end marker")
    strings = {}
    for offset, kind in fixups.items():
        if kind not in range(7) or not 0 <= offset < len(code):
            raise ValueError("invalid SCOM fixup")
        if kind == 3:
            address = code[offset]
            if not 0 <= address < len(blob) or (address and blob[address - 1] != 0):
                raise ValueError("invalid SCOM string offset")
            end = blob.find(b"\0", address)
            if end < 0:
                raise ValueError("unterminated SCOM string")
            strings[offset] = blob[address:end].decode(ENCODING)
    return Script(code, fixups, imports, exports, sections, strings), r.pos


def scripts(data):
    pos = data.find(b"SCOM\x5a\0\0\0")
    while pos >= 0:
        value, end = script(data, pos)
        yield value
        pos = data.find(b"SCOM\x5a\0\0\0", end)


def crypt(raw, direction):
    return bytes((value + direction * KEY[i % len(KEY)]) % 256
                 for i, value in enumerate(raw))


def tra_string(value):
    raw = value.encode(ENCODING)
    if b"\0" in raw or len(raw) > 1022:
        raise ValueError("AGS translation string exceeds native buffer or contains NUL")
    return pack("<i", len(raw) + 1) + crypt(raw + b"\0", 1)


def block(kind, payload):
    return pack("<ii", kind, len(payload)) + payload


def encode_tra(entries):
    dictionary = bytearray()
    for original, translation in sorted(entries.items()):
        if not original or not translation:
            raise ValueError("TRA requires non-empty keys and values")
        dictionary.extend(tra_string(original))
        dictionary.extend(tra_string(translation))
    return (TRA + block(2, pack("<i", UID) + tra_string(TITLE))
            + block(1, dictionary + tra_string("") * 2)
            + block(3, pack("<iii", -1, -1, -1)) + pack("<i", -1))


def decode_tra(data):
    def string(reader):
        raw = crypt(reader.take(reader.count(1023)), -1)
        if not raw.endswith(b"\0") or b"\0" in raw[:-1]:
            raise ValueError("invalid TRA string")
        return raw[:-1].decode(ENCODING)

    reader = Reader(data)
    if reader.take(len(TRA)) != TRA:
        raise ValueError("invalid TRA signature")
    identity = -1
    entries = None
    seen = set()
    kind = reader.number()
    while kind != -1:
        if kind in seen:
            raise ValueError("duplicate TRA block")
        seen.add(kind)
        payload = Reader(reader.take(reader.count(len(data))))
        if kind == 2:
            identity = payload.number()
            if string(payload) != TITLE:
                raise ValueError("wrong TRA game name")
        elif kind == 1:
            entries = {}
            while True:
                original, translation = string(payload), string(payload)
                if not original and not translation:
                    break
                if original in entries or not original or not translation:
                    raise ValueError("invalid or duplicate TRA entry")
                entries[original] = translation
        elif kind == 3:
            if payload.take(12) != pack("<iii", -1, -1, -1):
                raise ValueError("unsupported TRA text options")
        else:
            raise ValueError(f"unsupported TRA block: {kind}")
        if payload.pos != len(payload.data):
            raise ValueError("trailing bytes inside TRA block")
        kind = reader.number()
    if identity != UID or entries is None or reader.pos != len(data):
        raise ValueError("invalid TRA game identity or end marker")
    return entries

# AGS 3.6.1 VM instruction sizes in opcode order. Only straight-line literals
# reaching a verified display argument are included. Computed values stay unknown.
ARG_COUNTS = (
    0, 2, 2, 2, 2, 0, 2, 1, 1, 2, 2, 2, 2, 2, 2, 2,
    2, 2, 2, 2, 2, 2, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1,
    2, 1, 1, 1, 1, 1, 1, 1, 2, 2, 1, 2, 2, 1, 2, 1,
    1, 0, 1, 1, 0, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 1,
    1, 2, 2, 1, 0, 0, 1, 1, 3, 2,
)
DISPLAY_ARGUMENTS = {
    "Character::Say^101": (0, "dialogue"), "Character::SayAt^104": (3, "dialogue"),
    "Character::Think^101": (0, "dialogue"), "Display": (0, "messages"),
    "DisplayAtY": (1, "messages"), "Label::set_Text": (0, "interface"),
    "Button::set_Text": (0, "interface"), "Overlay::CreateTextual^106": (5, "messages"),
}


# This is the stable wrapper vocabulary of the accepted source catalog.
# Audit findings are hash-anchored overrides, not new editable source rows.
CATALOG_DISPLAY_WRAPPERS = {
    "MyLateDisplay": (0, "messages"), "AddNote": (0, "messages"),
    **{name: (0, "dialogue") for name in
       ("NancyHmph", "NancySurprised", "NancyScared", "NancyThinkScared", "NessaEnraged")},
}
AUDIT_ONLY_DISPLAY_WRAPPERS = {
    # The native implementations forward argument 1 to DisplayAtY.
    # Argument 0 is a sprite, not text.
    name: (1, "messages") for name in
    ("ExamineCloseup", "ExamineCloseup2", "ShowInvCloseup", "ExaminePrint")
}


class DisplayMode(Enum):
    DIRECT = "direct"
    CATALOG_WRAPPERS = "catalog-wrappers"
    CATALOG_LOCAL = "catalog-local"
    CATALOG_CUPBOARDS = "catalog-cupboards"
    AUDIT = "audit"

# Eavesdrop_mod.asc passes these two parameters to MyLateDisplay.
# Stack offsets 8 + 4 * argument_index in the exported implementations
# identify both the default and conditional descriptions of the contents.
CUPBOARD_DISPLAY_ARGUMENTS = {
    "OpenCupboard": (5, 10),
    "Open2xCupboard": (6, 11),
    "Open3xCupboard": (7, 12),
    "OpenCupboardRegional": (6, 11),
}


def display_literals(compiled, *, mode=DisplayMode.DIRECT):
    if not isinstance(mode, DisplayMode):
        raise ValueError("invalid AGS display scan mode")
    include_wrappers = mode is not DisplayMode.DIRECT
    include_local = mode in (DisplayMode.CATALOG_LOCAL, DisplayMode.CATALOG_CUPBOARDS, DisplayMode.AUDIT)
    include_cupboards = mode in (DisplayMode.CATALOG_CUPBOARDS, DisplayMode.AUDIT)
    wrappers = CATALOG_DISPLAY_WRAPPERS
    if mode is DisplayMode.AUDIT:
        wrappers = wrappers | AUDIT_ONLY_DISPLAY_WRAPPERS
    display = DISPLAY_ARGUMENTS | wrappers if include_wrappers else DISPLAY_ARGUMENTS
    regs = {}
    args = []
    stack = []
    obj = None
    argc = None
    pc = 0
    line = None
    while pc < len(compiled.code):
        op = compiled.code[pc]
        if not 0 <= op < len(ARG_COUNTS):
            raise ValueError(f"invalid opcode: {op} at {pc}")
        size = ARG_COUNTS[op]
        operands = compiled.code[pc + 1:pc + size + 1]
        if len(operands) != size:
            raise ValueError("truncated AGS instruction")
        if op == 6:
            register, literal = operands
            kind = compiled.fixups.get(pc + 2)
            if kind == 3:
                regs[register] = ("string", compiled.strings[pc + 2])
            elif kind == 2 and include_local:
                name = compiled.exports.get(literal, "").partition("$")[0]
                regs[register] = ("local", name)
            elif kind == 4:
                if not 0 <= literal < len(compiled.imports):
                    raise ValueError("invalid AGS import index")
                regs[register] = ("import", compiled.imports[literal])
            else:
                regs.pop(register, None)
        elif op == 3:
            source, target = operands
            regs[target] = regs.get(source)
        elif op == 29:
            stack.append(regs.get(operands[0]))
        elif op == 30:
            regs[operands[0]] = stack.pop() if stack else None
        elif op == 48:
            regs[operands[0]] = regs.get(2)
        elif op == 34:
            args.append(regs.get(operands[0]))
        elif op == 39:
            argc = operands[0]
        elif op == 45:
            obj = regs.get(operands[0])
        elif op == 64 and include_wrappers:
            # CREATESTRING converts a literal into a managed AGS String in the same register.
            pass
        elif op == 33:
            fn = regs.get(operands[0])
            if fn and fn[0] == "import":
                arguments = []
                if fn[1] in display:
                    arguments.append(display[fn[1]])
                if include_wrappers and include_cupboards:
                    arguments.extend((index, "messages") for index in
                                     CUPBOARD_DISPLAY_ARGUMENTS.get(fn[1], ()))
                for argument, category in arguments:
                    if len(args) > argument and (argc is None or argc > argument):
                        value = args[-1 - argument]
                        if value and value[0] == "string" and value[1].strip():
                            yield pc, line, fn[1], category, value[1], obj
            regs.clear()
            obj, argc = None, None
        elif op == 35:
            amount = operands[0]
            if amount > 0:
                del args[-amount:]
        elif op == 36:
            line = operands[0]
        elif op == 23 and include_local:
            fn = regs.get(operands[0])
            if fn and fn[0] == "local" and fn[1] in wrappers:
                argument, category = wrappers[fn[1]]
                value = stack[-1 - argument] if len(stack) > argument else None
                if value and value[0] == "string" and value[1].strip():
                    yield pc, line, fn[1], category, value[1], None
            regs.clear()
            args.clear()
            stack.clear()
            obj, argc = None, None
        elif op in {5, 23, 28, 31, 37, 38, 69}:
            regs.clear()
            args.clear()
            stack.clear()
            obj, argc = None, None
        elif op not in {4, 8, 26, 27, 29, 46, 47, 49, 50, 52, 62, 66, 67, 68, 70}:
            if operands:
                regs.pop(operands[0], None)
        pc += size + 1
    if pc != len(compiled.code):
        raise ValueError("invalid AGS instruction extent")



def gui_text(data):
    magic = pack("<II", 0xcafebeef, 119)
    position = data.find(magic)
    if position < 0 or data.find(magic, position + 1) >= 0:
        raise ValueError("AGS GUI v119 header missing or ambiguous")
    reader = Reader(data, position + len(magic))

    def text():
        return reader.take(reader.count(65535)).rstrip(b"\0").decode(ENCODING)

    owners = {}
    for _ in range(reader.count(1000)):
        gui = text()
        text()
        reader.take(16)
        count = reader.count(4096)
        reader.take(40)
        for _ in range(count):
            reference = reader.number("I")
            if reference in owners:
                raise ValueError("multiple owners of AGS GUI control")
            owners[reference] = gui

    for kind, extra in ((1, 36), (2, 0)):
        for index in range(reader.count(5000)):
            raw = unpack("<6i", reader.take(24))
            name = reader.cstring().decode(ENCODING)
            for _ in range(reader.count(64)):
                reader.cstring()
            reader.take(extra)
            label = text()
            reader.take(4 if kind == 1 else 12)
            owner = owners.get((kind << 16) | index)
            if not owner:
                raise ValueError(f"unowned AGS control: {name}")
            if label.strip() and label not in {"New Button", "New Label", "@SCORETEXT@"}:
                yield owner, name, label, raw[3:5]


def room_blocks(data):
    reader = Reader(data)
    if reader.take(2) != pack("<H", 33):
        raise ValueError("unsupported AGS room version")
    blocks = {}
    while True:
        kind = reader.take(1)[0]
        if kind == 255:
            break
        key = kind if kind else reader.take(16).rstrip(b"\0").decode("ascii")
        if key in blocks:
            raise ValueError(f"duplicate AGS room block: {key}")
        blocks[key] = reader.take(reader.number("Q"))
    if 1 not in blocks or reader.pos != len(data):
        raise ValueError("invalid AGS room block inventory")
    return blocks


def prefixed_name(reader):
    return reader.take(reader.count(65535)).decode(ENCODING)


def room_names(blocks):
    main = Reader(blocks[1])
    if main.number() not in {1, 2, 4}:
        raise ValueError("invalid room pixel depth")
    main.take(2 * unpack("<H", main.take(2))[0])
    count = main.count(1000)
    main.take(count * 4)
    labels = [prefixed_name(main) for _ in range(count)]
    identifiers = [prefixed_name(main) for _ in range(count)]
    seen = set()
    for row, (name, label) in enumerate(zip(identifiers, labels)):
        if row and label.strip():
            key = "hotspot:" + (name or str(row))
            if key in seen:
                raise ValueError(f"ambiguous room hotspot: {key}")
            seen.add(key)
            yield key, row, label

    def objects(kind):
        reader = Reader(blocks.get(kind, b"\0"))
        names = [prefixed_name(reader) for _ in range(reader.take(1)[0])]
        if reader.pos != len(reader.data):
            raise ValueError("invalid room object name block")
        return names

    names, identifiers = objects(5), objects(9)
    if len(names) != len(identifiers):
        raise ValueError("room object names and identifiers disagree")
    for row, (name, label) in enumerate(zip(identifiers, names)):
        if label.strip():
            key = "object:" + (name or str(row))
            if key in seen:
                raise ValueError(f"ambiguous room object: {key}")
            seen.add(key)
            yield key, row, label


def inventory_names(data):
    game_header(data)
    reader = Reader(data, len(GAME_HEADER) + 4)
    reader.take(reader.count(32))
    if reader.number() != 0:
        raise ValueError("unexpected setup capabilities")
    # GameSetupStructBase with 32-bit alignment relative to its own start.
    reader.take(52 + 400 + 256 + 1024 + 16)
    count = unpack("<H", reader.take(4)[:2])[0]
    if not 1 <= count <= 1000:
        raise ValueError("invalid inventory count")
    reader.take(8)
    fonts = reader.count(1000)
    reader.take(16)
    if reader.number() != UID:
        raise ValueError("wrong game UID in native setup")
    reader.take(8)
    if reader.number() == 8:
        reader.take(8)
    reader.take(8 + 17 * 4 + 500 * 4 + 16 + 110 + fonts * 20)
    reader.take(reader.count(1_000_000))
    for row in range(count):
        label = reader.take(68)[:25].split(b"\0", 1)[0].decode(ENCODING)
        if row and label.strip():
            yield f"inventory:{row}", row, label
