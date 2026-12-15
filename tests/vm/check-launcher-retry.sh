#!/usr/bin/env bash
# LINST M0. Interrupt a test worker inside a disposable XDG data tree.
set -euo pipefail
umask 077
if [[ $EUID -eq 0 ]]; then
    echo 'Run as your regular user without sudo.' >&2
    exit 1
fi
for tool in python3 update-mime-database update-desktop-database desktop-file-validate; do
    command -v "$tool" >/dev/null || { echo "Missing command: $tool" >&2; exit 1; }
done
report=$(mktemp "$HOME/linst-retry-XXXXXX")
echo "Report: $report"
python3 -u - <<'PY' 2>&1 | tee "$report"
from datetime import datetime, timezone
from pathlib import Path
import os
import subprocess
import sys
import tempfile

print("LINST M0 isolated launcher cleanup retry v1")
print(datetime.now(timezone.utc).isoformat(), os.getenv("XDG_CURRENT_DESKTOP", "unknown"))
print("Only temporary data. No live desktop registrations or app changes.")

# Each launch of this worker starts from the same desired set of registrations.
# Exit 73 models a process stopping with a pending cleanup on disk.
worker = r'''
from pathlib import Path
import os
import subprocess
import sys

step = sys.argv[1]
data = Path("data")
mime = data / "mime"
apps = data / "applications"
icons = data / "icons/hicolor/scalable/mimetypes"
shared = "application/x-linst-m0-retry"
names = ["circle", "diamond"]
if step != "setup":
    action, name = Path("pending").read_text().split()
    if (action, name) != ("remove", "circle"):
        sys.exit("Unexpected request")
    names.remove(name)

def checkpoint(label):
    if step == label:
        print("  Simulated interruption:", label, flush=True)
        os._exit(73)

def run(*args):
    subprocess.run(args, check=True, timeout=30)

def replace(path, text):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)

def rule(kind, glob, weight):
    return (f'<mime-type type="{kind}"><comment>Test</comment>'
            f'<glob pattern="{glob}" weight="{weight}"/>'
            f'<icon name="{kind.replace("/", "-")}"/></mime-type>')

kinds = [shared] + [shared + "-" + name for name in names]
rules = [rule(shared, "*.linstapp", 50)]
rules += [rule(shared + "-" + name, "*." + name + ".linstapp", 80) for name in names]
if step == "setup":
    for name in names:
        (icons / ("application-x-linst-m0-retry-" + name + ".svg")).write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32">'
            f'<title>{name}</title><circle cx="16" cy="16" r="14"/></svg>')
replace(mime / "packages/retry.xml",
        '<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">'
        + "".join(rules) + "</mime-info>\n")
checkpoint("after-xml")
entry = apps / "retry.desktop"
replace(entry, "[Desktop Entry]\nType=Application\nName=Retry probe\n"
        "Exec=/usr/bin/true %f\nNoDisplay=true\nMimeType=" + ";".join(kinds) + ";\n")
run("desktop-file-validate", entry)
run("update-mime-database", mime)
checkpoint("between-databases")
run("update-desktop-database", apps)
if step != "setup":
    (icons / "application-x-linst-m0-retry-circle.svg").unlink(missing_ok=True)
checkpoint("after-icon")
'''

def check(value, detail):
    if not value:
        raise SystemExit("FAIL: " + detail)

def trial(root, stage):
    data = root / "data"
    mime = data / "mime"
    apps = data / "applications"
    icons = data / "icons/hicolor/scalable/mimetypes"
    for folder in (mime / "packages", apps, icons, root / "config", root / "cache"):
        folder.mkdir(parents=True)
    env = dict(PATH=os.environ["PATH"], HOME=str(root), LC_ALL="C",
               XDG_DATA_HOME=str(data), XDG_CONFIG_HOME=str(root / "config"),
               XDG_CACHE_HOME=str(root / "cache"))
    control = apps / "other.desktop"
    original = ("[Desktop Entry]\nType=Application\nName=Other\nExec=/usr/bin/true %f\n"
                "MimeType=text/plain;\n")
    control.write_text(original)
    pending = root / "pending"
    def run(mode, expected=0):
        proc = subprocess.run([sys.executable, "-c", worker, mode], env=env,
                              cwd=root, timeout=110)
        check(proc.returncode == expected, f"{mode} exited {proc.returncode}")

    def verify(circle):
        kinds = {"application/x-linst-m0-retry": "*.linstapp",
                 "application/x-linst-m0-retry-diamond": "*.diamond.linstapp"}
        removed = "application/x-linst-m0-retry-circle"
        if circle:
            kinds[removed] = "*.circle.linstapp"
        patterns = {row.split(":")[1]: row.split(":")[2]
                    for row in (mime / "globs2").read_text().splitlines()
                    if row and not row.startswith("#") and row.count(":") >= 2}
        cache = dict(line.split("=", 1) for line in (apps / "mimeinfo.cache").read_text().splitlines()
                     if "=" in line)
        binary = (mime / "mime.cache").read_bytes()
        check(control.read_text() == original and control.name in cache.get("text/plain", "").split(";"),
              "unrelated handler changed")
        for kind in set(kinds) | {removed}:
            exists = kind in kinds
            states = [kind in patterns, "retry.desktop" in cache.get(kind, "").split(";"),
                      (kind.encode() + b"\0") in binary, (mime / (kind + ".xml")).is_file()]
            check(all(state == exists for state in states), f"{kind} inconsistent: {states}")
            if exists:
                check(patterns[kind] == kinds[kind], f"wrong glob for {kind}")
        check((icons / "application-x-linst-m0-retry-circle.svg").exists() == circle,
              "wrong Circle icon state")
        check((icons / "application-x-linst-m0-retry-diamond.svg").read_bytes() == diamond,
              "Diamond icon changed")

    run("setup")
    diamond = (icons / "application-x-linst-m0-retry-diamond.svg").read_bytes()
    verify(True)
    pending.write_text("remove circle\n")
    run(stage, 73)
    check(pending.read_text() == "remove circle\n", "pending request lost")
    # Confirm that the intended partial state actually reached disk.
    key = "application/x-linst-m0-retry-circle"
    observed = (key in (mime / "packages/retry.xml").read_text(),
                key in (mime / "globs2").read_text(),
                key in (apps / "mimeinfo.cache").read_text(),
                (icons / "application-x-linst-m0-retry-circle.svg").exists())
    expected = {"after-xml": (False, True, True, True),
                "between-databases": (False, False, True, True),
                "after-icon": (False, False, False, False)}
    check(observed == expected[stage], f"{stage} unexpected partial state {observed}")
    run("retry")
    verify(False)
    # Replay the pending request once more before acknowledging completion.
    run("retry")
    verify(False)
    pending.unlink()
    print("  PASS: retry and repeat preserved Diamond, the shared type and the unrelated handler.")

for stage in ("after-xml", "between-databases", "after-icon"):
    with tempfile.TemporaryDirectory(prefix="linst-retry-") as directory:
        trial(Path(directory).resolve(), stage)
print("PASS: All three isolated retry cases passed. Temporary trees removed.")
PY
echo "Share $report"
