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
    return app_id in command("list", "--app", "--columns=application").splitlines()


def install(path, ref, commit):
    command("install", "--user", "--noninteractive", "--bundle", str(path))
    if (
        command("info", "--user", "--show-ref", ref) != ref
        or command("info", "--user", "--show-commit", ref) != commit
    ):
        raise ValueError("Flatpak installation did not match the verified build")
