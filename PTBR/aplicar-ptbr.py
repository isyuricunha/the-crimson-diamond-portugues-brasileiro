"""Instala a tradução na build Windows 24742677 de The Crimson Diamond."""

import argparse
import bz2
from hashlib import sha256
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ORIGINAL = "The Crimson Diamond - Full Game.exe"
LOCALIZED = "The Crimson Diamond - PT-BR.exe"
SOURCE_SHA256 = "e94e0894272785396f11ab796d9f9f91ca504ade29f33c5bf05cae8d555356e0"
TARGET_SHA256 = "de82bc107e777f3a7a9e50e6875221031fa80eab3d7c92335539998b583e9321"
TARGET_SIZE = 160583989
LAUNCHER = (
    '@echo off\r\n'
    'cd /d "%~dp0"\r\n'
    'start "" "The Crimson Diamond - PT-BR.exe" --translation PTBR\r\n'
).encode("ascii")


def number(data, offset):
    word = int.from_bytes(data[offset:offset + 8], "little")
    return -(word & ((1 << 63) - 1)) if word >> 63 else word


def restore(original, delta, output):
    if len(delta) < 32 or delta[:8] != b"BSDIFF40" or number(delta, 24) != TARGET_SIZE:
        raise ValueError("patch incompatível")
    ctrl_end = 32 + number(delta, 8)
    diff_end = ctrl_end + number(delta, 16)
    if not 32 < ctrl_end < diff_end < len(delta):
        raise ValueError("blocos do patch inválidos")
    control = bz2.decompress(delta[32:ctrl_end])
    diff = bz2.decompress(delta[ctrl_end:diff_end])
    extra = bz2.decompress(delta[diff_end:])
    if len(control) % 24:
        raise ValueError("instruções do patch incompletas")
    old = diff_position = extra_position = written = 0
    digest = sha256()
    for i in range(0, len(control), 24):
        count, literal, seek = (number(control, i + field) for field in (0, 8, 16))
        if (count < 0 or literal < 0 or written + count + literal > TARGET_SIZE
                or diff_position + count > len(diff) or extra_position + literal > len(extra)):
            raise ValueError("instrução do patch fora dos limites")
        for offset in range(0, count, 1 << 20):
            size = min(1 << 20, count - offset)
            start = old + offset
            end = start + size
            change = diff[diff_position + offset:diff_position + offset + size]
            source = original[max(0, start):max(0, end)]
            if 0 <= start and end <= len(original) and not change.strip(b"\0"):
                block = source
            else:
                source = source.rjust(size, b"\0") if start < 0 else source.ljust(size, b"\0")
                block = bytes((a + b) & 255 for a, b in zip(source, change))
            output.write(block)
            digest.update(block)
        block = extra[extra_position:extra_position + literal]
        output.write(block)
        digest.update(block)
        diff_position += count
        extra_position += literal
        written += count + literal
        old += count + seek
    if (written != TARGET_SIZE or diff_position != len(diff) or extra_position != len(extra)
            or digest.hexdigest() != TARGET_SHA256):
        raise ValueError("a cópia reconstruída não corresponde ao executável validado")


def install(folder, replace):
    package = Path(__file__).resolve().parent
    original = (folder / ORIGINAL).read_bytes()
    if sha256(original).hexdigest() != SOURCE_SHA256:
        raise ValueError("executável original incompatível com esta tradução (Windows, build 24742677)")
    files = {LOCALIZED: TARGET_SHA256, "PTBR.tra": None, "Jogar PT-BR.cmd": None}
    translation = (package / "PTBR.tra").read_bytes()
    if not translation.startswith(b"AGSTranslation\0"):
        raise ValueError("PTBR.tra inválido")
    contents = {"PTBR.tra": translation, "Jogar PT-BR.cmd": LAUNCHER}
    with TemporaryDirectory(prefix=".crimson-ptbr-", dir=folder) as directory:
        staging = Path(directory)
        update = {}
        for name, digest in files.items():
            target = folder / name
            if target.is_symlink() or (target.exists() and not target.is_file()):
                raise ValueError(f"destino inválido: {target}")
            expected = digest or sha256(contents[name]).hexdigest()
            if target.exists():
                if sha256(target.read_bytes()).hexdigest() == expected:
                    continue
                if not replace:
                    raise ValueError(f"{target.name} já existe e é diferente. Use --substituir para atualizar.")
            update[staging / name] = target
        for temporary in update:
            if temporary.name == LOCALIZED:
                with temporary.open("wb") as output:
                    restore(original, (package / "crimson-windows.bsdiff").read_bytes(), output)
            else:
                temporary.write_bytes(contents[temporary.name])
        for temporary, target in update.items():
            os.replace(temporary, target)
    return folder / "Jogar PT-BR.cmd"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pasta", type=Path, help="pasta que contém o executável original do jogo")
    parser.add_argument("--substituir", action="store_true", help="atualiza arquivos PT-BR instalados")
    args = parser.parse_args()
    try:
        launcher = install(args.pasta.resolve(strict=True), args.substituir)
    except (OSError, ValueError, EOFError) as error:
        print(f"Erro: {error}", file=sys.stderr)
        return 1
    print(f"Tradução instalada. Para jogar, abra {launcher}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
