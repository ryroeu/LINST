#!/usr/bin/env bash
# LINST M0. Run in the disposable Fedora KDE guest as the logged-in user.
set -euo pipefail
umask 077
if [[ $EUID -eq 0 || ! -t 0 || ${XDG_CURRENT_DESKTOP:-} != *KDE* ]]; then
    echo 'Use a normal terminal in your Fedora KDE session, without sudo.' >&2
    exit 1
fi
if (( $# > 1 )) || [[ ! ${1:-} =~ ^(--retry|--literal|--notify|--touch|--touch-long)?$ ]]; then
    echo 'Usage: bash check-dolphin-cleanup.sh [--retry|--literal|--notify|--touch|--touch-long]' >&2
    exit 2
fi
exec /usr/bin/python3 - "$@" 3<&0 <<'PY'
from datetime import datetime, timezone
from pathlib import Path
import os
import re
import secrets
import shutil
import signal
import subprocess
import tempfile
import sys
import time

retry = sys.argv[1:] == ["--retry"]
notify = sys.argv[1:] == ["--notify"]
long_wait = sys.argv[1:] == ["--touch-long"]
touch = long_wait or sys.argv[1:] == ["--touch"]
literal = notify or touch or sys.argv[1:] == ["--literal"]
if notify and not shutil.which("gdbus"):
    raise SystemExit("Missing command: gdbus. No changes made.")
home = Path.home()
data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share")
if not re.fullmatch(r"/home/[a-zA-Z0-9._-]+", str(home)) or not data.is_absolute():
    raise SystemExit("Expected a regular Fedora home and absolute XDG data path.")
for cmd in ("dolphin", "xdg-open", "gio", "update-mime-database",
            "desktop-file-validate", "update-desktop-database", "kbuildsycoca6"):
    if not shutil.which(cmd):
        raise SystemExit(f"Missing command: {cmd}. No changes made.")

# Literal mode adds a temporary fallback for this extension across the user session.
if literal:
    roots = os.getenv("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    for base in (data, *(Path(d) for d in roots.split(":") if d)):
        cache = base / "mime/globs2"
        if cache.is_file() and any(
                row.split(":")[2].lower() in {"*.linstapp", "circle.linstapp",
                                             "diamond.linstapp", "orbit.linstapp", "control.linstapp"}
                for row in cache.read_text(errors="replace").splitlines()
                if not row.startswith("#") and row.count(":") >= 2):
            raise SystemExit(f"Existing .linstapp rule in {cache}. No changes made.")

lab = Path(tempfile.mkdtemp(prefix="linst-live-", dir=home))
folder = lab / "Launchers"
folder.mkdir()
report = lab / ("filename-report.txt" if literal else "cleanup-report.txt")
launches = lab / "launches.txt"
terminal = os.fdopen(3)
tag = secrets.token_hex(4)
key = "linst-m0-live-" + tag
desktop = data / "applications" / (key + ".desktop")
xml = data / "mime/packages" / (key + ".xml")
icons = data / "icons/hicolor/scalable/mimetypes"
drawings = {"Circle": '<circle cx="64" cy="64" r="56" fill="#1464dd"/>',
            "Diamond": '<path d="M64 2 L126 64 L64 126 L2 64 Z" fill="#f97316"/>'}
if literal:
    drawings["Control"] = '<rect x="12" y="12" width="104" height="104" fill="#14834a"/>'
types = {n: f"application/x-{key}-{n.lower()}" for n in drawings}
suffixes = {n: ".linstapp" if literal else "." + secrets.token_hex(3) + ".linstapp"
            for n in drawings}
if not literal and len(set(suffixes.values())) != 2:
    raise SystemExit("Duplicate test keys. Run again.")
paths = {n: icons / (t.replace("/", "-") + ".svg") for n, t in types.items()}
owned = {}

def log(line):
    print(line, flush=True)
    with report.open("a", encoding="utf-8") as out:
        print(line, file=out)

def ask(message):
    print(message, flush=True)
    reply = terminal.readline()
    if not reply or reply.strip().lower() == "stop":
        raise SystemExit("Stopped by tester.")
    return reply.strip()

def run(*args, check=True):
    p = subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=60)
    log(f"{args[0]} exit={p.returncode} " + (p.stdout + p.stderr).strip())
    if check and p.returncode:
        raise RuntimeError(f"{args[0]} failed")
    return p.stdout

def intact(path):
    return (path.parent.resolve().is_relative_to(home.resolve()) and not path.is_symlink()
            and path.is_file() and path.read_bytes() == owned[path])

def put(path, text):
    content = text.encode()
    if path in owned:
        if not intact(path):
            raise RuntimeError(f"Changed file, refusing to replace {path}")
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            tmp.write(content)
        os.replace(tmp.name, path)
    else:
        with path.open("xb") as out:
            out.write(content)
    owned[path] = content

def remove(path):
    if not intact(path):
        log(f"STOP: expected file changed or missing, left untouched: {path}")
        return False
    path.unlink()
    del owned[path]
    return True

def refresh():
    run("update-mime-database", data / "mime")
    run("update-desktop-database", data / "applications")
    run("kbuildsycoca6")

def register(names, *, rebuild=True, renamed=False):
    rules = []
    for n in names:
        pattern, weight = "*" + suffixes[n], 80
        if literal:
            if n == "Control":
                weight = 50
            else:
                pattern = "Orbit.linstapp" if renamed and n == "Circle" else sample(n).name
        rules.append(f'<mime-type type="{types[n]}"><comment>LINST M0 {n}</comment>'
                     f'<glob pattern="{pattern}" weight="{weight}"/>'
                     f'<icon name="{types[n].replace("/", "-")}"/></mime-type>')
    put(xml, '<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">\n'
        + "\n".join(rules) + "\n</mime-info>\n")
    put(desktop, "[Desktop Entry]\nType=Application\nName=LINST M0 live check\n"
        f"Exec=/usr/bin/python3 {lab}/open.py %f\nNoDisplay=true\nTerminal=false\n"
        + "MimeType=" + ";".join(types[n] for n in names) + ";\n")
    run("desktop-file-validate", desktop)
    if rebuild:
        refresh()

def verify_caches(phase, circle_glob, circle_handler):
    # Check only the random types created by this run.
    globs = (data / "mime/globs2").read_text(errors="replace").splitlines()
    cache = (data / "applications/mimeinfo.cache").read_text(errors="replace").splitlines()
    handlers = dict(line.split("=", 1) for line in cache if "=" in line)
    for name, kind in types.items():
        patterns = [row.split(":")[2] for row in globs
                    if row.count(":") >= 2 and row.split(":")[1] == kind]
        associated = desktop.name in handlers.get(kind, "").split(";")
        log(f"{phase} {name}: patterns={patterns}, shared handler={associated}")
        expected = ["*" + suffixes[name]] if name == "Diamond" or circle_glob else []
        if sorted(set(patterns)) != expected or associated != (name == "Diamond" or circle_handler):
            raise SystemExit(f"Unexpected cache entries for {name} during {phase}.")

def interrupt_and_retry():
    verify_caches("Baseline", True, True)
    pending = lab / "pending"
    request = types["Circle"] + "\n"
    with pending.open("x") as out:
        out.write(request)
    # The supervisor owns all source files and can clean up if the worker fails.
    register(["Diamond"], rebuild=False)
    worker = """import os, subprocess, sys
subprocess.run(["update-mime-database", sys.argv[1]], check=True, timeout=60)
os._exit(73)
"""
    result = subprocess.run([sys.executable, "-c", worker, str(data / "mime")],
                            stdin=subprocess.DEVNULL, timeout=75)
    log(f"Interrupted worker exit={result.returncode} (expected 73)")
    if result.returncode != 73:
        raise SystemExit("Worker did not reach the interruption point.")
    verify_caches("Interrupted", False, True)
    for phase in ("Retry", "Repeat"):
        if pending.is_symlink() or pending.read_text() != request:
            raise SystemExit("Pending test request changed.")
        if paths["Circle"] in owned and not remove(paths["Circle"]):
            raise SystemExit("Could not remove the test icon.")
        register(["Diamond"])
        verify_caches(phase, False, False)
        if os.path.lexists(paths["Circle"]) or not intact(paths["Diamond"]):
            raise SystemExit("Unexpected test icon state.")
    pending.unlink()
    log("Retry and repeat verified. Diamond retained its mapping and icon file.")

def sample(n):
    return folder / (n + suffixes[n])

def records():
    return launches.read_text().splitlines() if launches.exists() else []

def inspect_type(n, phase):
    log(f"{phase}: {sample(n).name}")
    run("gio", "info", "-a", "standard::content-type,standard::icon", sample(n), check=False)
    run("gio", "mime", types[n], check=False)

def observe_pair():
    # The log belongs to this new lab. Include launches made as the window opened.
    prompt = ("STEP 1: Open Circle and Diamond once each, returning to Launchers between them.\n"
              "Cancel any chooser. Describe both icons and both results together, then press Enter.")
    for _ in range(2):
        log("Before removal observation: " + ask(prompt))
        baseline = records()
        log("Before removal helper records: " + repr(baseline))
        seen = {line.rsplit(" ", 1)[-1] for line in baseline}
        missing = sorted(set(drawings) - seen)
        if not missing:
            return
        prompt = ("Still missing: " + ", ".join(missing) + ". Open only the missing file(s).\n"
                  "Describe the result and press Enter. If a launch failed, type stop.")
    raise SystemExit("Missing a baseline launch. Circle-only removal was not tested.")

def observe_orbit(stage, prompt):
    while True:
        reply = ask(prompt + "\nOrbit icon? Enter B for blue circle, G for green square, or describe another icon.")
        if reply:
            stamp = f"{datetime.now(timezone.utc).isoformat()} " if long_wait else ""
            log(f"{stamp}Orbit icon {stage}: {reply}")
            return reply.casefold() in {"b", "blue", "blue circle"}

def notify_orbit(orbit, held):
    # Compare the same open view before and after a single session-bus signal.
    print("Stay in Launchers. Do not refresh, navigate or open any file.", flush=True)
    time.sleep(3)
    if observe_orbit("before notification", "STEP 3: Look at Orbit now. Leave the folder open."):
        log("Orbit was already blue. Skipped the notification.")
        return
    if (orbit.is_symlink() or not orbit.is_file()
            or not os.path.samestat(os.fstat(held.fileno()), orbit.stat())
            or orbit.read_bytes() != b"Circle"):
        raise SystemExit("Orbit changed before the notification.")
    before = os.fstat(held.fileno())
    log(f"{datetime.now(timezone.utc).isoformat()} Sending KDirNotify.FilesChanged for {orbit.as_uri()}")
    run("gdbus", "emit", "--session", "--object-path", "/", "--signal",
        "org.kde.KDirNotify.FilesChanged", repr([orbit.as_uri()]))
    time.sleep(3)
    observe_orbit("after notification", "Notification sent. Look again without refreshing.")
    if (orbit.is_symlink() or not orbit.is_file()
            or not os.path.samestat(before, orbit.stat())
            or before.st_mtime_ns != orbit.stat().st_mtime_ns or orbit.read_bytes() != b"Circle"):
        raise SystemExit("Orbit identity, modification time or contents changed.")
    log("Orbit identity, modification time and contents unchanged.")
    log("No manual reload requested. Signal delivery to Dolphin is not independently verified.")

def touch_orbit(orbit, held):
    # Use the open descriptor of the disposable sample, never a path supplied by the tester.
    fd = held.fileno()
    def verify():
        info = os.fstat(fd)
        if (info.st_nlink != 1 or info.st_size != 6 or not orbit.is_file()
                or not os.path.samestat(info, orbit.lstat()) or os.pread(fd, 6, 0) != b"Circle"):
            raise SystemExit("Orbit identity, link count or marker changed. Stopping.")
        return info

    start = verify()
    print("Stay in Launchers. Do not refresh, navigate or open any file.", flush=True)
    time.sleep(3)
    if observe_orbit("before wait", "STEP 3: Look at Orbit now. Leave the folder open."):
        log("Orbit was already blue. Skipped the timestamp change.")
        return
    seconds = 30 if long_wait else 3
    log(f"Waiting {seconds} seconds without changing Orbit. Wait for the next prompt.")
    started = time.monotonic()
    time.sleep(seconds)
    if long_wait:
        log(f"Unchanged wait elapsed: {time.monotonic() - started:.2f} seconds.")
    blue = observe_orbit("after unchanged wait", "Look again. Orbit has not been touched yet.")
    before = verify()
    if start.st_mtime_ns != before.st_mtime_ns:
        raise SystemExit("Modification time changed during the comparison.")
    if blue:
        log("Orbit turned blue during the wait. Skipped the timestamp change.")
        return
    os.utime(fd, ns=(before.st_atime_ns, time.time_ns()))
    changed = verify()
    log(f"{datetime.now(timezone.utc).isoformat()} Orbit mtime ns: "
        f"{before.st_mtime_ns} -> {changed.st_mtime_ns}")
    if changed.st_mtime_ns == before.st_mtime_ns:
        raise SystemExit("Orbit modification time did not change.")
    time.sleep(3)
    observe_orbit("after timestamp change", "Timestamp updated. Look again without refreshing.")
    if verify().st_mtime_ns != changed.st_mtime_ns:
        raise SystemExit("Orbit modification time changed again.")
    log("Orbit identity and contents unchanged. No D-Bus signal sent by the probe.")

def check_literal_names():
    original = sample("Circle")
    orbit = folder / "Orbit.linstapp"
    with original.open("rb") as held:
        prompt = ("STEP 1: Look only. Is Circle a blue circle, Diamond an orange diamond, "
                  "and Control a green square?\nEnter Y if all three match, otherwise describe the icons.")
        answer = ask(prompt)
        while not answer:
            answer = ask("Enter Y or describe what you see.")
        log("Initial icons (Circle blue, Diamond orange, Control green?): " + answer)
        ask("STEP 2: Rename Circle.linstapp to Orbit.linstapp in Dolphin. Keep the extension once.\n"
            "Stay in Launchers. Do not refresh or open anything. Press Enter here when done.")
        if (os.path.lexists(original) or orbit.is_symlink() or not orbit.is_file()
                or not os.path.samestat(os.fstat(held.fileno()), orbit.stat())
                or orbit.read_bytes() != b"Circle"):
            raise SystemExit("Could not verify the rename of the original Circle sample.")
        log("Verified Orbit is the original Circle file with its marker intact.")
        run("gio", "info", "-a", "standard::content-type,standard::icon", orbit, check=False)
        log("Updating the exact filename rule from Circle to Orbit.")
        register(list(drawings), renamed=True)
        for path in (orbit, sample("Diamond"), sample("Control")):
            run("gio", "info", "-a", "standard::content-type,standard::icon", path, check=False)
        if touch:
            touch_orbit(orbit, held)
        elif notify:
            notify_orbit(orbit, held)
        else:
            blue = observe_orbit("before refresh", "STEP 3: Look at Orbit now, without refreshing or opening it.")
            if not blue:
                blue = observe_orbit("after reload", "Refresh check: In Dolphin use View > Reload (F5) once, then look at Orbit.")
            if not blue:
                observe_orbit("after re-entry", "Re-entry check: Go up one folder and back into Launchers, then look at Orbit.")
        before = records()
        if before:
            log("Early helper records, excluded from the final check: " + repr(before))
        answer = ask("STEP 4: Double-click Orbit ONCE, even if its icon is wrong. Cancel any chooser.\n"
                     "Wait for the result without retrying. Describe what opened and press Enter.")
        log("After rename observation: " + answer)
        after = records()
        if after[:len(before)] != before:
            raise SystemExit("The launch log changed unexpectedly.")
        new = after[len(before):]
        log("After rename helper records: " + repr(new))
        if not new:
            raise SystemExit("No new Orbit launch was recorded.")
        if any(not entry.endswith(" Orbit.linstapp Circle") for entry in new):
            raise SystemExit("Unexpected source or target in the new launch records.")
        log(f"Orbit to Circle helper records: {len(new)}.")
        if len(new) > 1:
            log("Multiple matching launches. A single activation was not established.")
        log("Review the visible icons separately from the launch records.")

log("LINST M0 Dolphin rename timestamp v2 (30-second wait)" if long_wait else
    "LINST M0 Dolphin rename timestamp v1" if touch else
    "LINST M0 Dolphin rename notification v1" if notify else
    "LINST M0 Dolphin exact filenames v2" if literal else
    "LINST M0 live Dolphin retry v1" if retry else "LINST M0 live Dolphin cleanup v2")
log(datetime.now(timezone.utc).isoformat())
log(f"Report: {report}")
run("dolphin", "--version")
for path in (desktop, xml, *paths.values()):
    if not path.parent.resolve().is_relative_to(home.resolve()) or os.path.lexists(path):
        raise SystemExit(f"Unsafe or existing path: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    log(f"Temporary registration: {path}")

# The disposable helper accepts only these local samples and fixed targets.
allowed_names = {sample(n).name: n for n in drawings}
if literal:
    allowed_names["Orbit.linstapp"] = "Circle"
helper = """from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
lab = Path(__file__).resolve().parent
""" + f"allowed = {allowed_names!r}\n" + """
if len(sys.argv) != 2:
    sys.exit(1)
p = Path(sys.argv[1])
n = allowed.get(p.name)
if not n or p.parent != lab / "Launchers" or p.is_symlink() or not p.is_file():
    sys.exit(1)
target = lab / ("Opened-" + n)
if (target.is_symlink() or not target.is_dir() or p.stat().st_size != len(n)
        or p.read_bytes() != n.encode()):
    sys.exit(1)
with (lab / "launches.txt").open("a") as out:
    detail = [p.name, n] if "Orbit.linstapp" in allowed else [n]
    print(datetime.now(timezone.utc).isoformat(), *detail, file=out)
subprocess.run(["xdg-open", str(target)], check=True)
"""
(lab / "open.py").write_text(helper)
for n in drawings:
    (lab / ("Opened-" + n)).mkdir()

def stop(*_):
    raise SystemExit("Interrupted. Cleaning up.")

for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
    signal.signal(sig, stop)
try:
    for n, drawing in drawings.items():
        put(paths[n], '<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128">'
            + drawing + '</svg>\n')
    register(list(drawings))
    for n in drawings:
        with sample(n).open("x") as f:
            f.write(n)
    for n in drawings:
        inspect_type(n, "Initial" if literal else "Before removal")
    print("Use only the new Launchers window. Type stop at any prompt to end early.", flush=True)
    with (lab / "dolphin.log").open("w") as out:
        subprocess.Popen(["dolphin", str(folder)], stdout=out, stderr=out, stdin=subprocess.DEVNULL)
    if literal:
        check_literal_names()
    else:
        observe_pair()
        ask("STEP 2: Return to Launchers. Press Enter to remove only Circle's test registration, or type stop.")
        # Keep both sample files visible. Only the registration and icon are removed.
        if retry:
            print("Simulating an interrupted database update. Wait for STEP 3.", flush=True)
            interrupt_and_retry()
        else:
            if not remove(paths["Circle"]):
                raise SystemExit("Could not remove the test icon.")
            register(["Diamond"])
        log("Circle registration removed. Leave Circle unopened.")
        for n in drawings:
            inspect_type(n, "After Circle removal")
        # A Diamond launch during the baseline cannot satisfy the post-removal check.
        before = records()
        reply = ask("STEP 3: Without refreshing, note both icons. Double-click ONLY Diamond once.\n"
                    "Cancel any chooser. Describe both icons and what opened, then press Enter.")
        log("After removal observation: " + reply)
        after = records()
        new = after[len(before):]
        log("After removal helper records: " + repr(new))
        if after[:len(before)] != before or len(new) != 1 or not new[0].endswith(" Diamond"):
            raise SystemExit("Could not confirm exactly one new Diamond launch after Circle removal.")
        log("Both initial launches and a fresh Diamond launch after Circle removal recorded.")
        log("Review visible icons and opened folders separately.")
except (SystemExit, Exception) as exc:
    log(f"Test incomplete: {exc}")
    raise
finally:
    for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, signal.SIG_IGN)
    if owned:
        for path in list(owned):
            remove(path)
        refresh()
        if owned:
            raise SystemExit("Some files changed. Check the report before retrying.")
        log("Temporary registration sources and test icons removed. Cache commands succeeded.")
    log(f"Share {report}")
PY
