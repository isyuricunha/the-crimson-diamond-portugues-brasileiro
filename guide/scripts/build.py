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


def player_commands(commands, selections):
    """Resolve exact forms against evidence and expose only player-facing fields."""
    def version(value):
        if value is not None and re.fullmatch(r"v\d+\.\d+\.\d+", value):
            return tuple(map(int, value[1:].split(".")))
        return (0, 0, 0)

    commands = {command["id"]: command for command in commands}
    seen = set()
    for selection in selections:
        key = selection["id"]
        if key in seen or key not in commands:
            raise ValueError("Duplicate or missing command selection")
        seen.add(key)
        command = commands[key]
        variants = command_variants(command) + [(v["language"], v) for v in command.get("retests", [])]
        picks = selection["picks"]
        if not picks or not all(selection[field].strip() for field in ("action", "scene")):
            raise ValueError(f"Missing player-facing command or context: {key}")
        if picks[0]["language"] == "en" and any(v["language"] == "pt_br" for v in picks):
            raise ValueError(f"Prefer Portuguese for {key}")
        public = []
        for pick in picks:
            lang, text = pick["language"], pick["text"]
            build = pick.get("build")
            exact = [v for loc, v in variants if loc == lang and v["text"].casefold() == text.casefold()]
            if not any(v["status"] == "gameplay" and v["text"] == text and (build is None or v.get("build") == build) for v in exact):
                raise ValueError(f"Unverified player-facing command: {key}")
            selected_version = max((version(v.get("build")) for v in exact
                                    if v["status"] == "gameplay" and (build is None or v.get("build") == build)),
                                   default=(0, 0, 0))
            if any(v["status"] == "rejected" and version(v.get("build")) >= selected_version for v in exact):
                raise ValueError(f"Player-facing command rejected by newer evidence: {key}")
            published = {"language": "pt-BR" if lang == "pt_br" else "en", "text": text}
            if published in public:
                raise ValueError(f"Duplicate player-facing input: {key}")
            public.append(published)
        yield {
            "id": key, "chapter": command["chapter"], "goal": command["goal"],
            "action": selection["action"], "scene": selection["scene"], "inputs": public,
        }


def cmd_card(cmd):
    rows = "".join(
        f'<li><code lang="{esc(v["language"])}">{esc(v["text"])}</code></li>' for v in cmd["inputs"]
    )
    return (f'<article class="command" id="{esc(cmd["id"])}"><h3>{esc(cmd["action"])}</h3>'
            f'<p class="command-scene">{esc(cmd["scene"])}</p><ul class="command-inputs">{rows}</ul></article>')


def layout(current, title, description, main, active):
    asset = lambda p: esc(local(current, p))
    nav = "".join(
        link(current, p, t, ' aria-current="page"' if active == p else '')
        for p, t in [("/", "Capítulos"), ("comandos/", "Comandos"), ("fontes/", "Créditos")]
    )
    return f'''<!doctype html><html lang="pt-BR" data-theme="yu-dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark"><title>{esc(title)} | Caderno de Crimson</title><meta name="description" content="{esc(description)}"><link rel="icon" type="image/svg+xml" href="{asset("assets/marca.svg")}"><link rel="stylesheet" href="{asset("yutheme/yutheme.css")}"><link rel="stylesheet" href="{asset("assets/guia.css")}"><script src="{asset("assets/guia.js")}" defer></script><script type="module" src="{asset("assets/estrelas.js")}"></script></head><body><div class="site-starfield" id="fundo-estrelado" aria-hidden="true"></div><a href="#conteudo" class="skip">Pular para o conteúdo</a><header class="mast"><div class="bar"><a class="brand" href="{asset("/")}"><img alt="" src="{asset("assets/marca.svg")}" width="30" height="30"> Caderno de Crimson</a><nav aria-label="Principal">{nav}</nav></div></header><main id="conteudo" tabindex="-1">{main}</main><footer class="foot"><div><b>Caderno de Crimson</b><p>Guia de fãs para o jogo de Julia Minamata.</p></div><div>{link(current,"fontes/","Fontes e créditos")} · <a href="{REPO}/releases">Baixar a tradução</a></div></footer></body></html>'''


def search_box(label, placeholder, mode):
    return f'''<div class="searchbox" data-mode="{mode}" hidden><label for="busca">{esc(label)}</label><div class="searchline"><svg width="21" height="21" viewBox="0 0 24 24" aria-hidden="true"><circle cx="10" cy="10" r="6.7" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="m15 15 6 6" stroke="currentColor" stroke-width="1.6"/></svg><input type="search" id="busca" placeholder="{esc(placeholder)}" autocomplete="off"><button id="limpar" type="button" hidden>Limpar busca</button></div><p id="total" class="feedback" role="status"></p><ul id="achados" class="hits" hidden></ul></div>'''


def home(chapters):
    hero = '''<section class="cover"><div class="covertext"><p class="bookline">Guia em português</p><h1>The Crimson <br>Diamond</h1><p class="lead">Travou em alguma parte? Procure o que quer fazer ou vá direto ao seu capítulo.</p><a class="action" href="capitulo-1/">Começar pelo capítulo 1</a></div><figure class="vista"><img src="assets/margem.svg" width="760" height="420" alt="Hospedaria à beira do rio, ao lado de uma amostra desenhada de granada."></figure></section>'''
    rows = "".join(
        f'<li><a href="{chapter_path(c["chapter"])}"><span class="folio">{c["chapter"]:02}</span><span><strong>{esc(c["title"])}</strong><small>{esc(c["summary"])}</small></span><span class="turn" aria-hidden="true">›</span></a></li>'
        for c in chapters
    )
    body = hero + '<section class="index" aria-labelledby="indice"><div class="indexintro"><h2 id="indice">Capítulos</h2><p>Abra uma pista para começar. O passo a passo fica fechado até você querer ver.</p>' + search_box("Buscar no guia", "Ex.: mapa, martelo, pegadas", "objectives") + '</div><ol class="chaplist">' + rows + '</ol></section>'
    return layout("/", "Guia de The Crimson Diamond", "Pistas, soluções e comandos de The Crimson Diamond em português.", body, "/")


def chapter_page(c, chapters, commands, answers):
    n = c["chapter"]
    cur = chapter_path(n)
    top = f'<header class="pagehead"><div class="crumb">{link(cur,"/","Capítulos")} <span>/ Capítulo {n}</span></div><h1>{esc(c["title"])}</h1><p class="lead">{esc(c["summary"])}</p></header>'
    links = "".join(f'<li><a href="#{g["id"]}">{esc(g["title"])}</a></li>' for g in c["goals"])
    toc = '<aside class="contents"><h2>O que você quer fazer?</h2><ol>' + links + '</ol>'
    if n == 7:
        toc += '<a href="#respostas">Perguntas do final</a>'
    toc += '</aside>'
    sections = []
    for g in c["goals"]:
        subset = [cmd for cmd in commands if cmd["chapter"] == n and cmd["goal"] == g["id"]]
        steps = "".join(f'<li>{esc(step)}</li>' for step in g["steps"])
        hints = (f'<details><summary>Uma pista</summary><p class="fold">{esc(g["hint"])}</p></details>'
                 f'<details><summary>Outra pista</summary><p class="fold">{esc(g["next"])}</p></details>'
                 f'<details><summary>Ver o passo a passo</summary><ol class="fold steps">{steps}</ol></details>')
        if subset:
            hints += '<details><summary>O que digitar</summary><div class="fold">' + "".join(cmd_card(cmd) for cmd in subset) + '</div></details>'
        sections.append(f'<section id="{g["id"]}" class="goal"><p class="place">{esc(g["scene"])}</p><h2>{esc(g["title"])}</h2>{hints}</section>')
    if n == 7:
        answer_sections = []
        for group in answers:
            answer_sections.append(f'<h3>{esc(group["section"])}</h3>')
            for q in group["items"]:
                answer_sections.append(f'<details><summary>{esc(q["question"])}</summary><p class="fold">{esc(q["answer"])}</p></details>')
        sections.append(
            '<section id="respostas" class="goal"><h2>Perguntas do final</h2><details class="gabarito">'
            '<summary>Mostrar perguntas finais (contém spoilers)</summary><div class="fold">'
            '<p>Abra só a pergunta em que travou. Algumas dependem das pistas que você encontrou.</p>'
            + "".join(answer_sections) + '</div></details></section>'
        )
    prev = link(cur, chapter_path(n-1), "Capítulo anterior") if n > 1 else link(cur, "/", "Todos os capítulos")
    following = link(cur, chapter_path(n+1), "Próximo capítulo") if n < 7 else link(cur, "/", "Todos os capítulos")
    nav = f'<nav class="stepnav" aria-label="Navegação entre capítulos">{prev}{following}</nav>'
    body = top + '<div class="reader">' + toc + '<div class="pages">' + "".join(sections) + nav + '</div></div>'
    return layout(cur, c["title"], c["summary"], body, "")


def command_index(chapters, commands):
    cur = "comandos/"
    body = f'<header class="pagehead"><div class="crumb">{link(cur,"/","Capítulos")} / Comandos</div><h1>O que digitar no jogo</h1><p class="lead">Procure o que você quer fazer. Digite o comando como está escrito e confira onde usar.</p></header><div class="single">'
    body += search_box("Buscar um comando", "Ex.: abrir gaveta, martelo, mina", "commands")
    body += '<p class="fine">Se Nancy estiver longe do objeto, chegue mais perto antes de tentar.</p><h2 class="sr">Comandos por capítulo</h2>'
    for c in chapters:
        body += f'<details class="cmd-group"><summary>Capítulo {c["chapter"]}: {esc(c["title"])}</summary><div class="fold">'
        for cmd in [x for x in commands if x["chapter"] == c["chapter"]]:
            body += cmd_card(cmd)
        body += '</div></details>'
    body += '</div>'
    return layout(cur, "Comandos", "O que digitar e onde usar cada comando em The Crimson Diamond.", body, cur)


def sources():
    cur = "fontes/"
    body = f'''<header class="pagehead"><div class="crumb">{link(cur,"/","Capítulos")} / Créditos</div><h1>Fontes e créditos</h1></header><div class="single prose"><h2>O jogo e a tradução</h2><p>The Crimson Diamond, por Julia Minamata. Este é um guia de fãs da tradução brasileira da comunidade Vai Brasil.</p><ul><li><a href="{REPO}/releases">Baixar a tradução</a></li><li><a href="{HINT}">Livro de pistas de Julia Minamata</a> (em inglês)</li><li><a href="{WALK}">Guia de The Walkthrough King</a> (em inglês)</li></ul><h2>Sobre o Caderno</h2><p>O texto e a ilustração deste guia seguem a <a href="{REPO}/blob/main/LICENSE">licença do projeto</a>. O jogo, sua arte e suas marcas pertencem aos respectivos titulares.</p><p>Visual: <a href="{THEME}">YuTheme</a>, de Yuri Cunha ({link(cur,"yutheme/LICENSE.txt","licença")}, {link(cur,"yutheme/NOTICE","avisos")} e {link(cur,"yutheme/src/effects/starfield-depth.ts","código do fundo estrelado")}). Tipografia: <a href="https://github.com/vercel/geist-font">Geist</a>, de Vercel ({link(cur,"assets/fonts/LICENSE.txt","licença")}).</p></div>'''
    return layout(cur, "Fontes e créditos", "Onde encontrar o jogo, a tradução e os guias originais.", body, cur)


def help_page():
    cur = "evidencias/"
    body = f'''<header class="pagehead"><div class="crumb">{link(cur,"/","Capítulos")} / Ajuda</div><h1>Por onde continuar?</h1><p class="lead">Escolha uma pista pelo capítulo ou procure direto pelo comando de que precisa.</p></header><div class="single prose"><ul><li>{link(cur,"/","Ver todos os capítulos")}</li><li>{link(cur,"comandos/","Buscar um comando")}</li><li>{link(cur,"fontes/","Consultar fontes e créditos")}</li></ul></div>'''
    return layout(cur, "Ajuda com o jogo", "Encontre uma pista, um capítulo ou um comando.", body, "")


def build():
    chapters, commands, answers = read("chapters"), read("commands"), read("answers")
    check(chapters, commands, answers)
    add_retests(commands, read("retests-v1013"))
    public = list(player_commands(commands, read("player-commands")))
    if OUT.is_symlink():
        raise ValueError("Refusing a symlink for build output")
    if OUT.exists():
        shutil.rmtree(OUT)  # This directory contains only generated files.
    OUT.mkdir()
    fetch_theme()
    shutil.copytree(ROOT / "assets", OUT / "assets", dirs_exist_ok=True)
    fonts = ROOT / "node_modules" / "geist"
    dest = OUT / "assets" / "fonts"
    dest.mkdir(exist_ok=True)
    for src, name in [("dist/fonts/geist-sans/Geist-Variable.woff2", "geist.woff2"),
                      ("dist/fonts/geist-serif/GeistSerif-Regular.woff2", "serif.woff2"),
                      ("LICENSE.txt", "LICENSE.txt")]:
        shutil.copy2(fonts / src, dest / name)
    routes = {"/": home(chapters), "comandos/": command_index(chapters, public), "fontes/": sources(),
              "evidencias/": help_page(),
              **{chapter_path(c["chapter"]): chapter_page(c, chapters, public, answers) for c in chapters}}
    for route, document in routes.items():
        write(OUT / route.strip("/") / "index.html", document)
    index = [dict(title=g["title"], scene=g["scene"], keywords=g["keywords"], chapter=c["chapter"],
                  path=f'{chapter_path(c["chapter"])}#{g["id"]}')
             for c in chapters for g in c["goals"]]
    write(OUT / "dados" / "busca.json", json.dumps(index, ensure_ascii=False))
    write(OUT / "dados" / "comandos.json", json.dumps(public, ensure_ascii=False, indent=2) + "\n")
    write(OUT / ".nojekyll", "")
    print(f'{len(routes)} pages, {len(index)} objectives, {len(public)} command cards: {OUT}')


if __name__ == "__main__":
    build()
