"""Private GTK and GIO installer dispatch exercise for the Docker images."""

import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch


def receive(path, receipt):
    from gi.repository import GLib

    from linst import dialog, installer
    from linst.container import InvalidPackage

    result = {"path": str(path), "mapped": False, "verified": False}
    original = dialog.Prompt.run

    def observe(prompt):
        def inspect():
            if not prompt.window.get_mapped():
                return True
            result.update(
                mapped=True,
                hasAction=prompt.accept is not None,
                signer=prompt.values["Signed by"].get_text(),
                title=prompt.window.get_title(),
            )
            prompt.window.close()
            return False

        GLib.timeout_add(40, inspect)
        return original(prompt)

    try:
        with patch.object(dialog.Prompt, "run", observe):
            answer = installer.process(path, preview=True)
            result.update(
                verified=True, installed=answer["installed"], name=answer["name"]
            )
    except InvalidPackage:
        result.update(rejected=True)
    with receipt.open("a") as out:
        print(json.dumps(result), file=out)


def exercise_install(package):
    """Drive only the synthetic Field Notes package in the Docker test home."""
    from gi.repository import GLib

    from linst import dialog, installer
    from linst.applications.registry import open_registry
    from linst.backends import flatpak

    home = Path.home()
    data = home / ".local/share"
    if (
        package.resolve() != home / "renamed"
        or os.environ.get("XDG_DATA_HOME") != str(data)
        or os.environ.get("FLATPAK_USER_DIR") != str(data / "flatpak")
        or os.environ.get("LINST_TEST_PROFILE") != str(home / "test-keys")
    ):
        raise RuntimeError("Unexpected install fixture")
    app = "org.example.FieldNotes"
    ref = f"app/{app}/{platform.machine()}/stable"
    original = dialog.Prompt.run

    def drive(prompt):
        if (
            prompt.window.get_title() != "Install application"
            or prompt.values["Application ID"].get_text() != app
            or prompt.values["Target"].get_text() != ref
            or prompt.values["Signed by"].get_text() != "LINST test signer"
            or prompt.values["Backend"].get_text() != "Flatpak · this user"
            or prompt.window.get_default_widget() != prompt.cancel
            or prompt.accept.get_label() != "Install"
        ):
            raise RuntimeError("Unexpected confirmation dialog")

        def respond():
            if not prompt.window.get_mapped():
                return True
            actions.append(choice)
            if choice == "close":
                prompt.window.close()
            elif choice == "cancel":
                prompt.cancel.emit("clicked")
            else:
                prompt.accept.emit("clicked")
            return False

        GLib.timeout_add(40, respond)
        return original(prompt)

    actions = []
    with patch.object(dialog.Prompt, "run", drive):
        for choice in ("close", "cancel", "install"):
            result = installer.process(package, dialog=True)
            if choice != "install":
                with open_registry() as db:
                    if db.installations() or db.pending_installs():
                        raise RuntimeError("Dismissal changed registry state")
                if result["installed"] or flatpak.any_copy(app):
                    raise RuntimeError("Dismissal installed the fixture")
    if actions != ["close", "cancel", "install"] or not result["installed"]:
        raise RuntimeError(f"Unexpected dialog actions: {actions}")
    # Keep display diagnostics out of the structured result.
    with (home / "install-receipt.json").open("x") as receipt:
        json.dump(result, receipt)


def test_open(package):
    def cmd(*args):
        return subprocess.check_output(args, timeout=10, text=True).strip()

    data = Path(os.environ["XDG_DATA_HOME"])
    apps = data / "applications"
    apps.mkdir(parents=True, exist_ok=True)
    desktop = apps / "linst-trial-installer.desktop"
    desktop.write_text(
        "[Desktop Entry]\nType=Application\nName=LINST trial preview\nNoDisplay=true\n"
        "Exec=/usr/bin/python3 -P /tmp/tests/unit/preview_probe.py --open %f\n"
        "Terminal=false\nMimeType=application/x-linst;\n"
    )
    cmd("desktop-file-validate", str(desktop))
    cmd("update-desktop-database", str(apps))
    if desktop.name not in cmd("gio", "mime", "application/x-linst").splitlines()[0]:
        raise RuntimeError("Unexpected installer handler")
    receipt = Path.home() / "preview-receipts"
    expected = []
    for name in (
        "Field Notes 100%.linst",
        "Field Notes without suffix",
        "Tampered.linst",
    ):
        target = package.with_name(name)
        shutil.copyfile(package, target)
        tampered = name == "Tampered.linst"
        if tampered:
            with target.open("ab") as out:
                out.write(b"changed")
        cmd("gio", "open", str(target))
        deadline = time.monotonic() + 7
        while time.monotonic() < deadline:
            if receipt.exists() and len(receipt.read_text().splitlines()) > len(
                expected
            ):
                break
            time.sleep(0.05)
        if tampered:
            expected.append(
                {
                    "path": str(target),
                    "mapped": False,
                    "verified": False,
                    "rejected": True,
                }
            )
        else:
            expected.append(
                {
                    "path": str(target),
                    "mapped": True,
                    "verified": True,
                    "hasAction": False,
                    "signer": "LINST test signer",
                    "title": "LINST package preview",
                    "installed": False,
                    "name": "Field Notes",
                }
            )
        actual = (
            [json.loads(line) for line in receipt.read_text().splitlines()]
            if receipt.exists()
            else []
        )
        if actual != expected:
            raise RuntimeError(f"Unexpected desktop dispatch: {actual!r}")
        target.unlink()
    desktop.unlink()
    cmd("update-desktop-database", str(apps))
    if (data / "linst/linst.db").exists():
        raise RuntimeError("Preview created a registry")
    print(
        "GIO to GTK: two verified previews with and without extension. Tampered input rejected before mapping."
    )


if __name__ == "__main__":
    if (
        os.getuid() != 10001
        or not Path.home().is_relative_to("/tmp")
        or not os.getenv("DISPLAY")
    ):
        sys.exit("Requires the isolated display and home in the LINST image")
    if len(sys.argv) == 3 and sys.argv[1] == "--open":
        receive(Path(sys.argv[2]), Path.home() / "preview-receipts")
    elif len(sys.argv) == 3 and sys.argv[1] == "--dialog":
        exercise_install(Path(sys.argv[2]))
    else:
        test_open(Path(sys.argv[1]))
