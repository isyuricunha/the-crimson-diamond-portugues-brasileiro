"""Publish a verified The Crimson Diamond PT-BR build on the canonical GitHub repository."""

from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from build import ALLOWED_PACKAGES, WINDOWS_PACKAGE, verify_release
from crimson_ags import PATCH
from toolkit import ROOT, WORK, load, source_checks
from transactions import managed, read
from workspace import canonical_json, indexed

REPO = "isyuricunha/the-crimson-diamond-portugues-brasileiro"
WEB = f"https://github.com/{REPO}"
ASSET = "PTBR.zip"
LAUNCHER = "Jogar-PT-BR.exe"
SEMVER = re.compile(r"v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
SHA = re.compile(r"[0-9a-f]{40}")
NATIVE_RECEIPT = re.compile(r"<!-- crimson-tra-sha256: ([0-9a-f]{64}) -->")
LABELS = {"dialogue": "Diálogos", "interface": "Menus e interface", "messages": "Mensagens de jogo",
          "inventory": "Inventário", "locations": "Locais e objetos"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("API redirecionou a solicitação; credenciais não foram encaminhadas")


class Client:
    def __init__(self, token, transport=None, sleep=time.sleep):
        if not token:
            raise ValueError("token de publicação ausente")
        self.token = token
        self.transport = transport or self.http
        self.sleep = sleep

    @staticmethod
    def http(request):
        try:
            with build_opener(NoRedirect).open(request, timeout=60) as response:
                return response.status, response.read()
        except HTTPError as error:
            return error.code, error.read()

    def request(self, method, path="", data=None, *, missing=False, upload=False):
        if path and (not path.startswith("/") or path.startswith("//")):
            raise ValueError("endpoint inválido")
        host = "uploads.github.com" if upload else "api.github.com"
        headers = {"Accept": "application/vnd.github+json", "Authorization": f"Bearer {self.token}",
                   "User-Agent": "Crimson-Diamond-PTBR", "X-GitHub-Api-Version": "2022-11-28"}
        if data is not None:
            headers["Content-Type"] = "application/octet-stream" if upload else "application/json"
        body = data if upload or data is None else canonical_json(data)
        request = Request(f"https://{host}/repos/{REPO}{path}", body, headers, method=method)
        for attempt in range(3):
            try:
                status, raw = self.transport(request)
            except URLError:
                if method != "GET" or attempt == 2:
                    raise
            else:
                if status == 404 and missing:
                    return None
                if 200 <= status < 300:
                    return json.loads(raw) if raw else None
                if method != "GET" or status not in {429, 500, 502, 503, 504} or attempt == 2:
                    raise ValueError(f"GitHub HTTP {status}: {method} {path}; verifique acesso e permissões")
            self.sleep(2 ** attempt)

    def releases(self):
        rows = []
        for page in range(1, 101):
            items = self.request("GET", f"/releases?per_page=100&page={page}")
            rows.extend(items)
            if len(items) < 100:
                return rows
        raise ValueError("paginação de releases excedeu o limite")

    def tag(self, tag):
        ref = self.request("GET", "/git/ref/tags/" + quote(tag, safe=""), missing=True)
        if ref is None:
            return None
        obj = ref["object"]
        for _ in range(8):
            if obj["type"] == "commit" and SHA.fullmatch(obj["sha"]):
                return obj["sha"]
            if obj["type"] != "tag" or not SHA.fullmatch(obj["sha"]):
                break
            obj = self.request("GET", "/git/tags/" + obj["sha"])["object"]
        raise ValueError(f"referência Git inválida: {tag}")


def git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=False)
    if result.returncode:
        raise ValueError(f"Git recusou {' '.join(args)}: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def compile_launcher(files):
    env = dict(os.environ, CGO_ENABLED="0", GOOS="windows", GOARCH="amd64", GOAMD64="v1",
               GOENV="off", GOFLAGS="", GOTOOLCHAIN="local")
    with TemporaryDirectory(prefix="crimson-launcher-") as directory:
        staging = Path(directory)
        for name, content in files.items():
            (staging / name).write_bytes(content)
        result = subprocess.run(
            ["go", "build", "-trimpath", "-buildvcs=false", "-ldflags", "-s -w -H=windowsgui",
             "-o", LAUNCHER, "launcher.go"], cwd=staging, env=env, capture_output=True,
        )
        if result.returncode:
            raise ValueError(f"Go recusou a build do launcher: {result.stderr.decode(errors='replace').strip()}")
        return (staging / LAUNCHER).read_bytes()


def package(root, receipt):
    if set(receipt["output"]) not in ALLOWED_PACKAGES:
        raise ValueError("inventário de arquivos não autorizado no ZIP")
    files = {}
    for name, digest in sorted(receipt["output"].items()):
        content = read(managed(root, f"PTBR/{name}"))
        if not content or sha256(content).hexdigest() != digest:
            raise ValueError(f"arquivo mudou após a verificação: {name}")
        files[name] = content
    if set(files) == WINDOWS_PACKAGE:
        launcher = compile_launcher(files)
        if not launcher.startswith(b"MZ"):
            raise ValueError("o launcher gerado não é um executável Windows")
        return launcher
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as zip_file:
        for name, content in files.items():
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            zip_file.writestr(info, content, compress_type=ZIP_DEFLATED)
    data = output.getvalue()
    with ZipFile(BytesIO(data)) as zip_file:
        if (zip_file.namelist() != list(files) or zip_file.testzip()
                or any(zip_file.read(name) != content for name, content in files.items())):
            raise ValueError("ZIP inválido")
    return data


def historic_output(root, commit):
    paths = git(root, "ls-tree", "-r", "--name-only", commit, "--", "PTBR").decode().splitlines()
    return {path.removeprefix("PTBR/"): sha256(git(root, "show", f"{commit}:{path}")).hexdigest()
            for path in paths}


def historic(root, commit):
    manifest = json.loads(git(root, "show", f"{commit}:{WORK}/manifest.json"))
    rows = []
    for index in range(1, manifest["batch_count"] + 1):
        data = git(root, "show", f"{commit}:{WORK}/batch-{index:04}.jsonl")
        rows.extend(json.loads(line) for line in data.splitlines())
    return indexed(rows)


def changes(previous, current):
    counts = Counter()
    for identity in previous.keys() | current.keys():
        old, new = previous.get(identity), current.get(identity)
        if old and new and (old["EN"], old["PTBR"]) == (new["EN"], new["PTBR"]):
            continue
        label = LABELS.get((new or old).get("category"), "Outros textos")
        verb = "incluídas" if old is None else "removidas" if new is None else "atualizadas"
        counts[label, verb] += 1
    return [f"- **{label}** — {count} entradas {verb}."
            for (label, verb), count in sorted(counts.items())]


def notes(tag, previous_tag, changelog, version, windows_patch=False):
    summary = "\n".join(changelog or [
        "- Atualização do pacote nativo com os mesmos textos em português."
    ])
    comparison = f"\n\n[Comparar versões]({WEB}/compare/{previous_tag}...{tag})" if previous_tag else ""
    asset = LAUNCHER if windows_patch else ASSET
    install = (
        f"Feche o jogo e copie `{LAUNCHER}` para a pasta do executável original. "
        f"Abra `{LAUNCHER}`. Na primeira execução ele cria a cópia traduzida e inicia o jogo."
        if windows_patch else
        "Feche o jogo e extraia o ZIP na pasta do executável. "
        f"Deixe `{PATCH}` ao lado do jogo e selecione PTBR no configurador."
    )
    return (
        f"# The Crimson Diamond em português brasileiro · {tag}\n\n"
        f"## 📦 Download\n\n[Baixar {asset}]({WEB}/releases/download/{tag}/{quote(asset)}). "
        "O download está em Assets. Os arquivos Source code contêm o projeto.\n\n"
        f"## ✨ O que mudou\n\n{summary}{comparison}\n\n"
        "## 🛠️ Como instalar ou atualizar\n\n"
        f"{install} [Guia completo]({WEB}#como-instalar).\n\n"
        f"## 🎮 Compatibilidade\n\nPacote gerado para The Crimson Diamond {version} no Windows. "
        "Confira a versão do seu jogo antes da instalação.\n\n"
        "## 💬 Comunidade e suporte\n\n"
        f"[Vai Brasil no Discord](https://discord.gg/uFEwSMwUYb) · [Relatar problema]({WEB}/issues)\n\n"
        f"[Licença]({WEB}/blob/{tag}/LICENSE) · "
        f"[Permissão de integração oficial]({WEB}/blob/{tag}/GAME-DEVELOPER-PERMISSION.md)\n"
    )


def confirm_asset(release, *, name=None, content=None):
    assets = release["assets"]
    allowed = {name} if name else {ASSET, LAUNCHER}
    if len(assets) != 1 or assets[0]["name"] not in allowed or assets[0]["state"] != "uploaded":
        raise ValueError("release contém anexos inesperados ou incompletos")
    digest = assets[0].get("digest", "")
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest or ""):
        raise ValueError("GitHub não confirmou o SHA-256 do anexo")
    if content is not None and (digest != "sha256:" + sha256(content).hexdigest()
                                or assets[0]["size"] != len(content)):
        raise ValueError("anexo existente diverge do pacote verificado")


def publish(root, client, commit, ref):
    if not SHA.fullmatch(commit) or git(root, "rev-parse", "HEAD").decode().strip() != commit:
        raise ValueError("HEAD precisa coincidir com o SHA do disparo")
    if git(root, "status", "--porcelain", "--untracked-files=no").strip():
        raise ValueError("checkout contém alterações fora do commit")
    receipt = verify_release(root, load, source_checks)
    metadata = client.request("GET")
    if metadata["full_name"].lower() != REPO:
        raise ValueError("repositório de publicação divergente")
    branch = metadata["default_branch"]
    if ref != f"refs/heads/{branch}":
        raise ValueError("publicação restrita à branch padrão")
    endpoint = "/branches/" + quote(branch, safe="")

    def check_head():
        if client.request("GET", endpoint)["commit"]["sha"] != commit:
            raise ValueError("build superada pelo HEAD da branch padrão")

    check_head()
    releases = client.releases()
    stable = {}
    for release in releases:
        if release["draft"] or release["prerelease"]:
            continue
        match = SEMVER.fullmatch(release["tag_name"])
        if not match:
            raise ValueError("release estável com versão inválida")
        version = tuple(map(int, match.groups()))
        if version in stable:
            raise ValueError("releases estáveis duplicadas")
        stable[version] = release
    previous_tag = previous_sha = None
    previous_output = {}
    if stable:
        version = max(stable)
        previous = stable[version]
        previous_tag = previous["tag_name"]
        confirm_asset(previous)
        previous_sha = client.tag(previous_tag)
        if previous_sha is None:
            raise ValueError("tag da release anterior ausente")
        git(root, "merge-base", "--is-ancestor", previous_sha, commit)
        previous_hashes = NATIVE_RECEIPT.findall(previous.get("body") or "")
        previous_output = historic_output(root, previous_sha)
        if previous_hashes and previous_hashes != [previous_output.get(PATCH)]:
            raise ValueError("recibo da release anterior diverge do arquivo na tag")
        if previous_output == receipt["output"]:
            return {"status": "unchanged", "tag": previous_tag}
        major, minor, patch = version
        tag = f"v{major}.{minor}.{patch + 1}"
    else:
        tag = "v1.0.0"
    matching = [item for item in releases if item["tag_name"] == tag]
    if len(matching) > 1 or any(not item["draft"] or item["prerelease"] for item in matching):
        raise ValueError(f"versão ocupada: {tag}")
    tag_sha = client.tag(tag)
    if tag_sha and tag_sha != commit:
        raise ValueError(f"tag aponta para outro commit: {tag}")
    content = package(root, receipt)
    changelog = changes(historic(root, previous_sha) if previous_sha else {}, historic(root, commit))
    windows_patch = set(receipt["output"]) == WINDOWS_PACKAGE
    asset = LAUNCHER if windows_patch else ASSET
    if windows_patch and previous_output.get("launcher.go") != receipt["output"]["launcher.go"]:
        changelog.append("- Launcher único para preparar a tradução e abrir o jogo.")
    if windows_patch and previous_output.get("crimson-windows.bsdiff") != receipt["output"]["crimson-windows.bsdiff"]:
        changelog.append("- Patch Windows com menu, fontes acentuadas, tutorial e comandos em português em teste.")
    if windows_patch and previous_output and previous_output.get(PATCH) != receipt["output"][PATCH] and not changelog:
        changelog.append("- Textos da tradução atualizados.")
    body = notes(tag, previous_tag, changelog, receipt["source_build"]["version"], windows_patch)
    body += f"\n<!-- crimson-tra-sha256: {receipt['output'][PATCH]} -->\n"
    payload = {"tag_name": tag, "target_commitish": commit, "name": f"The Crimson Diamond PT-BR {tag}",
               "body": body, "draft": True, "prerelease": False}
    check_head()
    if not tag_sha:
        # Draft releases may have no ref until publication; create it at the verified SHA.
        client.request("POST", "/git/refs", {"ref": f"refs/tags/{tag}", "sha": commit})
    if client.tag(tag) != commit:
        raise ValueError("tag criada em um commit divergente")
    draft = matching[0] if matching else client.request("POST", "/releases", payload)
    number = int(draft["id"])
    path = f"/releases/{number}"
    draft = client.request("GET", path)
    if not draft["draft"] or draft["tag_name"] != tag:
        raise ValueError("o rascunho mudou durante a publicação")
    if not draft["assets"]:
        client.request("POST", path + "/assets?" + urlencode({"name": asset}), content, upload=True)
    confirm_asset(client.request("GET", path), name=asset, content=content)
    check_head()
    client.request("PATCH", path, {**payload, "draft": False})
    published = client.request("GET", path)
    if published["draft"] or published["prerelease"] or published["tag_name"] != tag or client.tag(tag) != commit:
        raise ValueError("publicação não confirmada")
    confirm_asset(published, name=asset, content=content)
    return {"status": "published", "tag": tag, "asset": asset}


def main():
    try:
        if os.environ.get("GITHUB_REPOSITORY") != REPO:
            raise ValueError("repositório fora da configuração de publicação")
        result = publish(ROOT, Client(os.environ.get("GH_TOKEN")), os.environ["GITHUB_SHA"],
                         os.environ["GITHUB_REF"])
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(f"erro: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

