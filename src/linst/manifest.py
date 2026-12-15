"""Draft v0 signed metadata, structural schema and cross-field invariants."""

import json
import re
import unicodedata

from .arch import FLATPAK

MAGIC = b"LINST0\r\n"
MIME_XML = """<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="application/x-linst">
    <comment>LINST installer</comment>
    <glob pattern="*.linst"/>
    <magic priority="80">
      <match type="string" value="LINST0\\x0d\\x0a" offset="0"/>
    </magic>
  </mime-type>
  <mime-type type="application/x-linst-app">
    <comment>LINST application launcher</comment>
    <glob pattern="*.linstapp"/>
  </mime-type>
</mime-info>
"""
MAX_MANIFEST = 65536
TEXT = {
    "type": "string",
    "minLength": 1,
    "maxLength": 160,
    "pattern": r"^[^\x00-\x1f\x7f]+$",
}
APP_ID = r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*){2,}"
ARCH = {"enum": list(FLATPAK)}
PATH = r"^payloads/(arm64|amd64)/app\."


def obj(**fields):
    return {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }


def pattern(value):
    return {"type": "string", "pattern": value}


FLATPAK_ENTRY = obj(
    backend={"const": "flatpak"},
    arch=ARCH,
    file=pattern(PATH + "flatpak$"),
    ref=pattern(rf"^app/{APP_ID}/(aarch64|x86_64)/[A-Za-z0-9_][A-Za-z0-9_.-]{{0,63}}$"),
)
SNAP_ENTRY = obj(
    backend={"const": "snap"},
    arch=ARCH,
    file=pattern(PATH + "snap$"),
    assertion=pattern(PATH + "assert$"),
    name=pattern(r"^[a-z0-9]+(-[a-z0-9]+)*$"),
    storeId=pattern("^[A-Za-z0-9]{32}$"),
)
SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "LINST draft v0 manifest",
    **obj(
        formatVersion={"type": "integer", "const": 0},
        id=pattern(rf"^{APP_ID}$"),
        name=TEXT,
        version=TEXT,
        publisher=TEXT,
        icon={"const": "icon.png"},
        payloads={
            "type": "array",
            "minItems": 1,
            "maxItems": 4,
            "items": {"oneOf": [FLATPAK_ENTRY, SNAP_ENTRY]},
        },
        sha256={
            "type": "object",
            "minProperties": 2,
            "maxProperties": 7,
            "propertyNames": pattern(
                r"^(icon\.png|payloads/(arm64|amd64)/app\.(flatpak|snap|assert))$"
            ),
            "additionalProperties": pattern("^[0-9a-f]{64}$"),
        },
    ),
}


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate JSON field")
    return result


def _invalid_number(_):
    raise ValueError("Expected integer JSON numbers")


def parse(raw: bytes):
    if len(raw) > MAX_MANIFEST or raw.startswith(b"\xef\xbb\xbf"):
        raise ValueError("Oversized or BOM-prefixed JSON")
    try:
        return json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique,
            parse_float=_invalid_number,
            parse_constant=_invalid_number,
        )
    except RecursionError as exc:
        raise ValueError("JSON too deeply nested") from exc


def dump(data):
    return json.dumps(
        data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def validate(manifest):
    from jsonschema import Draft202012Validator

    error = next(Draft202012Validator(SCHEMA).iter_errors(manifest), None)
    if error:
        raise ValueError(f"Invalid manifest at {error.json_path} ({error.validator})")
    if (
        len(dump(manifest)) > MAX_MANIFEST
        or len(manifest["id"]) > 255
        or not manifest["id"].isascii()
    ):
        raise ValueError("Invalid manifest size or ID")
    for value in (
        manifest["name"],
        manifest["version"],
        manifest["publisher"],
        manifest["id"],
    ):
        if value.strip() != value or any(
            unicodedata.category(c).startswith("C") for c in value
        ):
            raise ValueError("Invalid display metadata")
    files = {manifest["icon"]}
    snap_identity = None
    for target in manifest["payloads"]:
        arch, backend = target["arch"], target["backend"]
        path = f"payloads/{arch}/app.{backend}"
        if path != target["file"] or path in files:
            raise ValueError("Duplicate target or inconsistent member name")
        files.add(path)
        if backend == "flatpak":
            if (
                not target["ref"].startswith(f"app/{manifest['id']}/{FLATPAK[arch]}/")
                or not target["ref"].isprintable()
            ):
                raise ValueError("Flatpak identity or architecture mismatch")
        else:
            assertion = f"payloads/{arch}/app.assert"
            name = target["name"]
            if (
                target["assertion"] != assertion
                or not 1 <= len(name) <= 40
                or not re.search("[a-z]", name)
                or not name.isprintable()
                or len(target["storeId"]) != 32
            ):
                raise ValueError("Invalid Snap identity or assertion")
            identity = (name, target["storeId"])
            if snap_identity and snap_identity != identity:
                raise ValueError("Inconsistent Snap identity")
            snap_identity = identity
            files.add(assertion)
    if files != set(manifest["sha256"]) or any(
        len(v) != 64 for v in manifest["sha256"].values()
    ):
        raise ValueError("Every content member needs exactly one SHA-256")
    return manifest
