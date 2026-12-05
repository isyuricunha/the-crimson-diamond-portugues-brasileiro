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
        if (type(n) is not int or n < 0 or row["id"] != f"acsprset.spr#sprite:{n}"
                or row["id"] in ids or len(row["size"]) != 2
                or any(type(v) is not int or v <= 0 for v in row["size"])
                or not isinstance(row["EN"], str) or not row["EN"].strip()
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
    return {"graphic_assets_pending": len(rows),
            "text_pending": sum(not row["PTBR"] for row in rows),
            "observed_in_game": sum(row["evidence"] == "gameplay" for row in rows),
            "asset_only": sum(row["evidence"] == "asset_only" for row in rows),
            "source_verified": original is not None,
            "entries": rows}
