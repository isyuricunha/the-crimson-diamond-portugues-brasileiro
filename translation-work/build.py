"""Complete AGS build and lightweight verification of the publishable tree."""

import json
import re

from catalog import DEPLOYMENT, PRISTINE, SOURCE_BUILD, inventory, SOURCE
from crimson_ags import PATCH, archive, decode_tra, encode_tra, scripts
import transactions as txn
from native_neutral_display import PATH as NEUTRAL_DISPLAY, reject_protected_tra, release_keys
from workspace import canonical_json, fingerprint, immutable

BUILD = "translation-work/build-manifest.json"
OVERRIDES = "translation-work/tra-overrides.json"
COVERAGE = "translation-work/release-coverage.json"
WINDOWS_FILES = frozenset({"launcher.go", "crimson-windows.bsdiff"})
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


def release_receipt(manifest, records, overrides, output, neutral_display=None):
    receipt = {**expected(manifest, records), "output": output}
    if overrides is not None:
        receipt["tra_overrides_sha256"] = txn.digest(overrides)
    if neutral_display is not None:
        receipt["native_neutral_display_sha256"] = txn.digest(neutral_display)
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


def override_entries(raw, prior=None, pristine=None):
    """Resolve narrow runtime keys without tracking extracted source text."""
    if raw is None:
        return {}
    profile = json.loads(raw)
    if not isinstance(profile, dict):
        raise ValueError("sobrescritas TRA inválidas")
    anchored = {key: value for key, value in profile.items() if key.startswith("sha256:")}
    reject_protected_tra({key.removeprefix("sha256:") if key in anchored
                          else txn.digest(key.encode("cp1252")) for key in profile})
    old = prior or {}
    digests = {txn.digest(source.encode("cp1252")): source for source in old} if anchored else {}
    assets = None
    if pristine is not None and anchored:
        if txn.digest(pristine) != PRISTINE:
            raise ValueError("executável original não corresponde à build das chaves de execução")
        assets = archive(pristine)
    output = {}
    script_cache = {}
    for key, override in profile.items():
        source = key
        if key in anchored:
            digest = key.removeprefix("sha256:")
            if (not re.fullmatch(r"[0-9a-f]{64}", digest) or
                    set(override) != {"previous", "text", "resource", "section", "operand"} or
                    override["previous"] is not None or
                    any(not isinstance(override[field], str) for field in ("resource", "section", "text")) or
                    not override["text"] or
                    not re.fullmatch(r"game28[.]dta|room[0-9]+[.]crm", override["resource"]) or
                    not re.fullmatch(r"[A-Za-z0-9_]+[.]asc", override["section"]) or
                    type(override["operand"]) is not int or override["operand"] < 0):
                raise ValueError(f"âncora de execução inválida: {key}")
            source = digests.get(digest)
            if assets is not None:
                resource = override["resource"]
                if resource not in script_cache:
                    script_cache[resource] = tuple(scripts(assets.get(resource, b"")))
                matches = [
                    unit.strings[override["operand"]]
                    for unit in script_cache[resource]
                    if override["section"] in {name for name, _ in unit.sections} and
                    override["operand"] in unit.strings
                ]
                if len(matches) != 1:
                    raise ValueError(f"âncora de execução não encontrada: {key}")
                source = matches[0]
            if source is None or txn.digest(source.encode("cp1252")) != digest:
                raise ValueError(f"chave de execução {key} ausente; use build --game-root")
        if source in output:
            raise ValueError("sobrescrita duplicada para uma chave TRA")
        output[source] = override
    return output


def build(root, load, check_sources, *, pristine=None):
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
            prior_keys = None
            if pristine is None and any(key.startswith("sha256:") for key in json.loads(overrides)):
                previous_tra = txn.read(txn.managed(root, f"PTBR/{PATCH}"))
                prior_keys = decode_tra(previous_tra) if previous_tra else None
            for source, override in override_entries(overrides, prior_keys, pristine).items():
                if entries.get(source) != override["previous"]:
                    raise ValueError(f"texto de origem da sobrescrita mudou: {source!r}")
                entries[source] = override["text"]
        reject_protected_tra({txn.digest(source.encode("cp1252")) for source in entries})
        data = encode_tra(entries)
        if decode_tra(data) != entries:
            raise ValueError("round-trip TRA divergiu")
        observed.update({f"PTBR/{name}": digest for name, digest in files.items()})
        observed[f"PTBR/{PATCH}"] = files.get(PATCH)
        neutral = txn.read(txn.managed(root, NEUTRAL_DISPLAY))
        observed[NEUTRAL_DISPLAY] = txn.digest(neutral)
        receipt = release_receipt(manifest, records, overrides, {**files, PATCH: txn.digest(data)}, neutral)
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
    neutral = txn.read(txn.managed(root, NEUTRAL_DISPLAY))
    if PATCH not in output or receipt != release_receipt(manifest, records, overrides, output, neutral):
        raise ValueError("a saída PTBR está alterada, incompleta ou desatualizada")
    return receipt


def coverage(keys):
    return {"schema": 1, "source_sha256": PRISTINE,
            "keys": sorted({txn.digest(key.encode("cp1252")) for key in keys})}


def read_coverage(root, *, required=True):
    raw = txn.read(txn.safe_path(root, COVERAGE))
    if raw is None:
        if not required:
            return None
        raise ValueError("publicação bloqueada: inventário de cobertura ausente")
    profile = json.loads(raw)
    if not isinstance(profile, dict):
        raise ValueError("publicação bloqueada: inventário de cobertura inválido")
    keys = profile.get("keys")
    if (profile.get("schema") != 1 or profile.get("source_sha256") != PRISTINE
            or not isinstance(keys, list) or not keys
            or any(not isinstance(key, str) or not re.fullmatch(r"[0-9a-f]{64}", key) for key in keys)
            or keys != sorted(set(keys))):
        raise ValueError("publicação bloqueada: inventário de cobertura inválido")
    return profile


def release_coverage(root, visible_keys):
    """Add verified display keys without dropping prior nonliteral requirements."""
    observed = coverage(visible_keys)
    previous = read_coverage(root, required=False)
    if previous is not None:
        observed["keys"] = sorted(set(observed["keys"]) | set(previous["keys"]))
    return observed


def verify_release(root, load, check_sources):
    receipt = verify(root, load, check_sources)
    keys = set(read_coverage(root)["keys"])
    raw_tra = txn.read(txn.managed(root, f"PTBR/{PATCH}"))
    if txn.digest(raw_tra) != receipt["output"][PATCH]:
        raise ValueError("publicação bloqueada: tradução mudou depois da verificação")
    translation = decode_tra(raw_tra)
    overrides = txn.read(txn.managed(root, OVERRIDES))
    for source, entry in override_entries(overrides, translation).items():
        if translation.get(source) != entry["text"]:
            raise ValueError("publicação bloqueada: sobrescrita não corresponde ao TRA")
    covered = set(coverage(translation)["keys"])
    neutral = release_keys(root, receipt, covered)
    if neutral - keys:
        raise ValueError("publicação bloqueada: substituição nativa fora do inventário obrigatório")
    if missing := keys - covered - neutral:
        raise ValueError(f"publicação bloqueada: {len(missing)} chaves obrigatórias sem tradução")
    return receipt
