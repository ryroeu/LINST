"""Render shared launcher registrations from registry rows without mutating defaults."""

import re
from collections import Counter
from xml.etree import ElementTree as ET

from .launcher import encode, valid_name

SHARED = "application/x-linst-app"


def registrations(records, *, exact=False, executable, content=False):
    """Use only a setup-owned executable, never metadata from an app or launcher."""
    if not re.fullmatch(r"/[A-Za-z0-9._/-]+", executable) or ".." in executable.split(
        "/"
    ):
        raise ValueError("Expected a simple absolute handler path")
    if exact and content:
        raise ValueError("Choose one launcher rule strategy")
    records = sorted(records, key=lambda item: item.install_id)
    names = Counter(item.launcher.casefold() for item in records)
    root = ET.Element(
        "mime-info", xmlns="http://www.freedesktop.org/standards/shared-mime-info"
    )
    expected = {}
    types = {SHARED}
    if content and records:
        # Match the canonical marker prefix for unregistered IDs. This is display
        # metadata only. Every activation still requires the managed file and row.
        sample = encode(records[0].install_id)
        prefix = sample.split(records[0].install_id.encode(), 1)[0].decode()
        fallback = ET.SubElement(root, "mime-type", type=SHARED)
        # Both registered and unknown canonical markers need high-priority
        # matches even when GIO has more glob candidates than it can retain.
        magic = ET.SubElement(fallback, "magic", priority="80")
        ET.SubElement(magic, "match", type="string", value=prefix, offset="0")
    for record in records:
        name = record.launcher
        # Glob characters, cache delimiters and case collisions use the shared rule.
        if not content and (
            not exact
            or not valid_name(name)
            or names[name.casefold()] != 1
            or any(c in name for c in "*?[]\\:")
            or not re.fullmatch("[a-f0-9-]{36}", record.install_id)
        ):
            expected[record.install_id] = SHARED
            continue
        kind = f"application/x-linst-app-{record.install_id}"
        types.add(kind)
        expected[record.install_id] = kind
        entry = ET.SubElement(root, "mime-type", type=kind)
        ET.SubElement(entry, "comment").text = "LINST launcher"
        if content:
            raw = encode(record.install_id)
            ET.SubElement(entry, "glob", pattern="*.linstapp", weight="50")
            magic = ET.SubElement(entry, "magic", priority="90")
            ET.SubElement(
                magic,
                "match",
                type="string",
                value=raw.rstrip(b"\n").decode(),
                offset="0",
            )
        else:
            ET.SubElement(
                entry,
                "glob",
                {"pattern": name, "weight": "80", "case-sensitive": "true"},
            )
            ET.SubElement(entry, "sub-class-of", type=SHARED)
        ET.SubElement(entry, "icon", name="linst-" + record.install_id)
    xml = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    desktop = (
        "[Desktop Entry]\nType=Application\nName=LINST launcher\nNoDisplay=true\n"
        f"Exec={executable} %f\nTerminal=false\nMimeType="
        + ";".join(sorted(types))
        + ";\n"
    )
    return xml, desktop, expected
