"""Resolve a managed launcher to the exact user Flatpak."""

import argparse
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

from ..backends.flatpak import command
from ..manifest import FLATPAK_ENTRY
from .launcher import resolve
from .registry import Conflict, open_registry


def launch_argv(db, folder, path):
    record = resolve(db, folder, path)
    ref = record.target
    pattern = FLATPAK_ENTRY["properties"]["ref"]["pattern"]
    if (
        record.backend != "flatpak"
        or record.scope != "user"
        or not re.fullmatch(pattern, ref)
        or ref.split("/")[1] != record.app_id
    ):
        raise Conflict("Unsupported or mismatched Flatpak record")
    if command("info", "--user", "--show-ref", ref) != ref:
        raise Conflict("User Flatpak identity mismatch")
    if resolve(db, folder, path) != record:
        raise Conflict("Launcher changed during activation")
    return ["/usr/bin/flatpak", "run", "--user", ref]


def main():
    parser = argparse.ArgumentParser(prog="linst-launch", description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Report the checked ref without starting it",
    )
    parser.add_argument("launcher", type=Path)
    args = parser.parse_args()
    try:
        if os.getuid() == 0:
            raise PermissionError("Use an ordinary user account")
        with open_registry() as db:
            argv = launch_argv(
                db, Path.home() / "Applications", args.launcher.absolute()
            )
        if args.check:
            print(argv[-1])
        else:
            os.execv(argv[0], argv)
    except (
        OSError,
        ValueError,
        Conflict,
        sqlite3.Error,
        subprocess.SubprocessError,
    ) as exc:
        sys.exit(f"LINST launch stopped. {exc}")


if __name__ == "__main__":
    main()
