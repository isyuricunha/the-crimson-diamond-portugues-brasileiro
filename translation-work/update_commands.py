"""Maintenance-only: patch the verified game with exact command normalization."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
from struct import pack_into
from bsdiff4 import patch
from crimson_ags import archive, script
from command_normalization import script_edits,apply_script_edits,SITE,ORIGINAL,COMPARE,command_rules
from update_graphics import locate,extend_patch

def global_script(data):
    magic = b"SCOMZ" + bytes(3)
    pos = data.find(magic)
    while pos >= 0:
        item, end = script(data, pos)
        if item.sections == [("GlobalScript.asc", 0)]:
            return item, pos, end
        pos = data.find(magic, end)
    raise ValueError("global script missing")


def prepare_script_update(stock, current, rules):
    """Replace only spans emitted by this patcher; verify the old patch first."""
    before, start, end = global_script(stock)
    prior, prior_start, prior_end = global_script(current)
    stock_script = stock[start:end]
    prior_script = current[prior_start:prior_end]
    new_edits, _, _ = script_edits(stock_script, 0, rules)
    expected = apply_script_edits(stock_script, new_edits)
    if prior_script == stock_script:
        return ([(prior_start+a, prior_start+b, chunk) for a,b,chunk in new_edits],
                prior_start, before, expected)
    literals = [prior.strings[k] for k in sorted(prior.strings) if k >= len(before.code)]
    if not literals or len(literals) % 2:
        raise ValueError("unrecognized existing parser normalization")
    previous_rules = dict(zip(literals[::2], literals[1::2]))
    if 2 * len(previous_rules) != len(literals):
        raise ValueError("duplicate existing exact commands")
    prev_edits, _, _ = script_edits(stock_script, 0, previous_rules)
    if apply_script_edits(stock_script, prev_edits) != prior_script:
        raise ValueError("existing parser normalization cannot be reproduced from verified source")
    old_spans = sorted(prev_edits, key=lambda edit: edit[:2])
    new_spans = sorted(new_edits, key=lambda edit: edit[:2])
    if [e[:2] for e in old_spans] != [e[:2] for e in new_spans]:
        raise ValueError("incompatible parser edit layouts")
    rebased = []
    shift = prior_start
    for (a,b,old),(_,_,new) in zip(old_spans,new_spans):
        if old != new:
            rebased.append((a+shift,a+shift+len(old),new))
        shift += len(old) - (b-a)
    return rebased, prior_start, before, expected


def main():
    p=argparse.ArgumentParser()
    p.add_argument("original",type=Path)
    p.add_argument("localized",type=Path)
    p.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1])
    a=p.parse_args()
    src=a.original.read_bytes();old=a.localized.read_bytes()
    delta_path=a.root/"PTBR/crimson-windows.bsdiff"
    launcher=a.root/"PTBR/launcher.go"
    code=launcher.read_text(encoding="utf-8")
    for name,data in (("sourceSHA",src),("targetSHA",old)):
        if sha256(data).hexdigest()!=re.search(rf'{name}\s*=\s*"([a-f0-9]+)"',code)[1]:
            raise ValueError(f"{name} mismatch")
    previous=delta_path.read_bytes()
    if patch(src,previous)!=old:raise ValueError("existing delta mismatch")
    assets=archive(old)
    data=assets["game28.dta"]
    stock = archive(src)["game28.dta"]
    edits, pos, before, expected = prepare_script_update(stock, data, command_rules())
    if not edits:
        print("Exact parser commands already current")
        return
    changed = apply_script_edits(data, edits)
    after, new_end = script(changed, pos)
    if changed[pos:new_end] != expected:
        raise ValueError("rebased parser edits differ from independently rebuilt script")
    assert after.code[:SITE]==before.code[:SITE]
    assert after.code[SITE+2:len(before.code)]==before.code[SITE+2:]
    assert after.imports==before.imports+[COMPARE]
    assert after.exports==before.exports and after.sections==before.sections
    assert all(after.fixups[k]==v for k,v in before.fixups.items())
    assert all(after.strings[k]==v for k,v in before.strings.items())
    start,table_end,entries=locate(old)
    hdr=bytearray(old[start:table_end])
    shift=0
    game_offset=entries["game28.dta"][1]
    for name,(slot,offset,size) in sorted(entries.items(),key=lambda item:item[1][1]):
        new_size=len(changed) if name=="game28.dta" else size
        pack_into("<QQ",hdr,slot-start,offset-start+shift,new_size)
        shift+=new_size-size
    edits=[(start,table_end,bytes(hdr))]+[(game_offset+x,game_offset+y,z) for x,y,z in edits]
    new=apply_script_edits(old,edits)
    assert archive(new)==(assets|{"game28.dta":changed})
    delta=extend_patch(previous,old,edits)
    assert patch(src,delta)==new
    code=re.sub(r'(targetSHA\s*=\s*")[a-f0-9]+(")',rf'\g<1>{sha256(new).hexdigest()}\2',code)
    code=re.sub(r'(targetSize\s*=\s*)\d+',rf'\g<1>{len(new)}',code)
    delta_path.write_bytes(delta)
    launcher.write_text(code,encoding="utf-8",newline="\n")
    a.localized.write_bytes(new)
    print("Verified",len(command_rules()),"exact commands; delta bytes",len(delta),sha256(new).hexdigest())

if __name__=="__main__":
    main()
