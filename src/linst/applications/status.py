"""List local management records and interrupted work. No backend calls."""

import argparse
import json
import os
import sqlite3
import sys

from .registry import open_registry


def summary(db):
    records = []
    for row in db.installations():
        records.append(
            {
                "installId": row.install_id,
                "appId": row.app_id,
                "target": row.target,
                "scope": row.scope,
                "phase": row.phase,
                "launcher": row.launcher,
                "desktopPending": row.desktop_pending,
                "awaitRestore": row.await_restore,
                "lastError": row.last_error,
            }
        )
    pending = [
        {field: intent[field] for field in ("backend", "scope", "target", "launcher")}
        for intent in db.pending_installs()
    ]
    return {"installations": records, "unfinishedInstalls": pending}


def main():
    parser = argparse.ArgumentParser(prog="linst-status", description=__doc__)
    parser.add_argument(
        "--json", action="store_true", help="Print a machine-readable report"
    )
    args = parser.parse_args()
    if os.getuid() == 0:
        sys.exit("Run as the desktop user")
    try:
        with open_registry() as db:
            report = summary(db)
    except (OSError, ValueError, sqlite3.Error) as exc:
        sys.exit(f"Registry unavailable. {exc}")
    if args.json:
        print(json.dumps(report, indent=2))
        return
    print("Managed installations:", len(report["installations"]))
    for item in report["installations"]:
        print(
            item["installId"],
            ascii(item["appId"]),
            item["phase"],
            ascii(item["launcher"]),
        )
        if item["desktopPending"]:
            print("  Desktop registration needs verification.")
        if item["awaitRestore"]:
            print("  Restore the launcher to resume Trash detection.")
        if item["lastError"]:
            print("  Last error:", ascii(item["lastError"]))
    print("Unfinished attempts:", len(report["unfinishedInstalls"]))
    for item in report["unfinishedInstalls"]:
        print("  Review required. Ownership unconfirmed.", ascii(item["target"]))


if __name__ == "__main__":
    main()
