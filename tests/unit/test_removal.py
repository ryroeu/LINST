import tempfile
import unittest
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path

from test_registry import FLATPAK, SNAP

from linst.applications.registry import Conflict, open_registry
from linst.applications.removal import (
    Inventory,
    check_purge,
    cleanup_targets,
    confirm,
    plan,
)


class RemovalTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.db = stack.enter_context(
            open_registry(root / "db" / "linst.db", create=True)
        )
        self.snap = self.db.request_removal(self.db.record_install(**SNAP))
        self.flat = self.db.request_removal(self.db.record_install(**FLATPAK))
        self.snaps = Inventory(
            "snap", "system", self.snap.target, self.snap.store_id, snapshot_ids=(3, 17)
        )
        self.copies = Inventory(
            "flatpak", "user", self.flat.target, None, other_copies=("system",)
        )

    def test_shared_data_and_scope_change(self):
        shown = plan(self.flat, self.copies)
        self.assertFalse(shown.delete_data)
        self.assertIn("Keep shared", shown.summary())
        alone = replace(self.copies, other_copies=())
        self.assertTrue(plan(self.flat, alone).delete_data)
        with self.assertRaises(Conflict):
            confirm(self.db, shown, alone, approved=True)
        self.assertEqual(self.db.get(self.flat.install_id), self.flat)

    def test_store_id_and_scope(self):
        for changed in (
            {"store_id": "replacement"},
            {"complete": False},
            {"scope": "user"},
            {"target": "other"},
            {"present": False},
            {"snapshot_ids": (4, 4)},
        ):
            with self.assertRaises(Conflict):
                plan(self.snap, replace(self.snaps, **changed))
        self.assertEqual(self.db.get(self.snap.install_id), self.snap)

    def test_restore_cancels_stale_prompt(self):
        shown = plan(self.snap, self.snaps)
        restored = self.db.cancel_removal(self.snap)
        with self.assertRaises(Conflict):
            confirm(self.db, shown, self.snaps, approved=True)
        self.assertEqual(self.db.get(restored.install_id), restored)

    def test_confirm_scope_then_check_again(self):
        shown = plan(self.snap, self.snaps)
        self.assertIn("every account", shown.summary())
        self.assertIn("3, 17", shown.summary())
        self.assertIn("documents", shown.summary())
        with self.assertRaises(ValueError):
            confirm(self.db, shown, self.snaps, approved="yes")
        current = confirm(self.db, shown, self.snaps, approved=True)
        check_purge(current, shown, self.snaps)
        for change in (
            {"snapshot_ids": (3, 17, 19)},
            {"store_id": "other"},
            {"present": False},
        ):
            with self.assertRaises(Conflict):
                check_purge(current, shown, replace(self.snaps, **change))
        cleanup = self.db.backend_removed(current)
        remaining = replace(self.snaps, present=False, snapshot_ids=(17,))
        self.assertEqual(cleanup_targets(cleanup, remaining), ((17, "diamond"),))
        with self.assertRaises(Conflict):
            cleanup_targets(cleanup, replace(remaining, snapshot_ids=(17, 19)))
        with self.assertRaises(Conflict):
            cleanup_targets(cleanup, replace(remaining, present=True))

    def test_decline_keeps_ownership(self):
        shown = plan(self.flat, self.copies)
        kept = confirm(self.db, shown, self.copies, approved=False)
        self.assertEqual(kept.phase, "managed")
        self.assertEqual(kept.install_id, self.flat.install_id)

    def test_native_uninstall_blocks_changed_inventory_and_stale_consent(self):
        from linst.backends.flatpak import uninstall_confirmed

        shown = plan(self.flat, self.copies)
        confirm(self.db, shown, self.copies, approved=True)
        actions = []

        def execute(evidence):
            return uninstall_confirmed(
                self.db,
                shown,
                read=lambda _: evidence,
                run=lambda *args: actions.append(args),
            )

        with self.assertRaises(Conflict):
            execute(replace(self.copies, other_copies=()))
        self.assertFalse(actions)
        self.db.confirm_unmanage(self.db.get(self.flat.install_id))
        with self.assertRaises(Conflict):
            execute(self.copies)
        self.assertFalse(actions)

    def test_uncertain_exit_cannot_complete_cleanup_or_replay(self):
        from linst.backends.flatpak import uninstall_confirmed

        shown = plan(self.flat, self.copies)
        confirm(self.db, shown, self.copies, approved=True)
        actions = []

        def execute():
            return uninstall_confirmed(
                self.db,
                shown,
                read=lambda _: self.copies,
                run=lambda *args: actions.append(args),
            )

        with self.assertRaises(Conflict):
            execute()
        kept = self.db.get(self.flat.install_id)
        self.assertEqual(kept.phase, "purging")
        self.assertTrue(kept.last_error)
        with self.assertRaises(Conflict):
            execute()
        self.assertEqual(
            actions, [("uninstall", "--user", "--noninteractive", self.flat.target)]
        )
