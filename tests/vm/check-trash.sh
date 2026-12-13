#!/usr/bin/env bash
# LINST M0 v3. The tester moves, restores and renames probes in the file manager.
set -euo pipefail
umask 077
if [[ $EUID == 0 || ! -t 0 || $# -lt 1 || $# -gt 2 ||
      ( $# == 2 && $2 != restore && $2 != rebuild ) ]]; then
    echo 'Usage in a guest terminal: bash check-trash.sh LAB_PATH [rebuild|restore]' >&2
    exit 1
fi

python3 - "$@" 3<&0 <<'PY'
import os
import re
import stat
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote_to_bytes

lab = Path(sys.argv[1])
work = lab.parent
probe = lab / "Probe.linstprobe"
if (lab.name != "Launchers" or work.parent != Path.home()
        or not re.fullmatch(r"linst-launch\.[A-Za-z0-9]{6}", work.name)
        or lab.is_symlink() or work.is_symlink() or not lab.is_dir()
        or not (work / "launcher-report.txt").is_file()):
    sys.exit("Use the Lab path printed by check-launchers.sh in this guest.")

trash = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "Trash"
old = b"install-id=old\n"
current = b"install-id=current\n"
terminal = os.fdopen(3)
restoring = sys.argv[2:] == ["restore"]
rebuilding = sys.argv[2:] == ["rebuild"]
prefix = "restore-" if restoring else "trash-"
report = tempfile.NamedTemporaryFile(mode="w", dir=work, prefix=prefix, suffix=".txt",
                                     encoding="utf-8", delete=False)

def log(text):
    print(text, flush=True)
    print(text, file=report, flush=True)

def stop(message):
    log("STOP: " + message)
    sys.exit(1)

def read_small(path, limit):
    # Skip symlinks, directories, special files and oversized entries.
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            return None
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                return None
            data = f.read(limit + 1)
            return data if len(data) <= limit else None
    except FileNotFoundError:
        return None

def matching_pairs(original=probe):
    result = {}
    for info in (trash / "info").glob("*.trashinfo"):
        raw = read_small(info, 65536)
        if not raw or raw.splitlines()[0] != b"[Trash Info]":
            continue
        lines = raw.splitlines()
        path = next((line[5:] for line in lines if line.startswith(b"Path=")), None)
        if path is None or unquote_to_bytes(path) != os.fsencode(original):
            continue
        name = info.name.removesuffix(".trashinfo")
        if name in ("", ".", ".."):
            stop("Unexpected Trash entry name.")
        marker = read_small(trash / "files" / name, 64)
        label = {old: "old", current: "current"}.get(marker, "unrecognized or missing")
        deleted = next((line[13:] for line in lines if line.startswith(b"DeletionDate=")), b"")
        log(f"  {ascii(info.name)}  ID={label}  deleted={ascii(deleted.decode(errors='replace'))}")
        result[name] = label
    return result

def wait_for_tester(message):
    print(message, flush=True)
    print("Press Enter here when done, or q to stop.", flush=True)
    reply = terminal.readline()
    if not reply or reply.strip():
        stop("Stopped by tester.")

def observe_move(number):
    wait_for_tester(f"\n{number}/2  Move ONLY Probe.linstprobe from Launchers to the Trash. "
                    "Cancel any permanent deletion prompt.")
    if os.path.lexists(probe):
        stop("Probe is still in Launchers. Nothing was overwritten.")
    log(f"After move {number} at {datetime.now(timezone.utc).isoformat()}")
    return matching_pairs()

def observe_restore():
    renamed = lab / "Renamed.linstprobe"
    if os.path.lexists(probe) or os.path.lexists(renamed):
        stop("The original or renamed path is occupied. Do not overwrite anything.")
    pairs = matching_pairs()
    if sorted(pairs.values()) != ["current", "old"]:
        stop("Expected one current and one old entry for this exact path.")
    if matching_pairs(renamed):
        stop("The proposed new name already has Trash history in this lab.")
    keep = {name: label for name, label in pairs.items() if label == "old"}
    target = next(name for name, label in pairs.items() if label == "current")
    log(f"Current Trash storage name: {ascii(target)}")
    wait_for_tester("\n1/2  Restore ONLY the ID=current entry using the file manager. "
                    "Check the deletion time above. Stop if uncertain or asked to replace a file.")
    log(f"After restore at {datetime.now(timezone.utc).isoformat()}")
    if read_small(probe, 64) != current:
        stop("The current marker was not found at the original path. Do not rename anything.")
    if matching_pairs() != keep or os.path.lexists(trash / "files" / target):
        stop("Expected only the old pair to remain in the Trash.")
    log("Restored Probe.linstprobe with ID=current. The old entry remains in the Trash.")
    if os.path.lexists(renamed):
        stop("Renamed.linstprobe already exists. Do not replace it.")
    wait_for_tester("\n2/2  In Launchers, rename Probe.linstprobe to Renamed.linstprobe. "
                    "Keep the extension exactly once.")
    log(f"After rename at {datetime.now(timezone.utc).isoformat()}")
    if os.path.lexists(probe) or read_small(renamed, 64) != current:
        stop("The original path should be absent and Renamed.linstprobe should have ID=current.")
    if matching_pairs() != keep or matching_pairs(renamed):
        stop("The Trash entries for the original or renamed path changed unexpectedly.")
    log("PASS: Renamed.linstprobe retains ID=current. Only the old Trash pair remains for the original path.")

def rebuild_probe():
    # Create a new disposable marker only in the lab recorded by check-launchers.sh.
    launcher_report = read_small(work / "launcher-report.txt", 65536)
    if not launcher_report or b"Lab=" + os.fsencode(lab) not in launcher_report.splitlines():
        stop("The launcher report does not identify this lab.")
    renamed = lab / "Renamed.linstprobe"
    if os.path.lexists(probe) or os.path.lexists(renamed):
        stop("A probe path is occupied. No files replaced.")
    if matching_pairs() or matching_pairs(renamed):
        stop("This lab still has Trash entries. Leave them in place for review.")
    with probe.open("xb") as f:
        f.write(old)
    log("Created a fresh Probe.linstprobe with install-id=old. Use this run's deletion times.")

def run():
    mode = "restore and rename" if restoring else "rebuild" if rebuilding else "comparison"
    log(f"LINST M0 home Trash {mode} v3")
    log(f"Desktop: {os.environ.get('XDG_CURRENT_DESKTOP', 'unknown')}")
    log(f"Original path: {probe}")
    if restoring:
        return observe_restore()
    if rebuilding:
        rebuild_probe()
    if read_small(probe, 64) != old:
        stop("Expected the original test file with install-id=old.")
    if matching_pairs():
        stop("This Lab path already has a Trash entry. Keep it for review.")
    first = observe_move(1)
    if list(first.values()) != ["old"]:
        stop("Expected exactly one old file with matching Trash metadata.")
    with probe.open("xb") as f:
        f.write(current)
    log("Created a second test file at the original path with install-id=current.")
    second = observe_move(2)
    if len(second) != 2 or second.get(next(iter(first))) != "old" or "current" not in second.values():
        stop("Could not verify two distinct matching entries. Leave the Trash as it is.")
    log("PASS: Two distinct entries match the original path, one old and one current.")
    log("Leave both entries in the Trash for the restore test.")

print("Report:", report.name, flush=True)
try:
    run()
except OSError as error:
    stop(f"File operation failed ({error.strerror}). Leave the files in place.")
finally:
    report.close()
    print("Share", report.name, flush=True)
PY
