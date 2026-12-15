"""Build the portable, dependency-free Fedora content-icon lab."""

import hashlib
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

if __name__ == "__main__":
    build = runpy.run_path(str(ROOT / "tests/unit/desktop_lab.py"))["build"]
    destination = ROOT / "dist/check-content.pyz"
    build(ROOT, destination)
    print(destination, hashlib.sha256(destination.read_bytes()).hexdigest())
