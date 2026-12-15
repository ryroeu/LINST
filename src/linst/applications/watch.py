"""Reconcile LINST launcher state and report each change as JSON."""

import argparse
import json
import os
import signal
import sqlite3
import sys
from pathlib import Path

from .launcher import directory
from .registry import open_registry, registry_path
from .watcher import DirectoryWatch, Observer


def main():
    parser = argparse.ArgumentParser(prog="linst-watch", description=__doc__)
    parser.add_argument("--once", action="store_true", help="Reconcile once and exit")
    args = parser.parse_args()
    if os.getuid() == 0:
        sys.exit("Run the watcher as the desktop user")
    folder = Path.home() / "Applications"
    trash = registry_path().parent.parent / "Trash"
    try:
        directory(folder)
        with open_registry() as db, Observer(db, folder, trash) as observer:
            previous = {}

            def report(key, result):
                if previous.get(key) != result:
                    print(json.dumps({"installId": key, "status": result}), flush=True)
                    previous[key] = result

            watch = DirectoryWatch(observer, report)
            if args.once:
                watch.scan()
                return
            import gi
            from gi.repository import GLib

            try:
                gi.require_version("GLibUnix", "2.0")
                from gi.repository import GLibUnix

                add_signal = GLibUnix.signal_add
            except (ImportError, AttributeError, ValueError):
                add_signal = GLib.unix_signal_add
            loop = GLib.MainLoop()
            for signum in (signal.SIGINT, signal.SIGTERM):
                add_signal(GLib.PRIORITY_DEFAULT, signum, loop.quit)
            with watch:
                loop.run()
    except (OSError, ValueError, sqlite3.Error) as exc:
        sys.exit(f"Watch stopped. {exc}")


if __name__ == "__main__":
    main()
