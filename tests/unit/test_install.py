"""Install recovery and refusal to turn uncertain results into ownership."""

import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from test_registry import FLATPAK, SNAP

from linst.applications.registry import Conflict, open_registry


class InstallJournalTests(unittest.TestCase):
    def setUp(self):
        env = tempfile.TemporaryDirectory()
        self.addCleanup(env.cleanup)
        self.path = Path(env.name) / "local" / "linst.db"
        with open_registry(self.path, create=True):
            pass

    def test_interruption_does_not_adopt(self):
        with open_registry(self.path) as db:
            db.reserve_install(**FLATPAK)
            self.assertEqual(db.installations(), [])
        with open_registry(self.path) as db:
            (intent,) = db.pending_installs()
            self.assertEqual(intent["target"], FLATPAK["target"])
            self.assertEqual(db.installations(), [])
            with self.assertRaises(Conflict):
                db.reserve_install(**FLATPAK)
            with self.assertRaises(Conflict):
                db.reserve_install(**(SNAP | {"launcher": FLATPAK["launcher"]}))

    def test_verified_completion_exactly_once(self):
        with open_registry(self.path) as db:
            token = db.reserve_install(**FLATPAK)
            result = db.complete_install(token)
            self.assertEqual(result.target, FLATPAK["target"])
            self.assertTrue(result.desktop_pending)
            self.assertEqual(db.pending_installs(), [])
            with self.assertRaises(Conflict):
                db.complete_install(token)
            with self.assertRaises(Conflict):
                db.reserve_install(**FLATPAK)

    def test_completion_collision_retains_intent(self):
        with open_registry(self.path) as db:
            token = db.reserve_install(**FLATPAK)
            other = db.record_install(**SNAP)
            other = db.rename(other, FLATPAK["launcher"])
            with self.assertRaises(sqlite3.IntegrityError):
                db.complete_install(token)
            self.assertEqual(db.installations(), [other])
            self.assertEqual(db.pending_installs()[0]["token"], token)

    def test_upgrade_explicit_and_preserves_pending(self):
        with open_registry(self.path) as db:
            current = db.request_removal(db.record_install(**SNAP))
        with closing(sqlite3.connect(self.path, autocommit=True)) as conn:
            conn.execute("ALTER TABLE installations DROP COLUMN await_restore")
            conn.execute("DROP TABLE install_intents")
            conn.execute("PRAGMA user_version=1")
        with self.assertRaises(sqlite3.DatabaseError), open_registry(self.path):
            self.fail("Implicit migration")
        with open_registry(self.path, upgrade=True) as db:
            self.assertEqual(db.installations(), [current])
            self.assertEqual(db.pending_installs(), [])
        with open_registry(self.path) as db:
            self.assertEqual(db.installations(), [current])

    def test_v2_upgrade_preserves_intent_and_record(self):
        with open_registry(self.path) as db:
            row = db.record_install(**SNAP)
            token = db.reserve_install(**FLATPAK)
        with closing(sqlite3.connect(self.path, autocommit=True)) as conn:
            conn.execute("ALTER TABLE installations DROP COLUMN await_restore")
            conn.execute("PRAGMA user_version=2")
        with self.assertRaises(sqlite3.DatabaseError), open_registry(self.path):
            self.fail("Implicit migration")
        with open_registry(self.path, upgrade=True) as db:
            self.assertEqual(db.get(row.install_id), row)
            self.assertEqual(db.pending_installs()[0]["token"], token)
            self.assertEqual(db.complete_install(token).target, FLATPAK["target"])
