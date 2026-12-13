#!/usr/bin/env bash
# LINST M0. Fedora KDE guest only. Run once in the current test snapshot.
set -euo pipefail
umask 077
if [[ $EUID == 0 || -z ${DISPLAY:-}${WAYLAND_DISPLAY:-} ]]; then
    echo 'Use a terminal in the guest desktop session as your regular user.' >&2
    exit 1
fi
if [[ ! $HOME =~ ^/home/[a-zA-Z0-9._-]+$ ]]; then
    echo 'Expected a standard /home/username path.' >&2
    exit 1
fi
for tool in dolphin desktop-file-validate update-mime-database update-desktop-database gio; do
    command -v "$tool" >/dev/null || { echo "Missing command: $tool" >&2; exit 1; }
done
if [[ ! -x /usr/bin/kwrite ]]; then
    echo 'KWrite is missing. Stop here and report the result.' >&2
    exit 1
fi
/usr/bin/python3 - <<'PY'
from datetime import datetime, timezone
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

home = Path.home()
data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share")
if not data.is_absolute() or not data.resolve().is_relative_to(home.resolve()):
    raise SystemExit("Expected the guest user's local data directory.")
key = "linst-m0-shapes"
xml = data / "mime/packages" / (key + ".xml")
desktop = data / "applications" / (key + ".desktop")
icons = data / "icons/hicolor/scalable/mimetypes"
samples = {
    "blue": ("Circle", '<circle cx="64" cy="64" r="57" fill="#1464dd"/>'),
    "orange": ("Diamond", '<path d="M64 2 L126 64 L64 126 L2 64 Z" fill="#f97316"/>'),
}
types = {color: f"application/x-{key}-{color}" for color in samples}
names = {color: mime.replace("/", "-") for color, mime in types.items()}
paths = {color: icons / (name + ".svg") for color, name in names.items()}
for dest in (xml, desktop, *paths.values()):
    if not dest.parent.resolve().is_relative_to(home.resolve()) or os.path.lexists(dest):
        raise SystemExit(f"Stopped before writing. Check existing path: {dest}")

lab = Path(tempfile.mkdtemp(prefix="linst-shapes.", dir=home))
folder = lab / "Shapes"
folder.mkdir()
report = lab / "shape-report.txt"

def log(text):
    print(text, flush=True)
    with report.open("a", encoding="utf-8") as out:
        print(text, file=out)

def run(*cmd, required=True):
    result = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    log(f"{' '.join(map(str, cmd))} exit={result.returncode}")
    for value in (result.stdout, result.stderr):
        if value.strip():
            log(value.strip())
    if required and result.returncode:
        raise SystemExit(f"Stopped. Share {report}")

def create(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as dst:
        dst.write(text)

log("LINST M0 Dolphin icons by file type v1")
log(datetime.now(timezone.utc).isoformat())
log(f"Report: {report}")
run("dolphin", "--version")
helper = lab / "open-shape.py"
create(helper, r'''from datetime import datetime, timezone
from pathlib import Path
import os
import sys

lab = Path(__file__).absolute().parent
allowed = {"Circle.blue.linstprobe": "Circle", "Diamond.orange.linstprobe": "Diamond"}
if len(sys.argv) != 2:
    sys.exit("One test file expected")
probe = Path(sys.argv[1])
shape = allowed.get(probe.name)
if not shape or probe.parent != lab / "Shapes" or probe.is_symlink() or not probe.is_file():
    sys.exit("Unexpected test file")
marker = f"install-id={shape}\n".encode()
if probe.stat().st_size != len(marker) or probe.read_bytes() != marker:
    sys.exit("Unexpected marker")
with (lab / "shape-launches.txt").open("a") as out:
    print(datetime.now(timezone.utc).isoformat(), shape, file=out)
os.execv("/usr/bin/kwrite", ["kwrite", str(lab / f"{shape}-result.txt")])
''')
entry = f"""[Desktop Entry]
Type=Application
Name=LINST M0 Shapes
Exec=/usr/bin/python3 {helper} %f
Terminal=false
NoDisplay=true
MimeType={';'.join(types.values())};
"""
candidate = lab / desktop.name
create(candidate, entry)
run("desktop-file-validate", candidate)
definitions = []
probes = []
for color, (shape, drawing) in samples.items():
    probe = folder / f"{shape}.{color}.linstprobe"
    probes.append(probe)
    create(probe, f"install-id={shape}\n")
    create(lab / f"{shape}-result.txt", f"LINST M0 - {shape}\nTest folder: {lab}\n")
    definitions.append(f"""  <mime-type type="{types[color]}">
    <comment>LINST M0 {shape}</comment>
    <glob pattern="*.{color}.linstprobe" weight="80"/>
    <icon name="{names[color]}"/>
  </mime-type>""")
    create(paths[color], '<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128">'
           + drawing + '</svg>\n')
    log(f"{probe.name} -> {types[color]} -> {paths[color]}")

create(xml, '<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">\n'
       + "\n".join(definitions) + "\n</mime-info>\n")
create(desktop, entry)
run("update-mime-database", data / "mime")
run("update-desktop-database", data / "applications")
if shutil.which("kbuildsycoca6"):
    run("kbuildsycoca6", required=False)
for probe, mime in zip(probes, types.values()):
    run("gio", "info", "-a", "standard::content-type,standard::icon", probe, required=False)
    run("gio", "mime", mime, required=False)
    if shutil.which("kmimetypefinder6"):
        run("kmimetypefinder6", probe, required=False)

log(f"Folder: {folder}")
log("Take a screenshot before opening either file. Leave settings unchanged.")
log(f"Share {report}")
with (lab / "dolphin.log").open("w") as out:
    subprocess.Popen(["dolphin", str(folder)], stdin=subprocess.DEVNULL,
                     stdout=out, stderr=out, start_new_session=True)
PY
