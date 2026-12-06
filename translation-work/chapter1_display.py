"""Native GetTranslation for five display-only parameters in the verified Windows game.

The formatter already translates its format string, but not string arguments.
Use the existing AGS translation API only where the argument is passed to
Display; raw parser terms, identifiers and save metadata are not rewritten.
"""

from hashlib import sha256
from struct import pack, unpack_from

from crimson_ags import script


SECTION = "Eavesdrop_mod.asc"
IMPORT = "GetTranslation"
# (PUSHREAL site, stack slot for the display name, SHA-256 of the format)
SITES = (
    (3380, 20, "d369f95825edd7879e2cc9af78417a0494839a465294b6dfbd212ef4efd066a4"),
    (3559, 20, "62bf22173ef36cffbd26c3c40c355587f5b8402762fc4abf90994e94ca611d94"),
    (17635, 8, "c1faeacea8dd3eafd3cb58b3dfd24be2c2c6348f84f9b737f0d84e1178fbf2a6"),
    (18785, 20, "9d9a3c6b71e9a2320d0ef3c880e91fbbcfe913075ff9d423deb9c16fdffbd846"),
    (18950, 20, "62675bd59ffbec87b1f3269f908346fc18003d2031f3a408bed647ad353bfa72"),
)


def trampoline(sites, initial, import_index):
    """Append a null-safe lookup and the replaced argument push for each site."""
    code, fixups, jumps = [], {}, {}
    for site in sites:
        start = initial + len(code)
        # AX already contains the display name. A null argument must follow
        # the original PUSHREAL without entering AGS GetTranslation.
        code.extend((28, 11, 34, 3, 39, 1, 6, 3, import_index, 33, 3, 35, 1))
        fixups[start + 8] = 4
        pc = initial + len(code)
        code.extend((34, 3, 31, site + 2 - (pc + 4)))
        jumps[site] = (31, start - (site + 2))
    return tuple(code), fixups, jumps


def _format_site(compiled, site, slot, digest):
    if compiled.code[site - 8:site] != (51, slot, 29, 2, 30, 2, 48, 3):
        raise ValueError("unexpected display-name source slot")
    if compiled.code[site:site + 2] != (34, 3):
        raise ValueError("unexpected display argument opcode")
    fmt = compiled.strings.get(site + 4)
    if not fmt or sha256(fmt.encode("cp1252")).hexdigest() != digest:
        raise ValueError("unexpected display format")
    code = compiled.code
    if (code[site + 2:site + 4] != (6, 3) or
            code[site + 5:site + 11] != (34, 3, 39, 2, 6, 3) or
            compiled.imports[code[site + 11]] != "Display" or
            compiled.fixups.get(site + 11) != 4 or
            code[site + 12:site + 16] != (33, 3, 35, 2)):
        raise ValueError("unexpected formatter call")


def script_edits(data, start):
    original, end = script(data, start)
    if original.sections != [(SECTION, 0)] or IMPORT in original.imports:
        raise ValueError("unexpected or already modified display module")
    for site, slot, digest in SITES:
        _format_site(original, site, slot, digest)
    global_size, code_size, strings_size = unpack_from("<III", data, start + 8)
    if code_size != len(original.code):
        raise ValueError("unexpected display script header")
    code_start = start + 20 + global_size
    strings_start = code_start + 4 * code_size
    fixup_count_at = strings_start + strings_size
    count = unpack_from("<I", data, fixup_count_at)[0]
    kinds_at = fixup_count_at + 4
    fixup_positions_at = kinds_at + count
    imports_at = fixup_positions_at + 4 * count
    n_imports = unpack_from("<I", data, imports_at)[0]
    if n_imports != len(original.imports):
        raise ValueError("unexpected display script imports")
    imports_end = imports_at + 4
    for _ in range(n_imports):
        imports_end = data.index(b"\0", imports_end) + 1
    extra, fixups, jumps = trampoline((s[0] for s in SITES), code_size, n_imports)
    edits = [
        (start + 12, start + 16, pack("<I", code_size + len(extra))),
        (strings_start, strings_start, pack(f"<{len(extra)}i", *extra)),
        (fixup_count_at, fixup_count_at + 4, pack("<I", count + len(fixups))),
        (fixup_positions_at, fixup_positions_at, bytes(fixups.values())),
        (imports_at, imports_at, pack(f"<{len(fixups)}I", *fixups)),
        (imports_at, imports_at + 4, pack("<I", n_imports + 1)),
        (imports_end, imports_end, IMPORT.encode("ascii") + b"\0"),
    ]
    for site, instruction in jumps.items():
        edits.append((code_start + 4 * site, code_start + 4 * (site + 2),
                      pack("<ii", *instruction)))
    return edits, original, end, extra, fixups, jumps
