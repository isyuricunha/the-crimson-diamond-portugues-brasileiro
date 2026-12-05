"""Read-only runtime and checked-out byte integrity preflight."""

import json
import platform
import sys

from crimson_ags import archive, decode_tra, display_literals, encode_tra, game_header, script, room_blocks, room_names
from native_fixture import fixture
from transactions import digest, safe_path
from workspace import canonical_text

WORK = "translation-work"


def checked(root, filename, checksum=None):
    path = safe_path(root, filename)
    if not path.is_file():
        raise ValueError(f"dependência ou arquivo ausente: {filename}")
    raw = path.read_bytes()
    expected_bytes = canonical_text(raw)
    if checksum and digest(expected_bytes) != checksum:
        raise ValueError(f"checksum divergente: {filename}")
    return expected_bytes


def check_receipts(root):
    runtime = json.loads(checked(root, f"{WORK}/runtime-support.json"))
    toolchain = json.loads(checked(root, f"{WORK}/toolchain.json", runtime["toolchain_sha256"]))
    shape = json.loads(checked(root, f"{WORK}/engine-shapes.json", toolchain["shape_sha256"]))
    if runtime["schema"] != 1 or shape["format"] != "AGS CLIB v30 / SCOM v90 / TRA":
        raise ValueError("recibos de portabilidade incompatíveis")
    for filename, checksum in toolchain["files"].items():
        checked(root, filename, checksum)


def doctor(root, load, check_sources, windows_development=False):
    if sys.version_info < (3, 10):
        raise ValueError("runtime ausente ou incompatível: Python 3.10+")
    target = (platform.system(), platform.machine().lower())
    if windows_development:
        if target[0] != "Windows":
            raise ValueError("--windows-development é exclusivo do Windows")
    else:
        if target not in {("Linux", "aarch64"), ("Linux", "arm64")}:
            raise ValueError(f"arquitetura incompatível: {target}; esperado Ubuntu 24.04 ARM64")
        os_release = platform.freedesktop_os_release()
        if os_release.get("ID") != "ubuntu" or os_release.get("VERSION_ID") != "24.04":
            raise ValueError("sistema incompatível: esperado Ubuntu 24.04")
    check_receipts(root)
    manifest, records, _, _ = load(root)
    check_sources(root, manifest)
    try:
        assets = archive(fixture())
        game_header(assets["game28.dta"])
        blocks = room_blocks(assets["room1.crm"])
        compiled, end = script(blocks[7], 0)
        if end != len(blocks[7]) or list(room_names(blocks)) != [
                ("hotspot:hFixtureDoor", 1, "Fixture doorway")]:
            raise ValueError("estrutura de sala inesperada")
        visible, = display_literals(compiled)
        samples = {visible[4]: "Example %d"}
        binary = encode_tra(samples)
        if visible[4] != "Example %d" or encode_tra(decode_tra(binary)) != binary:
            raise ValueError("saída inesperada")
    except (KeyError, ValueError, UnicodeError) as error:
        raise ValueError(f"fixture AGS malformada: {error}") from error
    return {"platform": target, "source": manifest["source_build"], "records": len(records),
            "fixture": "passed", "dependencies": "Python standard library"}
