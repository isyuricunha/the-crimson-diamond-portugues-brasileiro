"""Complete AGS build and lightweight verification of the publishable tree."""

import json

from catalog import DEPLOYMENT, SOURCE_BUILD, inventory, SOURCE
from crimson_ags import PATCH, decode_tra, encode_tra
import transactions as txn
from workspace import canonical_json, fingerprint, immutable

BUILD = "translation-work/build-manifest.json"
OVERRIDES = "translation-work/tra-overrides.json"
WINDOWS_FILES = frozenset({"aplicar-ptbr.py", "crimson-windows.bsdiff"})
NATIVE_FILES = frozenset({PATCH})
WINDOWS_PACKAGE = NATIVE_FILES | WINDOWS_FILES
ALLOWED_PACKAGES = (NATIVE_FILES, WINDOWS_PACKAGE)


def release_inputs(root, files):
    overrides = txn.read(txn.managed(root, OVERRIDES))
    expected_files = WINDOWS_PACKAGE if overrides is not None else NATIVE_FILES
    required_assets = expected_files - NATIVE_FILES
    if files.keys() - expected_files or required_assets - files.keys():
        raise ValueError("PTBR contém arquivos fora do layout de publicação ou está incompleta")
    return overrides


def release_receipt(manifest, records, overrides, output):
    receipt = {**expected(manifest, records), "output": output}
    if overrides is not None:
        receipt["tra_overrides_sha256"] = txn.digest(overrides)
    return receipt


def expected(manifest, records):
    return {
        "schema": 1,
        "complete": True,
        "sources": manifest["sources"],
        "catalog_sha256": manifest["catalog_sha256"],
        "translation_sha256": fingerprint(records),
        "source_build": manifest["source_build"],
        "deployment": manifest["deployment"],
        "records": len(records),
    }


def check_complete(manifest, records):
    if manifest["deployment"] != DEPLOYMENT or manifest["source_build"] != SOURCE_BUILD:
        raise ValueError("perfil de build incompatível")
    if pending := sum(not row["PTBR"] for row in records):
        raise ValueError(f"build incompleta: {pending} entradas pendentes")


def output_files(root):
    folder = txn.safe_path(root, "PTBR")
    if not folder.exists():
        return {}
    result = {}
    for path in folder.rglob("*"):
        if path.is_dir() and not path.is_symlink():
            txn.safe_path(folder, path.relative_to(folder).as_posix())
            continue
        name = path.relative_to(folder).as_posix()
        result[name] = txn.digest(txn.read(txn.safe_path(folder, name)))
    return result


def build(root, load, check_sources):
    with txn.lock(root):
        txn.finish_completed(root)
        manifest, records, _, observed = load(root)
        check_sources(root, manifest)
        check_complete(manifest, records)
        filename = f"EN/{SOURCE}"
        original = txn.read(txn.managed(root, filename))
        observed[filename] = manifest["sources"][SOURCE]
        native, _, _ = inventory(original)
        if {r["id"]: immutable(r) for r in native} != {r["id"]: immutable(r) for r in records}:
            raise ValueError("a origem diverge dos metadados aceitos")
        entries = {}
        for row in records:
            source, localized = row["EN"], row["PTBR"]
            if source in entries and entries[source] != localized:
                raise ValueError(f"traduções diferentes para a mesma chave nativa: {row['id']}")
            entries[source] = localized
        files = output_files(root)
        overrides = release_inputs(root, files)
        observed[OVERRIDES] = txn.digest(overrides)
        if overrides is not None:
            for source, override in json.loads(overrides).items():
                if entries.get(source) != override["previous"]:
                    raise ValueError(f"texto de origem da sobrescrita mudou: {source!r}")
                entries[source] = override["text"]
        data = encode_tra(entries)
        if decode_tra(data) != entries:
            raise ValueError("round-trip TRA divergiu")
        observed.update({f"PTBR/{name}": digest for name, digest in files.items()})
        observed[f"PTBR/{PATCH}"] = files.get(PATCH)
        receipt = release_receipt(manifest, records, overrides, {**files, PATCH: txn.digest(data)})
        txn.commit(root, {f"PTBR/{PATCH}": data, BUILD: canonical_json(receipt)}, observed=observed)
        return receipt


def verify(root, load, check_sources):
    manifest, records, _, _ = load(root)
    check_sources(root, manifest)
    check_complete(manifest, records)
    raw = txn.read(txn.managed(root, BUILD))
    if not raw:
        raise ValueError("recibo da build ausente")
    receipt = json.loads(raw)
    output = output_files(root)
    overrides = release_inputs(root, output)
    if PATCH not in output or receipt != release_receipt(manifest, records, overrides, output):
        raise ValueError("a saída PTBR está alterada, incompleta ou desatualizada")
    return receipt
