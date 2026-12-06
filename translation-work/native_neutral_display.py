"""Verify approved fixed-width substitutions at audited native display calls.

The checked-in plan contains only digests, structural anchors, and neutral
player-facing strings. No original literal is needed for offline release
verification. A stock audit independently verifies every native source anchor.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from struct import unpack_from

from catalog import PRISTINE
from crimson_ags import DisplayMode, archive_extents, display_literals, script
from native_neutral_delta import verify_literal_edits
from transactions import digest, managed, read

PATH = "translation-work/native-neutral-display.json"
DELTA = "PTBR/crimson-windows.bsdiff"


@dataclass(frozen=True)
class Slot:
    key: str
    asset: str
    section: str
    operand: int
    source: int
    target: int
    length: int
    text: str

    def literal(self):
        return self.text.encode("cp1252").ljust(self.length, b"\0")


def plan(raw):
    data = json.loads(raw)
    if (not isinstance(data, dict)
            or set(data) != {"schema", "source_sha256", "source_size", "target_size", "slots"}
            or type(data["schema"]) is not int or data["schema"] != 1 or data["source_sha256"] != PRISTINE
            or any(type(data[k]) is not int or not 1 <= data[k] <= 512_000_000
                   for k in ("source_size", "target_size"))
            or not isinstance(data["slots"], dict) or not data["slots"]):
        raise ValueError("plano de substituição nativa inválido")
    slots = []
    anchors = set()
    for key, row in data["slots"].items():
        if (not re.fullmatch(r"[0-9a-f]{64}", key)
                or not isinstance(row, dict)
                or set(row) != {"asset", "section", "operand", "source", "target", "length", "text"}
                or row["asset"] not in ("game28.dta", "room74.crm")
                or row["section"] != {"game28.dta": "Look_Items_mod.asc",
                                     "room74.crm": "room74.asc"}[row["asset"]]
                or any(type(row[k]) is not int or row[k] < 0 for k in ("operand", "source", "target"))
                or type(row["length"]) is not int or not 2 <= row["length"] <= 1023
                or not isinstance(row["text"], str) or not row["text"]
                or any(c in row["text"] for c in ("\0", "%", "\r", "\n"))
                or not len(row["text"].encode("cp1252")) < row["length"]):
            raise ValueError("âncora de substituição nativa inválida")
        s = Slot(key, **row)
        if (s.source + s.length > data["source_size"]
                or s.target + s.length > data["target_size"]
                or (s.asset, s.section, s.operand) in anchors):
            raise ValueError("limites de substituição nativa inválidos")
        anchors.add((s.asset, s.section, s.operand))
        slots.append(s)
    return data["source_size"], data["target_size"], tuple(slots)


def compiled_sections(data, slots):
    """Read only the relevant CLIB/SCOM structures, never export source text."""
    extents = archive_extents(data)
    sections = {}
    wanted = {(s.asset, s.section) for s in slots}
    for asset in {s.asset for s in slots}:
        start, size = extents[asset]
        value = data[start:start + size]
        pos = value.find(b"SCOM\x5a\0\0\0")
        while pos >= 0:
            unit, end = script(value, pos)
            if len(unit.sections) == 1:
                name = (asset, unit.sections[0][0])
                if name in wanted:
                    if name in sections:
                        raise ValueError("SCOM de exibição ambíguo")
                    global_size, code_size = unpack_from("<II", value, pos + 8)
                    blob = start + pos + 20 + global_size + 4 * code_size
                    display = {digest(text.encode("cp1252")) for _, _, api, _, text, _ in
                               display_literals(unit, mode=DisplayMode.AUDIT)
                               if api == "ShowInvCloseup"}
                    sections[name] = (unit, blob, display)
            pos = value.find(b"SCOM\x5a\0\0\0", end)
    if sections.keys() != wanted:
        raise ValueError("SCOM de exibição ausente")
    return sections


def check_binary(data, slots, coordinate, *, replaced=False):
    """Tie each fixed-width range to one display operand (not parser or state)."""
    sections = compiled_sections(data, slots)
    for slot in slots:
        unit, strings_start, display = sections[slot.asset, slot.section]
        at = getattr(slot, coordinate)
        if unit.fixups.get(slot.operand) != 3 or unit.code[slot.operand] + strings_start != at:
            raise ValueError("operando de exibição mudou")
        references = {i for i in unit.strings if at <= unit.code[i] + strings_start < at + slot.length}
        if references != {slot.operand}:
            raise ValueError("intervalo nativo é compartilhado")
        value = data[at:at + slot.length]
        if replaced:
            if value != slot.literal() or digest(slot.text.encode("cp1252")) not in display:
                raise ValueError("texto neutro não chega à exibição nativa")
        elif (value[-1:] != b"\0" or b"\0" in value[:-1]
              or digest(value[:-1]) != slot.key or slot.key not in display
              or data.count(value[:-1]) != 1):
            raise ValueError("chave de exibição não corresponde à origem verificada")


def release_keys(root, receipt, tra_keys, *, pristine=None):
    """Retain each required key unless its text is actually delivered by the delta."""
    raw = read(managed(root, PATH))
    if raw is None:
        return set()
    source_size, target_size, slots = plan(raw)
    keys = {slot.key for slot in slots}
    neutral_literals = {digest(slot.text.encode("cp1252")) for slot in slots}
    if (receipt.get("native_neutral_display_sha256") != digest(raw)
            or (keys | neutral_literals) & tra_keys):
        raise ValueError("publicação bloqueada: plano nativo divergente ou fonte presente no TRA")
    delta = read(managed(root, DELTA))
    if delta is None or receipt["output"].get("crimson-windows.bsdiff") != digest(delta):
        raise ValueError("publicação bloqueada: delta de substituição nativa divergente")
    if pristine is not None:
        if len(pristine) != source_size or sha256(pristine).hexdigest() != PRISTINE:
            raise ValueError("edição original não corresponde ao plano nativo")
        check_binary(pristine, slots, "source")
    verify_literal_edits(delta, [(s.source, s.target, s.literal()) for s in slots],
                         source_size=source_size, target_size=target_size)
    return keys
