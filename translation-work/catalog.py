"""Identity, scope and source inventory for the supported Crimson Diamond build."""

from collections import defaultdict
from hashlib import sha256
import re
from urllib.parse import quote

from crimson_ags import (
    AUDIT_ONLY_DISPLAY_WRAPPERS, EXE, PATCH, DisplayMode, archive, display_literals,
    game_header, gui_text, inventory_names, room_blocks, room_names, script, scripts,
)
from workspace import canonical_json, read_json

SOURCE = "crimson-english.json"
SOURCE_BUILD = {"version": "1.10v6", "build": "24742677", "platform": "Windows", "engine": "3.6.1.25"}
PRISTINE = "e94e0894272785396f11ab796d9f9f91ca504ade29f33c5bf05cae8d555356e0"
DEPLOYMENT = {"source": SOURCE, "patch": PATCH, "location": "game root", "encoding": "Windows-1252"}
EXCLUSIONS = [
    "parser commands and technical script values",
    "graphics, sprites, audio and externally hosted hintbook",
    "computed strings, indirect call arguments and native text without a verified extraction rule",
]
ACTORS = {
    "player": ("Nancy Maple", "feminine", "official Steam synopsis + player import"),
    "cEgo": ("Nancy Maple", "feminine", "official Steam synopsis + native protagonist object"),
    "cMargot": ("Margot", "feminine", "native character record + official manual p. 9"),
    "cSis": ("Nessa Crabbe", "feminine", "cSis in Nessa module + official manual p. 9"),
    "cBoddy": ("Evan Richards", "masculine", "cBoddy in Evan module + official manual p. 8"),
    "cJack": ("Jack", "masculine", "native character record + official manual p. 8"),
    "cBirder": ("Kimi Kishiro", "feminine", "cBirder in Kimi module + official manual p. 7"),
    "cLawyer": ("Corvus Shaw", "masculine", "cLawyer in Corvus module + official manual p. 10"),
    "cBelgian": ("Albert Respa", "masculine", "native Belgian role + official manual p. 8"),
    "cNathan": ("Nathan Cardinal", "masculine", "native character record + official manual p. 9"),
    "cRanger": ("Ranger Murdoch", None, "native character alias + dialogue"),
}


def dialogue_context(actor, section):
    symbol = actor[1] if actor and actor[0] == "import" else None
    verified = ACTORS.get(symbol)
    speaker = {"id": symbol, "certainty": "unknown", "gender": None}
    if verified:
        name, gender, evidence = verified
        speaker.update(name=name, gender=gender, evidence=evidence, certainty="verified")
    return {"speaker": speaker, "addressee": {"certainty": "unknown"},
            "referent": {"certainty": "unknown"}, "script": section}


def from_installation(data, *, mode=DisplayMode.DIRECT):
    digest = sha256(data).hexdigest()
    if digest != PRISTINE:
        raise ValueError(f"executável não reconhecido ({digest}); use uma cópia original verificada da build 24742677")
    assets = archive(data)
    game = assets.get("game28.dta")
    if not game:
        raise ValueError("CLIB não contém game28.dta")
    game_header(game)
    resources = {name: value for name, value in assets.items()
                 if name == "game28.dta" or re.fullmatch(r"room\d+\.crm", name)}
    records = []
    for asset, value in sorted(resources.items()):
        if asset == "game28.dta":
            compiled_scripts = scripts(value)
            names = inventory_names(value)
        else:
            blocks = room_blocks(value)
            if 7 in blocks:
                compiled, end = script(blocks[7], 0)
                if end != len(blocks[7]):
                    raise ValueError(f"dados depois do SCOM em {asset}")
                compiled_scripts = [compiled]
            else:
                compiled_scripts = []
            names = room_names(blocks)
        for key, row, text in names:
            if text == "New inventory item" or re.fullmatch(r"Hotspot [0-9]+", text):
                continue
            category = "inventory" if asset == "game28.dta" else "locations"
            records.append({"key": key, "asset": asset, "row": row, "EN": text,
                            "category": category, "context": {"resource": asset, "native": key}})
        for compiled in compiled_scripts:
            if len(compiled.sections) != 1:
                raise ValueError(f"SCOM sem sessão única em {asset}")
            section = compiled.sections[0][0]
            ordinal = defaultdict(int)
            visible = display_literals(compiled, mode=mode)
            for pc, line, api, category, text, actor in visible:
                if len(text.encode("cp1252")) > 1022:
                    raise ValueError(f"string de exibição excede limite TRA em {section}:{line}")
                scope = (line, api)
                ordinal[scope] += 1
                key = f"{section}:{line}:{api}:{ordinal[scope]}"
                context = dialogue_context(actor, section) if category == "dialogue" else {"script": section}
                records.append({"key": key, "asset": asset, "row": pc, "EN": text,
                                "category": category, "context": context})
    for row, (gui, name, text, size) in enumerate(gui_text(game)):
        records.append({"key": f"{gui}.{name}", "asset": "game28.dta", "row": row,
                        "EN": text, "category": "interface",
                        "context": {"gui": gui, "control": name, "size": list(size)}})
    return canonical_json({
        "schema": 1, "source_build": SOURCE_BUILD,
        "resources": {name: sha256(value).hexdigest() for name, value in sorted(resources.items())},
        "records": records,
    })


def translation_catalog(data):
    """Reproduce the accepted catalog with its original pass order and IDs."""
    baseline = read_json(from_installation(data))
    known = {row["EN"] for row in baseline["records"]}
    # Earlier passes own the ID for text also found by later passes.
    for mode in (DisplayMode.CATALOG_WRAPPERS, DisplayMode.CATALOG_LOCAL,
                 DisplayMode.CATALOG_CUPBOARDS):
        extracted = read_json(from_installation(data, mode=mode))
        for row in extracted["records"]:
            if row["EN"] not in known:
                known.add(row["EN"])
                baseline["records"].append(row)
    return canonical_json(baseline)


def validate_catalog_key(key):
    """Keep audit-only source strings out of the editable catalog and batches."""
    if not isinstance(key, str) or not key:
        raise ValueError("identidade de origem AGS inválida")
    parts = key.rsplit(":", 2)
    if len(parts) == 3 and parts[1] in AUDIT_ONLY_DISPLAY_WRAPPERS:
        raise ValueError("entrada exclusiva da auditoria; use uma âncora TRA por hash")


def missing_display(records, translated):
    """Report source-safe evidence without printing extracted English literals."""
    missing = defaultdict(list)
    for row in records:
        source = row["EN"]
        if source not in translated:
            digest = sha256(source.encode("cp1252")).hexdigest()
            missing[digest].append(f"{row['asset']}#{row['key']}")
    return dict(sorted(missing.items()))


def inventory(source):
    catalog = read_json(source)
    if not isinstance(catalog, dict) or catalog.get("schema") != 1 or catalog.get("source_build") != SOURCE_BUILD:
        raise ValueError("perfil de origem AGS não suportado")
    resources = catalog["resources"]
    if not isinstance(resources, dict) or not isinstance(catalog["records"], list):
        raise ValueError("schema de catálogo AGS inválido")
    if "game28.dta" not in resources or not any(n.endswith(".crm") for n in resources):
        raise ValueError("inventário AGS incompleto")
    for name, digest in resources.items():
        if (name != "game28.dta" and not re.fullmatch(r"room\d+\.crm", name)
                or not re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise ValueError(f"recurso AGS inválido: {name}")
    records = []
    for row in catalog["records"]:
        if (set(row) != {"key", "asset", "row", "EN", "category", "context"}
                or row["asset"] not in resources or not isinstance(row["row"], int)
                or not isinstance(row["context"], dict)
                or not row["key"] or not row["EN"].strip() or "\0" in row["EN"]
                or not isinstance(row["category"], str)
                or len(row["EN"].encode("cp1252")) > 1022):
            raise ValueError(f"registro de origem AGS inválido: {row.get('key')}")
        validate_catalog_key(row["key"])
        identity = quote(row["asset"], safe="") + "#" + quote(row["key"], safe=":")
        records.append({**row, "id": identity, "source_file": SOURCE, "PTBR": ""})
    if not records:
        raise ValueError("catálogo AGS vazio")
    return records, {SOURCE: sha256(source).hexdigest()}, EXCLUSIONS
