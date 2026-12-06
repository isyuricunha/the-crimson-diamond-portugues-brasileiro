"""Inventory of visually confirmed text drawn into original AGS sprites.

This is not a TRA catalog. Text here remains a graphical localization
task even after a Portuguese draft is supplied.
"""
from hashlib import sha256
import json
import re

from catalog import SOURCE_BUILD, PRISTINE
from crimson_ags import archive
from transactions import safe_path

PATH = "translation-work/graphics-catalog.json"


def graphics_pending(root, original=None):
    doc = json.loads(safe_path(root, PATH).read_bytes())
    if (doc["schema"] != 1 or doc["source_build"] != SOURCE_BUILD
            or doc["source_sha256"] != PRISTINE
            or doc["resource"] != "acsprset.spr"
            or not re.fullmatch(r"[0-9a-f]{64}", doc["resource_sha256"])):
        raise ValueError("perfil de recursos gráficos inválido")
    rows = doc["entries"]
    ids = set()
    for row in rows:
        n = row["sprite"]
        legacy_source = row.get("EN")
        source_hash = row.get("source_text_sha256")
        valid_source = ((isinstance(legacy_source, str) and legacy_source.strip()
                         and "source_text_sha256" not in row)
                        or ("EN" not in row and isinstance(source_hash, str)
                            and re.fullmatch(r"[0-9a-f]{64}", source_hash)))
        if (type(n) is not int or n < 0 or row["id"] != f"acsprset.spr#sprite:{n}"
                or row["id"] in ids or len(row["size"]) != 2
                or any(type(v) is not int or v <= 0 for v in row["size"])
                or not valid_source
                or not isinstance(row["PTBR"], str)
                or row["evidence"] not in {"gameplay", "asset_only"}
                or not isinstance(row["context"], str) or not row["context"].strip()):
            raise ValueError(f"entrada gráfica inválida: {row.get('id')}")
        ids.add(row["id"])
    if original is not None:
        if sha256(original).hexdigest() != PRISTINE:
            raise ValueError("executável original não reconhecido")
        resource = archive(original)[doc["resource"]]
        if sha256(resource).hexdigest() != doc["resource_sha256"]:
            raise ValueError("pacote de sprites não reconhecido")
    applied = 0
    receipt = doc.get("applied_delta_sha256")
    if receipt is not None:
        if not re.fullmatch(r"[0-9a-f]{64}", receipt) or not re.fullmatch(
                r"[0-9a-f]{64}", doc.get("localized_sha256", "")):
            raise ValueError("recibo gráfico inválido")
        delta = safe_path(root, "PTBR/crimson-windows.bsdiff")
        if delta.is_file() and sha256(delta.read_bytes()).hexdigest() == receipt:
            for row in rows:
                if row.get("applied_sprite_sha256") is not None:
                    if not row["PTBR"] or not re.fullmatch(
                            r"[0-9a-f]{64}", row["applied_sprite_sha256"]):
                        raise ValueError("recibo de sprite inválido")
                    applied += 1
    return {"graphic_assets_total": len(rows),
            "graphic_assets_applied": applied,
            "graphic_assets_pending": len(rows) - applied,
            "localized_gameplay_verified": sum(
                row.get("localized_gameplay_verified") is True for row in rows) if applied else 0,
            "text_pending": sum(not row["PTBR"] for row in rows),
            "observed_in_game": sum(row["evidence"] == "gameplay" for row in rows),
            "asset_only": sum(row["evidence"] == "asset_only" for row in rows),
            "source_verified": original is not None,
            "entries": rows}
