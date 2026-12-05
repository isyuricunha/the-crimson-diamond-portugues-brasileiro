"""Synthetic AGS data used for portable diagnostics."""

from struct import pack

from crimson_ags import GAME_HEADER, SIGNATURE, TITLE


def fixture():
    name = b"room1.asc\0"
    text = b"Example %d\0"
    imported = b"Display\0"
    code = (6, 3, 0, 34, 3, 39, 1, 6, 3, 0, 33, 3, 35, 1, 5)
    compiled = (
        b"SCOM" + pack("<4i", 90, 0, len(code), len(text))
        + pack(f"<{len(code)}i", *code) + text
        + pack("<iBB2i", 2, 3, 4, 2, 9)
        + pack("<i", 1) + imported + pack("<2i", 0, 1) + name + pack("<iI", 0, 0xbeefcafe)
    )
    game = (GAME_HEADER + pack("<ii", 3060114, 8) + b"3.6.1.25" + pack("<i", 0)
            + TITLE.encode().ljust(50, b"\0"))
    labels = (b"", b"Fixture doorway", b"", b"hFixtureDoor")
    main = pack("<iHi", 4, 0, 2) + b"\0" * 8
    main += b"".join(pack("<i", len(label)) + label for label in labels)
    room = pack("<H", 33)
    for kind, payload in ((1, main), (7, compiled)):
        room += pack("<BQ", kind, len(payload)) + payload
    room += b"\xff"
    items = {"game28.dta": game, "room1.crm": room}
    header = SIGNATURE + pack("<ii", 0, 1) + b"fixture.ags\0" + pack("<i", len(items))
    offset = len(header) + sum(len(name) + 18 for name in items)
    for name, data in items.items():
        header += name.encode() + b"\0" + pack("<BQQ", 0, offset, len(data))
        offset += len(data)
    return header + b"".join(items.values())
