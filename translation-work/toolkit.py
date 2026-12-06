"""The Crimson Diamond PT-BR workspace CLI."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import zlib

sys.dont_write_bytecode = True

import transactions as txn
from workspace import canonical_json, fingerprint, immutable, indexed, read_json, validate_translation

ROOT = Path(__file__).resolve().parents[1]
WORK = "translation-work/translations"
MANIFEST = WORK + "/manifest.json"
BUILD = "translation-work/build-manifest.json"


def load(root):
    from catalog import validate_catalog_key

    txn.refuse_pending(root)
    manifest_bytes = txn.read(txn.managed(root, MANIFEST))
    if manifest_bytes is None:
        raise ValueError("manifesto ausente: importe as fontes primeiro")
    manifest = read_json(manifest_bytes)
    size = manifest["batch_size"]
    count = manifest["batch_count"]
    total = manifest["record_count"]
    lengths = manifest.get("batch_lengths")
    if lengths is None:
        lengths = [size] * (count - 1) + [total - (count - 1) * size]
    if (manifest["schema"] != 1 or not 0 < size <= 10000 or count <= 0
            or count != len(lengths) or any(not 0 <= length <= size for length in lengths)
            or sum(lengths) != total or total <= 0 or lengths[-1] == 0):
        raise ValueError("schema ou contagem de lotes inválida")
    expected = [f"batch-{index:04}.jsonl" for index in range(1, count+1)]
    if sorted(path.name for path in txn.safe_path(root, WORK).glob("batch-*.jsonl")) != expected:
        raise ValueError("inventário de lotes difere do manifesto")
    batches = {}
    observed = {MANIFEST: txn.digest(manifest_bytes)}
    records = []
    for index, filename in enumerate(expected):
        name = f"{WORK}/{filename}"
        data = txn.read(txn.managed(root, name))
        if data is None:
            raise ValueError(f"lote ausente: {name}")
        observed[name] = txn.digest(data)
        lines = data.decode("utf-8").removesuffix("\n").split("\n") if data else []
        if any(not line.strip() for line in lines):
            raise ValueError(f"linha JSONL vazia em {name}")
        rows = [read_json(line) for line in lines]
        expected_size = lengths[index]
        if len(rows) != expected_size:
            raise ValueError(f"contagem inválida em {name}")
        for record in rows:
            validate_translation(record)
            validate_catalog_key(record["key"])
        records.extend(rows)
        batches[name] = rows
    indexed(records)
    if fingerprint([immutable(record) for record in records]) != manifest["catalog_sha256"]:
        raise ValueError("metadados ou fontes dos lotes divergem do catálogo aceito")
    txn.refuse_pending(root)
    return manifest, records, batches, observed


def source_checks(root, manifest):
    sources = manifest["sources"]
    from catalog import SOURCE
    from sources import SNAPSHOT

    archived = txn.read(txn.managed(root, SNAPSHOT))
    if archived is None or txn.digest(zlib.decompress(archived)) != sources.get(SOURCE):
        raise ValueError("snapshot de origem aceito ausente ou adulterado")
    en = txn.safe_path(root, "EN")
    actual = {file.relative_to(en).as_posix() for file in en.rglob("*")
              if file.is_file() or file.is_symlink()}
    if actual != sources.keys():
        raise ValueError("inventário de EN diverge do manifesto aceito")
    for name, expected in sources.items():
        if txn.digest(txn.read(txn.managed(root, f"EN/{name}"))) != expected:
            raise ValueError(f"checksum da fonte diverge: {name}")


def status(root, check_sources=False):
    manifest, records, _, _ = load(root)
    if check_sources:
        source_checks(root, manifest)
    pending = [record["id"] for record in records if record["PTBR"] == ""]
    complete = len(records) - len(pending)
    build_data = txn.read(txn.managed(root, BUILD))
    build = json.loads(build_data) if build_data else {}
    saved = txn.snapshots(root)
    eligible = txn.prune(root, True)
    report_bytes = txn.read(txn.managed(root, "translation-work/reports/latest-sync.json"))
    latest = json.loads(report_bytes) if report_bytes else {}
    alternatives = {}
    conflicts = set()
    for record in records:
        value = record["PTBR"]
        if value and alternatives.setdefault(record["EN"], value) != value:
            conflicts.add(record["EN"])
    max_count, max_bytes = txn.retention()
    return {
        "native_key_conflicts": len(conflicts),
        "catalog_sha256": manifest["catalog_sha256"],
        "source_build": manifest["source_build"],
        "batches": manifest["batch_count"],
        "complete": complete,
        "pending": len(pending),
        "next_ids": pending[:10],
        "latest_sync": dict(Counter(entry["change"] for entry in latest.get("entries", []))),
        "output": ("missing" if not build else "current" if
                   build.get("translation_sha256") == fingerprint(records) and
                   build.get("sources") == manifest["sources"] else "stale"),
        "history": {"count": len(saved), "bytes": sum(size for _, size in saved),
                    "max_count": max_count, "max_bytes": max_bytes,
                    "protected": int(bool(saved)), "reclaimable_bytes": sum(x["bytes"] for x in eligible)},
    }


def apply(root, filename, replace=False):
    payload = read_json(filename.read_bytes())
    if set(payload) != {"catalog_sha256", "entries"} or not isinstance(payload["entries"], list):
        raise ValueError("payload requer catalog_sha256 e lista entries")
    proposed = indexed(payload["entries"])
    with txn.lock(root):
        txn.finish_completed(root)
        manifest, records, batches, observed = load(root)
        if payload["catalog_sha256"] != manifest["catalog_sha256"]:
            raise ValueError("payload pertence a outro catálogo")
        unknown = proposed.keys() - indexed(records).keys()
        if unknown:
            raise ValueError(f"IDs ausentes: {sorted(unknown)}")
        changes = {}
        accepted, rejected = [], {}
        for name, rows in batches.items():
            dirty = False
            for record in rows:
                identity = record["id"]
                if identity not in proposed:
                    continue
                change = proposed[identity]
                try:
                    if set(change) != {"id", "PTBR"} or not change["PTBR"]:
                        raise ValueError("informe somente id e PTBR não vazio")
                    if record["PTBR"] and record["PTBR"] != change["PTBR"] and not replace:
                        raise ValueError("tradução já existente; use --replace após revisão")
                    validate_translation({**record, "PTBR": change["PTBR"]})
                except (ValueError, UnicodeError) as error:
                    rejected[identity] = str(error)
                    continue
                accepted.append(identity)
                if record["PTBR"] != change["PTBR"]:
                    record["PTBR"] = change["PTBR"]
                    dirty = True
            if dirty:
                changes[name] = b"".join(canonical_json(record) for record in rows)
        written = txn.commit(root, changes, observed=observed)
    return {"accepted": accepted, "rejected": rejected, "written": written}


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "status", "resume", "recover", "rollback"):
        commands.add_parser(name)
    for name in ("extract", "sync", "update-sources"):
        source = commands.add_parser(name)
        source.add_argument("--batch-size", type=int, default=500)
        source.add_argument("--dry-run", action="store_true")
        if name in {"extract", "update-sources"}:
            source.add_argument("--game-root", type=Path)
        if name in {"extract", "sync"}:
            group = source.add_mutually_exclusive_group()
            group.add_argument("--source-root", type=Path)
            group.add_argument("--source-file", type=Path)
    package = commands.add_parser("build")
    package.add_argument("--game-root", type=Path)
    commands.add_parser("verify-output")
    commands.add_parser("verify-release")
    graphics = commands.add_parser("pending-graphics")
    graphics.add_argument("--game-root", type=Path)
    pending = commands.add_parser("pending")
    pending.add_argument("--category")
    pending.add_argument("--limit", type=int)
    for name in ("audit-display", "release-coverage"):
        audit = commands.add_parser(name)
        audit.add_argument("--game-root", type=Path)
    doctor = commands.add_parser("doctor")
    doctor.add_argument("--windows-development", action="store_true")
    diff = commands.add_parser("diff")
    comparison = diff.add_mutually_exclusive_group()
    comparison.add_argument("--source-root", type=Path)
    comparison.add_argument("--source-file", type=Path)
    gc = commands.add_parser("gc")
    gc.add_argument("--dry-run", action="store_true")
    action = commands.add_parser("apply")
    action.add_argument("payload", type=Path)
    action.add_argument("--replace", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command in {"check", "status", "resume"}:
            result = status(root, check_sources=args.command == "check")
        elif args.command == "pending-graphics":
            from graphics_catalog import graphics_pending
            from sources import installation
            original = installation(args.game_root)[1] if args.game_root else None
            result = graphics_pending(root, original)
        elif args.command == "pending":
            if args.limit is not None and args.limit < 1:
                raise ValueError("--limit precisa ser maior que zero")
            _, records, _, _ = load(root)
            rows = [row for row in records if not row["PTBR"]]
            counts = Counter(row["category"] for row in rows)
            selected = [row for row in rows if not args.category or row["category"] == args.category]
            result = {"pending": len(rows), "by_category": dict(counts),
                      "selected": len(selected), "entries": selected[:args.limit]}
        elif args.command in {"extract", "sync", "update-sources"}:
            from sources import run
            result = run(root, args, load)
        elif args.command == "diff":
            from sources import REPORT, run
            if args.source_root or args.source_file:
                args.dry_run = True
                args.batch_size = 500
                result = run(root, args, load, compare=True)
            else:
                txn.refuse_pending(root)
                report = txn.read(txn.managed(root, REPORT))
                result = json.loads(report) if report else {"entries": [], "native": []}
        elif args.command in {"audit-display", "release-coverage"}:
            from build import coverage, release_coverage, verify
            from catalog import PRISTINE, from_installation, missing_display
            from crimson_ags import PATCH, DisplayMode, decode_tra
            from native_neutral_display import release_keys
            from sources import installation

            _, original = installation(args.game_root)
            records = read_json(from_installation(original, mode=DisplayMode.AUDIT))["records"]
            if args.command == "release-coverage":
                result = release_coverage(root, (record["EN"] for record in records))
            else:
                receipt = verify(root, load, source_checks)
                raw = txn.read(txn.managed(root, f"PTBR/{PATCH}"))
                if txn.digest(raw) != receipt["output"][PATCH]:
                    raise ValueError("a tradução mudou após a verificação")
                translation = decode_tra(raw)
                neutral = release_keys(root, receipt, set(coverage(translation)["keys"]), pristine=original)
                missing = missing_display(records, translation)
                if neutral - missing.keys():
                    raise ValueError("substituição nativa fora das chaves observadas")
                missing = {key: value for key, value in missing.items() if key not in neutral}
                result = {"source_sha256": PRISTINE, "missing_count": len(missing), "missing": missing}
                if neutral:
                    result["neutralized"] = sorted(neutral)
        elif args.command == "doctor":
            from doctor import doctor
            result = doctor(root, load, source_checks, args.windows_development)
        elif args.command in {"build", "verify-output", "verify-release"}:
            from build import build, verify, verify_release
            action = {"build": build, "verify-output": verify, "verify-release": verify_release}
            if args.command == "build" and args.game_root:
                from sources import installation
                result = build(root, load, source_checks, pristine=installation(args.game_root)[1])
            else:
                result = action[args.command](root, load, source_checks)
        elif args.command == "apply":
            result = apply(root, args.payload, args.replace)
        elif args.command == "gc" and args.dry_run:
            result = {"eligible": txn.prune(root, True)}
        else:
            with txn.lock(root):
                txn.finish_completed(root)
                if args.command == "recover":
                    result = {"recovered": txn.recover(root)}
                elif args.command == "rollback":
                    result = {"restored": txn.rollback(root)}
                else:
                    result = {"removed": txn.prune(root, False)}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return int(bool(result.get("rejected"))
                   or (args.command == "audit-display" and result["missing_count"] > 0))
    except (OSError, ValueError, TypeError, KeyError, zlib.error) as error:
        print(f"erro: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())


