"""Headless Linux checks. Run inside a fresh LINST test container only."""

import os
import platform
import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from linst.applications.registry import open_registry


class LinuxChecks(unittest.TestCase):
    def test_distro_bindings(self):
        import cryptography
        import gi

        gi.require_version("Gtk", "4.0")
        from gi.repository import Gtk

        print(
            f"GTK {Gtk.get_major_version()}.{Gtk.get_minor_version()}, "
            f"PyGObject {gi.__version__}, cryptography {cryptography.__version__}"
        )
        self.assertEqual(Gtk.get_major_version(), 4)

    def test_flatpak_release_cli(self):
        import base64
        import json

        from linst.manifest import MIME_XML

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / ".local/share"
            (root / "run").mkdir(mode=0o700)
            env = dict(
                os.environ,
                HOME=tmp,
                TMPDIR=tmp,
                XDG_RUNTIME_DIR=str(root / "run"),
                XDG_CONFIG_HOME=str(root / ".config"),
                XDG_CACHE_HOME=str(root / ".cache"),
                FLATPAK_USER_DIR=str(data / "flatpak"),
                XDG_DATA_HOME=str(data),
                LINST_TEST_PROFILE=str(root / "test-keys"),
                LC_ALL="C",
            )

            # This disposable container has no system bus. Give the fixture commands
            # their own D-Bus instance. Never mount or connect to a host bus.
            bus = subprocess.Popen(
                ["dbus-daemon", "--session", "--nofork", "--print-address=1"],
                env=env,
                stdout=subprocess.PIPE,
                text=True,
            )
            self.addCleanup(bus.stdout.close)
            self.addCleanup(bus.wait, timeout=5)
            self.addCleanup(bus.terminate)
            address = bus.stdout.readline().strip()
            self.assertTrue(address.startswith("unix:"), address)
            env["DBUS_SYSTEM_BUS_ADDRESS"] = address

            def cmd(*args, code=0):
                if args[0] == "flatpak" and args[1] in {"install", "uninstall"}:
                    args = ("dbus-run-session", "--", *args)
                proc = subprocess.run(
                    args,
                    cwd=root,
                    env=env,
                    capture_output=True,
                    check=False,
                    text=True,
                    timeout=30,
                )
                self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
                return proc.stdout

            def cli(*args, code=0):
                response = json.loads(
                    cmd(
                        sys.executable, "-m", "linst.packer", *args, "--json", code=code
                    )
                )
                self.assertEqual(response["ok"], code == 0, response)
                return response

            app = "org.example.FieldNotes"
            arch = platform.machine()
            (root / "app/files/bin").mkdir(parents=True)
            (root / "app/export").mkdir()
            (root / "app/metadata").write_text(
                f"[Application]\nname={app}\nruntime=org.example.Platform/{arch}/1\n"
                f"sdk=org.example.Sdk/{arch}/1\ncommand=field-notes\n"
            )
            binary = root / "app/files/bin/field-notes"
            binary.write_text("#!/bin/sh\nexit 0\n")
            binary.chmod(0o755)
            cmd("flatpak", "build-export", "repo", "app", "stable")
            cmd("flatpak", "build-bundle", "repo", "example.flatpak", app, "stable")
            (root / "icon.png").write_bytes(
                base64.b64decode(
                    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
                )
            )
            cli("init-key")
            cli(
                "init",
                "--id",
                app,
                "--name",
                "Field Notes",
                "--version",
                "1.0",
                "--icon",
                "icon.png",
                "--publisher",
                "Example Studio",
            )
            cli("add", "--flatpak", "example.flatpak", "--arch", "arm64")
            project = root / "linst-project.json"
            original = project.read_bytes()
            cli("add", "--flatpak", "example.flatpak", "--arch", "arm64", code=3)
            self.assertEqual(project.read_bytes(), original)
            cli("validate")
            package = root / "example.linst"
            cli("build", "--signer", "test", "--output", package.name)
            self.assertEqual(cli("inspect", package.name)["signature"], "unverified")
            result = cli("verify", package.name, "--trust", "test")
            self.assertEqual(result["signature"], "LINST test signer")
            self.assertNotIn(tmp, json.dumps(result))
            self.assertEqual(
                result["manifest"]["payloads"][0]["ref"], f"app/{app}/{arch}/stable"
            )
            packages = data / "mime/packages"
            packages.mkdir(parents=True, exist_ok=True)
            (packages / "linst.xml").write_text(MIME_XML)
            cmd("update-mime-database", str(data / "mime"))
            for name in ("example.linst", "renamed"):
                if name != package.name:
                    package = package.rename(root / name)
                result = cmd("gio", "info", "-a", "standard::content-type", name)
                self.assertIn("standard::content-type: application/x-linst", result)
                preview = cli("preview", name, "--trust", "test")
                self.assertEqual(preview["selected"]["backend"], "flatpak")
            display = (
                "dbus-run-session",
                "--",
                "xvfb-run",
                "-a",
                "env",
                "GDK_BACKEND=x11",
                "GSK_RENDERER=cairo",
                "GTK_A11Y=none",
                sys.executable,
            )
            print(
                cmd(
                    *display, str(Path(__file__).resolve()), "--gtk-smoke", str(package)
                ).strip()
            )
            print(
                cmd(*display, "/tmp/tests/unit/preview_probe.py", str(package)).strip()
            )
            # Seed a synthetic platform in the isolated user installation. No runtime
            # is exported to a LINST package. The inert fixture has no launchable runtime.
            (root / "platform/usr/share").mkdir(parents=True)
            (root / "platform/files").mkdir()
            (root / "platform/export").mkdir()
            (root / "platform/usr/share/fixture").write_text("test runtime")
            (root / "platform/metadata").write_text(
                f"[Runtime]\nname=org.example.Platform\nruntime=org.example.Platform/{arch}/1\n"
                f"sdk=org.example.Sdk/{arch}/1\n"
            )
            cmd(
                "flatpak",
                "build-export",
                "--runtime",
                "--files=usr",
                "repo",
                "platform",
                "1",
            )
            cmd(
                "flatpak",
                "build-bundle",
                "--runtime",
                "repo",
                "fixture.flatpak",
                "org.example.Platform",
                "1",
            )
            cmd(
                "flatpak",
                "install",
                "--user",
                "--noninteractive",
                "--bundle",
                "fixture.flatpak",
            )
            # Force the install path to use only verified staged package members.
            (root / "example.flatpak").unlink()
            registry = data / "linst/linst.db"
            with open_registry(registry, create=True):
                pass
            installer = (
                "dbus-run-session",
                "--",
                sys.executable,
                "-m",
                "linst.installer",
                package.name,
            )
            self.assertFalse(json.loads(cmd(*installer))["installed"])
            print(
                cmd(
                    *display,
                    "/tmp/tests/unit/preview_probe.py",
                    "--dialog",
                    str(package),
                ).strip()
            )
            installed = json.loads((root / "install-receipt.json").read_text())
            self.assertTrue(installed["installed"])
            self.assertTrue(installed["desktopPending"])
            cmd(*installer, "--yes", code=1)
            with open_registry(registry) as db:
                (row,) = db.installations()
                self.assertEqual(row.install_id, installed["installId"])
                self.assertEqual(row.target, f"app/{app}/{arch}/stable")
                self.assertEqual(db.pending_installs(), [])
            print(
                "GTK close and Cancel left no app or intent. Install verified, one ownership record, repeat refused."
            )
            ref = f"app/{app}/{arch}/stable"
            self.assertEqual(
                cmd("flatpak", "info", "--user", "--show-ref", ref).strip(), ref
            )
            self.exercise_installed(root, cmd, registry, ref)
            print("Isolated user Flatpak install and uninstall verified.")
            self.exercise_shared_copy(root, cmd, installer, registry, app)
            self.exercise_interrupted_installs(root, cmd, package, ref)
            package.write_bytes(package.read_bytes() + b"x")
            cli("verify", package.name, "--trust", "test", code=4)
            print(
                "Local Flatpak signed, verified, detected with and without extension. Tampered copy refused."
            )

    def exercise_interrupted_installs(self, root, cmd, package, ref):
        """Terminate only a child installing the inert local test build."""
        import json

        self.assertEqual(ref, f"app/org.example.FieldNotes/{platform.machine()}/stable")
        # A separate registry per case. The FLATPAK_USER_DIR remains the
        # fixture's existing installation with its pre-seeded platform.
        cmd("flatpak", "uninstall", "--user", "--noninteractive", ref)
        worker = """
import os,sys
from pathlib import Path
from unittest.mock import patch
from linst import installer
from linst.applications.registry import Registry,open_registry
from linst.backends import flatpak

if os.getuid()!=10001 or not Path.home().is_relative_to("/tmp"):
    sys.exit("Disposable image required")
with open_registry(create=True):
    pass
def stop(*args,**kwargs):
    os._exit(73)
owner,method={"reserved":(flatpak,"install"),"installed":(Registry,"complete_install"),
              "transaction":(Registry,"record_install")}[sys.argv[1]]
with patch.object(owner,method,stop):
    installer.process(Path(sys.argv[2]),yes=True)
"""
        for stage in ("reserved", "installed", "transaction"):
            prefix = (
                "dbus-run-session",
                "--",
                "env",
                f"XDG_DATA_HOME={root / stage}",
                sys.executable,
            )
            cmd(*prefix, "-c", worker, stage, package.name, code=73)
            if stage != "reserved":
                self.assertEqual(
                    cmd("flatpak", "info", "--user", "--show-ref", ref).strip(), ref
                )
            else:
                cmd("flatpak", "info", "--user", "--show-ref", ref, code=1)

            def status(prefix=prefix):
                return json.loads(
                    cmd(*prefix, "-m", "linst.applications.status", "--json")
                )

            first = status()
            self.assertEqual(first["installations"], [])
            (attempt,) = first["unfinishedInstalls"]
            self.assertEqual(attempt["target"], ref)
            self.assertNotIn("token", attempt)
            self.assertFalse((root / "Applications" / attempt["launcher"]).exists())
            cmd(*prefix, "-m", "linst.installer", package.name, "--yes", code=1)
            self.assertEqual(status(), first)
            if stage != "reserved":
                cmd("flatpak", "uninstall", "--user", "--noninteractive", ref)
                self.assertEqual(status(), first)
            print("Interrupted", stage, "one intent, zero ownership, retry refused.")

    def native_inventory(self, cmd, record):
        import json

        from linst.applications.removal import Inventory

        code = """
import sys,json
from dataclasses import asdict
from linst.applications.registry import open_registry
from linst.backends.flatpak import inventory
with open_registry() as db:
    print(json.dumps(asdict(inventory(db.get(sys.argv[1])))))
"""
        data = json.loads(cmd(sys.executable, "-c", code, record.install_id))
        for name in ("other_copies", "snapshot_ids"):
            data[name] = tuple(data[name])
        return Inventory(**data)

    def remove_fixture(self, db, cmd, shown):
        from linst.backends.flatpak import uninstall_confirmed

        self.assertEqual(shown.record.app_id, "org.example.FieldNotes")
        return uninstall_confirmed(
            db,
            shown,
            read=lambda row: self.native_inventory(cmd, row),
            run=lambda *args: cmd("flatpak", *args),
        )

    def exercise_shared_copy(self, root, cmd, installer, registry, app):
        """Manage stable only. An independently installed beta must keep its data."""
        from linst.applications.launcher import publish
        from linst.applications.removal import Inventory, confirm, plan
        from linst.applications.unmanage import unmanage

        folder = root / "Applications"
        trash = root / ".local/share/Trash"
        arch = platform.machine()
        stable = f"app/{app}/{arch}/stable"
        beta = f"app/{app}/{arch}/beta"
        cmd(*installer, "--yes")
        cmd("flatpak", "build-export", "repo", "app", "beta")
        cmd("flatpak", "build-bundle", "repo", "beta.flatpak", app, "beta")
        cmd(
            "flatpak",
            "install",
            "--user",
            "--noninteractive",
            "--bundle",
            "beta.flatpak",
        )
        marker = root / ".var/app" / app / "data/shared"
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("shared")
        with open_registry(registry) as db:
            (row,) = db.installations()
            self.assertEqual(row.target, stable)

            def inventory():
                for ref in (stable, beta):
                    self.assertEqual(
                        cmd("flatpak", "info", "--user", "--show-ref", ref).strip(), ref
                    )
                result = self.native_inventory(cmd, row)
                self.assertEqual(
                    result,
                    Inventory(
                        "flatpak", "user", stable, None, other_copies=("user:" + beta,)
                    ),
                )
                return result

            requested = db.request_removal(row)
            shown = plan(requested, inventory())
            self.assertFalse(shown.delete_data)
            confirm(db, shown, inventory(), approved=True)
            cleanup = self.remove_fixture(db, cmd, shown)
            self.assertEqual(
                cmd("flatpak", "info", "--user", "--show-ref", beta).strip(), beta
            )
            cmd("flatpak", "info", "--user", "--show-ref", stable, code=1)
            self.assertEqual(marker.read_text(), "shared")
            db.finish_cleanup(cleanup)
        cmd(*installer, "--yes", code=1)
        with open_registry(registry) as db:
            self.assertFalse(db.installations())
            self.assertFalse(db.pending_installs())
        # Retire the externally installed fixture from the private test home.
        cmd("flatpak", "uninstall", "--user", "--noninteractive", beta)
        cmd(*installer, "--yes")
        with open_registry(registry) as db:
            (row,) = db.installations()
            path = publish(folder, row, association_ready=lambda _: True)
            pending = db.request_removal(row)
            self.assertFalse(unmanage(db, pending, folder, trash, approved=False))
            self.assertTrue(path.is_file())
            self.assertTrue(unmanage(db, pending, folder, trash, approved=True))
            self.assertFalse(path.exists())
            self.assertFalse(db.installations())
        self.assertEqual(
            cmd("flatpak", "info", "--user", "--show-ref", stable).strip(), stable
        )
        self.assertEqual(marker.read_text(), "shared")
        print(
            "Shared beta and data preserved. Outside install refused. Unmanage kept stable and its data."
        )

    def exercise_installed(self, root, cmd, registry, ref):
        """One synthetic target in a disposable, offline user installation."""
        from linst.applications.desktop import registrations
        from linst.applications.launcher import publish, trash_matches
        from linst.applications.removal import Inventory, review
        from linst.applications.unmanage import cleanup_launcher
        from linst.applications.watcher import Observer

        data = root / ".local/share"
        folder = root / "Applications"
        folder.mkdir(mode=0o700)
        trash = data / "Trash"
        app = "org.example.FieldNotes"
        self.assertEqual(ref, f"app/{app}/{platform.machine()}/stable")
        apps = data / "applications"
        apps.mkdir(parents=True, exist_ok=True)
        handler = apps / "linst-test-launch.desktop"
        rules = data / "mime/packages/linst-launchers.xml"
        marker = root / ".var/app" / app / "data/fixture"
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("remove this fixture")
        doc = root / "Documents" / "saved.txt"
        doc.parent.mkdir(exist_ok=True)
        doc.write_text("keep this document")
        with open_registry(registry) as db:
            (row,) = db.installations()
            xml, entry, types = registrations(
                [row], exact=True, executable="/usr/bin/true"
            )
            rules.write_bytes(xml)
            handler.write_text(entry)
            cmd("desktop-file-validate", str(handler))
            cmd("update-desktop-database", str(apps))
            cmd("update-mime-database", str(data / "mime"))
            kind = types[row.install_id]

            def ready(current):
                return (
                    handler.name
                    in cmd("gio", "mime", types[current.install_id]).splitlines()[0]
                )

            launcher = publish(folder, row, association_ready=ready)
            self.assertIn(
                "standard::content-type: " + kind,
                cmd("gio", "info", "-a", "standard::content-type", str(launcher)),
            )
            check = (
                sys.executable,
                "-m",
                "linst.applications.launch",
                "--check",
                str(launcher),
            )
            self.assertEqual(cmd(*check).strip(), ref)
            with Observer(db, folder, trash) as observer:
                self.assertEqual(observer.reconcile(row.install_id), "present")
                cmd("gio", "trash", str(launcher))
                self.assertEqual(observer.reconcile(row.install_id), "requested")
                cmd(*check, code=1)

                def inventory():
                    self.assertEqual(
                        cmd("flatpak", "info", "--user", "--show-ref", ref).strip(), ref
                    )
                    self.assertEqual(
                        cmd("flatpak", "list", "--app", "--columns=application")
                        .splitlines()
                        .count(app),
                        1,
                    )
                    result = self.native_inventory(cmd, row)
                    self.assertEqual(result, Inventory("flatpak", "user", ref, None))
                    return result

                shown = review(
                    observer,
                    row.install_id,
                    inventory=lambda _: inventory(),
                    ask=lambda _: True,
                )
                self.assertTrue(shown.delete_data)
                cleanup = self.remove_fixture(db, cmd, shown)
                self.assertNotIn(
                    app,
                    cmd("flatpak", "list", "--user", "--app", "--columns=application"),
                )
                self.assertFalse(self.native_inventory(cmd, row).present)
                self.assertFalse(marker.exists())
                self.assertEqual(doc.read_text(), "keep this document")
                (target,) = trash_matches(trash, launcher, row.install_id)
                cleanup_launcher(folder, trash, cleanup)
                self.assertFalse(target.exists())
                self.assertFalse(
                    (trash / "info" / (target.name + ".trashinfo")).exists()
                )
                rules.unlink()
                handler.unlink()
                cmd("update-desktop-database", str(apps))
                cmd("update-mime-database", str(data / "mime"))
                db.finish_cleanup(cleanup)
                self.assertFalse(db.installations())
                print(
                    "Verified launcher resolution, Trash request, confirmed fixture purge and document retention."
                )

    def test_portable_content_lab(self):
        from desktop_lab import build

        with TemporaryDirectory() as tmp:
            archive = Path(tmp) / "check-content.pyz"
            build(Path(__file__).resolve().parents[2], archive)
            run = subprocess.run(
                [sys.executable, "-I", str(archive), "--self-test"],
                check=False,
                capture_output=True,
                timeout=40,
                text=True,
            )
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            print(run.stdout.strip())
            self.assertIn("Orbit.linstapp resolved once to Circle", run.stdout)
            self.assertIn("Diamond.linstapp resolved once to Diamond", run.stdout)
            self.assertIn(
                "PASS for identity, dispatch and temporary directory cleanup.",
                run.stdout,
            )

    def test_content_rules_scale_and_cleanup(self):
        import time
        from dataclasses import replace
        from uuid import uuid4

        from test_registry import FLATPAK

        from linst.applications.desktop import SHARED, registrations
        from linst.applications.launcher import encode
        from linst.manifest import MIME_XML

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / ".local/share"
            mime = data / "mime"
            packages = mime / "packages"
            apps = data / "applications"
            packages.mkdir(parents=True)
            apps.mkdir()
            env = dict(
                os.environ,
                HOME=tmp,
                XDG_DATA_HOME=str(data),
                XDG_CONFIG_HOME=str(root / ".config"),
                LC_ALL="C",
            )

            def cmd(*args):
                return subprocess.check_output(
                    args, env=env, text=True, timeout=12
                ).strip()

            (packages / "linst.xml").write_text(MIME_XML)
            handler = apps / "linst-trial.desktop"
            rules = packages / "launchers.xml"
            with open_registry(root / "db/linst.db", create=True) as db:
                seed = db.record_install(**FLATPAK)
            rows = [
                replace(seed, install_id=str(uuid4()), launcher=f"Entry {i}.linstapp")
                for i in range(100)
            ]

            def refresh(records):
                xml, desktop, types = registrations(
                    records, content=True, executable="/usr/bin/true"
                )
                rules.write_bytes(xml)
                handler.write_text(desktop)
                cmd("desktop-file-validate", str(handler))
                start = time.monotonic()
                cmd("update-mime-database", str(mime))
                cmd("update-desktop-database", str(apps))
                elapsed = (time.monotonic() - start) * 1000
                print(
                    f"Content rules {len(records)}: {len(xml)} XML bytes, rebuild {elapsed:.1f} ms"
                )
                return types

            def check(path, kind):
                result = cmd("gio", "info", "-a", "standard::content-type", str(path))
                self.assertEqual(
                    "standard::content-type: " + kind, result.splitlines()[-1].strip()
                )
                self.assertIn(handler.name, cmd("gio", "mime", kind).splitlines()[0])

            control = root / "Unknown.linstapp"
            control.write_bytes(encode(str(uuid4())))
            for row in rows:
                (root / row.launcher).write_bytes(encode(row.install_id))
            types = refresh(rows)
            check(control, SHARED)
            for row in rows:
                check(root / row.launcher, types[row.install_id])
            first = rows[0]
            moved = (root / first.launcher).rename(
                root / "Orbit [2026] + 100%.linstapp"
            )
            check(moved, types[first.install_id])
            remaining = refresh(rows[1:])
            check(moved, SHARED)
            check(root / rows[-1].launcher, remaining[rows[-1].install_id])
            self.assertNotIn(types[first.install_id], handler.read_text())
            self.assertNotIn(first.install_id, rules.read_text())
            self.assertNotIn(handler.name, cmd("gio", "mime", types[first.install_id]))
            refresh([])
            check(root / rows[-1].launcher, SHARED)
            check(moved, SHARED)
            self.assertTrue(control.exists())
            print(
                "Content: 100 full MIME matches, rename, one removal and full cleanup passed."
            )

    def test_launcher_timestamp_event(self):
        # Observe a disposable Orbit file with GIO. A repaint requires a desktop trial.
        from gi.repository import Gio, GLib

        with TemporaryDirectory() as tmp:
            orbit = Path(tmp) / "Orbit.linstapp"
            orbit.write_bytes(b"Circle")
            before = orbit.stat()
            loop = GLib.MainLoop()
            events = []

            def changed(monitor, file, other, event):
                if file.get_path() == str(orbit):
                    events.append(event.value_nick)
                    loop.quit()

            folder = Gio.File.new_for_path(tmp)
            monitor = folder.monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
            monitor.connect("changed", changed)
            deadline = GLib.timeout_source_new(3000)
            deadline.set_callback(lambda *_: loop.quit())
            deadline.attach(loop.get_context())
            try:
                with orbit.open("rb") as held:
                    new_time = before.st_mtime_ns + 1_000_000_000
                    os.utime(held.fileno(), ns=(before.st_atime_ns, new_time))
                    loop.run()
            finally:
                deadline.destroy()
                monitor.cancel()

            after = orbit.stat()
            self.assertTrue(os.path.samestat(before, after))
            self.assertEqual(after.st_mtime_ns, new_time)
            self.assertEqual(orbit.read_bytes(), b"Circle")
            self.assertTrue(events, "No GIO event for the timestamp change within 3s")
            print("Orbit first GIO event:", events[0])
            self.assertIn(
                events[0], {"attribute-changed", "changed", "changes-done-hint"}
            )

    def test_watcher_process_before_trash_exists(self):
        import json
        import select
        import time
        from urllib.parse import quote

        from test_registry import FLATPAK

        from linst.applications.launcher import publish

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / ".local/share"
            trash = data / "Trash"
            folder = root / "Applications"
            folder.mkdir(mode=0o700)
            env = dict(os.environ, HOME=tmp, XDG_DATA_HOME=str(data))
            registry = data / "linst/linst.db"
            with open_registry(registry, create=True) as db:
                row = db.record_install(**FLATPAK)
                path = publish(folder, row, association_ready=lambda _: True)
            args = [sys.executable, "-m", "linst.applications.watch"]
            self.assertFalse(trash.exists())
            with subprocess.Popen(
                args, env=env, stdout=subprocess.PIPE, bufsize=0
            ) as worker:
                seen = []

                def wait(status):
                    until = time.monotonic() + 5
                    while time.monotonic() < until:
                        ready, _, _ = select.select(
                            [worker.stdout], [], [], max(0, until - time.monotonic())
                        )
                        if not ready:
                            break
                        line = worker.stdout.readline()
                        self.assertTrue(line, seen)
                        event = json.loads(line)
                        self.assertEqual(event["installId"], row.install_id)
                        seen.append(event["status"])
                        if seen[-1] == status:
                            return
                    self.fail(f"Missing {status} in {seen}")

                try:
                    wait("present")
                    for folder in (trash / "files", trash / "info"):
                        folder.mkdir(mode=0o700, parents=True)
                    moved = path.rename(trash / "files" / "synthetic")
                    wait("review")
                    # Publish metadata after both initial coalescing timers expired.
                    time.sleep(1.25)
                    info = trash / "info/synthetic.trashinfo"
                    info.write_text(
                        f"[Trash Info]\nPath={quote(str(path))}\nDeletionDate=2026-12-15T12:00:00\n"
                    )
                    wait("requested")
                    pending = json.loads(
                        subprocess.check_output([*args, "--once"], env=env, timeout=5)
                    )
                    self.assertEqual(pending["status"], "pending")
                    moved.rename(path)
                    info.unlink()
                    wait("restored")
                finally:
                    worker.terminate()
                    try:
                        worker.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        worker.kill()
                        raise
                self.assertEqual(worker.returncode, 0)
                print("Watcher process with late Trash metadata:", seen)
            with open_registry(registry) as db:
                self.assertEqual(db.get(row.install_id).phase, "managed")

    def test_gio_trash_watcher(self):
        from gi.repository import GLib
        from test_registry import FLATPAK

        from linst.applications.launcher import publish, trash_matches
        from linst.applications.watcher import DirectoryWatch, Observer

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / ".local/share"
            trash = data / "Trash"
            folder = root / "Applications"
            for path in (folder, trash / "info", trash / "files"):
                path.mkdir(mode=0o700, parents=True)
            env = dict(os.environ, HOME=tmp, XDG_DATA_HOME=str(data))
            loop = GLib.MainLoop()
            observed = []

            def report(key, result):
                observed.append(result)
                if result in ("renamed", "requested", "restored"):
                    loop.quit()

            def wait_for(result):
                timer = GLib.timeout_source_new(4000)
                timer.set_callback(lambda *_: loop.quit())
                timer.attach(loop.get_context())
                try:
                    loop.run()
                finally:
                    timer.destroy()
                self.assertEqual(observed[-1], result, observed)

            with open_registry(root / "db" / "linst.db", create=True) as db:
                row = db.record_install(**FLATPAK)
                circle = publish(folder, row, association_ready=lambda _: True)
                with (
                    Observer(db, folder, trash) as observer,
                    DirectoryWatch(observer, report),
                ):
                    self.assertEqual(observed, ["present"])
                    orbit = circle.rename(folder / "Orbit Test.linstapp")
                    wait_for("renamed")
                    subprocess.run(["gio", "trash", str(orbit)], env=env, check=True)
                    wait_for("requested")
                    self.assertEqual(db.get(row.install_id).phase, "requested")
                    (target,) = trash_matches(trash, orbit, row.install_id)
                    target.rename(orbit)
                    (trash / "info" / (target.name + ".trashinfo")).unlink()
                    wait_for("restored")
                    self.assertEqual(db.get(row.install_id).phase, "managed")
                    print("GIO watcher:", observed)

    def test_registry_and_mime_rename(self):
        # Use fresh GIO processes. This does not observe an open file manager.
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "data"
            with patch.dict(
                os.environ,
                HOME=tmp,
                XDG_DATA_HOME=str(data),
                XDG_CONFIG_HOME=str(root / "config"),
                LC_ALL="C",
            ):
                self.check_rules(root, data)

    def check_rules(self, root, data):
        mime = data / "mime"
        packages = mime / "packages"
        apps = data / "applications"
        packages.mkdir(parents=True)
        apps.mkdir()
        handler = apps / "linst-test.desktop"
        specific = "application/x-linst-test-circle"
        fallback = "application/x-linst-test-shared"
        handler.write_text(
            "[Desktop Entry]\nType=Application\nName=LINST test\nExec=/usr/bin/true %f\n"
            f"NoDisplay=true\nMimeType={specific};{fallback};\n"
        )
        subprocess.run(["desktop-file-validate", handler], check=True)
        subprocess.run(["update-desktop-database", apps], check=True)

        def publish(record):
            # Synthetic records use fixed safe names. This is a fixture for the M0 rules.
            (packages / "linst-test.xml").write_text(
                '<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">\n'
                f'<mime-type type="{record.mime_type}"><comment>Circle</comment>'
                f'<glob pattern="{record.launcher}" weight="80"/></mime-type>\n'
                f'<mime-type type="{fallback}"><comment>Shared</comment>'
                '<glob pattern="*.linstapp" weight="50"/></mime-type>\n</mime-info>\n'
            )
            subprocess.run(["update-mime-database", mime], check=True)

        def expect(path, kind):
            info = subprocess.check_output(
                ["gio", "info", "-a", "standard::content-type", path], text=True
            )
            self.assertIn(
                f"standard::content-type: {kind}",
                [line.strip() for line in info.splitlines()],
            )
            default = subprocess.check_output(["gio", "mime", kind], text=True)
            self.assertIn(handler.name, default.splitlines()[0])

        with open_registry(create=True) as db:
            record = db.record_install(
                app_id="org.example.Circle",
                display_name="Circle",
                version="1",
                backend="flatpak",
                scope="user",
                target="app/org.example.Circle/aarch64/stable",
                launcher="Circle.linstapp",
                icon_key="circle",
                mime_type=specific,
            )
            publish(record)
            circle = root / record.launcher
            circle.write_text(record.install_id)
            expect(circle, specific)
            orbit = circle.rename(root / "Orbit.linstapp")
            expect(orbit, fallback)
            renamed = db.rename(record, orbit.name)
            self.assertEqual(renamed.install_id, orbit.read_text())
            self.assertTrue(renamed.desktop_pending)
            publish(renamed)
            expect(orbit, specific)
            circle.write_text("unmanaged")
            expect(circle, fallback)


def exercise_dialogs(package):
    """Run on a private X display, never pass simulated approval to the installer."""
    from gi.repository import GLib

    from linst import container, dialog, signing
    from linst.applications.removal import Inventory, plan
    from linst.arch import select

    def choose(prompt, action, expected, before=None):
        fired = []

        def press():
            if not prompt.window.get_mapped():
                return True
            fired.append(True)
            if before is not None:
                try:
                    before()
                except (ValueError, OSError, RuntimeError) as exc:
                    fired.append(exc)
                    prompt.window.close()
                    return False
            if action == "close":
                prompt.window.close()
            else:
                getattr(prompt, action).emit("clicked")
            return False

        timer = GLib.timeout_source_new(40)
        timer.set_callback(lambda *_: press())
        timer.attach(prompt.loop.get_context())
        try:
            answer = prompt.run()
            if len(fired) > 1:
                raise fired[-1]
            if answer is not expected or not fired:
                raise RuntimeError(f"Unexpected result from {action}")
            return answer
        finally:
            timer.destroy()

    with container.staged(package, signing.public()) as (manifest, root):
        item = select(
            manifest, platform.freedesktop_os_release()["ID"], platform.machine()
        )
        preview = dialog.installation(manifest, item, root, preview=True)
        if (
            preview.accept is not None
            or preview.values["Signed by"].get_text() != signing.LABEL
            or preview.values["Application ID"].get_text() != manifest["id"]
            or preview.values["Target"].get_text() != item["ref"]
        ):
            raise RuntimeError("Invalid preview controls")
        choose(preview, "close", None)
        for action, value in (("cancel", False), ("accept", True)):
            prompt = dialog.installation(manifest, item, root)
            if prompt.values["Backend signature"].get_text() != "Unchecked":
                raise RuntimeError("Incorrect backend trust label")
            choose(prompt, action, value)
    with (
        TemporaryDirectory() as tmp,
        open_registry(Path(tmp) / "db" / "linst.db", create=True) as db,
    ):
        row = db.record_install(
            app_id="org.example.Demo",
            display_name="Example",
            version="1",
            backend="snap",
            scope="system",
            target="example",
            store_id="S" * 32,
            icon_key="example",
            mime_type="application/x-linst-app",
            launcher="Example.linstapp",
        )
        row = db.request_removal(row)
        shown = plan(
            row,
            Inventory("snap", "system", row.target, row.store_id, snapshot_ids=(2, 9)),
        )
        for action, value in (("close", None), ("cancel", False), ("accept", True)):
            prompt = dialog.removal(shown)
            if (
                prompt.values["Snapshot sets"].get_text() != "2, 9"
                or prompt.values["Scope"].get_text() != "All accounts"
            ):
                raise RuntimeError("Missing removal warning")
            choose(prompt, action, value)
            if db.get(row.install_id) != row:
                raise RuntimeError("Dialog changed registry without a controller")
    print("GTK preview, install choices and removal choices verified.")
    # Drive a separate synthetic installation through the real review controller.
    # This never calls a backend, including on the simulated affirmative answer.
    from linst.applications.launcher import publish, trash_matches
    from linst.applications.removal import review
    from linst.applications.watcher import Observer

    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        folder = base / "Applications"
        folder.mkdir(mode=0o700)
        trash = base / "data/Trash"
        trash.parent.mkdir(mode=0o700)
        with (
            open_registry(base / "db/linst.db", create=True) as db,
            Observer(db, folder, trash) as observer,
        ):
            row = db.record_install(
                app_id="org.example.Dialog",
                display_name="Dialog test",
                version="1",
                backend="flatpak",
                scope="user",
                target=f"app/org.example.Dialog/{platform.machine()}/stable",
                icon_key="sample",
                mime_type="application/x-linst-app",
                launcher="Dialog.linstapp",
            )
            key = row.install_id
            path = publish(folder, row, association_ready=lambda _: True)
            if observer.reconcile(key) != "present":
                raise RuntimeError("Missing original launcher")

            def move():
                subprocess.run(
                    ["gio", "trash", str(path)],
                    check=True,
                    timeout=5,
                    env=dict(os.environ, HOME=tmp, XDG_DATA_HOME=str(trash.parent)),
                )
                if observer.reconcile(key) != "requested":
                    raise RuntimeError("Missing Trash request")

            def restore():
                (target,) = trash_matches(trash, path, key)
                target.rename(path)
                (trash / "info" / (target.name + ".trashinfo")).unlink()

            def ask(action, expected, before=None):
                return review(
                    observer,
                    key,
                    inventory=lambda _: Inventory("flatpak", "user", row.target, None),
                    ask=lambda shown: choose(
                        dialog.removal(shown), action, expected, before
                    ),
                )

            move()
            if ask("close", None) is not None or observer.reconcile(key) != "pending":
                raise RuntimeError("Dismissal lost the request")
            if (
                ask("cancel", False) is not None
                or observer.reconcile(key) != "awaiting-restore"
            ):
                raise RuntimeError("Explicit cancel did not pause the request")
            restore()
            if observer.reconcile(key) != "restored":
                raise RuntimeError("Could not resume after cancellation")
            move()
            if (
                ask("accept", True, restore) is not None
                or db.get(key).phase != "managed"
            ):
                raise RuntimeError("A stale prompt advanced a restored launcher")
            move()
            if ask("accept", True) is None or db.get(key).phase != "purging":
                raise RuntimeError("Fresh approval was lost")
            print(
                "GTK handoff: dismissed, cancelled, restored during approval, fresh approval. Backend calls: zero."
            )


def main():
    if sys.argv[1:2] == ["--gtk-smoke"]:
        exercise_dialogs(Path(sys.argv[2]))
        return 0
    distro, version = sys.argv[1:]
    release = platform.freedesktop_os_release()
    print(
        release["PRETTY_NAME"],
        platform.machine(),
        "Python",
        platform.python_version(),
        "SQLite",
        sqlite3.sqlite_version,
    )
    if (release["ID"], release["VERSION_ID"], platform.machine()) != (
        distro,
        version,
        "aarch64",
    ):
        sys.exit("Unexpected distribution, release or CPU architecture")
    if os.getuid() == 0:
        sys.exit("Expected an unprivileged test user")
    Path.home().mkdir(mode=0o700, exist_ok=True)
    if distro == "fedora" and os.getenv("LINST_DOLPHIN_TRIAL") in {"1", "2"}:
        counts = (
            ("1", "2", "100") if os.getenv("LINST_DOLPHIN_TRIAL") == "2" else ("1",)
        )
        for count in counts:
            subprocess.run(
                [
                    "dbus-run-session",
                    "--",
                    "xvfb-run",
                    "-a",
                    sys.executable,
                    "tests/unit/dolphin_probe.py",
                ],
                check=True,
                timeout=85,
                env=dict(os.environ, LINST_CONTENT_COUNT=count),
            )
    suite = unittest.defaultTestLoader.discover("tests/unit")
    if not suite.countTestCases():
        sys.exit("No unit tests discovered")
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(LinuxChecks))
    return int(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
