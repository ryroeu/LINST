import os
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote
from uuid import uuid4

from test_registry import FLATPAK

from linst.applications.launcher import decode, encode, publish, resolve, trash_matches
from linst.applications.registry import Conflict, open_registry
from linst.applications.watcher import Observer


class LauncherTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.folder = root / "Applications"
        self.trash = root / "Trash"
        for path in (self.folder, self.trash / "info", self.trash / "files"):
            path.mkdir(mode=0o700, parents=True)
        self.db = stack.enter_context(
            open_registry(root / "db" / "linst.db", create=True)
        )
        self.row = self.db.record_install(
            **(FLATPAK | {"launcher": "Field Notes + 100%.linstapp"})
        )
        self.key = self.row.install_id
        self.path = publish(self.folder, self.row, association_ready=lambda row: True)
        self.observer = stack.enter_context(Observer(self.db, self.folder, self.trash))
        self.assertEqual(self.check(), "present")

    def check(self):
        return self.observer.reconcile(self.key)

    def transfer(self, name="current", *, move=True, key=None, original=None):
        target = self.trash / "files" / name
        if move:
            self.path.rename(target)
        else:
            target.write_bytes(encode(key or self.key))
        info = self.trash / "info" / (name + ".trashinfo")
        path = quote(str(original or self.path))
        info.write_text(
            f"[Trash Info]\nPath={path}\nDeletionDate=2026-12-15T10:00:00\n"
        )
        return target, info

    def test_strict_marker(self):
        self.assertEqual(decode(self.path.read_bytes()), self.key)
        for data in (
            b"{}",
            b"[]",
            b"x" * 1025,
            b"\xff",
            b"[" * 2000,
            encode(self.key).replace(b"1,", b"true,"),
            encode(self.key).replace(b"1,", b'1,"version":1,'),
            encode(self.key).replace(b"1,", b'1,"exec":"bad",'),
            encode(self.key).replace(b"1,", b"2,"),
        ):
            with self.subTest(data=data[:45]), self.assertRaises(ValueError):
                decode(data)

    def test_publication_requires_registration_and_exclusive_name(self):
        with self.assertRaises(FileExistsError):
            publish(self.folder, self.row, association_ready=lambda row: True)
        self.path.unlink()
        with self.assertRaises(ValueError):
            publish(self.folder, self.row, association_ready=lambda row: False)
        self.assertFalse(self.path.exists())
        self.assertEqual(self.db.get(self.key), self.row)

    def test_publication_sync_failure_leaves_name_available_for_retry(self):
        self.path.unlink()

        def fail_sync(fd):
            self.assertFalse(os.path.lexists(self.path))
            self.assertEqual(os.fstat(fd).st_size, len(encode(self.key)))
            raise OSError("Unable to sync launcher")

        with (
            patch("os.fsync", side_effect=fail_sync),
            self.assertRaisesRegex(OSError, "Unable to sync"),
        ):
            publish(self.folder, self.row, association_ready=lambda _: True)
        self.assertEqual(list(self.folder.iterdir()), [])
        self.assertTrue(self.db.get(self.key).desktop_pending)
        path = publish(self.folder, self.row, association_ready=lambda _: True)
        self.assertEqual(resolve(self.db, self.folder, path), self.row)
        self.assertEqual(path.stat().st_nlink, 1)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_publication_preserves_a_racing_symlink(self):
        self.path.unlink()
        other = self.folder.parent / "other"
        other.write_bytes(b"keep")
        link = os.link

        def compete(candidate, destination):
            self.assertEqual(candidate.read_bytes(), encode(self.key))
            self.path.symlink_to(other)
            return link(candidate, destination)

        with patch("os.link", side_effect=compete), self.assertRaises(FileExistsError):
            publish(self.folder, self.row, association_ready=lambda _: True)
        self.assertEqual(list(self.folder.iterdir()), [self.path])
        self.assertEqual(self.path.readlink(), other)
        self.assertEqual(other.read_bytes(), b"keep")
        self.assertEqual(self.db.get(self.key), self.row)

    def test_rename_retains_id_and_blocks_stale_activation(self):
        self.transfer("old", move=False, key=str(uuid4()))
        self.assertEqual(resolve(self.db, self.folder, self.path), self.row)
        orbit = self.path.rename(self.folder / "Orbit.linstapp")
        with self.assertRaises(ValueError):
            resolve(self.db, self.folder, orbit)
        self.assertEqual(self.check(), "renamed")
        after = resolve(self.db, self.folder, orbit)
        self.assertEqual(after.install_id, self.key)
        self.assertTrue(after.desktop_pending)
        self.assertEqual(self.check(), "present")
        self.assertEqual(after, self.db.get(self.key))

    def test_foreign_duplicate_or_unknown_id(self):
        foreign = self.folder.parent / self.path.name
        foreign.write_bytes(self.path.read_bytes())
        with self.assertRaises(ValueError):
            resolve(self.db, self.folder, foreign)
        copy = self.folder / "Copy.linstapp"
        copy.write_bytes(self.path.read_bytes())
        with self.assertRaises(ValueError):
            resolve(self.db, self.folder, self.path)
        self.assertEqual(self.check(), "review")
        self.path.unlink()
        self.assertEqual(self.check(), "review")
        copy.write_bytes(encode(str(uuid4())))
        with self.assertRaises(Conflict):
            resolve(self.db, self.folder, copy)
        self.assertEqual(self.db.get(self.key), self.row)

    def test_move_while_stopped_needs_review(self):
        self.path.rename(self.folder / "Orbit.linstapp")
        with Observer(self.db, self.folder, self.trash) as other:
            self.assertEqual(other.reconcile(self.key), "review")
        self.assertEqual(self.db.get(self.key), self.row)

    def test_old_trash_and_permanent_deletion(self):
        self.transfer("old", move=False, key=str(uuid4()))
        self.path.unlink()
        self.assertEqual(self.check(), "review")
        self.assertEqual(self.db.get(self.key), self.row)

    def test_current_trash_restore_rename_with_stale_pair(self):
        self.transfer("old", move=False, key=str(uuid4()))
        target, info = self.transfer("Field Notes.2.linstapp")
        self.assertEqual(self.check(), "requested")
        row = self.db.get(self.key)
        self.assertEqual(self.check(), "pending")
        target.rename(self.path)
        info.unlink()
        self.assertEqual(self.check(), "restored")
        with self.assertRaises(Conflict):
            self.db.confirm_removal(row, snapshot_ids=[])
        self.path.rename(self.folder / "Orbit.linstapp")
        self.assertEqual(self.check(), "renamed")
        self.assertEqual(self.db.get(self.key).phase, "managed")

    def test_empty_trash_and_restart_retain_request(self):
        target, info = self.transfer()
        self.assertEqual(self.check(), "requested")
        target.unlink()
        info.unlink()
        with Observer(self.db, self.folder, self.trash) as other:
            self.assertEqual(other.reconcile(self.key), "pending")
        self.assertEqual(self.db.get(self.key).phase, "requested")

    def test_trashed_copy_is_not_original(self):
        self.transfer(move=False)
        self.assertEqual(self.check(), "present")
        self.path.unlink()
        self.assertEqual(self.check(), "review")

    def test_ambiguous_pairs(self):
        self.transfer("copy", move=False)
        self.transfer()
        self.assertEqual(self.check(), "review")

    def test_wrong_path_missing_or_malformed_metadata(self):
        target, info = self.transfer(original=self.folder.parent / self.path.name)
        self.assertEqual(self.check(), "review")
        original = quote(str(self.path))
        for value in ("xx", "2026-02-31T12:00:00", "2026-12-15T00:00:00\nPath=/other"):
            info.write_text(f"[Trash Info]\nPath={original}\nDeletionDate={value}\n")
            self.assertFalse(trash_matches(self.trash, self.path, self.key))
        info.unlink()
        self.assertEqual(self.check(), "review")
        info.symlink_to(target)
        self.assertEqual(self.check(), "review")

    def test_unsafe_launcher(self):
        alias = self.folder / "Alias.linstapp"
        os.link(self.path, alias)
        with self.assertRaises(ValueError):
            resolve(self.db, self.folder, self.path)
        alias.unlink()
        alias.symlink_to(self.path)
        with self.assertRaises(ValueError):
            resolve(self.db, self.folder, alias)
        self.path.chmod(0o700)
        with self.assertRaises(ValueError):
            resolve(self.db, self.folder, self.path)

    def test_timestamp_only_keeps_revision(self):
        before = self.path.stat()
        os.utime(self.path, ns=(before.st_atime_ns, before.st_mtime_ns + 1000000000))
        self.assertEqual(self.check(), "present")
        self.assertEqual(self.db.get(self.key), self.row)

    def test_decline_stays_cancelled_until_restore_even_on_restart(self):
        from linst.applications.removal import Inventory, confirm, plan

        target, info = self.transfer()
        self.assertEqual(self.check(), "requested")
        evidence = Inventory("flatpak", "user", self.row.target, None)
        shown = plan(self.db.get(self.key), evidence)
        kept = confirm(self.db, shown, evidence, approved=False)
        self.assertEqual(self.check(), "awaiting-restore")
        with self.assertRaises(Conflict):
            self.db.request_removal(kept)
        with (
            open_registry(self.folder.parent / "db/linst.db") as db,
            Observer(db, self.folder, self.trash) as other,
        ):
            self.assertEqual(other.reconcile(self.key), "awaiting-restore")
            self.assertEqual(db.get(self.key), kept)
            target.rename(self.path)
            info.unlink()
            self.assertEqual(other.reconcile(self.key), "restored")
            self.assertEqual(other.reconcile(self.key), "present")
            self.transfer()
            self.assertEqual(other.reconcile(self.key), "requested")

    def test_controller_rechecks_restore_and_inventory_before_accepting(self):
        from dataclasses import replace

        from linst.applications.removal import Inventory, review

        target, info = self.transfer()
        self.assertEqual(self.check(), "requested")
        row = self.db.get(self.key)
        evidence = Inventory("flatpak", "user", row.target, None)

        def run(answer, inventory=lambda _: evidence):
            return review(self.observer, self.key, inventory=inventory, ask=answer)

        self.assertIsNone(run(lambda _: None))
        self.assertEqual(self.db.get(self.key), row)
        answers = iter([evidence, replace(evidence, other_copies=("system",))])
        with self.assertRaises(Conflict):
            run(lambda _: True, lambda _: next(answers))
        self.assertEqual(self.db.get(self.key), row)

        def restore(_):
            target.rename(self.path)
            info.unlink()
            return True

        self.assertIsNone(run(restore))
        self.assertEqual(self.db.get(self.key).phase, "managed")
        self.transfer()
        self.assertEqual(self.check(), "requested")
        approved = run(lambda _: True)
        self.assertTrue(approved.delete_data)
        self.assertEqual(self.db.get(self.key).phase, "purging")

    def test_controller_no_consent_on_copy_or_ambiguous_evidence(self):
        from linst.applications.removal import Inventory, review

        self.transfer()
        self.assertEqual(self.check(), "requested")
        evidence = Inventory("flatpak", "user", self.row.target, None)

        def copy(_):
            self.path.write_bytes(encode(self.key))
            return True

        with self.assertRaises(Conflict):
            review(self.observer, self.key, inventory=lambda _: evidence, ask=copy)
        self.assertEqual(self.db.get(self.key).phase, "requested")

    def test_second_trash_marker_blocks_approval_without_retiring_request(self):
        from linst.applications.removal import Inventory, review

        self.transfer()
        self.assertEqual(self.check(), "requested")
        row = self.db.get(self.key)

        def duplicate(_):
            self.transfer("collision", move=False)
            return True

        with self.assertRaises(Conflict):
            review(
                self.observer,
                self.key,
                inventory=lambda _: Inventory("flatpak", "user", row.target, None),
                ask=duplicate,
            )
        self.assertEqual(self.db.get(self.key), row)
        self.assertEqual(self.check(), "review")

    def test_unmanaged_marker_descriptor_is_released_on_scan(self):
        from linst.applications.watcher import DirectoryWatch

        held = self.observer.held[self.key]
        self.db.finish_cleanup(self.db.confirm_unmanage(self.row))
        DirectoryWatch(
            self.observer, lambda *_: self.fail("Retired row reported")
        ).scan()
        self.assertTrue(held.closed)
        self.assertFalse(self.observer.held)

    def test_batch_scan_indexes_stable_markers_and_still_detects_copies(self):
        from unittest.mock import patch

        from linst.applications.watcher import DirectoryWatch

        for i in range(1, 100):
            row = self.db.record_install(
                **(
                    FLATPAK
                    | {
                        "launcher": f"Lab {i}.linstapp",
                        "app_id": f"org.example.Lab{i}",
                        "target": f"app/org.example.Lab{i}/aarch64/stable",
                    }
                )
            )
            publish(self.folder, row, association_ready=lambda _: True)
        results = {}
        watch = DirectoryWatch(self.observer, results.__setitem__)
        watch.scan()
        self.assertEqual(len(results), 100)
        self.assertEqual(set(results.values()), {"present"})
        listing = Path.iterdir
        with patch.object(
            Path, "iterdir", autospec=True, side_effect=listing
        ) as entries:
            watch.scan()
            self.assertEqual(entries.call_count, 1)
        duplicate = self.folder / "Copy.linstapp"
        duplicate.write_bytes(self.path.read_bytes())
        watch.scan()
        self.assertEqual(results[self.key], "review")
        self.assertEqual(list(results.values()).count("present"), 99)
