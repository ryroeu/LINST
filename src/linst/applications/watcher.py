"""Observe managed launcher moves. No backend calls, confirmations or deletions."""

import os
import sqlite3

from .launcher import (
    directory,
    live_matches,
    open_regular,
    read_id,
    trash_matches,
    valid_name,
)


class Observer:
    """Hold the original open across events to distinguish moves from copies."""

    def __init__(self, db, folder, trash):
        self.db = db
        self.folder = folder
        self.trash = trash
        self.held = {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        for file in self.held.values():
            file.close()
        self.held.clear()

    def matches_original(self, key, path):
        return os.path.samestat(os.fstat(self.held[key].fileno()), path.lstat())

    def reconcile(self, key, *, observed=None):
        current = self.db.get(key)
        if current.phase not in {"managed", "requested"}:
            return "busy"
        expected = self.folder / current.launcher
        if not valid_name(current.launcher):
            return "review"
        # Only reuse a batch observation for stable, managed files. Confirm
        # mutations and ambiguous moves against a fresh directory listing.
        if (
            observed is not None
            and current.phase == "managed"
            and not current.await_restore
            and observed.get(key) == [expected]
        ):
            live = [expected]
        else:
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
                try:
                    if read_id(path) != key or not os.path.samestat(
                        os.fstat(file.fileno()), path.lstat()
                    ):
                        file.close()
                        return "review"
                    self.held[key] = file
                except BaseException:
                    file.close()
                    raise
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
            # Emptying Trash cannot cancel an existing request. Conflicting
            # evidence does, however, block confirmation until reviewed.
            pairs = trash_matches(self.trash, expected, key)
            if len(pairs) > 1 or (
                pairs and key in self.held and not self.matches_original(key, pairs[0])
            ):
                return "review"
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
        self.monitors = {}
        self.pending = []

    def scan(self):
        from .registry import Conflict

        records = self.observer.db.installations()
        active = {row.install_id for row in records}
        for key in self.observer.held.keys() - active:
            self.observer.held.pop(key).close()
        observed = {}
        try:
            directory(self.observer.folder)
            for path in self.observer.folder.iterdir():
                key = read_id(path)
                if key in active:
                    observed.setdefault(key, []).append(path)
        except (OSError, ValueError):
            for record in records:
                self.report(record.install_id, "review")
            return
        for record in records:
            try:
                result = self.observer.reconcile(record.install_id, observed=observed)
            except (Conflict, ValueError, OSError, sqlite3.IntegrityError):
                result = "review"
            self.report(record.install_id, result)

    def changed(self, *_):
        from gi.repository import GLib

        for source in self.pending:
            source.destroy()
        self.pending.clear()
        for delay in (100, 1000):
            timer = GLib.timeout_source_new(delay)
            timer.set_callback(lambda *_: self.rescan())
            timer.attach(GLib.MainContext.default())
            self.pending.append(timer)

    def rescan(self):
        from gi.repository import Gio

        # On first use the Trash subdirectories may not exist yet. Follow
        # their nearest available parent until they can be watched directly.
        trash = self.observer.trash
        targets = {self.observer.folder}
        if trash.is_dir() and not trash.is_symlink():
            targets.add(trash)
            targets.update(trash / part for part in ("files", "info"))
        else:
            targets.add(trash.parent)
        wanted = {}
        for folder in targets:
            try:
                directory(folder)
                wanted[folder] = folder.lstat()
            except (FileNotFoundError, PermissionError):
                continue
        for path, (monitor, stat) in list(self.monitors.items()):
            if path not in wanted or not os.path.samestat(stat, wanted[path]):
                self.monitors.pop(path)
                monitor.cancel()
        for folder in wanted.keys() - self.monitors.keys():
            monitor = Gio.File.new_for_path(str(folder)).monitor_directory(
                Gio.FileMonitorFlags.WATCH_MOVES, None
            )
            monitor.connect("changed", self.changed)
            self.monitors[folder] = (monitor, wanted[folder])
        self.scan()

    def __enter__(self):
        try:
            self.rescan()
        except BaseException:
            self.close()
            raise
        return self

    def close(self):
        for timer in self.pending:
            timer.destroy()
        for monitor, _ in self.monitors.values():
            monitor.cancel()
        self.pending.clear()
        self.monitors.clear()

    def __exit__(self, *exc):
        self.close()
