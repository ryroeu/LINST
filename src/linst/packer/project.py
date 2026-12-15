"""Flatpak project ingest. Keep editable paths and signing material out of releases."""

import os
import stat
import tempfile
from pathlib import Path

from .. import container
from ..arch import FLATPAK
from ..backends.flatpak import bundle_identity
from ..manifest import APP_ID, MAX_MANIFEST, TEXT, dump, obj, parse, pattern, validate

APP = obj(
    id=pattern(rf"^{APP_ID}$"), name=TEXT, version=TEXT, publisher=TEXT, icon=TEXT
)
PROJECT = obj(
    projectVersion={"type": "integer", "const": 1},
    app=APP,
    payloads={
        "type": "array",
        "maxItems": 2,
        "items": obj(
            backend={"const": "flatpak"}, arch={"enum": list(FLATPAK)}, file=TEXT
        ),
    },
)


def read(path):
    with container._regular(path, MAX_MANIFEST) as (stream, size):
        return parse(stream.read(size))


def save(path, data, *, create=False):
    raw = dump(data) + b"\n"
    if len(raw) > MAX_MANIFEST:
        raise ValueError("Project too large")
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / "project.json"
        staged.write_bytes(raw)
        if create:
            os.link(staged, path)
        else:
            os.replace(staged, path)


def resolve_input(root, value):
    relative = Path(value)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(
            "Project input must be relative and inside the project directory"
        )
    path = root
    for part in relative.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError("Symlink in project input")
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("Expected a regular project input")
    return path


def relative(project, path):
    root = project.parent.resolve(strict=True)
    name = Path(os.path.abspath(path)).relative_to(root)
    return str(resolve_input(root, name).relative_to(root))


def check_icon(path):
    with container._regular(path, container.MAX_ICON) as (file, _):
        header = file.read(24)
    if (
        len(header) != 24
        or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        or not all(
            0 < int.from_bytes(header[i : i + 4], "big") <= 4096 for i in (16, 20)
        )
    ):
        raise ValueError("Expected a PNG icon with dimensions up to 4096 pixels")


def prepare(project, data, *, draft=False):
    from jsonschema import Draft202012Validator

    error = next(Draft202012Validator(PROJECT).iter_errors(data), None)
    if error:
        raise ValueError(f"Invalid project at {error.json_path} ({error.validator})")
    root = project.parent.resolve(strict=True)
    app = data["app"]
    icon = resolve_input(root, app["icon"])
    check_icon(icon)
    if draft and not data["payloads"]:
        return None
    files = {"icon.png": icon}
    metadata = {**app, "formatVersion": 0, "icon": "icon.png", "payloads": []}
    for item in data["payloads"]:
        path = resolve_input(root, item["file"])
        arch = item["arch"]
        name = f"payloads/{arch}/app.flatpak"
        if name in files:
            raise ValueError("Duplicate Flatpak target")
        files[name] = path
        metadata["payloads"].append(
            {**item, "file": name, "ref": bundle_identity(path)[0]}
        )
    validate({**metadata, "sha256": dict.fromkeys(files, "0" * 64)})
    return metadata, files


def export(metadata, files, key, output):
    # Re-check the actual signed bytes, even if an input changed after prepare().
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        candidate = Path(tmp) / "release"
        container.build(metadata, files, key, candidate)
        with container.staged(candidate, key.public_key()) as (manifest, root):
            check_icon(root / "icon.png")
            for item in manifest["payloads"]:
                if (
                    item["backend"] != "flatpak"
                    or bundle_identity(root / item["file"])[0] != item["ref"]
                ):
                    raise ValueError("Signed bundle identity mismatch")
        os.link(candidate, output)
    return manifest
