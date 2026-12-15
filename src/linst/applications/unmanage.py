"""Explicitly end management. Only LINST launcher files and registry state are eligible."""

import argparse
import os
import sqlite3
import sys
from pathlib import Path

from .launcher import live_matches, original_path, read_id, trash_matches, valid_name
from .registry import Conflict, open_registry, registry_path


def locate(db, app):
    matches = [row for row in db.installations() if app in (row.app_id, row.install_id)]
    if len(matches) != 1:
        raise Conflict("Expected one managed app. Use its unique installation ID.")
    return matches[0]


def cleanup_launcher(folder, trash, row):
    """The prototype publishes only a marker. Refuse ambiguous copies."""
    if row.phase not in {"unmanaging", "cleanup"} or not valid_name(row.launcher):
        raise Conflict("Expected a confirmed cleanup operation")
    key = row.install_id
    expected = folder / row.launcher
    live = live_matches(folder, key) if os.path.lexists(folder) else []
    pairs = trash_matches(trash, expected, key)
    if live and live != [expected] or len(pairs) + len(live) > 1:
        raise Conflict("Multiple or moved launchers. Review before retrying.")
    if live:
        if read_id(expected) != key:
            raise Conflict("Launcher changed")
        expected.unlink()
    if pairs:
        target = pairs[0]
        info = trash / "info" / (target.name + ".trashinfo")
        if original_path(info) != os.fsencode(expected) or read_id(target) != key:
            raise Conflict("Trash entry changed")
        target.unlink()
        if original_path(info) != os.fsencode(expected):
            raise Conflict("Trash metadata changed")
        info.unlink()


def unmanage(db, row, folder, trash, *, approved):
    if approved is not True:
        return False
    if db.get(row.install_id) != row:
        raise Conflict("Record changed. Review before retrying.")
    if row.phase != "unmanaging":
        row = db.confirm_unmanage(row)
    try:
        cleanup_launcher(folder, trash, row)
    except (OSError, ValueError, Conflict) as exc:
        db.record_failure(row, str(exc))
        raise
    db.finish_cleanup(row)
    return True


def main():
    parser = argparse.ArgumentParser(prog="linst-unmanage", description=__doc__)
    parser.add_argument("app", help="App ID or installation UUID")
    args = parser.parse_args()
    try:
        if os.getuid() == 0 or not sys.stdin.isatty():
            raise PermissionError("Use a regular user's interactive terminal")
        with open_registry() as db:
            row = locate(db, args.app)
            print(f"Stop managing {row.app_id!r} ({row.target!r})?")
            print("Remove its LINST launcher and record. Cancel pending LINST work.")
            print("Leave the app, remaining data and snapshots untouched.")
            answer = input("Type unmanage to confirm, or press Enter to cancel. ")
            result = unmanage(
                db,
                row,
                Path.home() / "Applications",
                registry_path().parent.parent / "Trash",
                approved=answer == "unmanage",
            )
            print("Management ended." if result else "Cancelled.")
    except (Conflict, ValueError, sqlite3.Error, OSError, EOFError) as exc:
        sys.exit(f"LINST stopped. {exc}")


if __name__ == "__main__":
    main()
