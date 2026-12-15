"""User Flatpak prototype. Native metadata and installation checks."""

import subprocess


def bundle_identity(path):
    import gi

    gi.require_version("Flatpak", "1.0")
    from gi.repository import Flatpak, Gio, GLib

    try:
        bundle = Flatpak.BundleRef.new(Gio.File.new_for_path(str(path)))
    except GLib.Error as exc:
        raise ValueError("Cannot read Flatpak bundle metadata") from exc
    if bundle.get_kind() != Flatpak.RefKind.APP:
        raise ValueError("Only Flatpak app bundles are supported")
    return bundle.format_ref(), bundle.get_commit()


def command(*args):
    return subprocess.run(
        ["/usr/bin/flatpak", *args],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        timeout=1200,
    ).stdout.strip()


def any_copy(app_id):
    return bool(installed_copies(app_id))


def install(path, ref, commit):
    command("install", "--user", "--noninteractive", "--bundle", str(path))
    if (
        command("info", "--user", "--show-ref", ref) != ref
        or command("info", "--user", "--show-commit", ref) != commit
    ):
        raise ValueError("Flatpak installation did not match the verified build")


def validated_ref(record):
    import re

    from ..applications.registry import Conflict
    from ..manifest import FLATPAK_ENTRY

    ref = record.target
    if (
        record.backend != "flatpak"
        or record.scope != "user"
        or record.store_id is not None
        or not re.fullmatch(FLATPAK_ENTRY["properties"]["ref"]["pattern"], ref)
        or ref.split("/")[1] != record.app_id
    ):
        raise Conflict("Unsupported or mismatched Flatpak record")
    return ref


def installed_copies(app_id):
    """Enumerate all user and system application refs. Any error blocks action."""
    import gi

    gi.require_version("Flatpak", "1.0")
    from gi.repository import Flatpak, GLib

    try:
        user = Flatpak.Installation.new_user(None)
        systems = Flatpak.get_system_installations(None)
        result = []
        for location in [user, *systems]:
            path = location.get_path().get_path()
            if not path:
                raise ValueError("Missing Flatpak installation path")
            scope = "user" if location.get_is_user() else "system:" + path
            refs = location.list_installed_refs_by_kind(Flatpak.RefKind.APP, None)
            for ref in refs:
                if ref.get_name() == app_id:
                    result.append((scope, ref.format_ref()))
        return tuple(sorted(result))
    except GLib.Error as exc:
        raise ValueError("Flatpak inventory unavailable") from exc


def inventory(record):
    from ..applications.removal import Inventory

    ref = validated_ref(record)
    copies = installed_copies(record.app_id)
    exact = ("user", ref)
    return Inventory(
        "flatpak",
        "user",
        ref,
        None,
        other_copies=tuple(
            f"{scope}:{name}" for scope, name in copies if (scope, name) != exact
        ),
        present=exact in copies,
        complete=copies.count(exact) <= 1,
    )


def uninstall_confirmed(db, shown, *, read=inventory, run=command):
    """Use a live approval only. Keep the record until cleanup is verified separately."""
    from ..applications.registry import Conflict
    from ..applications.removal import check_purge

    record = shown.record
    ref = validated_ref(record)
    latest = read(record)
    current = db.get(record.install_id)
    check_purge(current, shown, latest)
    args = ["uninstall", "--user", "--noninteractive"]
    if shown.delete_data:
        args.append("--delete-data")
    try:
        run(*args, ref)
        after = read(record)
        if (
            not after.complete
            or after.present
            or after.target != ref
            or after.backend != "flatpak"
            or after.scope != "user"
            or after.store_id is not None
            or after.snapshot_ids
            or after.other_copies != latest.other_copies
        ):
            raise Conflict("Uninstall result needs review")
    except (Conflict, ValueError, OSError, subprocess.SubprocessError) as exc:
        db.record_failure(current, str(exc))
        raise
    return db.backend_removed(current)
