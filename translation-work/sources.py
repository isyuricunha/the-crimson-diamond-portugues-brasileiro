"""Verified installation discovery and transactional catalog synchronization."""

from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import zlib

from catalog import SOURCE, SOURCE_BUILD, DEPLOYMENT, PRISTINE, EXE, inventory, translation_catalog
import transactions as txn
from workspace import canonical_json, manifest, reconcile, stable_batches, validate_translation

WORK = "translation-work/translations"
MANIFEST = WORK + "/manifest.json"
SNAPSHOT = WORK + "/source-catalog.json.zlib"
REPORT = "translation-work/reports/latest-sync.json"
SUMMARY = "translation-work/reports/latest-sync.md"


def candidates():
    if os.environ.get("CRIMSON_GAME_ROOT"):
        yield Path(os.environ["CRIMSON_GAME_ROOT"])
    roots = [Path.home() / ".steam/steam", Path.home() / ".local/share/Steam"]
    if base := os.environ.get("ProgramFiles(x86)"):
        roots.append(Path(base) / "Steam")
    for root in roots:
        libraries = [root]
        file = root / "steamapps/libraryfolders.vdf"
        if file.is_file():
            paths = re.findall(r'"path"\s+"([^"]+)"', file.read_text(encoding="utf-8-sig"))
            libraries.extend(Path(value.replace("\\\\", "\\")) for value in paths)
        for library in libraries:
            apps = library / "steamapps"
            app = apps / "appmanifest_1098770.acf"
            if not app.is_file():
                continue
            config = app.read_text(encoding="utf-8-sig")
            folder = re.search(r'"installdir"\s+"([^"]+)"', config)
            if folder and re.search(r'"appid"\s+"1098770"', config):
                yield txn.safe_path(apps / "common", folder[1])


def installation(explicit):
    if explicit is not None:
        path = txn.safe_path(explicit.absolute(), EXE)
        if not path.is_file() or explicit.is_symlink():
            raise ValueError(f"instalação inválida: informe --game-root contendo {EXE}")
        return path, path.read_bytes()
    verified = {}
    for place in candidates():
        path = txn.safe_path(place.absolute(), EXE)
        if place.is_symlink() or not path.is_file() or path.resolve() in verified:
            continue
        data = path.read_bytes()
        if sha256(data).hexdigest() == PRISTINE:
            verified[path.resolve()] = data
    if len(verified) != 1:
        raise ValueError("nenhuma instalação única verificada; informe --game-root CAMINHO")
    return next(iter(verified.items()))



def report_text(report):
    counts = report["counts"]
    values = {
        "added": "Novas", "modified": "Alteradas", "removed": "Removidas",
        "moved": "Reposicionadas", "unchanged": "Inalteradas",
        "pending": "Pendentes", "preserved": "Traduções preservadas",
        "invalidated": "Traduções a revisar",
    }
    body = ["# Última sincronização aceita", "",
            f"Origem anterior — `{report['from'] or 'extração inicial'}`",
            f"Origem atual — `{report['to']}`", ""]
    body.extend(f"- {label} — {counts.get(key, 0)}" for key, label in values.items())
    body.extend(["", "O [relatório completo](latest-sync.json) contém os IDs, antes/depois,",
                 "contextos e lotes afetados. Confira primeiro as entradas alteradas",
                 "que tinham uma tradução anterior.", ""])
    return "\n".join(body).encode("utf-8")

def update(root, candidate, current, size, dry):
    records, sources, excluded = inventory(candidate)
    resources = json.loads(candidate)["resources"]
    previous, old_records, old_batches, observed = current or ({}, [], {}, {})
    records, entries = reconcile(old_records, records)
    for row in records:
        validate_translation(row)
    layout = stable_batches(old_batches, records, previous.get("batch_size", size))
    packed = {f"{WORK}/batch-{i:04}.jsonl": rows for i, rows in enumerate(layout, 1)}
    proposed = manifest([row for rows in layout for row in rows], sources, excluded,
                        previous.get("batch_size", size), SOURCE_BUILD, DEPLOYMENT,
                        [len(rows) for rows in layout])
    changes = {name: b"".join(canonical_json(row) for row in rows)
               for name, rows in packed.items() if old_batches.get(name) != rows}
    changes.update({name: None for name in old_batches.keys() - packed.keys()})
    batches = {row["id"]: name for name, rows in {**old_batches, **packed}.items() for row in rows}
    previous_batches = {row["id"]: name for name, rows in old_batches.items() for row in rows}
    for entry in entries:
        entry["batch"] = batches.get(entry["id"], previous_batches.get(entry["id"]))
    target = f"EN/{SOURCE}"
    before = txn.read(txn.managed(root, target))
    observed[target] = txn.digest(before)
    previous_hash = previous.get("sources", {}).get(SOURCE)
    archive = txn.read(txn.managed(root, SNAPSHOT))
    prior_resources = {}
    if current:
        if archive is None:
            raise ValueError("snapshot de origem anterior ausente")
        accepted = zlib.decompress(archive)
        if sha256(accepted).hexdigest() != previous_hash:
            raise ValueError("snapshot de origem anterior inválido")
        prior_resources = json.loads(accepted)["resources"]
        if missing := prior_resources.keys() - resources.keys():
            raise ValueError(f"origem incompleta; recursos ausentes: {', '.join(sorted(missing))}")
    observed[SNAPSHOT] = txn.digest(archive)
    if previous_hash != sources[SOURCE]:
        changes[SNAPSHOT] = zlib.compress(candidate, 9)
    if candidate != before:
        changes[target] = candidate
    if proposed != previous:
        changes[MANIFEST] = canonical_json(proposed)
    summary = Counter(item["change"] for item in entries)
    summary.update(unchanged=len(records) - sum(summary[k] for k in ("added", "modified", "moved")),
                   pending=sum(not row["PTBR"] for row in records),
                   preserved=sum(bool(row["PTBR"]) for row in records),
                   invalidated=sum(bool(item.get("old", {}).get("PTBR")) for item in entries
                                   if item["change"] == "modified"))
    native = [] if previous_hash == sources[SOURCE] else [
        {"path": SOURCE, "old": previous_hash, "new": sources[SOURCE]}
    ]
    native.extend({"path": name, "old": prior_resources.get(name), "new": resources.get(name)}
                  for name in sorted(prior_resources.keys() | resources.keys())
                  if prior_resources.get(name) != resources.get(name))
    report = {"from": previous.get("catalog_sha256"), "to": proposed["catalog_sha256"],
              "entries": entries, "native": native, "counts": dict(summary),
              "affected_batches": sorted(name for name in changes if name.endswith(".jsonl"))}
    if entries or native:
        changes[REPORT] = canonical_json(report)
        changes[SUMMARY] = report_text(report)
    if not dry:
        report["written"] = txn.commit(root, changes, observed=observed)
    return report


def run(root, args, load, *, compare=False):
    def execute():
        exists = txn.managed(root, MANIFEST).exists()
        if args.command == "extract" and exists:
            raise ValueError("catálogo já existe; use sync ou update-sources")
        if args.command in {"sync", "diff"} and not exists:
            raise ValueError("catálogo ausente; use extract")
        if not 1 <= args.batch_size <= 10000:
            raise ValueError("tamanho de lote fora do intervalo 1–10000")
        current = load(root) if exists else None
        supplied = getattr(args, "source_file", None) or getattr(args, "source_root", None)
        game = getattr(args, "game_root", None)
        if supplied and game:
            raise ValueError("escolha a instalação ou um catálogo EN")
        en = root / "EN"
        if args.command == "update-sources" or game or (args.command == "extract" and not supplied and not en.exists()):
            path, data = installation(game)
            report = update(root, translation_catalog(data), current, args.batch_size, args.dry_run)
            report["installation"] = str(path.parent)
            return report
        files = getattr(args, "source_file", None)
        path = files.absolute() if files else txn.safe_path((supplied or en).absolute(), SOURCE)
        if path.is_symlink() or path.resolve().is_relative_to(root / "PTBR") or not path.is_file():
            raise ValueError(f"catálogo EN ausente ou inválido: {path}")
        report = update(root, path.read_bytes(), current, args.batch_size, compare or args.dry_run)
        return report

    if compare or args.dry_run:
        return execute()
    with txn.lock(root):
        txn.finish_completed(root)
        return execute()
