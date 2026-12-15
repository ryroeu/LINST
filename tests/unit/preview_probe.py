"""Private GTK and GIO installer dispatch exercise for the Docker images."""

import json
import os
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
    else:
        test_open(Path(sys.argv[1]))
