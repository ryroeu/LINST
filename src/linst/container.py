"""Bounded v0 archive codec. Never extract paths supplied by an archive."""

import hashlib
import os
import stat
import tarfile
import tempfile
from contextlib import contextmanager, nullcontext
from pathlib import Path

from .manifest import MAGIC, MAX_MANIFEST, dump, parse, validate

MAX_PACKAGE = 4 * 1024**3
MAX_MEMBER = 2 * 1024**3
MAX_ICON = 4 * 1024**2
CHUNK = 1024**2
BLOCK = 512
MANIFEST = "manifest.json"
SIGNATURE = MANIFEST + ".sig"


class InvalidPackage(ValueError):
    pass


def _limit(name):
    if name == "icon.png":
        return MAX_ICON
    if name.endswith(".assert"):
        return 16 * 1024**2
    return MAX_MEMBER


def _header(name, size):
    entry = tarfile.TarInfo(name)
    entry.size = size
    entry.mode = 0o644
    return entry.tobuf(tarfile.USTAR_FORMAT)


def _exact(stream, size):
    data = stream.read(size)
    if len(data) != size:
        raise InvalidPackage("Truncated package")
    return data


def _size(stream, name, limit):
    block = _exact(stream, BLOCK)
    try:
        size = int(block[124:135], 8)
    except ValueError as exc:
        raise InvalidPackage("Invalid member length") from exc
    if not 0 < size <= limit or block != _header(name, size):
        raise InvalidPackage(
            f"Expected canonical regular member {name}, up to {limit} bytes"
        )
    return size


def _padding(stream, size):
    count = (-size) % BLOCK
    if _exact(stream, count) != bytes(count):
        raise InvalidPackage("Invalid member padding")


def _small(stream, name, limit):
    size = _size(stream, name, limit)
    data = _exact(stream, size)
    _padding(stream, size)
    return data


def _transfer(source, size, target=None):
    digest = hashlib.sha256()
    while size:
        block = _exact(source, min(CHUNK, size))
        digest.update(block)
        if target is not None:
            target.write(block)
        size -= len(block)
    return digest.hexdigest()


@contextmanager
def _regular(path, limit):
    if not stat.S_ISREG(path.lstat().st_mode):
        raise InvalidPackage("Expected a regular file")
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= limit:
            raise InvalidPackage(f"Expected a regular file of 1–{limit} bytes")
        yield stream, info.st_size


def _metadata(stream):
    if _exact(stream, len(MAGIC)) != MAGIC:
        raise InvalidPackage("Unrecognized LINST header")
    raw = _small(stream, MANIFEST, MAX_MANIFEST)
    signature = _small(stream, SIGNATURE, 64)
    if len(signature) != 64:
        raise InvalidPackage("Invalid signature length")
    return raw, signature


def inspect(path):
    """Read unverified metadata only. Never use to choose an install target."""
    with _regular(path, MAX_PACKAGE) as (stream, _):
        raw, _ = _metadata(stream)
        return validate(parse(raw))


def _verify(path, public_key, destination=None):
    from cryptography.exceptions import InvalidSignature

    with _regular(path, MAX_PACKAGE) as (stream, total):
        raw, signature = _metadata(stream)
        try:
            public_key.verify(signature, raw)
        except InvalidSignature as exc:
            raise InvalidPackage("Unknown signer or changed manifest") from exc
        manifest = validate(parse(raw))
        for name, expected in sorted(manifest["sha256"].items()):
            # Validation fixes the exact set of permitted relative paths before any writes.
            size = _size(stream, name, _limit(name))
            if size > total - stream.tell():
                raise InvalidPackage("Member exceeds remaining package")
            sink = nullcontext()
            if destination is not None:
                file = destination / name
                file.parent.mkdir(parents=True, exist_ok=True)
                sink = file.open("xb")
            with sink as out:
                digest = _transfer(stream, size, out)
            if digest != expected:
                raise InvalidPackage(f"Hash mismatch for {name}")
            _padding(stream, size)
        if (
            _exact(stream, 2 * BLOCK) != bytes(2 * BLOCK)
            or stream.read(1)
            or stream.tell() != total
        ):
            raise InvalidPackage("Expected exactly two end blocks and EOF")
        return manifest


def verify(path, public_key):
    return _verify(path, public_key)


@contextmanager
def staged(path, public_key):
    """Expose verified private copies for the duration of a backend call only."""
    with tempfile.TemporaryDirectory(prefix="linst-") as tmp:
        root = Path(tmp)
        manifest = _verify(path, public_key, root)
        yield manifest, root


def build(metadata, files, private_key, output):
    """Low-level envelope writer. Callers must validate the backend builds separately."""
    if "sha256" in metadata:
        raise ValueError("Hashes are generated from the supplied inputs")
    manifest = validate({**metadata, "sha256": dict.fromkeys(files, "0" * 64)})
    sizes = {}
    total = 0
    for name, path in sorted(files.items()):
        with _regular(path, _limit(name)) as (stream, size):
            sizes[name] = size
            total += BLOCK + size + (-size) % BLOCK
            if total > MAX_PACKAGE:
                raise ValueError("Package too large")
            manifest["sha256"][name] = _transfer(stream, size)
    raw = dump(manifest)
    signature = private_key.sign(raw)
    if len(MAGIC) + total + 5 * BLOCK + len(raw) + (-len(raw)) % BLOCK > MAX_PACKAGE:
        raise ValueError("Package too large")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".linst-") as tmp:
        candidate = Path(tmp) / "candidate"
        with candidate.open("xb") as stream:
            stream.write(MAGIC)
            for name, data in ((MANIFEST, raw), (SIGNATURE, signature)):
                stream.write(_header(name, len(data)))
                stream.write(data)
                stream.write(bytes((-len(data)) % BLOCK))
            for name, path in sorted(files.items()):
                with _regular(path, _limit(name)) as (source, size):
                    if size != sizes[name]:
                        raise ValueError("Input size changed during packaging")
                    stream.write(_header(name, size))
                    if _transfer(source, size, stream) != manifest["sha256"][name]:
                        raise ValueError("Input changed during packaging")
                    stream.write(bytes((-size) % BLOCK))
            stream.write(bytes(2 * BLOCK))
            stream.flush()
            os.fsync(stream.fileno())
        verify(candidate, private_key.public_key())
        os.link(candidate, output)
    return manifest
