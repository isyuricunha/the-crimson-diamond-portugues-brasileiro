"""Maintenance: normalize targeted display arguments in an isolated Windows build."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import re
from struct import pack_into

from bsdiff4 import patch

from chapter1_display import IMPORT, SECTION, script_edits
from command_normalization import apply_script_edits
from crimson_ags import archive, script
from update_graphics import extend_patch, locate


def find_module(data):
    magic = b"SCOMZ" + bytes(3)
    start = data.find(magic)
    while start >= 0:
        item, end = script(data, start)
        if item.sections == [(SECTION, 0)]:
            return start, end
        start = data.find(magic, end)
    raise ValueError("display module not found")


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("original", type=Path)
    p.add_argument("localized", type=Path)
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = p.parse_args()
    digest = lambda data: sha256(data).hexdigest()
    original, localized = args.original.read_bytes(), args.localized.read_bytes()
    delta_path = args.root / "PTBR/crimson-windows.bsdiff"
    launcher_path = args.root / "PTBR/launcher.go"
    old_delta = delta_path.read_bytes()
    launcher = launcher_path.read_text(encoding="utf-8")
    for name, raw in (("sourceSHA", original), ("targetSHA", localized)):
        if digest(raw) != re.search(rf'{name}\s*=\s*"([a-f0-9]+)"', launcher)[1]:
            raise ValueError(f"{name} mismatch")
    if patch(original, old_delta) != localized:
        raise ValueError("prior delta round-trip failed")
    previous = archive(localized)
    asset_name = "game28.dta"
    game = previous[asset_name]
    native_game = archive(original)[asset_name]
    native_start, native_end = find_module(native_game)
    display_start, display_end = find_module(game)
    if native_game[native_start:native_end] != game[display_start:display_end]:
        raise ValueError("display module otherwise modified")
    edits, before, _, extra, fixups, jumps = script_edits(game, display_start)
    updated_game = apply_script_edits(game, edits)
    after, new_end = script(updated_game, display_start)
    words = list(before.code)
    for site, instruction in jumps.items():
        words[site:site + 2] = instruction
    if after.code != (*words, *extra) or after.imports != [*before.imports, IMPORT]:
        raise ValueError("compiled display normalization incomplete")
    if (after.fixups != before.fixups | fixups or after.exports != before.exports or
            after.sections != before.sections or after.strings != before.strings or
            updated_game[:display_start] != game[:display_start] or
            updated_game[new_end:] != game[display_end:]):
        raise ValueError("unrelated display module or assets changed")
    start, table_end, entries = locate(localized)
    header = bytearray(localized[start:table_end])
    shift = 0
    for name, (slot, offset, size) in sorted(entries.items(), key=lambda item: item[1][1]):
        new_size = len(updated_game) if name == asset_name else size
        pack_into("<QQ", header, slot - start, offset - start + shift, new_size)
        shift += new_size - size
    base = entries[asset_name][1]
    binary_edits = [(start, table_end, bytes(header))]
    binary_edits += [(base + a, base + b, value) for a, b, value in edits]
    updated = apply_script_edits(localized, binary_edits)
    if archive(updated) != previous | {asset_name: updated_game}:
        raise ValueError("archive changed outside the expected display module")
    delta = extend_patch(old_delta, localized, binary_edits)
    if patch(original, delta) != updated:
        raise ValueError("updated delta round-trip failed")
    launcher = re.sub(r'(targetSHA\s*=\s*")[a-f0-9]+(")',
                      rf'\g<1>{digest(updated)}\2', launcher)
    launcher = re.sub(r'(targetSize\s*=\s*)\d+', rf'\g<1>{len(updated)}', launcher)
    delta_path.write_bytes(delta)
    launcher_path.write_text(launcher, encoding="utf-8", newline="\n")
    args.localized.write_bytes(updated)
    print("Verified display sites:", len(jumps), "Target SHA256:", digest(updated))


if __name__ == "__main__":
    main()
