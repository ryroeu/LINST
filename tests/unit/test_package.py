import os
import tarfile
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from linst import container
from linst.arch import normalize, select
from linst.manifest import MAGIC, SCHEMA, parse, validate

FLAT = "payloads/arm64/app.flatpak"
SNAP = "payloads/arm64/app.snap"
ASSERTION = "payloads/arm64/app.assert"
META = {
    "formatVersion": 0,
    "id": "org.example.FieldNotes",
    "name": "Field Notes",
    "version": "1.0",
    "publisher": "Example Studio",
    "icon": "icon.png",
    "payloads": [
        {
            "backend": "flatpak",
            "arch": "arm64",
            "file": FLAT,
            "ref": "app/org.example.FieldNotes/aarch64/stable",
        },
        {
            "backend": "snap",
            "arch": "arm64",
            "file": SNAP,
            "name": "field-notes",
            "storeId": "N" * 32,
            "assertion": ASSERTION,
        },
    ],
}


class SelectionTests(unittest.TestCase):
    def test_exact_ubuntu(self):
        for distro in ("debian", "fedora", "linuxmint", "unknown"):
            self.assertEqual(select(META, distro, "aarch64")["backend"], "flatpak")
        self.assertEqual(select(META, "ubuntu", "arm64")["backend"], "snap")
        only_flat = {**META, "payloads": META["payloads"][:1]}
        self.assertEqual(select(only_flat, "ubuntu", "arm64")["file"], FLAT)
        with self.assertRaises(ValueError):
            select({**META, "payloads": META["payloads"][1:]}, "debian", "arm64")

    def test_machine_mapping_and_no_match(self):
        self.assertEqual(normalize("x86_64"), "amd64")
        self.assertEqual(normalize("aarch64"), "arm64")
        for arch in ("amd64", "riscv64", "i686"):
            with self.assertRaises(ValueError):
                select(META, "ubuntu", arch)

    def test_strict_json(self):
        for data in (
            b'{"x":0,"x":1}',
            b'{"x":{"a":1,"a":2}}',
            b"NaN",
            b"0.1",
            b"\xff",
            b"\xef\xbb\xbf{}",
            b"[" * 2000,
            b"x" * 65537,
        ):
            with self.assertRaises(ValueError):
                parse(data)


class PackageTests(unittest.TestCase):
    def setUp(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "Field Notes.linst"
        self.key = Ed25519PrivateKey.generate()
        self.pub = self.key.public_key()
        self.files = {}
        for name in ("icon.png", FLAT, SNAP, ASSERTION):
            path = self.root / Path(name).name
            path.write_bytes(b"fixture:" + name.encode())
            self.files[name] = path
        self.manifest = container.build(deepcopy(META), self.files, self.key, self.path)
        self.raw = self.path.read_bytes()

    def test_schema_and_round_trip(self):
        from jsonschema import Draft202012Validator

        Draft202012Validator.check_schema(SCHEMA)
        self.assertEqual(container.verify(self.path, self.pub), self.manifest)
        self.assertEqual(container.inspect(self.path), self.manifest)
        self.assertEqual(set(self.manifest["sha256"]), set(self.files))
        renamed = self.path.rename(self.root / "renamed")
        with container.staged(renamed, self.pub) as (manifest, root):
            self.assertEqual(manifest, self.manifest)
            for name, path in self.files.items():
                self.assertEqual((root / name).read_bytes(), path.read_bytes())
        self.assertFalse(root.exists())

    def test_reproducible_no_overwrite(self):
        other = self.root / "second"
        container.build(META, self.files, self.key, other)
        self.assertEqual(other.read_bytes(), self.raw)
        other.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            container.build(META, self.files, self.key, other)
        self.assertEqual(other.read_bytes(), b"keep")

    def test_wrong_signer(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        with self.assertRaises(container.InvalidPackage):
            container.verify(self.path, Ed25519PrivateKey.generate().public_key())

    def reject(self, data):
        self.path.write_bytes(data)
        with self.assertRaises(ValueError), container.staged(self.path, self.pub):
            self.fail("Released unauthenticated files")

    def test_changed_manifest_signature_and_each_member(self):
        for needle in (
            MAGIC,
            b"Field Notes",
            *(path.read_bytes() for path in self.files.values()),
        ):
            pos = self.raw.index(needle)
            self.reject(
                self.raw[:pos] + bytes([self.raw[pos] ^ 1]) + self.raw[pos + 1 :]
            )
        offset = self.raw.index(b"manifest.json.sig") + 512
        self.reject(self.raw[:offset] + bytes(64) + self.raw[offset + 64 :])

    def test_truncation_missing_assertion_and_trailing_data(self):
        for i in (0, 8, 521, len(self.raw) - 1):
            self.reject(self.raw[:i])
        offset = self.raw.index(ASSERTION.encode() + b"\x00")
        self.reject(self.raw[:offset] + self.raw[offset + 1024 :])
        self.reject(self.raw + bytes(512))
        self.reject(self.raw[:-1024] + self.raw)

    def test_bad_tar_members_and_duplicates(self):
        offset = self.raw.index(b"icon.png\x00")
        member = self.raw[offset : offset + 1024]
        self.reject(self.raw[:offset] + member + self.raw[offset:])
        for name, kind in (
            ("unexpected", tarfile.REGTYPE),
            ("../outside", tarfile.REGTYPE),
            ("/tmp/test", tarfile.REGTYPE),
            ("icon.png", tarfile.SYMTYPE),
            ("icon.png", tarfile.LNKTYPE),
            ("icon.png", tarfile.DIRTYPE),
            ("icon.png", tarfile.XHDTYPE),
            ("icon.png", tarfile.GNUTYPE_LONGNAME),
        ):
            info = tarfile.TarInfo(name)
            info.type = kind
            info.size = len(self.files["icon.png"].read_bytes())
            self.reject(self.raw[:offset] + info.tobuf() + self.raw[offset + 512 :])
        self.reject(self.raw[: offset + 1023] + b"x" + self.raw[offset + 1024 :])

    def test_bounds_and_symlinks(self):
        with (
            patch.object(container, "MAX_PACKAGE", len(self.raw) - 1),
            self.assertRaises(ValueError),
        ):
            container.verify(self.path, self.pub)
        with patch.object(container, "MAX_ICON", 2), self.assertRaises(ValueError):
            container.verify(self.path, self.pub)
        link = self.root / "link"
        link.symlink_to(self.path)
        with self.assertRaises(ValueError):
            container.verify(link, self.pub)
        self.assertEqual(os.stat(self.path).st_size, len(self.raw))

    def test_manifest_invariants(self):
        for patch_fields in (
            {"formatVersion": False},
            {"id": "com.other.App"},
            {"id": "a.b.c\n"},
            {"icon": "../thing"},
            {"publisher": "\u202eStudio"},
            {"name": ""},
            {"unlisted": True},
            {"payloads": []},
            {"sha256": {}},
            {"payloads": [*META["payloads"], META["payloads"][0]]},
        ):
            with self.subTest(patch=patch_fields), self.assertRaises(ValueError):
                validate({**self.manifest, **patch_fields})
        for i, changes in (
            (0, {"ref": "runtime/org.example.FieldNotes/aarch64/stable"}),
            (0, {"arch": "amd64"}),
            (1, {"storeId": "bad"}),
            (1, {"assertion": FLAT}),
            (1, {"backend": "appimage"}),
        ):
            bad = deepcopy(self.manifest)
            bad["payloads"][i].update(changes)
            with self.assertRaises(ValueError):
                validate(bad)
