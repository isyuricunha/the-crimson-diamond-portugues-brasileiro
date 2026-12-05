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
    pos=data.find(b"SCOM\x5a\0\0\0")
    while pos>=0:
        item,end=script(data,pos)
        if item.sections==[("GlobalScript.asc",0)]:break
        pos=data.find(b"SCOM\x5a\0\0\0",end)
    if pos<0:raise ValueError("global script missing")
    edits,_,before=script_edits(data,pos)
    changed=apply_script_edits(data,edits)
    after,_=script(changed,pos)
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
