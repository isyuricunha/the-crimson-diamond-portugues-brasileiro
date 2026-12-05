"""Extend a verified localized Windows game dictionary, preserving all other assets.

Maintenance only: requires bsdiff4. Never modifies the original game file.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from struct import pack_into, unpack_from

from bsdiff4 import patch
from bsdiff4.format import read_patch, unpack_control_block, pack_control_block, write_patch

from crimson_ags import archive
from parser_vocab import add_words, read_words


def rebuild(raw, profile):
    contents = archive(raw)
    original = contents["game28.dta"]
    _, old_end, _ = read_words(original)
    modified = add_words(original, profile)
    _, new_end, _ = read_words(modified)
    contents["game28.dta"] = modified
    start = unpack_from("<Q", raw, len(raw)-20)[0]
    if raw[start:start+7] != b"CLIB\x1a\x1e\0":
        raise ValueError("unexpected archive header")
    pos = raw.index(b"\0", start+15)+1
    count = unpack_from("<I", raw, pos)[0]
    pos += 4
    table = []
    insertion = None
    for _ in range(count):
        end = raw.index(b"\0", pos)
        name = raw[pos:end].decode("ascii")
        table.append((name, end+2))
        if name == "game28.dta":
            insertion = start + unpack_from("<Q", raw, end+2)[0] + old_end
        pos = end+18
    out = bytearray(raw[:pos])
    for name, where in table:
        payload = contents[name]
        pack_into("<QQ", out, where, len(out)-start, len(payload))
        out.extend(payload)
    out.extend(raw[-20:])
    result = bytes(out)
    if archive(result) != contents or insertion is None:
        raise ValueError("archive verification failed")
    return result, insertion, new_end-old_end


def extend_delta(previous, old, new, insertion, shift):
    if shift < 0 or len(new) != len(old)+shift or new[insertion+shift:] != old[insertion:]:
        raise ValueError("unexpected target layout")
    insert = new[insertion:insertion+shift]
    aligned = new[:insertion]+new[insertion+shift:]
    ctrl,diff,extra = read_patch(BytesIO(previous))
    controls = []
    diffs = bytearray()
    extras = bytearray()
    t = di = ei = 0
    inserted = False

    def emit(x, y, z, d, e):
        if x or y or z:
            controls.append((x,y,z))
            diffs.extend(d)
            extras.extend(e)

    def corrected(start, block):
        out = bytearray()
        for j in range(0,len(block),65536):
            chunk = block[j:j+65536]
            o = old[start+j:start+j+len(chunk)]
            n = aligned[start+j:start+j+len(chunk)]
            out.extend(chunk if o == n else bytes((v+b-a)&255 for v,a,b in zip(chunk,o,n)))
        return bytes(out)

    for x,y,z in unpack_control_block(ctrl):
        d = corrected(t,diff[di:di+x])
        e = aligned[t+x:t+x+y]
        if not inserted and t <= insertion <= t+x+y:
            if insertion < t+x:
                cut = insertion-t
                emit(cut,len(insert),0,d[:cut],insert)
                emit(x-cut,y,z,d[cut:],e)
            else:
                cut = insertion-(t+x)
                emit(x,y+len(insert),z,d,e[:cut]+insert+e[cut:])
            inserted = True
        else:
            emit(x,y,z,d,e)
        di += x
        ei += y
        t += x+y
    if not inserted or t != len(old) or di != len(diff) or ei != len(extra):
        raise ValueError("delta structure mismatch")
    if len(diffs)+len(extras) != len(new):
        raise ValueError("delta target size mismatch")
    f = BytesIO()
    write_patch(f,pack_control_block(*controls),bytes(diffs),bytes(extras))
    return f.getvalue()


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("original",type=Path)
    args.add_argument("localized",type=Path)
    args.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1])
    ns = args.parse_args()
    source = ns.original.read_bytes()
    old = ns.localized.read_bytes()
    p = ns.root/"PTBR/crimson-windows.bsdiff"
    launcher = ns.root/"PTBR/launcher.go"
    code = launcher.read_text(encoding="utf-8")
    for name,data in (("sourceSHA",source),("targetSHA",old)):
        match = re.search(rf'{name}\s*=\s*"([a-f0-9]+)"',code)
        if not match or sha256(data).hexdigest()!=match[1]:
            raise ValueError(f"{name} mismatch")
    previous = p.read_bytes()
    if patch(source,previous)!=old:
        raise ValueError("previous delta mismatch")
    profile = json.loads((ns.root/"translation-work/parser-vocabulary.json").read_text(encoding="utf-8"))
    new,insertion,shift = rebuild(old,profile)
    if not shift:
        print("Dictionary already current")
        return
    delta = extend_delta(previous,old,new,insertion,shift)
    if patch(source,delta)!=new:
        raise ValueError("new delta mismatch")
    code = re.sub(r'(targetSHA\s*=\s*")[a-f0-9]+(")',rf'\g<1>{sha256(new).hexdigest()}\2',code)
    code = re.sub(r'(targetSize\s*=\s*)\d+',rf'\g<1>{len(new)}',code)
    # All content validated before changing the release inputs.
    p.write_bytes(delta)
    launcher.write_bytes(code.encode("utf-8"))
    ns.localized.write_bytes(new)
    print("Verified BSDIFF:",len(delta),"bytes; SHA256",sha256(new).hexdigest())

if __name__ == "__main__":
    main()
