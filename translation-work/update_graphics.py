"""Maintenance: render localized AGS v12 sprites and extend the verified BSDIFF."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from struct import pack, pack_into, unpack_from
from PIL import Image, ImageDraw, ImageFont
from bsdiff4 import patch
from bsdiff4.format import read_patch, unpack_control_block, pack_control_block, write_patch
from crimson_ags import archive
from quiz_footer import QUIZ_FOOTER_SPRITE, render_quiz_footer

TITLES={2745:("Capítulo 1:","Apresentações"),2851:("Na manhã","seguinte"),
3148:("Capítulo 2:","Investigações"),4031:("Capítulo 2:","Excursões"),
4032:("Capítulo 3:","Investigações"),4033:("Capítulo 4:","Tensões"),
4841:("Capítulo 5:","Escalada"),6242:("Capítulo 6:","Confrontos"),7340:("Capítulo 7:","Conclusões")}
TOOLBAR={7606:"Salvar jogo",7613:"Salvar jogo",7607:"Carregar",7609:"Carregar",
7602:"Inventário",7608:"Inventário",7604:"Caderno",7611:"Caderno"}
HOVER={7613,7609,7608,7611}
MAP_LABELS=[
((34,6,78,19),"Estufa"),((120,10,163,28),"Planta\nbaixa"),
((49,35,79,47),"Estudo"),((113,47,141,57),"Cozinha"),
((46,64,77,81),"Sala de\nbilhar"),((116,70,142,86),"Sala de\njantar"),
((47,97,70,106),"Armário"),((116,96,132,106),"Bar"),
((40,125,69,142),"Lavabo"),((39,164,67,175),"Salão"),
((101,169,132,179),"Entrada"),((188,18,224,38),"Quarto do\ndono"),
((257,17,289,38),"Hóspede"),((258,44,290,66),"Hóspede"),
((189,87,226,102),"Hóspede"),((258,73,293,94),"Quarto de\nserviço"),
((194,114,222,130),"Rouparia"),((193,153,233,164),"Banheiro"),
((267,139,293,155),"Quarto\nextra"),((266,176,297,185),"Varanda")]

def text_mask(text,font_source,w,h):
    if isinstance(font_source,BytesIO):
        font_source.seek(0)
    f=ImageFont.truetype(font_source,64)
    l,t,r,b=f.getbbox(text)
    m=Image.new("L",(r-l,b-t))
    ImageDraw.Draw(m).text((-l,-t),text,font=f,fill=255)
    scale=min(w/m.width,h/m.height)
    return m.resize((max(1,round(m.width*scale)),max(1,round(m.height*scale))),
                    Image.Resampling.LANCZOS).point(lambda v:255 if v>=105 else 0)

def center(im,text,font,box,color,shadow=None):
    x,y,r,b=box
    m=text_mask(text,font,r-x,b-y)
    loc=(x+(r-x-m.width)//2,y+(b-y-m.height)//2)
    if shadow:
        im.paste(shadow,(loc[0]+2,loc[1]+2),m)
    im.paste(color,loc,m)

HELP_LINES = [
    (7,18,280,"Ajuda e atalhos de comandos",""),
    (7,33,139,"Espaço"," - Repetir comando"),
    (7,44,139,"ESC ou F1"," - Menu principal"),
    (7,55,139,"i ou TAB"," - Inventário"),
    (7,66,139,"n"," - Caderno"),
    (7,77,139,"l / Ctrl+l"," - Olhar"),
    (7,88,139,"x / Ctrl+e"," - Examinar"),
    (7,99,139,"s"," - Procurar"),
    (7,110,139,"g"," - Pegar"),
    (7,121,139,"t / Ctrl+t"," - Falar com"),
    (7,132,139,"a ab / Ctrl+a"," - Perguntar..."),
    (153,33,310,"o"," - Abrir (o d = abrir porta)"),
    (153,44,310,"c"," - Fechar (c d = fechar porta)"),
    (153,55,310,"F5 / Ctrl+s"," - Salvar jogo"),
    (153,66,310,"F7 / Ctrl+r"," - Carregar jogo"),
    (153,77,310,"\\ / PAUSAR"," - Pausar"),
    (153,94,216,"mm"," - Margot"),
    (153,105,216,"aa"," - Albert"),
    (153,116,216,"cc"," - Corvus"),
    (153,127,216,"ss"," - Nessa"),
    (222,94,310,"nn"," - Nathan"),
    (222,105,310,"kk"," - Kimi"),
    (222,116,310,"ee"," - Evan"),
    (222,127,310,"jj"," - Jack"),
    (7,150,310,"a ab hospedaria"," = Perguntar sobre a hospedaria"),
    (7,161,310,"l aa"," = Olhar para Albert"),
    (7,179,310,"ww + direção"," = Andar (ww e = andar para leste)"),
]

def render_help(original, font_source):
    im=original.convert("RGBA")
    # Preserve the original frame and close button; replace text only.
    draw=ImageDraw.Draw(im)
    draw.rectangle((5,14,284,36),fill=(85,85,85,255))
    draw.rectangle((5,32,314,191),fill=(85,85,85,255))
    for x,y,right,key,description in HELP_LINES:
        color=(255,255,255,255) if y==18 else (255,255,85,255)
        if y==77 and key.endswith(" / PAUSAR"):
            key=chr(92)+" / PAUSAR"
        for size in ((16,14,12) if y==18 else (14,12,10)):
            font_source.seek(0)
            font=ImageFont.truetype(font_source,size)
            l,t,r,b=font.getbbox(key+description)
            if r-l<=right-x and b-t<=(14 if y in (18,179) else 11): break
        else:
            raise ValueError(f"help label exceeds available width: {key}")
        # Use a shared baseline for both colors, and snap to the EGA palette.
        mask=Image.new("L",(max(1,r-l),max(1,b-t)))
        drawmask=ImageDraw.Draw(mask)
        drawmask.text((-l,-t),key,font=font,fill=255)
        mask=mask.point(lambda value:255 if value>=100 else 0)
        im.paste(color,(x+l,y),mask)
        mask=Image.new("L",(max(1,r-l),max(1,b-t)))
        ImageDraw.Draw(mask).text((font.getlength(key)-l,-t),description,font=font,fill=255)
        im.paste((255,255,255,255),(x+l,y),mask.point(lambda v:255 if v>=100 else 0))
    return im

INTRO_FRAMES = {i: ("apresenta"[:i-6116] if i<6124 else "apresenta")
                for i in range(6117,6125)}


def render_intro(n, original):
    # Glyph bounds of the original 320x200 type-on animation. Each prefix
    # uses only letters already present in that original frame. Preserve
    # the creator's name exactly and reuse original pixel glyphs.
    im=original.convert("RGBA")
    boxes={"a":(80,128,100,160), "p":(7,160,27,192),
           "r":(30,160,46,192), "e":(49,160,69,192),
           "s":(72,160,88,192), "n":(115,160,135,192),
           "t":(138,160,154,192)}
    glyphs={k:im.crop(box) for k,box in boxes.items()}
    im.paste(im.getpixel((0,199)),(0,160,320,200))
    x=7
    for char in INTRO_FRAMES[n]:
        glyph=glyphs[char]
        if glyph.getextrema()[3][1]==0:
            raise ValueError(f"missing intro glyph {char} in {n}")
        im.paste(glyph,(x,160))
        x+=glyph.width+3
    return im


def render(n,original,pixel_font,script_font,map_font):
    im=original.convert("RGBA")
    if n in INTRO_FRAMES:
        return render_intro(n,original)
    if n==3722:
        return render_help(original,pixel_font)
    if n==QUIZ_FOOTER_SPRITE:
        return render_quiz_footer(original,pixel_font)
    if n in TITLES:
        transparent=im.getextrema()[3][0]==0
        im=Image.new("RGBA",im.size,(255,0,255,0) if transparent else (0,0,0,255))
        for text,box in zip(TITLES[n],((5,5,313,96),(5,101,313,194))):
            center(im,text,script_font,box,(255,255,85,255),(0,0,0,255))
    elif n in TOOLBAR:
        im=Image.new("RGBA",im.size,(255,255,255,255))
        center(im,TOOLBAR[n],pixel_font,(0,0,im.width,im.height),
               (170,0,0,255) if n in HOVER else (0,0,0,255))
    elif n==4875:
        for y in range(12):
            for x in range(im.width):
                r,g,b,a=im.getpixel((x,y))
                if a and r>180 and g>180 and b<140:
                    im.putpixel((x,y),(85,85,255,255))
        glyphs={"N":("1001","1101","1011","1001","1001"),
                "O":("0110","1001","1001","1001","0110"),
                "T":("111","010","010","010","010"),
                "A":("0110","1001","1111","1001","1001"),
                "S":("0111","1000","0110","0001","1110")}
        x=11
        for char in "NOTAS":
            glyph=glyphs[char]
            for yy,line in enumerate(glyph):
                for xx,bit in enumerate(line):
                    if bit=="1":
                        im.putpixel((x+xx,2+yy+(x+xx-11)//7),(255,255,85,255))
            x+=len(glyph[0])+1
    elif n==7353:
        # Remove connected ink components belonging to the greeting,
        # including descenders; preserve the decorative lines below it.
        ink={(x,y) for y in range(15,65) for x in range(36,200)
             if (c:=im.getpixel((x,y)))[3] and c[2]>c[0]+40 and c[2]>c[1]+40}
        while ink:
            todo=[ink.pop()]
            component=set(todo)
            while todo:
                x,y=todo.pop()
                for dx,dy in ((-1,0),(1,0),(0,-1),(0,1),(-1,-1),(1,1),(-1,1),(1,-1)):
                    q=(x+dx,y+dy)
                    if q in ink:
                        ink.remove(q)
                        component.add(q)
                        todo.append(q)
            if min(y for x,y in component)<45:
                for point in component:
                    im.putpixel(point,(255,255,255,255))
        center(im,"Querida Nancy",script_font,(42,20,195,46),(85,85,255,255))
    elif n in (7907,7909):
        for i,(box,label) in enumerate(MAP_LABELS):
            x,y,r,b=box
            if n==7907 and i in (12,13,14):
                label+=f" {i-11}"
            for yy in range(y,b):
                for xx in range(x,r):
                    c=im.getpixel((xx,yy))
                    if c[3] and c[0]==c[1]==c[2] and c[0]<150:
                        im.putpixel((xx,yy),(255,255,255,255))
            parts=label.split("\n")
            h=(b-y)//len(parts)
            for j,part in enumerate(parts):
                center(im,part,map_font,(x,y+j*h,r,y+(j+1)*h),(85,85,85,255))
        if n==7907:
            ImageDraw.Draw(im).rectangle((76,168,94,176),fill=(255,255,255,255))
            center(im,"Porta",map_font,(76,167,96,177),(85,85,85,255))
    else: raise ValueError(f"unknown sprite {n}")
    return im

def locate(raw):
    start=unpack_from("<Q",raw,len(raw)-20)[0]
    if raw[start:start+7]!=b"CLIB\x1a\x1e\0":
        raise ValueError("unexpected CLIB")
    pos=raw.index(b"\0",start+15)+1
    count=unpack_from("<I",raw,pos)[0]
    pos+=4
    entries={}
    for _ in range(count):
        end=raw.index(b"\0",pos)
        name=raw[pos:end].decode("ascii")
        offset,size=unpack_from("<QQ",raw,end+2)
        entries[name]=(end+2,start+offset,size)
        pos=end+18
    return start,pos,entries

def sprite_edits(sprites,index,images):
    if sprites[:2]!=b"\x0c\0" or index[:12]!=b"SPRINDEX\x0b\0\0\0":
        raise ValueError("unexpected sprite format")
    index=bytearray(index)
    n=unpack_from("<I",index,20)[0]
    slot=24+n*4
    offsets=unpack_from(f"<{n}Q",index,slot)
    starts=sorted((o,i) for i,o in enumerate(offsets) if o)
    edits=[]
    shift=0
    for j,(offset,i) in enumerate(starts):
        pack_into("<Q",index,slot+i*8,offset+shift)
        if i not in images: continue
        end=starts[j+1][0] if j+1<len(starts) else len(sprites)
        im=images[i]
        w,h=unpack_from("<HH",sprites,offset+4)
        if (w,h)!=im.size: raise ValueError(f"dimensions changed: {i}")
        raw=im.tobytes("raw","BGRA")
        payload=pack("<BBBBHHI",4,0,0,0,w,h,len(raw))+raw
        edits.append((offset,end,payload))
        shift+=len(payload)-(end-offset)
    if len(edits)!=len(images): raise ValueError("missing sprites")
    return bytes(index),edits

def apply_edits(old,edits):
    parts=[]
    end=0
    for a,b,repl in sorted(edits):
        if not end<=a<=b<=len(old): raise ValueError("overlapping edits")
        parts.extend((old[end:a],repl))
        end=b
    parts.append(old[end:])
    return b"".join(parts)

def extend_patch(previous,old,edits):
    """Keep the prior BSDIFF source mappings outside edited target ranges."""
    ctrl,diff,extra=read_patch(BytesIO(previous))
    segments=[]
    t=s=di=ei=0
    for x,y,z in unpack_control_block(ctrl):
        if x: segments.append((t,t+x,s,di))
        t+=x
        s+=x
        di+=x
        if y: segments.append((t,t+y,None,ei))
        t+=y
        ei+=y
        s+=z
    if t!=len(old) or di!=len(diff) or ei!=len(extra):
        raise ValueError("old delta structure mismatch")
    controls=[]
    diffs=bytearray()
    extras=bytearray()
    current=j=0
    def unchanged(a,b):
        nonlocal j,current
        while a<b:
            while segments[j][1]<=a: j+=1
            lo,hi,source,offset=segments[j]
            stop=min(hi,b)
            n=stop-a
            p=offset+a-lo
            if source is None:
                controls.append((0,n,0))
                extras.extend(extra[p:p+n])
            else:
                wanted=source+a-lo
                if wanted!=current: controls.append((0,0,wanted-current))
                controls.append((n,0,0))
                diffs.extend(diff[p:p+n])
                current=wanted+n
            a=stop
    end=0
    for a,b,repl in sorted(edits):
        unchanged(end,a)
        if repl:
            controls.append((0,len(repl),0))
            extras.extend(repl)
        end=b
    unchanged(end,len(old))
    f=BytesIO()
    write_patch(f,pack_control_block(*controls),bytes(diffs),bytes(extras))
    return f.getvalue()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("original",type=Path)
    p.add_argument("localized",type=Path)
    p.add_argument("sprites",type=Path)
    p.add_argument("--script-font",required=True)
    p.add_argument("--map-font",required=True)
    p.add_argument("--preview",required=True,type=Path)
    p.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument("--apply",action="store_true")
    p.add_argument("--sprite",type=int,action="append",help="Update only these catalogued sprites")
    ns=p.parse_args()
    root=ns.root
    original=ns.original.read_bytes()
    old=ns.localized.read_bytes()
    delta_path=root/"PTBR/crimson-windows.bsdiff"
    launcher=root/"PTBR/launcher.go"
    code=launcher.read_text(encoding="utf-8")
    for name,data in (("sourceSHA",original),("targetSHA",old)):
        if sha256(data).hexdigest()!=re.search(rf'{name}\s*=\s*"([a-f0-9]+)"',code)[1]:
            raise ValueError(f"{name} mismatch")
    previous=delta_path.read_bytes()
    if patch(original,previous)!=old: raise ValueError("existing patch mismatch")
    base=archive(original)
    assets=archive(old)
    doc=json.loads((root/"translation-work/graphics-catalog.json").read_bytes())
    if sha256(base["acsprset.spr"]).hexdigest()!=doc["resource_sha256"]:
        raise ValueError("original sprites hash mismatch")
    images={}
    ns.preview.mkdir(parents=True,exist_ok=True)
    for row in doc["entries"]:
        n=row["sprite"]
        if ns.sprite and n not in ns.sprite: continue
        im=Image.open(ns.sprites/f"spr{n:05}.png")
        if list(im.size)!=row["size"]: raise ValueError(f"unexpected dimensions {n}")
        result=render(n,im,BytesIO(assets["agsfnt6.ttf" if n==3722 else "agsfnt5.ttf"]),ns.script_font,ns.map_font)
        result.save(ns.preview/f"pt-{n:05}.png")
        images[n]=result
    if ns.sprite and set(images)!=set(ns.sprite): raise ValueError("unknown sprite selection")
    if not ns.apply:
        print(f"Rendered {len(images)} previews")
        return
    index,sprite_changes=sprite_edits(assets["acsprset.spr"],assets["sprindex.dat"],images)
    start,table_end,entries=locate(old)
    hdr=bytearray(old[:table_end])
    new_sprites=apply_edits(assets["acsprset.spr"],sprite_changes)
    changes={"sprindex.dat":index,"acsprset.spr":new_sprites}
    edits=[]
    shift=0
    for name,(slot,offset,size) in sorted(entries.items(),key=lambda pair:pair[1][1]):
        updated=changes.get(name)
        new_size=len(updated) if updated is not None else size
        pack_into("<QQ",hdr,slot,offset-start+shift,new_size)
        if name=="sprindex.dat": edits.append((offset,offset+size,index))
        elif name=="acsprset.spr": edits.extend((offset+a,offset+b,c) for a,b,c in sprite_changes)
        shift+=new_size-size
    edits.append((start,table_end,bytes(hdr[start:])))
    new=apply_edits(old,edits)
    if archive(new)!=(assets|changes): raise ValueError("archive reconstruction mismatch")
    delta=extend_patch(previous,old,edits)
    if patch(original,delta)!=new: raise ValueError("new delta reconstruction mismatch")
    code=re.sub(r'(targetSHA\s*=\s*")[a-f0-9]+(")',rf'\g<1>{sha256(new).hexdigest()}\2',code)
    code=re.sub(r'(targetSize\s*=\s*)\d+',rf'\g<1>{len(new)}',code)
    delta_path.write_bytes(delta)
    launcher.write_bytes(code.encode("utf-8"))
    ns.localized.write_bytes(new)
    print(f"Verified {len(images)} sprites; delta {len(delta)} bytes; SHA-256 {sha256(new).hexdigest()}")

if __name__=="__main__":
    main()
