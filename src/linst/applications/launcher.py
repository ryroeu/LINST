"""Non-executable launcher records and home Trash evidence for the M0 prototype."""

import json
import os
import re
import stat
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote_to_bytes
from uuid import UUID

SUFFIX = ".linstapp"
LIMIT = 1024


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate launcher field")
    return result


def decode(raw: bytes) -> str:
    if len(raw) > LIMIT:
        raise ValueError("Oversized launcher")
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    if not isinstance(obj, dict) or set(obj) != {"version", "installId"}:
        raise ValueError("Unexpected launcher fields")
    key = obj["installId"]
    if type(obj["version"]) is not int or obj["version"] != 1:
        raise ValueError("Unsupported launcher version")
    if not isinstance(key, str) or str(UUID(key)) != key or UUID(key).version != 4:
        raise ValueError("Invalid installation ID")
    return key


def encode(install_id: str) -> bytes:
    data = json.dumps({"version": 1, "installId": install_id}).encode() + b"\n"
    decode(data)
    return data


def valid_name(name: str) -> bool:
    return (
        name.endswith(SUFFIX)
        and not name.startswith(".")
        and "/" not in name
        and name.isprintable()
        and len(os.fsencode(name)) <= 255
    )


def directory(path: Path):
    info = path.lstat()
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_mode & 0o022
    ):
        raise PermissionError(
            f"Expected a user-owned directory without shared write access: {path}"
        )


def open_regular(path: Path, limit=LIMIT):
    before = path.lstat()
    if (
        not stat.S_ISREG(before.st_mode)
        or before.st_uid != os.getuid()
        or before.st_nlink != 1
        or before.st_size > limit
        or before.st_mode & 0o111
    ):
        raise ValueError("Expected a small non-executable regular file with one link")
    file = os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb")
    try:
        if not os.path.samestat(before, os.fstat(file.fileno())):
            raise ValueError("File changed during lookup")
        return file
    except BaseException:
        file.close()
        raise


def read_id(path: Path):
    try:
        with open_regular(path) as file:
            return decode(file.read(LIMIT + 1))
    except (ValueError, RecursionError, FileNotFoundError):
        return None


def publish(folder: Path, record, *, association_ready):
    """Call only after the desktop adapter has verified the registration."""
    directory(folder)
    if not valid_name(record.launcher) or record.phase != "managed":
        raise ValueError("Invalid launcher or inactive record")
    if not association_ready(record):
        raise ValueError("Launcher association is not ready")
    data = encode(record.install_id)
    path = folder / record.launcher
    # Keep incomplete bytes outside the watcher's top-level marker scan.
    # Link only a fully written file, without replacing an occupied name.
    with TemporaryDirectory(prefix=".linst-", dir=folder) as staging:
        candidate = Path(staging) / "marker"
        fd = os.open(candidate, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.link(candidate, path)
        candidate.unlink()
    return path


def live_matches(folder, install_id):
    directory(folder)
    return [p for p in folder.iterdir() if read_id(p) == install_id]


def resolve(db, folder: Path, path: Path):
    """Resolve to a managed record only. Backend identity still needs verification."""
    directory(folder)
    if path.parent != folder or not valid_name(path.name):
        raise ValueError("Launcher outside managed directory or missing suffix")
    key = read_id(path)
    if key is None:
        raise ValueError("Invalid launcher")
    record = db.get(key)
    if (
        record.phase != "managed"
        or record.launcher != path.name
        or live_matches(folder, key) != [path]
    ):
        raise ValueError("Unresolved launcher, duplicate or pending removal")
    return record


def original_path(info: Path):
    """Read one absolute home-Trash Path. Never open a path from Trash metadata."""
    try:
        with open_regular(info, 65536) as stream:
            raw = stream.read(65537)
        lines = raw.splitlines()
        if len(raw) > 65536 or not lines or lines[0] != b"[Trash Info]":
            return None
        fields = {}
        for line in lines[1:]:
            if not line or line.startswith(b"#"):
                continue
            key, eq, value = line.partition(b"=")
            if not eq or key in fields or key.startswith(b"["):
                return None
            fields[key] = value
        value = fields[b"Path"]
        if not value.startswith(b"/") or re.search(rb"%(?![0-9a-fA-F]{2})", value):
            return None
        date = fields[b"DeletionDate"].decode("ascii")
        if not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}", date
        ):
            return None
        datetime.fromisoformat(date)
        return unquote_to_bytes(value)
    except (KeyError, ValueError, FileNotFoundError):
        return None


def trash_matches(trash: Path, original: Path, install_id: str):
    info, files = trash / "info", trash / "files"
    for folder in (trash, info, files):
        try:
            directory(folder)
        except FileNotFoundError:
            return []
    matches = []
    for entry in info.glob("*.trashinfo"):
        name = entry.name.removesuffix(".trashinfo")
        if name in {"", ".", ".."} or original_path(entry) != os.fsencode(original):
            continue
        if read_id(files / name) == install_id:
            matches.append(files / name)
    return matches
