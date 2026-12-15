#!/usr/bin/env python3
"""LINST M0. Compare Dolphin icons without changing MIME registrations or defaults."""

import errno
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile


def references():
    # Reuse the earlier blue circle and orange diamond if still installed.
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    icons = data / "icons/hicolor/scalable/mimetypes"
    shapes = [("blue.linstprobe", "application/x-linst-m0-shapes-blue"),
              ("orange.linstprobe", "application/x-linst-m0-shapes-orange")]
    if all((data / "mime" / (mime + ".xml")).is_file() and
           (icons / (mime.replace("/", "-") + ".svg")).is_file()
           for _, mime in shapes):
        return shapes
    return [("pdf", "application/pdf"), ("zip", "application/zip")]


def sample(path, mime=None):
    # Identical, non-executable bytes. Only the two candidates get an attribute.
    path.write_bytes(b'{"version":1,"installId":"icon-test"}\n')
    key = "user.mime_type"
    if mime:
        os.setxattr(path, key, mime.encode("ascii"), os.XATTR_CREATE)
    try:
        actual = os.getxattr(path, key)
    except OSError as exc:
        if exc.errno != errno.ENODATA:
            raise
        actual = None
    if actual != (mime.encode("ascii") if mime else None):
        raise SystemExit(f"Unexpected attribute on {path.name}: {actual!r}")
    print(f"{path.name}  {key} = {mime or 'absent'}")


def main():
    if (sys.platform != "linux" or os.geteuid() == 0 or not sys.stdin.isatty()
            or "KDE" not in os.getenv("XDG_CURRENT_DESKTOP", "").split(":")
            or not shutil.which("dolphin")):
        raise SystemExit("Run in Konsole on Fedora KDE as your regular user.")

    print("LINST M0 Dolphin user.mime_type v1")
    subprocess.run(["dolphin", "--version"], check=True)
    with tempfile.TemporaryDirectory(prefix="linst-xattr-", dir=Path.home()) as folder:
        print(f"Temporary folder: {folder}")
        root = Path(folder)
        sample(root / "Control.linstapp")
        for app, (suffix, mime) in zip(("GIMP", "Inkscape"), references()):
            sample(root / f"{app}.linstapp", mime)
            sample(root / f"Reference-{app}.{suffix}")

        print("Read-back passed. Compare each app with its reference and Control.")
        print("Look only. Do not open files or add anything to this temporary folder.")
        subprocess.Popen(["dolphin", folder], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
        input("After capturing the view, close the test tab and press Enter to clean up. ")
    print("Temporary folder removed.")


def interrupt(*_):
    raise KeyboardInterrupt


if __name__ == "__main__":
    signal.signal(signal.SIGHUP, interrupt)
    signal.signal(signal.SIGTERM, interrupt)
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("Stopped.")
    except OSError as exc:
        sys.exit(f"Probe error: {exc}")
