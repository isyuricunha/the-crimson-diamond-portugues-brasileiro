"""Build static field notes; all browser assets are served by this site."""
from __future__ import annotations
import hashlib
import html
import json
import posixpath
import re
import shutil
import subprocess
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "_site"
DATA = ROOT / "data"
THEME_CACHE = ROOT / ".cache" / "yutheme"
HINT = "https://www.thecrimsondiamond.com/The-Crimson-Diamond-Hintbook.html"
WALK = "https://www.walkthroughking.com/text/crimsondiamond.aspx"
REPO = "https://github.com/isyuricunha/the-crimson-diamond-portugues-brasileiro"
THEME = "https://github.com/isyuricunha/yutheme"
QA = REPO + "/blob/e220b735304a7c339f99f9fa37e641c7c90d50d5/translation-work/reports/gameplay-qa-20261205.md"

def read(name):
    return json.loads((DATA / (name + ".json")).read_text(encoding="utf-8"))

def esc(x):
    return html.escape(str(x), quote=True)

def local(current, target):
    path, sep, anchor = target.partition("#")
    if not path:
        return "#" + anchor
    result = posixpath.relpath(path.strip("/") or ".", current.strip("/") or ".")
    if path.endswith("/") or path == "/":
        result = result.rstrip("/") + "/"
    return result + (sep + anchor if sep else "")

def link(current, target, title, attrs=""):
    return f'<a href="{esc(local(current,target))}"{attrs}>{esc(title)}</a>'

def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")

def fetch_theme():
    lock = read("theme-lock")
    dest = OUT / "yutheme"
    dest.mkdir(parents=True, exist_ok=True)
    for name, expected in lock["files"].items():
        cache = THEME_CACHE / name
        if not cache.is_file() or hashlib.sha256(cache.read_bytes()).hexdigest() != expected:
            url = f'https://raw.githubusercontent.com/{lock["repo"]}/{lock["revision"]}/{name}'
            for attempt in range(3):
                try:
                    with urlopen(url, timeout=15) as response:
                        data = response.read(2_000_000)
                    break
                except (TimeoutError, URLError):
                    if attempt == 2:
                        raise
                    time.sleep(attempt + 1)
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError("Unexpected upstream digest for " + name)
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_bytes(data)
        target = dest / (name if name.startswith("src/") else Path(name).name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cache, target)
    contract = json.loads((dest / "theme-contract.json").read_text())
    if contract["version"] != lock["version"] or contract["cssSha256"] != lock["files"]["styles/yutheme.css"]:
        raise ValueError("YuTheme contract differs from locked core")
    effect = "src/effects/starfield-depth.ts"
    # Keep the byte-identical sources beside their AGPL notices. Compile only
    # the official, dependency-free browser entry point; do not rewrite it.
    target = dest / "effects"
    target.mkdir()
    subprocess.run([
        "node", str(ROOT / "node_modules/typescript/bin/tsc"),
        "--strict", "--target", "esnext", "--module", "esnext",
        "--typeRoots", str(ROOT / ".cache" / "types"),
        "--outDir", str(target), str(dest / effect),
    ], check=True, cwd=ROOT)
    (target / "starfield-depth.js").rename(target / "starfield.js")


def chapter_path(n):
    return f"capitulo-{n}/"

STATES = {
    "gameplay": "Aceito em jogo",
    "rejected": "Recusado em jogo",
    "candidate": "Não testado nesta cena",
    "reference": "Na referência",
    "structural": "No código, sem teste na cena",
}


def command_variants(cmd):
    english = ([cmd["en"]] if cmd["en"] is not None else []) + cmd.get("en_alternates", [])
    return [("pt_br", variant) for variant in cmd["pt_br"]] + [("en", variant) for variant in english]


def check(chapters, commands, answers):
    if [c["chapter"] for c in chapters] != list(range(1, 8)):
        raise ValueError("Expected seven ordered chapters")
    goals = {(c["chapter"], g["id"]) for c in chapters for g in c["goals"]}
    if len(goals) != sum(len(c["goals"]) for c in chapters):
        raise ValueError("Duplicate objective")
    ids = set()
    campaign = read("campaign-v1012")
    campaign_build = campaign["release"]
    if len(campaign["coverage"]) != 7 or campaign_build != "v1.0.12":
        raise ValueError("Invalid campaign coverage")
    expected = {}
    for entry in campaign["entries"]:
        for v in entry["observations"]:
            key = (entry["id"], entry["chapter"], v["language"], v["text"])
            if key in expected or v["status"] not in {"gameplay", "rejected", "reference"} or not v["result"].strip():
                raise ValueError("Invalid or duplicate campaign observation")
            expected[key] = (v["status"], v["result"])
    actual = {}
    for cmd in commands:
        if not re.fullmatch(r"c\d+-\d+", cmd["id"]) or cmd["id"] in ids:
            raise ValueError("Invalid or duplicate command id")
        ids.add(cmd["id"])
        variants = command_variants(cmd)
        if (cmd["chapter"], cmd["goal"]) not in goals or not variants:
            raise ValueError("Orphan command or missing variant")
        seen = set()
        for language, v in variants:
            key = (cmd["id"], cmd["chapter"], language, v["text"])
            if key in seen or not v["text"].strip() or v["status"] not in STATES or not v.get("evidence"):
                raise ValueError("Missing or duplicate command text/status/evidence")
            seen.add(key)
            if v["status"] == "gameplay" and language == "pt_br" and not v.get("build"):
                raise ValueError("Verified Portuguese command missing build")
            if not v["evidence"].startswith(("https://", "evidencias/#")):
                raise ValueError("Unexpected evidence scheme")
            if v.get("build") == campaign_build and v["status"] in {"gameplay", "rejected", "reference"}:
                if v["evidence"] != f'evidencias/#v1012-{cmd["id"]}':
                    raise ValueError("Incorrect campaign evidence anchor")
                actual[key] = (v["status"], v.get("result"))
            elif v["status"] == "rejected" or v["evidence"].startswith("evidencias/#v1012-"):
                raise ValueError("Campaign outcome missing its observed build")
    if actual != expected:
        raise ValueError("Published v1.0.12 outcomes differ from the campaign ledger")
    documented = set(read("chapter-2-observations")["observed"])
    release_cases = {v["text"] for cmd in commands for v in cmd["pt_br"] if v.get("build")=="v1.0.11" and v["status"]=="gameplay" and cmd["chapter"]==2}
    if documented != release_cases:
        raise ValueError("The v1.0.11 labels do not match the independent observation ledger")
    if [len(g["items"]) for g in answers] != [11,9]:
        raise ValueError("Incomplete ending index")


RETEST_SOURCE = {"candidate": "Candidata equivalente", "release": "Instalador publicado"}


def add_retests(commands, retests):
    """Keep historical row fields intact; annotate only exact retested inputs."""
    if retests["release"] != "v1.0.13" or not re.fullmatch(r"[0-9a-f]{40}", retests["revision"]):
        raise ValueError("Invalid retest release")
    ids = {cmd["id"]: cmd for cmd in commands}
    updated = set()
    for entry in retests["entries"]:
        key = entry["id"]
        rows = entry["observations"]
        if key in updated or key not in ids or not rows or entry.get("testedOn") not in RETEST_SOURCE:
            raise ValueError("Duplicate, empty, or unknown retest entry")
        updated.add(key)
        seen = set()
        for row in rows:
            identity = (row["language"], row["text"], row["scene"])
            if (row["language"] not in {"en", "pt_br"} or identity in seen
                    or any(not row[field].strip() for field in ("text", "scene", "result"))
                    or set(row) != {"language", "text", "scene", "result"}):
                raise ValueError("Invalid or duplicate in-game retest result")
            seen.add(identity)
        ids[key]["retests"] = [
            dict(row, build=retests["release"], status="gameplay", testedOn=entry["testedOn"],
                 evidence=f"evidencias/#v1013-{key}")
            for row in rows
        ]


def badge(v):
    status = v["status"]
    return f'<span class="state state-{esc(status)}">{STATES[status]}</span>'


def lang_info(language):
    return ("EN", "en") if language == "en" else ("PT", "pt-BR")


def cmd_card(current, cmd):
    def row(v, language):
        label, lang = lang_info(language)
        evidence = v["evidence"]
        target = evidence if evidence.startswith("https://") else local(current, evidence)
        build = f' <span class="version">{esc(v["build"])}</span>' if v.get("build") else ""
        scene = f'<p class="command-scene">{esc(v["scene"])}</p>' if v.get("scene") else ""
        tested_on = RETEST_SOURCE.get(v.get("testedOn"))
        source = f' <span class="version">({tested_on})</span>' if tested_on else ""
        result = f'<p class="result">{esc(v["result"])}</p>' if v.get("result") else ""
        return (f'<div class="variant">{scene}<span class="lang">{label}</span> <code lang="{lang}">{esc(v["text"])}</code>'
                f' {badge(v)}{build}{source} <a class="proof" href="{esc(target)}">Fonte<span class="sr"> de {esc(v["text"])}</span></a>{result}</div>')
    historical = (f'<p class="command-scene">{esc(cmd["scene"])}</p>'
                  + "".join(row(v, language) for language, v in command_variants(cmd)))
    recent = "".join(row(v, v["language"]) for v in cmd.get("retests", []))
    if recent:
        variants = (recent + '<details class="command-history"><summary>Testes anteriores e outras variantes</summary>'
                    f'<div class="fold">{historical}</div></details>')
    else:
        variants = historical
    return f'<article class="command" id="{esc(cmd["id"])}"><h3>{esc(cmd["objective"])}</h3>{variants}</article>'

def layout(current, title, description, main, active, extra=""):
    asset=lambda p: esc(local(current,p))
    nav="".join(link(current,p,t, ' aria-current="page"' if active==p else '') for p,t in [("/","Capítulos"),("comandos/","Comandos"),("fontes/","Fontes")])
    return f'''<!doctype html><html lang="pt-BR" data-theme="yu-dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark"><title>{esc(title)} | Caderno de Crimson</title><meta name="description" content="{esc(description)}"><link rel="icon" type="image/svg+xml" href="{asset("assets/marca.svg")}"><link rel="stylesheet" href="{asset("yutheme/yutheme.css")}"><link rel="stylesheet" href="{asset("assets/guia.css")}"><script src="{asset("assets/guia.js")}" defer></script><script type="module" src="{asset("assets/estrelas.js")}"></script></head><body><div class="site-starfield" id="fundo-estrelado" aria-hidden="true"></div><a href="#conteudo" class="skip">Pular para o conteúdo</a><header class="mast"><div class="bar"><a class="brand" href="{asset("/")}"><img alt="" src="{asset("assets/marca.svg")}" width="30" height="30"> Caderno de Crimson</a><nav aria-label="Principal">{nav}</nav></div></header><main id="conteudo" tabindex="-1">{main}</main><footer class="foot"><div><b>Caderno de Crimson</b><p>Guia de fãs em português. Jogo de Julia Minamata.</p></div><div>{link(current,"fontes/","Fontes e créditos")} · <a href="{REPO}/tree/main/guide">Código do guia</a></div></footer>{extra}</body></html>'''

def search_box(label, placeholder, mode):
    return f'''<div class="searchbox" data-mode="{mode}" hidden><label for="busca">{esc(label)}</label><div class="searchline"><svg width="21" height="21" viewBox="0 0 24 24" aria-hidden="true"><circle cx="10" cy="10" r="6.7" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="m15 15 6 6" stroke="currentColor" stroke-width="1.6"/></svg><input type="search" id="busca" placeholder="{esc(placeholder)}" autocomplete="off"><button id="limpar" type="button" hidden>Limpar</button></div><p id="total" class="feedback" role="status"></p><ul id="achados" class="hits" hidden></ul></div>'''

def home(chapters):
    hero = '''<section class="cover"><div class="covertext"><p class="bookline">Guia de campo em português</p><h1>The Crimson <br>Diamond</h1><p class="lead">Uma gaveta que não abre, uma pegada sem dono, uma pergunta no caderno. Em que parte da investigação você parou?</p><a class="action" href="capitulo-1/">Começar pelo capítulo 1</a></div><figure class="vista"><img src="assets/margem.svg" width="760" height="420" alt="Hospedaria à beira do rio e uma amostra de granada, em ilustração original."></figure></section>'''
    rows="".join(f'<li><a href="{chapter_path(c["chapter"])}"><span class="folio">{c["chapter"]:02}</span><span><strong>{esc(c["title"])}</strong><small>{esc(c["summary"])}</small></span><span class="turn" aria-hidden="true">›</span></a></li>' for c in chapters)
    body=hero+'<section class="index" aria-labelledby="indice"><div class="indexintro"><h2 id="indice">Índice de campo</h2><p>Abra uma pista de cada vez. A solução e os comandos ficam fechados até você pedir.</p>'+search_box("Buscar no guia","Ex.: gaveta, Kimi, pegadas","objectives")+'</div><ol class="chaplist">'+rows+'</ol></section>'
    return layout("/","Guia de campo de The Crimson Diamond","Guia em português dos sete capítulos de The Crimson Diamond, com pistas graduais, comandos e respostas finais.",body,"/")

def chapter_page(c, chapters, commands, answers):
    n=c["chapter"];cur=chapter_path(n)
    crumb=link(cur,"/","Índice")
    top=f'<header class="pagehead"><div class="crumb">{crumb} <span>/ Capítulo {n}: <span lang="en">{esc(c["originalTitle"])}</span></span></div><h1>{esc(c["title"])}</h1><p class="lead">{esc(c["summary"])}</p></header>'
    toc='<aside class="contents"><h2>Nesta página</h2><ol>'+''.join(f'<li><a href="#{g["id"]}">{esc(g["title"])}</a></li>' for g in c["goals"])+('</ol><a href="#respostas">Perguntas finais</a>' if n==7 else '</ol>')+'</aside>'
    sections=[]
    for idx,g in enumerate(c["goals"],1):
        subset=[cmd for cmd in commands if cmd["chapter"]==n and cmd["goal"]==g["id"]]
        commandhtml=('<details><summary>Ver comandos em PT e EN</summary><div class="fold"><p class="fine">Confira a versão ao lado de cada comando. Nesta lista, os retestes da v1.0.13 vêm antes dos resultados de versões anteriores.</p>'+''.join(cmd_card(cur,cmd) for cmd in subset)+'</div></details>' if subset else '')
        sections.append(f'<section id="{g["id"]}" class="goal"><p class="place">{esc(g["scene"])}</p><h2>{esc(g["title"])}</h2><details><summary>Uma pista</summary><p class="fold">{esc(g["hint"])}</p></details><details><summary>Mostrar a solução</summary><p class="fold">{esc(g["solution"])}</p></details>{commandhtml}</section>')
    if n==7:
        response='<section id="respostas" class="goal"><h2>Perguntas finais</h2><details class="gabarito"><summary>Mostrar perguntas finais (contém spoilers)</summary><div class="fold"><p>O gabarito indica a resposta esperada. Para saber quais formas foram digitadas no jogo, veja os comandos acima. Algumas perguntas só aparecem se Nancy tiver encontrado as pistas.</p>'
        for group in answers:
            response+=f'<h3>{esc(group["section"])}</h3>'
            for q in group["items"]:
                response+=f'<details><summary>{esc(q["question"])}</summary><div class="fold"><p>{esc(q["answer"])}</p><p class="fine">Em inglês: <span lang="en">{esc(q["english"])}</span>.</p></div></details>'
        sections.append(response+'</div></details></section>')
    nav='<nav class="stepnav" aria-label="Outros capítulos">'+(link(cur,chapter_path(n-1),f'Capítulo anterior: {chapters[n-2]["title"]}') if n>1 else link(cur,"/","Voltar ao índice"))+(link(cur,chapter_path(n+1),f'Próximo: {chapters[n]["title"]}') if n<7 else link(cur,"/","Voltar ao índice"))+'</nav>'
    body=top+'<div class="reader">'+toc+'<div class="pages">'+''.join(sections)+f'<p class="closing">{esc(c["checkpoint"])}</p>'+nav+'</div></div>'
    return layout(cur,c["title"],c["summary"],body,"")

def command_index(chapters,commands):
    cur="comandos/"
    body=f'<header class="pagehead"><div class="crumb">{link(cur,"/","Índice")} / Consulta</div><h1>Comandos</h1><p class="lead">Procure o verbo ou o objeto, em português ou em inglês. A lista pode revelar partes dos enigmas.</p></header><div class="single">'+search_box("Filtrar comandos","Ex.: abrir gaveta ou open drawer","commands")
    body+=f'<p class="fine">Os {link(cur,"evidencias/#retestes","retestes da v1.0.13")} cobrem cenas específicas. Resultados de versões anteriores continuam identificados pela versão.</p>'
    body+='<p class="fine">Cada comando mostra a cena e, quando testado, a versão. <b>Aceito em jogo</b> e <b>Recusado em jogo</b> valem só para a forma exibida. Uma frase reconhecida pode receber uma recusa prevista pela história. <b>No código</b> indica uma regra que ainda não foi testada nessa cena. Entradas da referência ou marcadas como não testadas não são confirmações.</p>'
    body+='<h2 class="sr">Consultar por capítulo</h2>'
    for c in chapters:
        body+=f'<details class="cmd-group"><summary>Capítulo {c["chapter"]}: {esc(c["title"])}</summary><div class="fold">'
        for cmd in [x for x in commands if x["chapter"]==c["chapter"]]:
            body+=cmd_card(cur,cmd)
        body+='</div></details>'
    body+=f'<p class="fine">{link(cur,"dados/comandos.json","Baixar dados dos comandos (JSON)")} · {link(cur,"evidencias/","Como os comandos foram conferidos")}</p></div>'
    return layout(cur,"Comandos em português e inglês","Comandos do jogo por capítulo, objetivo e estado de verificação.",body,cur)

def sources():
    cur="fontes/"
    body=f'''<header class="pagehead"><div class="crumb">{link(cur,"/","Índice")} / Créditos</div><h1>Fontes e créditos</h1></header><div class="single prose"><h2>Para continuar a investigação</h2><p><a href="{HINT}">Livro de pistas de Julia Minamata</a>: pistas oficiais, mapa da hospedaria e opções de desfecho em inglês.</p><p><a href="{WALK}">The Walkthrough King</a>: roteiro independente em inglês, com conquistas e caminhos alternativos.</p><p><a href="{REPO}">Tradução brasileira da comunidade Vai Brasil</a>: instalação, compatibilidade e notas sobre o interpretador de comandos.</p><h2>Sobre esta edição</h2><p>The Crimson Diamond é um jogo de Julia Minamata. Este guia de fãs reúne texto e ilustração próprios. Não inclui o jogo nem reproduz o mapa, a arte, os diálogos ou os textos dos guias consultados.</p><p>O conteúdo original do projeto segue a <a href="{REPO}/blob/main/LICENSE">licença do repositório</a>. Os nomes e as marcas do jogo pertencem aos respectivos titulares.</p><h2>Tipografia e tema</h2><p>YuTheme de Yuri Cunha, contrato visual 2.8.1, variante Dark. <a href="{THEME}">Código-fonte</a>, {link(cur,"yutheme/LICENSE.txt","licença AGPL-3.0-only")}, {link(cur,"yutheme/NOTICE","avisos")} e {link(cur,"yutheme/CREDITS.md","créditos do tema")}. A folha de estilo e o {link(cur,"yutheme/src/effects/starfield-depth.ts","código-fonte do Starfield Depth")} são do mesmo commit upstream, sem alterações. O navegador recebe o módulo compilado a partir desse código.</p><p>Fontes <a href="https://github.com/vercel/geist-font">Geist, de Vercel</a>, distribuídas sob a {link(cur,"assets/fonts/LICENSE.txt","SIL Open Font License")}.</p></div>'''
    return layout(cur,"Fontes e créditos","Referências, créditos e direitos do guia e das dependências.",body,cur)

def evidence(commands, retests):
    cur = "evidencias/"
    observed = read("chapter-2-observations")["observed"]
    if not observed:
        raise ValueError("Missing v1.0.11 evidence")
    listing = "".join(f"<li><code>{esc(t)}</code></li>" for t in observed)
    campaign = read("campaign-v1012")
    version = campaign["release"]
    by_id = {cmd["id"]: cmd for cmd in commands}
    label_by_kind = {"screen": "Visto na tela da candidata", "structural": "Conferido no código", "limitation": "Ainda pendente"}
    findings = "".join(
        f'<li><strong>{esc(note["title"])}</strong> ({label_by_kind[note["kind"]]}). {esc(note["result"])}</li>'
        for note in retests["checks"]
    )
    release = esc(retests["release"])
    latest = [
        f'<h2 id="retestes">Retestes da {release}</h2><p>Retestes no Windows com a edição build {esc(retests["gameBuild"])}. '
        f'O instalador da <a href="{REPO}/releases/tag/{release}">{release}</a> é idêntico ao instalador da última checagem em jogo. Os retestes anteriores usaram o mesmo executável de jogo; o ajuste final só mudou rótulos de porta. '
        'A rodada retomou cenas selecionadas; não repetiu a campanha inteira nem confirmou todos os atalhos, salas ou finais.</p>'
        f'<ul>{findings}</ul><h3>Comandos digitados no reteste</h3>'
    ]
    for entry in retests["entries"]:
        key = entry["id"]
        command = by_id[key]
        observations = "".join(
            f'<li>{esc(v["scene"])}: <code lang="{lang_info(v["language"])[1]}">{esc(v["text"])}</code>. {esc(v["result"])}</li>'
            for v in entry["observations"]
        )
        latest.append(f'<details class="evidence-case" id="v1013-{esc(key)}"><summary>Capítulo {command["chapter"]}: {esc(command["objective"])}</summary><div class="fold"><p>{RETEST_SOURCE[entry["testedOn"]]}</p><ul>{observations}</ul></div></details>')
    sections = []
    for chapter, coverage in enumerate(campaign["coverage"], 1):
        cards = []
        for entry in campaign["entries"]:
            if entry["chapter"] != chapter:
                continue
            cmd = by_id[entry["id"]]
            variants = "".join(
                f'<li><code lang="{lang_info(v["language"])[1]}">{esc(v["text"])}</code> {badge(v)}: {esc(v["result"])}</li>'
                for v in entry["observations"]
            )
            cards.append(f'<details class="evidence-case" id="v1012-{esc(cmd["id"])}"><summary>{esc(cmd["objective"])}</summary><div class="fold"><p>{esc(cmd["scene"])}</p><ul>{variants}</ul></div></details>')
        sections.append(f'<section><h3>Capítulo {chapter}</h3><p>{esc(coverage)}</p>{"".join(cards)}</section>')
    body = f'''<header class="pagehead"><div class="crumb">{link(cur,"comandos/","Comandos")} / Verificação</div><h1>O que foi testado</h1></header><div class="single prose">{"".join(latest)}<h2 id="campanha">Campanha da {esc(version)}</h2><p>Do Novo Jogo aos créditos, em uma campanha no Windows com a <a href="{REPO}/releases/tag/{esc(version)}">tradução {esc(version)}</a> e a edição de PC build {esc(campaign["gameBuild"])}. A rodada cobriu os sete capítulos por uma rota. Não testa todos os finais, todas as respostas nem todas as grafias.</p><p>O jogo aceitou alternativas em inglês onde certas frases em português falharam. Uma recusa vale para a forma da entrada naquela cena. Acentos e sinônimos que não foram testados ficam sem confirmação.</p>{"".join(sections)}<h2>Testes anteriores</h2><p>O <a href="{QA}">relatório do Capítulo 1</a> identifica a cena, as entradas e as revisões jogadas. Um comando que abriu a gaveta do quarto pode não funcionar em outro móvel.</p><h3 id="capitulo-2">Capítulo 2, versão 1.0.11</h3><p>Nas áreas externas, estas entradas receberam uma resposta em jogo:</p><ul>{listing}</ul><p>Uma resposta pode confirmar uma ação, dar uma descrição ou explicar por que o item não pode ser pego.</p></div>'''
    return layout(cur, "Evidências dos comandos", "Cenas, versões e resultados dos testes de jogo.", body, "")

def build():
    chapters,commands,answers=read("chapters"),read("commands"),read("answers")
    check(chapters,commands,answers)
    retests = read("retests-v1013")
    add_retests(commands,retests)
    if OUT.is_symlink():
        raise ValueError("Refusing a symlink for build output")
    if OUT.exists():
        shutil.rmtree(OUT)  # This directory contains only generated files.
    OUT.mkdir()
    fetch_theme()
    shutil.copytree(ROOT/"assets",OUT/"assets",dirs_exist_ok=True)
    fonts=ROOT/"node_modules"/"geist"; dest=OUT/"assets"/"fonts";dest.mkdir(exist_ok=True)
    for src,name in [("dist/fonts/geist-sans/Geist-Variable.woff2","geist.woff2"),("dist/fonts/geist-serif/GeistSerif-Regular.woff2","serif.woff2"),("LICENSE.txt","LICENSE.txt")]:
        shutil.copy2(fonts/src,dest/name)
    routes={"/":home(chapters),"comandos/":command_index(chapters,commands),"fontes/":sources(),"evidencias/":evidence(commands,retests), **{chapter_path(c["chapter"]):chapter_page(c,chapters,commands,answers) for c in chapters}}
    for route,document in routes.items():
        write(OUT/route.strip("/")/"index.html",document)
    index=[dict(title=g["title"],scene=g["scene"],keywords=g["keywords"],chapter=c["chapter"],path=f'{chapter_path(c["chapter"])}#{g["id"]}') for c in chapters for g in c["goals"]]
    write(OUT/"dados"/"busca.json",json.dumps(index,ensure_ascii=False))
    write(OUT/"dados"/"comandos.json",json.dumps(commands,ensure_ascii=False,indent=2)+"\n")
    write(OUT/".nojekyll","")
    print(f'{len(routes)} pages, {len(index)} objectives, {len(commands)} commands: {OUT}')

if __name__=="__main__":
    build()
