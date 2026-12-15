"""Registry checks use temporary databases and synthetic backend identities only."""

import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from linst.applications.registry import Conflict, open_registry, registry_path

FLATPAK = {
    "app_id": "org.example.Circle",
    "display_name": "Circle",
    "version": "1",
    "backend": "flatpak",
    "scope": "user",
    "target": "app/org.example.Circle/aarch64/stable",
    "launcher": "Circle.linstapp",
    "icon_key": "circle",
    "mime_type": "application/x-linst-circle",
}
SNAP = {
    "app_id": "org.example.Diamond",
    "display_name": "Diamond",
    "version": "2",
    "backend": "snap",
    "scope": "system",
    "target": "diamond",
    "store_id": "test-store-id",
    "launcher": "Diamond.linstapp",
    "icon_key": "diamond",
    "mime_type": "application/x-linst-diamond",
}


class RegistryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "private" / "linst.db"
        with open_registry(self.path, create=True) as db:
            self.circle = db.record_install(**FLATPAK)
            self.diamond = db.record_install(**SNAP)

    def test_paths_and_access(self):
        with patch.dict(os.environ, HOME=str(self.root), XDG_DATA_HOME="relative"):
            self.assertEqual(registry_path(), self.root / ".local/share/linst/linst.db")
            os.environ["XDG_DATA_HOME"] = str(self.root / "custom")
            self.assertEqual(registry_path(), self.root / "custom/linst/linst.db")
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.path.parent.stat().st_mode & 0o777, 0o700)
        missing = self.path.with_name("missing.db")
        with self.assertRaises(FileNotFoundError), open_registry(missing):
            self.fail("Unexpected creation")
        self.assertFalse(missing.exists())
        missing.symlink_to(self.path)
        with self.assertRaises(PermissionError), open_registry(missing, create=True):
            self.fail("Followed a symlink")

    def test_unknown_database_is_preserved(self):
        other = self.path.with_name("other.db")
        other.write_bytes(b"unrecognized")
        other.chmod(0o600)
        with (
            self.assertRaises(sqlite3.DatabaseError),
            open_registry(other, create=True),
        ):
            self.fail("Accepted a corrupt file")
        self.assertEqual(other.read_bytes(), b"unrecognized")
        with closing(sqlite3.connect(self.path)) as conn:
            conn.execute("PRAGMA user_version=999")
        with (
            self.assertRaises(sqlite3.DatabaseError),
            open_registry(self.path, create=True),
        ):
            self.fail("Accepted a future schema")
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], 999)

    def test_reopening_setup_preserves_both_scopes(self):
        with open_registry(self.path, create=True) as db:
            self.assertEqual(db.installations(), [self.circle, self.diamond])
            self.assertTrue(self.circle.desktop_pending)
            self.assertEqual(self.diamond.store_id, SNAP["store_id"])

    def test_reject_duplicate_and_incomplete_installations(self):
        with open_registry(self.path) as db:
            for changed in (
                {"launcher": "Copy.linstapp"},
                {"target": "app/org.example.Circle/aarch64/beta"},
                {"backend": "snap", "scope": "system", "launcher": "Third.linstapp"},
                {"scope": "system", "launcher": "Fourth.linstapp"},
                {"launcher": "../outside", "target": "other"},
            ):
                with (
                    self.subTest(changed=changed),
                    self.assertRaises(sqlite3.IntegrityError),
                ):
                    db.record_install(**(FLATPAK | changed))
            self.assertEqual(db.installations(), [self.circle, self.diamond])

    def test_rename_collision_rolls_back(self):
        with open_registry(self.path) as db:
            original = db.desktop_verified(self.circle)
            with self.assertRaises(sqlite3.IntegrityError):
                db.rename(original, self.diamond.launcher)
            self.assertEqual(db.get(original.install_id), original)

    def test_pending_rename_survives_abrupt_exit(self):
        with open_registry(self.path) as db:
            original = db.desktop_verified(self.circle)
        # Exit before any desktop update or normal connection shutdown.
        code = """
import os, sys
from pathlib import Path
from linst.applications.registry import open_registry
with open_registry(Path(sys.argv[1])) as db:
    db.rename(db.get(sys.argv[2]), "Orbit.linstapp")
    os._exit(73)
"""
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
        worker = subprocess.run(
            [sys.executable, "-c", code, str(self.path), original.install_id],
            env=env,
            check=False,
            timeout=20,
        )
        self.assertEqual(worker.returncode, 73)
        with open_registry(self.path) as db:
            orbit = db.get(original.install_id)
            self.assertEqual(orbit.launcher, "Orbit.linstapp")
            self.assertTrue(orbit.desktop_pending)
            self.assertEqual(orbit.icon_key, original.icon_key)
            self.assertEqual(orbit.target, original.target)
            failed = db.record_failure(orbit, "MIME refresh interrupted")
        with open_registry(self.path) as db:
            self.assertEqual(db.get(orbit.install_id), failed)
            verified = db.desktop_verified(failed)
            self.assertFalse(verified.desktop_pending)
            self.assertIsNone(verified.last_error)
            self.assertEqual(db.get(self.diamond.install_id), self.diamond)

    def test_stale_watcher_result_cannot_overwrite_another_rename(self):
        with open_registry(self.path) as first, open_registry(self.path) as second:
            snapshot = second.get(self.circle.install_id)
            changed = first.rename(self.circle, "L'été [2].linstapp")
            with self.assertRaises(Conflict):
                second.desktop_verified(snapshot)
            with self.assertRaises(Conflict):
                second.request_removal(snapshot)
            self.assertEqual(second.get(snapshot.install_id), changed)

    def test_update_keeps_identity(self):
        with open_registry(self.path) as db:
            updated = db.record_version(self.diamond, "3")
            self.assertEqual(updated.install_id, self.diamond.install_id)
            self.assertEqual(updated.store_id, self.diamond.store_id)
            self.assertEqual(updated.version, "3")

    def test_request_survives_restart_and_restore_invalidates_confirmation(self):
        with open_registry(self.path) as db:
            pending = db.request_removal(self.circle)
            with self.assertRaises(Conflict):
                db.finish_cleanup(pending)
        with open_registry(self.path) as db:
            self.assertEqual(db.get(pending.install_id), pending)
            restored = db.cancel_removal(pending)
            with self.assertRaises(Conflict):
                db.confirm_removal(pending, snapshot_ids=[])
            self.assertEqual(restored.phase, "managed")
            self.assertEqual(restored.install_id, self.circle.install_id)

    def test_flatpak_purge_excludes_snapshots(self):
        with open_registry(self.path) as db:
            request = db.request_removal(self.circle)
            with self.assertRaises(sqlite3.IntegrityError):
                db.confirm_removal(request, snapshot_ids=[42])
            self.assertEqual(db.get(request.install_id), request)
            approved = db.confirm_removal(request, snapshot_ids=[])
            db.finish_cleanup(db.backend_removed(approved))
            self.assertEqual(db.installations(), [self.diamond])

    def test_unmanage_interruption_keeps_record(self):
        with open_registry(self.path) as db:
            requested = db.request_removal(self.circle)
            ending = db.confirm_unmanage(requested)
            failed = db.record_failure(ending, "Could not remove shortcut")
        with open_registry(self.path) as db:
            self.assertEqual(db.get(ending.install_id), failed)
            self.assertEqual(failed.phase, "unmanaging")
            with self.assertRaises(Conflict):
                db.confirm_removal(requested, snapshot_ids=[])
            db.finish_cleanup(failed)
            self.assertEqual(db.installations(), [self.diamond])

    def test_purge_and_interrupted_cleanup(self):
        with open_registry(self.path) as db:
            request = db.request_removal(self.diamond)
            for ids in ((-1,), (2, 2), (True,)):
                with self.assertRaises(ValueError):
                    db.confirm_removal(request, snapshot_ids=ids)
            approved = db.confirm_removal(request, snapshot_ids=[2, 9])
            with self.assertRaises(Conflict):
                db.finish_cleanup(approved)
            cleanup = db.backend_removed(approved)
            failed = db.record_failure(cleanup, "Snapshot removal interrupted")
        with open_registry(self.path) as db:
            recovered = db.get(failed.install_id)
            self.assertEqual(recovered.phase, "cleanup")
            self.assertEqual(recovered.snapshot_ids, (2, 9))
            self.assertEqual(recovered.last_error, failed.last_error)
            with self.assertRaises(Conflict):
                db.finish_cleanup(cleanup)
            db.finish_cleanup(recovered)
            self.assertEqual(db.installations(), [self.circle])
            fresh = db.record_install(**SNAP)
            self.assertNotEqual(fresh.install_id, self.diamond.install_id)
            with self.assertRaises(Conflict):
                db.finish_cleanup(recovered)
            self.assertEqual(db.get(fresh.install_id), fresh)

    def test_unmanage_cancels_pending_purge(self):
        with open_registry(self.path) as db:
            requested = db.request_removal(self.diamond)
            approved = db.confirm_removal(requested, snapshot_ids=[4])
            unmanaged = db.confirm_unmanage(approved)
            self.assertEqual(unmanaged.snapshot_ids, ())
            with self.assertRaises(Conflict):
                db.backend_removed(approved)
            db.finish_cleanup(unmanaged)
            self.assertEqual(db.installations(), [self.circle])

    def test_mismatch_and_missing_install_do_not_end_ownership(self):
        with open_registry(self.path) as db:
            failed = db.record_failure(self.circle, "Backend mismatch")
            with self.assertRaises(Conflict):
                db.finish_cleanup(failed)
            with self.assertRaises(Conflict):
                db.get("unknown")
            self.assertEqual(db.get(failed.install_id), failed)
