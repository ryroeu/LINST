"""Optional container-only Dolphin X11 trial. No host files, displays or input."""

import os
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import ImageGrab
from test_registry import FLATPAK

from linst.applications.desktop import registrations
from linst.applications.launcher import publish
from linst.applications.registry import open_registry
from linst.applications.watcher import Observer

BLUE = (20, 100, 221)
GREEN = (20, 131, 74)


def command(*args):
    return subprocess.check_output(args, text=True, timeout=15).strip()


def observe(stage):
    # The private X server displays one Dolphin window with one entry.
    frame = ImageGrab.grab(xdisplay=os.environ["DISPLAY"])
    colors = frame.getcolors(maxcolors=frame.width * frame.height)
    counts = {rgb: n for n, rgb in colors}
    blue, green = counts.get(BLUE, 0), counts.get(GREEN, 0)
    print(f"Dolphin {stage}: blue={blue} green={green}", flush=True)
    if blue >= 50 and green < 10:
        return "blue"
    if green >= 50 and blue < 10:
        return "green"
    raise RuntimeError(f"No unambiguous icon at {stage}")


def content_trial(folder, data, svg, handler):
    """Check ID dispatch with 1, 2 or 100 registrations and an unknown control."""
    from uuid import uuid4

    from test_registry import SNAP

    from linst.applications.launcher import encode, resolve

    count = int(os.environ["LINST_CONTENT_COUNT"])
    multiple = count > 1
    home = folder.parent
    with (
        open_registry(home / "db/linst.db", create=True) as db,
        Observer(db, folder, data / "Trash") as observer,
    ):
        row = db.record_install(**FLATPAK)
        key = row.install_id
        colors = {key: "#1464dd", "fallback": "#14834a"}
        if multiple:
            colors[db.record_install(**SNAP).install_id] = "#ee7923"
        # Register extra IDs for the scale trial, leaving the same three files visible.
        visible = db.installations()
        for i in range(2, count):
            app_id = f"org.example.Entry{i}"
            db.record_install(
                **(
                    FLATPAK
                    | {
                        "app_id": app_id,
                        "launcher": f"Entry {i}.linstapp",
                        "target": f"app/{app_id}/aarch64/stable",
                    }
                )
            )
        for name, color in colors.items():
            svg(
                "linst-" + name,
                f'<rect x="12" y="12" width="104" height="104" fill="{color}"/>',
            )

        def render():
            return registrations(
                db.installations(), content=True, executable="/usr/bin/python3"
            )

        def refresh():
            xml, desktop, types = render()
            apps = data / "applications"
            (data / "mime/packages/content.xml").write_bytes(xml)
            (apps / "linst-trial.desktop").write_text(
                desktop.replace(" %f", f" -I {handler} %f")
            )
            command("update-mime-database", str(data / "mime"))
            command("update-desktop-database", str(apps))
            command("kbuildsycoca6")
            return xml, desktop, types

        xml, desktop, types = refresh()
        for record in visible:
            publish(
                folder,
                record,
                association_ready=lambda current: (
                    "linst-trial.desktop"
                    in command("gio", "mime", types[current.install_id]).splitlines()[0]
                ),
            )
            if observer.reconcile(record.install_id) != "present":
                raise RuntimeError("Missing original")
        control = folder / "Control.linstapp"
        control.write_bytes(encode(str(uuid4())))

        def sample(stage, selected="Circle"):
            labels = {"Control": control.name}
            colors = {GREEN: "Control"}
            if key in types:
                colors[BLUE] = "Circle"
                labels["Circle"] = db.get(key).launcher
            orange = (238, 121, 35)
            if multiple and visible[1].install_id in types:
                colors[orange] = "Diamond"
                labels["Diamond"] = db.get(visible[1].install_id).launcher
            if sorted(p.name for p in folder.iterdir()) != sorted(labels.values()):
                raise RuntimeError("Unexpected launcher files")
            for path in sorted(folder.iterdir()):
                listing = command(
                    "gio",
                    "info",
                    "-a",
                    "standard::content-type,standard::fast-content-type",
                    str(path),
                )
                fields = dict(
                    item.strip().split(": ", 1)
                    for item in listing.splitlines()
                    if "content-type: " in item
                )
                expected = (
                    "application/x-linst-app"
                    if path == control
                    else types[resolve(db, folder, path).install_id]
                )
                print("Content", path.name, fields, flush=True)
                if fields["standard::content-type"] != expected:
                    raise RuntimeError("Wrong full MIME match")
            frame = ImageGrab.grab(xdisplay=os.environ["DISPLAY"])
            for rgb in {BLUE, orange} - colors.keys():
                if sum(p == rgb for p in frame.get_flattened_data()) >= 50:
                    raise RuntimeError("Removed icon still visible")
            centers = {}
            totals = {}
            for idx, rgb in enumerate(frame.get_flattened_data()):
                if rgb in colors:
                    name = colors[rgb]
                    x, y, n = totals.get(name, (0, 0, 0))
                    totals[name] = x + idx % frame.width, y + idx // frame.width, n + 1
            for name, (x, y, n) in totals.items():
                if n >= 100:
                    centers[name] = (x // n, y // n)
            print("Content", stage, "centers", centers, flush=True)
            if set(centers) != set(colors.values()):
                raise RuntimeError("Missing expected icon color")
            order = sorted(
                centers, key=lambda name: (centers[name][1] // 10, centers[name][0])
            )
            names = [labels[name] for name in order]
            if names != sorted(names):
                raise RuntimeError("Unexpected icon order")
            return centers[selected]

        manager = subprocess.Popen(["openbox", "--sm-disable"])
        time.sleep(1)
        dolphin = subprocess.Popen(["dolphin", "--new-window", str(folder)])
        try:
            time.sleep(4)
            before = (folder / row.launcher).stat()
            x, y = sample("initial")
            window = command(
                "xdotool",
                "search",
                "--onlyvisible",
                "--all",
                "--pid",
                str(dolphin.pid),
                "--class",
                "dolphin",
            )

            def select_icon(x, y):
                command("xdotool", "windowactivate", "--sync", window)
                command("xdotool", "mousemove", str(x), str(y))
                time.sleep(0.3)
                command("xdotool", "click", "1")
                time.sleep(0.5)

            def rename(x, y, name):
                select_icon(x, y)
                command("xdotool", "key", "F2")
                time.sleep(0.6)
                command("xdotool", "type", "--delay", "100", name)
                time.sleep(0.5)
                command("xdotool", "key", "Return")
                time.sleep(3)

            rename(x, y, "Orbit")
            orbit = folder / "Orbit.linstapp"
            if observer.reconcile(key) != "renamed" or render() != (
                xml,
                desktop,
                types,
            ):
                raise RuntimeError("Rename failed or registration changed")
            if (
                not os.path.samestat(before, orbit.stat())
                or before.st_mtime_ns != orbit.stat().st_mtime_ns
            ):
                raise RuntimeError("File identity or mtime changed")
            sample("renamed")
            command("xdotool", "key", "Return")
            time.sleep(3)
            if (home / "activation").read_text().splitlines() != [
                str(orbit)
            ] or resolve(db, folder, orbit).install_id != key:
                raise RuntimeError("Unexpected activation")
            print(
                "Content PASS",
                len(types),
                "managed, one control, F2, same mtime and rules, one Orbit receipt resolved to Circle",
                flush=True,
            )
            if count == 2:
                from linst.applications.launcher import trash_matches
                from linst.applications.unmanage import unmanage

                trash = data / "Trash"
                diamond = visible[1]
                before = (folder / diamond.launcher).stat()
                old_type = types[key]
                if not unmanage(db, db.get(key), folder, trash, approved=True):
                    raise RuntimeError("Fixture unmanage failed")
                (
                    data / "icons/hicolor/scalable/mimetypes" / f"linst-{key}.svg"
                ).unlink()
                xml, desktop, types = refresh()
                if (
                    orbit.exists()
                    or key in types
                    or "linst-trial.desktop" in command("gio", "mime", old_type)
                ):
                    raise RuntimeError("Removed registration survived")
                time.sleep(3)
                x, y = sample("after Circle cleanup", "Diamond")
                rename(x, y, "Amber")
                amber = folder / "Amber.linstapp"
                other = diamond.install_id
                if observer.reconcile(other) != "renamed" or render() != (
                    xml,
                    desktop,
                    types,
                ):
                    raise RuntimeError("Survivor rename failed")
                sample("after survivor rename", "Diamond")
                command("gio", "trash", str(amber))
                if observer.reconcile(other) != "requested":
                    raise RuntimeError("Missing removal request")
                (target,) = trash_matches(trash, amber, other)
                time.sleep(1)
                target.rename(amber)
                (trash / "info" / (target.name + ".trashinfo")).unlink()
                if (
                    observer.reconcile(other) != "restored"
                    or db.get(other).phase != "managed"
                ):
                    raise RuntimeError("Restore did not cancel removal")
                time.sleep(3)
                x, y = sample("after restore", "Diamond")
                if (
                    not os.path.samestat(before, amber.stat())
                    or before.st_mtime_ns != amber.stat().st_mtime_ns
                ):
                    raise RuntimeError("Identity or timestamp changed")
                select_icon(x, y)
                command("xdotool", "key", "Return")
                time.sleep(2)
                if (home / "activation").read_text().splitlines() != [
                    str(orbit),
                    str(amber),
                ] or resolve(db, folder, amber).install_id != other:
                    raise RuntimeError("Restored launcher dispatch failed")
                print(
                    "Survivor PASS: Circle cleaned, Diamond renamed Amber, trashed, restored, activated once",
                    flush=True,
                )
                last_type = types[other]
                if not unmanage(db, db.get(other), folder, trash, approved=True):
                    raise RuntimeError("Last unmanage failed")
                (
                    data / "icons/hicolor/scalable/mimetypes" / f"linst-{other}.svg"
                ).unlink()
                xml, desktop, types = refresh()
                shared = command("gio", "mime", "application/x-linst-app")
                if (
                    types
                    or db.installations()
                    or "linst-trial.desktop" in command("gio", "mime", last_type)
                    or "linst-trial.desktop" not in shared.splitlines()[0]
                ):
                    raise RuntimeError("Final registration cleanup failed")
                time.sleep(3)
                sample("after last cleanup", "Control")
                print(
                    "Last cleanup PASS: only shared handler and green control remain",
                    flush=True,
                )
        finally:
            manager.terminate()
            manager.wait(timeout=5)
            dolphin.terminate()
            dolphin.wait(timeout=5)


def run(home):
    data = home / ".local/share"
    folder = home / "Launchers"
    apps = data / "applications"
    packages = data / "mime/packages"
    icons = data / "icons/hicolor/scalable/mimetypes"
    for path in (folder, apps, packages, icons, home / "run", home / ".config"):
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.environ.update(
        HOME=str(home),
        XDG_DATA_HOME=str(data),
        XDG_CONFIG_HOME=str(home / ".config"),
        XDG_CACHE_HOME=str(home / ".cache"),
        XDG_RUNTIME_DIR=str(home / "run"),
        QT_QPA_PLATFORM="xcb",
        XDG_CURRENT_DESKTOP="KDE",
        QT_SCALE_FACTOR="1",
    )
    print(command("dolphin", "--version"), "X11 / Xvfb", flush=True)
    (packages / "shared.xml").write_text(
        '<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">'
        '<mime-type type="application/x-linst-app"><comment>LINST launcher</comment>'
        '<glob pattern="*.linstapp" weight="50"/><icon name="linst-fallback"/>'
        "</mime-type></mime-info>"
    )

    def svg(name, shape):
        (icons / (name + ".svg")).write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128">'
            + shape
            + "</svg>"
        )

    handler = home / "receipt"
    handler.write_text(
        "from pathlib import Path\nimport sys\n"
        'with (Path.home() / "activation").open("a") as out:\n'
        '    print(*sys.argv[1:], sep="\\n", file=out)\n'
    )

    if os.environ["LINST_DOLPHIN_TRIAL"] == "2":
        return content_trial(folder, data, svg, handler)

    def update(db):
        xml, desktop, expected = registrations(
            db.installations(), exact=True, executable="/usr/bin/python3"
        )
        # Test-only fixed receipt script on the non-executable tmpfs.
        desktop = desktop.replace(" %f", f" -I {handler} %f")
        (packages / "exact.xml").write_bytes(xml)
        (apps / "linst-trial.desktop").write_text(desktop)
        command("update-mime-database", str(data / "mime"))
        command("update-desktop-database", str(apps))
        command("kbuildsycoca6")
        return expected

    with open_registry(home / "db/linst.db", create=True) as db:
        row = db.record_install(**FLATPAK)
        key = row.install_id
        svg("linst-" + key, '<circle cx="64" cy="64" r="56" fill="#1464dd"/>')
        svg(
            "linst-fallback",
            '<rect x="12" y="12" width="104" height="104" fill="#14834a"/>',
        )
        expected = update(db)
        path = publish(
            folder,
            row,
            association_ready=lambda _: (
                "linst-trial.desktop"
                in command("gio", "mime", expected[key]).splitlines()[0]
            ),
        )
        with Observer(db, folder, data / "Trash") as observer:
            if observer.reconcile(key) != "present":
                raise RuntimeError("Cannot establish identity")
            manager = subprocess.Popen(["openbox", "--sm-disable"])
            time.sleep(1)
            dolphin = subprocess.Popen(["dolphin", "--new-window", str(folder)])
            try:
                time.sleep(4)
                if observe("initial") != "blue":
                    raise RuntimeError("Missing initial blue circle")
                windows = command(
                    "xdotool",
                    "search",
                    "--onlyvisible",
                    "--all",
                    "--pid",
                    str(dolphin.pid),
                    "--class",
                    "dolphin",
                ).splitlines()
                if len(windows) != 1:
                    raise RuntimeError(f"Expected one Dolphin window, found {windows}")
                command("xdotool", "windowactivate", "--sync", windows[0])
                frame = ImageGrab.grab(xdisplay=os.environ["DISPLAY"])
                points = [
                    (idx % frame.width, idx // frame.width)
                    for idx, rgb in enumerate(frame.get_flattened_data())
                    if rgb == BLUE
                ]
                x, y = [str(sum(axis) // len(axis)) for axis in zip(*points)]
                print("Dolphin selection at", x, y, flush=True)
                command("xdotool", "mousemove", x, y)
                time.sleep(0.3)
                command("xdotool", "click", "1")
                time.sleep(0.3)
                print(
                    "Selection focus",
                    command("xdotool", "getwindowfocus", "getwindowname"),
                    flush=True,
                )
                time.sleep(0.6)
                command("xdotool", "key", "--clearmodifiers", "F2")
                time.sleep(0.7)
                command("xdotool", "type", "--delay", "100", "Orbit")
                time.sleep(0.5)
                command("xdotool", "key", "Return")
                orbit = folder / "Orbit.linstapp"
                time.sleep(2)
                title = command("xdotool", "getwindowfocus", "getwindowname")
                print("Dolphin after F2:", title, flush=True)
                if title == "Change File Type — Dolphin":
                    if command("xdotool", "getwindowfocus", "getwindowpid") != str(
                        dolphin.pid
                    ):
                        raise RuntimeError("Unexpected dialog owner")
                    # Only the single synthetic file on this private X server.
                    command("xdotool", "key", "Return")
                    time.sleep(2)
                print(
                    "Dolphin F2 rename:", [p.name for p in folder.iterdir()], flush=True
                )
                if (
                    not orbit.is_file()
                    or path.exists()
                    or observer.reconcile(key) != "renamed"
                ):
                    raise RuntimeError("Unverified move")
                observe("before rule update")
                update(db)
                if expected[key] not in command(
                    "gio", "info", "-a", "standard::content-type", str(orbit)
                ):
                    raise RuntimeError("Missing updated MIME match")
                start = time.monotonic()
                for seconds in (3, 10, 20, 30):
                    time.sleep(max(0, start + seconds - time.monotonic()))
                    if observe(f"after {time.monotonic() - start:.1f}s") == "blue":
                        print(
                            "Dolphin result: blue before timestamp change. Skipped update."
                        )
                        return
                before = orbit.stat()
                with orbit.open("rb") as held:
                    os.utime(held.fileno(), ns=(before.st_atime_ns, before.st_mtime_ns))
                time.sleep(3)
                preserved = observe("3s after reapplying original times")
                after = orbit.stat()
                if (
                    not os.path.samestat(before, after)
                    or before.st_mtime_ns != after.st_mtime_ns
                ):
                    raise RuntimeError(
                        "Identity or mtime changed during preservation trial"
                    )
                print(
                    "Dolphin preserved mtime",
                    after.st_mtime_ns,
                    "ctime changed",
                    before.st_ctime_ns != after.st_ctime_ns,
                    flush=True,
                )
                if observer.reconcile(key) != "present":
                    raise RuntimeError("Lost marker during timestamp trial")
                if preserved == "blue":
                    print("Dolphin result: blue with original modification time.")
                    return
                with orbit.open("rb") as held:
                    os.utime(held.fileno(), ns=(before.st_atime_ns, time.time_ns()))
                time.sleep(3)
                after = observe("3s after timestamp change")
                if (
                    not os.path.samestat(before, orbit.stat())
                    or observer.reconcile(key) != "present"
                ):
                    raise RuntimeError("Lost identity during timestamp test")
                print("Dolphin result: after timestamp change", after, flush=True)
                if after != "blue":
                    raise RuntimeError("Stale after timestamp change")
                command("xdotool", "key", "Home", "Return")
                time.sleep(3)
                if (home / "activation").read_text().splitlines() != [str(orbit)]:
                    raise RuntimeError("Unexpected activation receipt")
                print("Dolphin activation: one Orbit.linstapp receipt", flush=True)
            finally:
                manager.terminate()
                manager.wait(timeout=5)
                dolphin.terminate()
                dolphin.wait(timeout=5)


if __name__ == "__main__":
    if os.environ.get("LINST_DOLPHIN_TRIAL") not in {"1", "2"} or os.getuid() != 10001:
        raise SystemExit("Only run inside the private Fedora trial container")
    with TemporaryDirectory() as tmp:
        run(Path(tmp))
