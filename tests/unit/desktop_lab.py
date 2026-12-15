"""Private LINST launcher experiment for Fedora Plasma. No package operations."""

import os
import platform
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile, ZipInfo


def build(root, destination):
    sources = ["linst/__init__.py"] + [
        f"linst/applications/{module}.py"
        for module in ("__init__", "desktop", "launcher", "registry", "watcher")
    ]
    destination.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(destination, "w") as archive:
        for name in sources:
            archive.writestr(ZipInfo(name), (root / "src" / name).read_bytes())
        archive.writestr(ZipInfo("__main__.py"), Path(__file__).read_bytes())


def cmd(*args):
    return subprocess.check_output(args, timeout=20, text=True).strip()


def lab(home, automated):
    from linst.applications.desktop import registrations
    from linst.applications.launcher import encode, publish, resolve
    from linst.applications.registry import Conflict, open_registry
    from linst.applications.watcher import Observer

    data = home / "data"
    apps = data / "applications"
    packages = data / "mime/packages"
    icons = data / "icons/hicolor/scalable/mimetypes"
    folder = home / "Launchers"
    receipt = home / "receipt"
    for path in (apps, packages, icons, folder):
        path.mkdir(mode=0o700, parents=True)
    packages.joinpath("shared.xml").write_text(
        '<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">'
        '<mime-type type="application/x-linst-app"><comment>LINST launcher</comment>'
        '<glob pattern="*.linstapp" weight="50"/><icon name="linst-fallback"/>'
        "</mime-type></mime-info>"
    )
    handler = home / "record.py"
    handler.write_text(
        "from pathlib import Path\nimport sys\n"
        "if len(sys.argv) == 2:\n"
        '    with Path(__file__).with_name("receipt").open("a") as out:\n'
        "        print(sys.argv[1], file=out)\n"
    )
    with (
        open_registry(home / "db/linst.db", create=True) as db,
        Observer(db, folder, data / "Trash") as observer,
    ):
        shapes = {
            "fallback": '<rect x="12" y="12" width="104" height="104" fill="#14834a"/>'
        }
        for name, shape in (
            ("Circle", '<circle cx="64" cy="64" r="56" fill="#1464dd"/>'),
            ("Diamond", '<path d="M64 4 L124 64 L64 124 L4 64 Z" fill="#ee7923"/>'),
        ):
            app_id = "org.example." + name
            row = db.record_install(
                app_id=app_id,
                display_name=name,
                version="1",
                backend="flatpak",
                scope="user",
                target=f"app/{app_id}/aarch64/stable",
                launcher=name + ".linstapp",
                icon_key=name,
                mime_type="application/x-linst-app",
            )
            shapes[row.install_id] = shape
        for key, shape in shapes.items():
            (icons / f"linst-{key}.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128">'
                + shape
                + "</svg>"
            )

        def render():
            return registrations(
                db.installations(), content=True, executable="/usr/bin/python3"
            )

        xml, desktop, types = render()
        (packages / "content.xml").write_bytes(xml)
        (apps / "linst-trial.desktop").write_text(
            desktop.replace(" %f", f" -I {handler} %f")
        )
        cmd("update-mime-database", str(data / "mime"))
        cmd("update-desktop-database", str(apps))
        if not automated:
            cmd("kbuildsycoca6")
        circle, diamond = db.installations()

        def ready(record):
            return (
                "linst-trial.desktop"
                in cmd("gio", "mime", types[record.install_id]).splitlines()[0]
            )

        for record in (circle, diamond):
            publish(folder, record, association_ready=ready)
            if observer.reconcile(record.install_id) != "present":
                raise RuntimeError("Cannot verify initial identity")
        control = folder / "Control.linstapp"
        control.write_bytes(encode(str(uuid4())))
        try:
            resolve(db, folder, control)
        except Conflict:
            print("Unknown control refused by the registry.")
        else:
            raise RuntimeError("Unregistered marker resolved")
        source = folder / circle.launcher
        before = source.stat()
        orbit = folder / "Orbit.linstapp"
        process = None
        try:
            if automated:
                source.rename(orbit)
            else:
                print(
                    cmd("dolphin", "--version"),
                    "session",
                    os.environ.get("XDG_SESSION_TYPE"),
                )
                process = subprocess.Popen(["dolphin", "--new-window", str(folder)])
                print("Look for a blue Circle, orange Diamond and green Control.")
                print(
                    "Initial icons:", input("Describe what you see, then press Enter. ")
                )
                print("Select Circle, press F2, type Orbit and press Enter once.")
                print(
                    "If a warning appears, cancel it. Stay in the folder. Do not reload."
                )
                print(
                    "Rename observation:",
                    input("Describe any warning and the resulting icon. "),
                )
            if (
                observer.reconcile(circle.install_id) != "renamed"
                or not orbit.is_file()
            ):
                raise RuntimeError("The Circle to Orbit move could not be verified")
            if (
                not os.path.samestat(before, orbit.stat())
                or before.st_mtime_ns != orbit.stat().st_mtime_ns
                or render() != (xml, desktop, types)
            ):
                raise RuntimeError("Identity, timestamp or registration changed")
            print("Verified same file, unchanged mtime and unchanged rules.")
            previous = []
            for path, expected in (
                (orbit, circle),
                (folder / diamond.launcher, diamond),
            ):
                if automated:
                    cmd("gio", "open", str(path))
                else:
                    input(
                        f"Double-click {path.name} once. Click this terminal, then press Enter. "
                    )
                deadline = time.monotonic() + 8
                while time.monotonic() < deadline:
                    if receipt.exists() and len(receipt.read_text().splitlines()) > len(
                        previous
                    ):
                        break
                    time.sleep(0.1)
                time.sleep(0.3)
                current = receipt.read_text().splitlines() if receipt.exists() else []
                previous.append(str(path))
                if current != previous:
                    raise RuntimeError(
                        f"Unexpected receipts for {path.name}: expected {previous!r}, got {current!r}"
                    )
                if resolve(db, folder, path).install_id != expected.install_id:
                    raise RuntimeError(f"Wrong registry identity for {path.name}")
                print(path.name, "resolved once to", expected.display_name)
        finally:
            if process and process.poll() is None:
                process.terminate()
                process.wait(timeout=8)


def main():
    if sys.platform != "linux" or os.getuid() == 0 or sys.version_info < (3, 13):
        sys.exit("Run as a regular Linux user with Python 3.13 or later.")
    if sys.argv[1:] in (["--isolated"], ["--isolated", "--self-test"]):
        home = Path.home()
        if (
            home.parent != Path("/tmp")
            or not home.name.startswith("linst-content-")
            or os.environ.get("XDG_DATA_HOME") != str(home / "data")
            or not os.environ.get("DBUS_SESSION_BUS_ADDRESS")
        ):
            sys.exit("Missing isolated test environment")
        lab(home, "--self-test" in sys.argv)
        return
    automated = sys.argv[1:] == ["--self-test"]
    if sys.argv[1:] and not automated:
        sys.exit("Unexpected argument")
    if not automated and (
        not sys.stdin.isatty() or platform.freedesktop_os_release()["ID"] != "fedora"
    ):
        sys.exit("Run from a terminal in the Fedora KDE guest.")
    print(
        "LINST content icons v2",
        datetime.now(UTC).isoformat(),
        platform.machine(),
        flush=True,
    )
    with TemporaryDirectory(dir="/tmp", prefix="linst-content-") as tmp:
        home = Path(tmp)
        for directory in ("config", "cache", "state"):
            (home / directory).mkdir(mode=0o700)
        environment = {
            "HOME": tmp,
            "XDG_DATA_HOME": str(home / "data"),
            "XDG_CONFIG_HOME": str(home / "config"),
            "XDG_STATE_HOME": str(home / "state"),
            "XDG_CACHE_HOME": str(home / "cache"),
            "LC_ALL": "C.UTF-8",
            "XDG_DATA_DIRS": "/usr/local/share:/usr/share",
            "XDG_CONFIG_DIRS": "/etc/xdg",
        }
        command = [
            "dbus-run-session",
            "--",
            sys.executable,
            "-I",
            str(Path(sys.argv[0]).resolve()),
            "--isolated",
            *sys.argv[1:],
        ]
        if automated:
            env = dict(os.environ, **environment)
            env.pop("DBUS_SESSION_BUS_ADDRESS", None)
            status = subprocess.call(command, env=env)
        else:
            # KDE's D-Bus helpers can outlive Dolphin and rewrite the temporary
            # home. Wait for the whole transient service before removing it.
            (home / "config/kded6rc").write_text(
                "[Module-kded_plasma_welcome]\nautoload=false\n"
            )
            for key in (
                "XDG_SESSION_TYPE",
                "XDG_CURRENT_DESKTOP",
                "WAYLAND_DISPLAY",
                "DISPLAY",
            ):
                if key in os.environ:
                    environment[key] = os.environ[key]
            status = subprocess.call(
                [
                    "systemd-run",
                    "--user",
                    "--quiet",
                    "--collect",
                    "--wait",
                    "--pipe",
                    "--property=TimeoutStopSec=5s",
                    f"--working-directory={tmp}",
                    "env",
                    "-u",
                    "DBUS_SESSION_BUS_ADDRESS",
                    *(f"{key}={value}" for key, value in environment.items()),
                    *command,
                ]
            )
    if status:
        raise SystemExit(status)
    print("PASS for identity, dispatch and temporary directory cleanup.")
    if not automated:
        print("Review visual observations separately.")


if __name__ == "__main__":
    main()
