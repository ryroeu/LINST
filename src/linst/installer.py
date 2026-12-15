"""Headless preflight and explicitly requested user-Flatpak installation."""

import argparse
import json
import os
import platform
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

from . import container, signing
from .applications.launcher import valid_name
from .applications.registry import Conflict, open_registry
from .arch import select
from .backends import flatpak
from .packer.project import check_icon


def provision(db, manifest, item, path, backend=flatpak):
    """Call only for a verified private copy after explicit consent."""
    if item["backend"] != "flatpak":
        raise ValueError("Snap installation is not enabled")
    ref, commit = backend.bundle_identity(path)
    if ref != item["ref"] or not commit or not re.fullmatch("[0-9a-f]{64}", commit):
        raise ValueError("Bundle metadata does not match the signed release")
    name = manifest["name"] + ".linstapp"
    if not valid_name(name) or os.path.lexists(Path.home() / "Applications" / name):
        raise Conflict("Choose an unoccupied valid launcher name")
    if backend.any_copy(manifest["id"]):
        raise Conflict("Already installed. No ownership changes were made.")
    token = db.reserve_install(
        app_id=manifest["id"],
        display_name=manifest["name"],
        version=manifest["version"],
        backend="flatpak",
        scope="user",
        target=ref,
        launcher=name,
        icon_key=manifest["sha256"]["icon.png"],
        mime_type="application/x-linst-app",
    )
    # Any exception from this point preserves the intent for explicit review.
    backend.install(path, ref, commit)
    return db.complete_install(token)


def process(package, *, yes=False, dialog=False, preview=False):
    with container.staged(package, signing.public()) as (manifest, root):
        item = select(
            manifest, platform.freedesktop_os_release()["ID"], platform.machine()
        )
        check_icon(root / manifest["icon"])
        result = {
            "signature": signing.LABEL,
            "name": manifest["name"],
            "version": manifest["version"],
            "publisherClaim": manifest["publisher"],
            "selected": item,
            "installed": False,
            "backendSignature": "unchecked",
        }
        if preview:
            from .dialog import installation

            installation(manifest, item, root, preview=True).run()
            return result
        if item["backend"] != "flatpak":
            raise ValueError("Snap installation is not enabled")
        path = root / item["file"]
        if flatpak.bundle_identity(path)[0] != item["ref"]:
            raise ValueError("Unexpected Flatpak identity")
        if dialog:
            from .dialog import installation

            yes = installation(manifest, item, root).run() is True
        if yes:
            with open_registry() as db:
                row = provision(db, manifest, item, path)
            result.update(
                installed=True,
                installId=row.install_id,
                desktopPending=row.desktop_pending,
            )
        return result


def main():
    parser = argparse.ArgumentParser(prog="linst-install", description=__doc__)
    parser.add_argument("package", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--preview", action="store_true", help="Show a verified read-only GTK preview"
    )
    mode.add_argument(
        "--dialog", action="store_true", help="Ask for confirmation in GTK"
    )
    mode.add_argument(
        "--yes",
        action="store_true",
        help="Install for this user. Desktop publication remains pending.",
    )
    args = parser.parse_args()
    try:
        if os.getuid() == 0:
            raise PermissionError("Use an ordinary user account")
        print(
            json.dumps(
                process(
                    args.package, yes=args.yes, dialog=args.dialog, preview=args.preview
                ),
                indent=2,
            )
        )
    except (
        RuntimeError,
        OSError,
        ValueError,
        Conflict,
        sqlite3.Error,
        subprocess.SubprocessError,
    ) as exc:
        sys.exit(f"LINST stopped. {exc}")


if __name__ == "__main__":
    main()
