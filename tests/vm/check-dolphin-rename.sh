#!/usr/bin/env bash
# LINST M0. Temporarily adapt the disposable Shapes handler in the Fedora VM.
set -euo pipefail
umask 077
if [[ $EUID == 0 || ! -t 0 || $# != 1 ]]; then
    echo 'Usage in a regular guest terminal: bash check-dolphin-rename.sh ~/linst-shapes.RUN' >&2
    exit 1
fi
exec /usr/bin/python3 - "$1" 3<&0 <<'PY'
from pathlib import Path
import hashlib
import os
import re
import signal
import sys
import tempfile

home = Path.home()
lab = Path(sys.argv[1]).absolute()
if (lab.parent != home or not re.fullmatch(r"linst-shapes\.[a-zA-Z0-9_-]+", lab.name)
        or lab.is_symlink() or not lab.is_dir() or lab.stat().st_uid != os.getuid()):
    sys.exit("STOP. Use the original Shapes test directory.")
helper = lab / "open-shape.py"
backup = lab / "open-shape.v1.bak"
folder = lab / "Shapes"
data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share")
entry = data / "applications/linst-m0-shapes.desktop"
expected = "e32ccaa08a9dec1fbdd3ba161506e5ceeb0f4392c5a3ecf9db93baf8821c2ef2"

def regular(path):
    return not path.is_symlink() and path.is_file() and path.stat().st_uid == os.getuid()

if not regular(helper) or hashlib.sha256(helper.read_bytes()).hexdigest() != expected:
    sys.exit("STOP. Expected an unchanged v1 open-shape.py.")
if not regular(entry) or f"Exec=/usr/bin/python3 {helper} %f" not in entry.read_text().splitlines():
    sys.exit("STOP. This directory does not match the registered test handler.")
if os.path.lexists(backup) or folder.is_symlink() or not os.access("/usr/bin/kwrite", os.X_OK):
    sys.exit("STOP. Check the backup, Shapes directory or KWrite.")
# Bind the two known files for this short test only.
bindings = {}
for name, shape in (("Orbit.blue.linstprobe", "Circle"), ("Diamond.orange.linstprobe", "Diamond")):
    probe = folder / name
    if not regular(probe) or probe.read_bytes() != f"install-id={shape}\n".encode():
        sys.exit(f"STOP. Unexpected test file or marker: {probe}")
    if not regular(lab / f"{shape}-result.txt"):
        sys.exit("STOP. Missing test document.")

    st = probe.stat()
    bindings[shape] = (st.st_dev, st.st_ino)

with tempfile.NamedTemporaryFile(dir=lab, prefix="rename-", suffix=".txt", delete=False) as report:
    log = Path(report.name)
code = f"bindings = {bindings!r}\nlogname = {log.name!r}\n" + r'''from datetime import datetime, timezone
from pathlib import Path
import os
import sys

lab = Path(__file__).absolute().parent
if len(sys.argv) != 2:
    sys.exit("Expected one test file")
probe = Path(sys.argv[1])
if probe.parent != lab / "Shapes" or probe.is_symlink() or not probe.is_file():
    sys.exit("Unexpected file")
st = probe.stat()
if st.st_size > 64:
    sys.exit("Unexpected marker size")
known = {b"install-id=Circle\n": ("Circle", ".blue.linstprobe"),
         b"install-id=Diamond\n": ("Diamond", ".orange.linstprobe")}
shape, suffix = known.get(probe.read_bytes(), (None, None))
if not shape or bindings[shape] != (st.st_dev, st.st_ino) or not probe.name.endswith(suffix):
    sys.exit("Unexpected marker, file or suffix")
document = lab / f"{shape}-result.txt"
if document.is_symlink() or not document.is_file():
    sys.exit("Unexpected test document")
with (lab / logname).open("a") as out:
    print(datetime.now(timezone.utc).isoformat(), ascii(probe.name), "->", shape, document.name, file=out)
os.execv("/usr/bin/kwrite", ["kwrite", str(document)])
'''
compile(code, str(helper), "exec")
with tempfile.NamedTemporaryFile(dir=lab, mode="w", delete=False) as tmp:
    tmp.write(code)
staged = Path(tmp.name)
terminal = os.fdopen(3)
def stop(signum, frame):
    raise SystemExit(128 + signum)

for sig in (signal.SIGHUP, signal.SIGTERM):
    signal.signal(sig, stop)
try:
    os.link(helper, backup)
    try:
        os.replace(staged, helper)
        print(f"READY. In {folder} double-click Orbit.blue.linstprobe once.", flush=True)
        print("Cancel any chooser. After the result appears or 10 seconds pass, press Enter here.", flush=True)
        terminal.readline()
    finally:
        if not regular(backup) or hashlib.sha256(backup.read_bytes()).hexdigest() != expected:
            sys.exit(f"STOP. Cannot verify backup. Keep {lab} for review.")
        if regular(helper) and helper.read_bytes() == code.encode():
            os.replace(backup, helper)
            print("Original v1 handler restored.")
        elif regular(helper) and helper.samefile(backup):
            backup.unlink()
        else:
            sys.exit(f"STOP. Handler changed unexpectedly. Backup retained at {backup}.")
finally:
    staged.unlink(missing_ok=True)
print(log.read_text().strip() or "No handler entry recorded.")
print(f"Report: {log}")
PY
