"""Generate or check the public draft schema and MIME registration from source."""

import argparse
import json
from pathlib import Path

from linst.manifest import MIME_XML, SCHEMA

root = Path(__file__).resolve().parents[1] / "spec"
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--check", action="store_true")
args = parser.parse_args()
for name, text in {
    "manifest.schema.json": json.dumps(SCHEMA, indent=2) + "\n",
    "linst-mime.xml": MIME_XML,
}.items():
    path = root / name
    if args.check:
        if path.read_text() != text:
            raise SystemExit(f"Out of date: {path}")
    else:
        path.write_text(text)
