"""Headless LINST Flatpak packaging and verification prototype."""

import argparse
import json
import platform
import sys
from pathlib import Path

from .. import container, signing
from ..arch import FLATPAK, select
from . import project


def arguments(argv):
    parser = argparse.ArgumentParser(prog="linst-pack", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in (
        "init-key",
        "init",
        "add",
        "validate",
        "build",
        "inspect",
        "verify",
        "preview",
    ):
        sub = commands.add_parser(name)
        sub.add_argument("--json", action="store_true")
        if name in {"init", "add", "validate", "build"}:
            sub.add_argument("--project", type=Path, default=Path("linst-project.json"))
        if name == "init":
            for field in ("id", "name", "version", "publisher", "icon"):
                sub.add_argument("--" + field, required=True)
        if name == "add":
            sub.add_argument("--flatpak", type=Path, required=True)
            sub.add_argument("--arch", choices=FLATPAK, required=True)
        if name == "build":
            sub.add_argument("--output", type=Path, required=True)
            sub.add_argument("--signer", choices=["test"], required=True)
        if name in ("inspect", "verify", "preview"):
            sub.add_argument("package", type=Path)
        if name in ("verify", "preview"):
            sub.add_argument("--trust", choices=["test"], required=True)
    return parser.parse_args(argv)


def execute(args):
    op = args.command
    if op == "init-key":
        root = signing.initialize()
        return {"profile": str(root), "label": signing.LABEL}
    if op == "inspect":
        return {"signature": "unverified", "manifest": container.inspect(args.package)}
    if op in ("verify", "preview"):
        manifest = container.verify(args.package, signing.public())
        result = {
            "signature": signing.LABEL,
            "backendVerification": "unchecked",
            "manifest": manifest,
        }
        if op == "preview":
            result["selected"] = select(
                manifest, platform.freedesktop_os_release()["ID"], platform.machine()
            )
        return result

    path = args.project
    if op == "init":
        app = {
            field: getattr(args, field)
            for field in ("id", "name", "version", "publisher")
        }
        app["icon"] = project.relative(path, args.icon)
        data = {"projectVersion": 1, "app": app, "payloads": []}
        project.prepare(path, data, draft=True)
        project.save(path, data, create=True)
        return {"project": str(path)}
    data = project.read(path)
    if op == "add":
        project.prepare(path, data, draft=True)
        data["payloads"].append(
            {
                "backend": "flatpak",
                "arch": args.arch,
                "file": project.relative(path, args.flatpak),
            }
        )
    metadata, files = project.prepare(path, data)
    if op == "add":
        project.save(path, data)
    if op == "build":
        if args.output.suffix != ".linst":
            raise ValueError("Choose a .linst output path")
        try:
            key = signing.private()
        except (ValueError, OSError) as exc:
            raise container.InvalidPackage(
                "Test signing profile unavailable or invalid"
            ) from exc
        project.export(metadata, files, key, args.output)
        return {
            "output": str(args.output),
            "signature": signing.LABEL,
            "backendVerification": "unchecked",
        }
    return {"project": str(path), "targets": metadata["payloads"]}


def main(argv=None):
    args = arguments(argv)
    result = {"operation": args.command, "ok": False, "issues": []}
    try:
        result.update(execute(args))
        result["ok"] = True
        code = 0
    except (OSError, ValueError) as exc:
        if isinstance(exc, container.InvalidPackage) or args.command in {
            "verify",
            "preview",
            "inspect",
        }:
            code, issue = 4, "verification_failed"
        elif isinstance(exc, OSError) and not isinstance(exc, FileNotFoundError):
            code, issue = 5, "file_error"
        else:
            code, issue = 3, "invalid_input"
        result["issues"].append({"code": issue, "message": str(exc)})
    print(
        json.dumps(result, ensure_ascii=True, indent=None if args.json else 2),
        file=sys.stdout if args.json or not code else sys.stderr,
    )
    return code


if __name__ == "__main__":
    sys.exit(main())
