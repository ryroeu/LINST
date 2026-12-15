"""Local PoC keys only. A package cannot supply its own trust anchor."""

import os
import stat
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

LABEL = "LINST test signer"


def profile():
    base = os.getenv("LINST_TEST_PROFILE")
    root = Path(base) if base else Path.home() / ".config/linst/test"
    if not root.is_absolute():
        raise ValueError("LINST_TEST_PROFILE must be an absolute path")
    return root


def initialize():
    root = profile()
    key = Ed25519PrivateKey.generate()
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name, value in (
        ("private", key.private_bytes_raw()),
        ("public", key.public_key().public_bytes_raw()),
    ):
        with os.fdopen(
            os.open(root / name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb"
        ) as file:
            file.write(value)
    return root


def _read(name):
    root = profile()
    for path in (root, root / name):
        info = path.lstat()
        if info.st_uid != os.getuid() or info.st_mode & (
            0o077 if name == "private" else 0o022
        ):
            raise PermissionError("Unexpected test profile ownership or permissions")
        if path == root:
            if not stat.S_ISDIR(info.st_mode):
                raise PermissionError("Invalid profile directory")
        elif not stat.S_ISREG(info.st_mode) or info.st_size != 32 or info.st_nlink != 1:
            raise PermissionError("Invalid test key")
    with os.fdopen(
        os.open(root / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as file:
        if not os.path.samestat(info, os.fstat(file.fileno())):
            raise PermissionError("Test key changed")
        return file.read(33)


def public():
    return Ed25519PublicKey.from_public_bytes(_read("public"))


def private():
    key = Ed25519PrivateKey.from_private_bytes(_read("private"))
    if key.public_key().public_bytes_raw() != _read("public"):
        raise ValueError("Signing key does not match the test profile")
    return key
