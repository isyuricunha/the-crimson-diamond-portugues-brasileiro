#!/usr/bin/env python3
"""Apply the approved display-only substitutions to a verified local candidate.

Run with a staged copy of the existing delta and launcher and the unchanged
matching EXE. The original game is read-only. No source literal is printed or
saved in any generated artifact.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re

from bsdiff4 import patch
from bsdiff4.format import read_patch

from catalog import PRISTINE
from native_neutral_delta import verify_literal_edits
from native_neutral_display import DELTA, PATH, check_binary, plan
from transactions import safe_path
from update_graphics import apply_edits, extend_patch


def install(root, original_path, candidate_path, *, inspect_only=False):
    raw = safe_path(root, PATH).read_bytes()
    source_size, target_size, slots = plan(raw)
    launcher = safe_path(root, "PTBR/launcher.go")
    delta_path = safe_path(root, DELTA)
    graphics = safe_path(root, "translation-work/graphics-catalog.json")
    original, candidate = original_path.read_bytes(), candidate_path.read_bytes()
    digest = lambda value: sha256(value).hexdigest()
    old_code = launcher.read_text("utf-8")
    old_delta = delta_path.read_bytes()
    if (len(original) != source_size or digest(original) != PRISTINE
            or len(candidate) != target_size
            or f'sourceSHA     = "{PRISTINE}"' not in old_code
            or f'targetSHA     = "{digest(candidate)}"' not in old_code
            or patch(original, old_delta) != candidate):
        raise ValueError("stock or previous native build does not match")
    check_binary(original, slots, "source")
    check_binary(candidate, slots, "target")
    layout = [(slot.target, slot.target + slot.length, slot.literal()) for slot in slots]
    localized = apply_edits(candidate, layout)
    if len(localized) != target_size:
        raise ValueError("display edit changed the executable size")
    check_binary(localized, slots, "target", replaced=True)
    # Existing delta mappings are retained only outside the removed slots. The
    # new slot is emitted as a literal extra, not a subtraction from stock.
    delta = extend_patch(old_delta, candidate, layout)
    verify_literal_edits(delta, [(s.source, s.target, s.literal()) for s in slots],
                         source_size=source_size, target_size=target_size)
    if patch(original, delta) != localized:
        raise ValueError("display delta did not reconstruct the verified candidate")
    streams = read_patch(BytesIO(delta))
    for s in slots:
        secret = original[s.source:s.source + s.length - 1]
        if secret in localized or any(secret in block for block in streams):
            raise ValueError("native display exclusion failed")
    localized_sha = digest(localized)
    delta_sha = digest(delta)
    new_code, count = re.subn(r'(targetSHA\s*=\s*")[a-f0-9]{64}(")',
                               r'\g<1>' + localized_sha + r'\2', old_code)
    if count != 1:
        raise ValueError("launcher target hash not unique")
    gfx = json.loads(graphics.read_bytes())
    if gfx["localized_sha256"] != digest(candidate) or gfx["applied_delta_sha256"] != digest(old_delta):
        raise ValueError("graphics receipt does not match the previous candidate")
    gfx["localized_sha256"] = localized_sha
    gfx["applied_delta_sha256"] = delta_sha
    gfx_bytes = (json.dumps(gfx, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    report = {"slots": len(slots), "exe_sha256": localized_sha, "delta_sha256": delta_sha,
              "same_size": True, "native_display_anchors": True, "source_consumed": False}
    if inspect_only:
        return report
    certificate = json.loads(raw)
    if certificate["delta_sha256"] != delta_sha or certificate["target_sha256"] != localized_sha:
        raise ValueError("native display proof does not match the certified delta and executable")
    delta_path.write_bytes(delta)
    launcher.write_text(new_code, encoding="utf-8", newline="\n")
    graphics.write_bytes(gfx_bytes)
    candidate_path.write_bytes(localized)
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("original", type=Path)
    cli.add_argument("candidate", type=Path)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--inspect", action="store_true", help="Prove and print hashes without writing outputs")
    args = cli.parse_args()
    if (args.candidate.resolve() == args.original.resolve()
            or args.candidate.is_file() and args.original.is_file() and args.candidate.samefile(args.original)):
        cli.error("candidate must be an independent localized copy")
    try:
        result = install(args.root, args.original, args.candidate, inspect_only=args.inspect)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        # Error diagnostics may contain parsed input; do not echo them.
        cli.exit(1, f"native display update refused ({type(exc).__name__})\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
