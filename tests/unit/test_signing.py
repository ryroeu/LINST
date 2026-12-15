"""Disposable Ed25519 test profiles never use a real developer key."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from linst import signing


class SigningTests(unittest.TestCase):
    def setUp(self):
        env = tempfile.TemporaryDirectory()
        self.addCleanup(env.cleanup)
        self.root = Path(env.name) / "profile"
        self.enterContext(patch.dict(os.environ, LINST_TEST_PROFILE=str(self.root)))
        self.assertEqual(signing.initialize(), self.root)
        self.private = self.root / "private"
        self.public = self.root / "public"

    def test_existing_profile_is_never_replaced(self):
        before = self.private.read_bytes()
        with self.assertRaises(FileExistsError):
            signing.initialize()
        self.assertEqual(before, self.private.read_bytes())
        self.assertEqual(len(before), 32)
        self.assertEqual(self.private.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.root.stat().st_mode & 0o777, 0o700)

    def test_verifier_needs_only_public_key(self):
        message = b"fixture"
        signature = signing.private().sign(message)
        self.private.unlink()
        signing.public().verify(signature, message)
        with self.assertRaises(FileNotFoundError):
            signing.private()

    def test_key_mismatch_stops_signing(self):
        self.public.write_bytes(bytes(32))
        with self.assertRaisesRegex(ValueError, "does not match"):
            signing.private()

    def test_private_modes_and_public_writability(self):
        self.private.chmod(0o640)
        with self.assertRaises(PermissionError):
            signing.private()
        self.private.chmod(0o600)
        self.root.chmod(0o750)
        with self.assertRaises(PermissionError):
            signing.private()
        self.root.chmod(0o700)
        self.public.chmod(0o620)
        with self.assertRaises(PermissionError):
            signing.public()

    def test_unsafe_key_paths(self):
        original = self.root / "backup"
        self.private.rename(original)
        self.private.symlink_to(original)
        with self.assertRaises(PermissionError):
            signing.private()
        self.private.unlink()
        os.link(original, self.private)
        with self.assertRaises(PermissionError):
            signing.private()
        with (
            patch.dict(os.environ, LINST_TEST_PROFILE="relative"),
            self.assertRaises(ValueError),
        ):
            signing.public()
