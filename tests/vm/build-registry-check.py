"""Bundle the current registry and its unit tests for guests without a repo checkout."""

from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
MAIN = """import platform
import sqlite3
import sys
import unittest

print("LINST M0 SQLite registry check v1")
print(platform.platform(), platform.machine())
if sys.platform == "linux":
    print(platform.freedesktop_os_release().get("PRETTY_NAME"))
print("Python", platform.python_version(), "SQLite", sqlite3.sqlite_version, flush=True)
if sys.version_info < (3, 13) or sqlite3.sqlite_version_info < (3, 37):
    sys.exit("This probe needs Python 3.13+ and SQLite 3.37+.")
unittest.main(module="test_registry", verbosity=2)
"""


def main():
    destination = ROOT / "dist/check-registry.pyz"
    destination.parent.mkdir(exist_ok=True)
    with ZipFile(destination, "w") as archive:
        for module in (
            "linst/__init__.py",
            "linst/applications/__init__.py",
            "linst/applications/registry.py",
        ):
            archive.write(ROOT / "src" / module, module)
        archive.write(ROOT / "tests/unit/test_registry.py", "test_registry.py")
        archive.writestr("__main__.py", MAIN)
    print(destination)


if __name__ == "__main__":
    main()
