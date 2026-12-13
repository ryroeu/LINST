#!/usr/bin/env bash
# LINST M0. Run after check-launchers.sh, as the same desktop user.
set -euo pipefail
umask 077
if [[ $EUID == 0 || -z ${DISPLAY:-}${WAYLAND_DISPLAY:-} ]]; then
    echo 'Use a terminal in the guest desktop session as your regular user.' >&2
    exit 1
fi
for tool in python3 gio xdg-open; do
    command -v "$tool" >/dev/null || { echo "Missing command: $tool" >&2; exit 1; }
done
python3 - <<'PY'
from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(tempfile.mkdtemp(prefix="linst-icons.", dir=Path.home()))
folder = root / "Icons"
folder.mkdir()
report = root / "icon-report.txt"

def log(line):
    print(line, flush=True)
    with report.open("a", encoding="utf-8") as out:
        print(line, file=out)

def gio(*args):
    result = subprocess.run(["gio", *args], env=dict(os.environ, LC_ALL="C"),
                            capture_output=True, text=True, errors="replace")
    log(f"gio {args[0]} exit={result.returncode}")
    for value in (result.stdout, result.stderr):
        if value.strip():
            log(value.strip())
    return result

log("LINST M0 per-file icon comparison v1")
log(datetime.now(timezone.utc).isoformat())
log("Desktop " + os.getenv("XDG_CURRENT_DESKTOP", "unknown"))
log(f"Report {report}")
# The same extension and contents isolate the effect of per-file metadata.
fixtures = {
    "Control": None,
    "Circle": '<circle cx="64" cy="64" r="57" fill="#1464dd"/>',
    "Diamond": '<path d="M64 2 L126 64 L64 126 L2 64 Z" fill="#f97316"/>',
}
for name in fixtures:
    (folder / f"{name}.linstprobe").write_bytes(b"install-id=icon-test\n")

mime = "application/x-linst-probe"
for name, shape in fixtures.items():
    probe = folder / f"{name}.linstprobe"
    log(probe.name)
    info = gio("info", "-a", "standard::content-type", str(probe))
    if info.returncode or not any(
        line.strip() == f"standard::content-type: {mime}" for line in info.stdout.splitlines()
    ):
        raise SystemExit("STOP. Expected the registered probe type. Share icon-report.txt.")
    if shape:
        icon = root / f"{name}.svg"
        icon.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128">'
                        + shape + '</svg>\n', encoding="utf-8")
        # A failed metadata write is a test result. Still open the comparison.
        log("Requested " + icon.as_uri())
        gio("set", str(probe), "metadata::custom-icon", icon.as_uri())
    gio("info", "-a", "metadata::custom-icon,standard::icon", str(probe))

log("Look for a blue circle, an orange diamond and a calculator on Control.")
log("Take a screenshot before opening any file. These samples test icons only.")
log(f"Share {report}")
with (root / "open-folder.log").open("w") as output:
    result = subprocess.run(["xdg-open", str(folder)], stdout=output, stderr=output)
if result.returncode:
    log(f"Open this folder manually: {folder}")
PY
