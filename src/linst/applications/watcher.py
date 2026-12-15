"""Observe managed launcher moves. No backend calls, confirmations or deletions."""

import os
from contextlib import ExitStack

from .launcher import live_matches, open_regular, read_id, trash_matches, valid_name


class Observer:
    """Hold the original open across events to distinguish moves from copies."""

    def __init__(self, db, folder, trash):
        self.db = db
        self.folder = folder
        self.trash = trash
        self.held = {}
        self.stack = ExitStack()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stack.close()
        self.held.clear()

    def matches_original(self, key, path):
        return os.path.samestat(os.fstat(self.held[key].fileno()), path.lstat())

    def reconcile(self, key):
        current = self.db.get(key)
        if current.phase not in {"managed", "requested"}:
            return "busy"
        expected = self.folder / current.launcher
        if not valid_name(current.launcher):
            return "review"
        live = live_matches(self.folder, key)
        if len(live) > 1:
            return "review"
        if live:
            path = live[0]
            if key in self.held and not self.matches_original(key, path):
                return "review"
            if current.await_restore and path != expected:
                return "review"
            if path != expected:
                if (
                    key not in self.held
                    or os.path.lexists(expected)
                    or not valid_name(path.name)
                    or current.phase != "managed"
                    or any(row.launcher == path.name for row in self.db.installations())
                ):
                    return "review"
                self.db.rename(current, path.name)
                return "renamed"
            if key not in self.held:
                file = open_regular(path)
                self.held[key] = self.stack.enter_context(file)
                if read_id(path) != key or not self.matches_original(key, path):
                    return "review"
            if current.await_restore:
                self.db.restored_after_cancel(current)
                return "restored"
            if current.phase == "requested":
                self.db.cancel_removal(current)
                return "restored"
            return "present"
        if os.path.lexists(expected):
            return "review"
        if current.phase == "requested":
            return "pending"
        if current.await_restore:
            return "awaiting-restore"
        trashed = trash_matches(self.trash, expected, key)
        if len(trashed) != 1 or (
            key in self.held and not self.matches_original(key, trashed[0])
        ):
            return "review"
        # A restore or a copied marker can race the initial scan.
        if os.path.lexists(expected) or live_matches(self.folder, key):
            return "review"
        self.db.request_removal(current)
        return "requested"


class DirectoryWatch:
    """Coalesce related GIO events and recheck evidence when Trash writes finish."""

    def __init__(self, observer, report):
        self.observer = observer
        self.report = report
        self.monitors = []
        self.pending = []

    def scan(self):
        from .registry import Conflict

        for record in self.observer.db.installations():
            try:
                result = self.observer.reconcile(record.install_id)
            except (Conflict, ValueError, OSError):
                result = "review"
            self.report(record.install_id, result)

    def changed(self, *_):
        from gi.repository import GLib

        for source in self.pending:
            source.destroy()
        self.pending.clear()
        for delay in (100, 1000):
            timer = GLib.timeout_source_new(delay)
            timer.set_callback(lambda *_: self.scan())
            timer.attach(GLib.MainContext.default())
            self.pending.append(timer)

    def __enter__(self):
        from gi.repository import Gio

        try:
            for folder in (
                self.observer.folder,
                self.observer.trash / "info",
                self.observer.trash / "files",
            ):
                if not folder.is_dir():
                    continue
                monitor = Gio.File.new_for_path(str(folder)).monitor_directory(
                    Gio.FileMonitorFlags.WATCH_MOVES, None
                )
                monitor.connect("changed", self.changed)
                self.monitors.append(monitor)
            self.scan()
        except BaseException:
            self.close()
            raise
        return self

    def close(self):
        for timer in self.pending:
            timer.destroy()
        for monitor in self.monitors:
            monitor.cancel()
        self.pending.clear()
        self.monitors.clear()

    def __exit__(self, *exc):
        self.close()
