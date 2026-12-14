#!/usr/bin/env bash
# LINST M0. Measure MIME registrations in a throwaway data tree on Fedora.
set -euo pipefail
umask 077
if [[ $EUID -eq 0 ]]; then
    echo 'Run as the regular desktop user, without sudo.' >&2
    exit 1
fi
for tool in python3 update-mime-database update-desktop-database desktop-file-validate; do
    command -v "$tool" >/dev/null || { echo "Missing command: $tool" >&2; exit 1; }
done
report=$(mktemp "$HOME/linst-type-cost.XXXXXX")
echo "Report: $report"
python3 -u - <<'PY' 2>&1 | tee "$report"
from datetime import datetime, timezone
from pathlib import Path
import os
import platform
import statistics
import subprocess
import tempfile
import time

print("LINST M0 launcher type cost v1")
print(datetime.now(timezone.utc).isoformat())
print(platform.freedesktop_os_release().get("PRETTY_NAME"), platform.machine(),
      os.getenv("XDG_CURRENT_DESKTOP", "unknown"))
print("Temporary tree only. Timings exclude KDE session caches and icon rendering.")

def write(path, content):
    path.write_text(content, encoding="utf-8")

def entry(name, types):
    return ("[Desktop Entry]\nType=Application\nName=" + name +
            "\nExec=/usr/bin/true %f\nNoDisplay=true\nMimeType=" +
            ";".join(types) + ";\n")

def definition(kind, pattern, weight):
    return (f'<mime-type type="{kind}"><comment>Test launcher</comment>'
            f'<glob pattern="{pattern}" weight="{weight}"/>'
            f'<icon name="{kind.replace("/", "-")}"/></mime-type>')

def xml(items):
    return ('<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">\n'
            + "\n".join(items) + "\n</mime-info>\n")

def check(condition, message):
    if not condition:
        raise SystemExit("FAIL: " + message)

with tempfile.TemporaryDirectory(prefix="linst-types-") as root:
    home = Path(root).resolve()
    data = home / "data"
    mime = data / "mime"
    packages = mime / "packages"
    apps = data / "applications"
    icons = data / "icons/hicolor/scalable/mimetypes"
    for folder in (packages, apps, icons, home / "config", home / "cache"):
        folder.mkdir(parents=True)
    env = dict(PATH=os.environ["PATH"], HOME=str(home), LC_ALL="C",
               XDG_DATA_HOME=str(data), XDG_CONFIG_HOME=str(home / "config"),
               XDG_CACHE_HOME=str(home / "cache"))

    def run(*cmd):
        subprocess.run(cmd, check=True, env=env, cwd=home, timeout=60)

    def rebuild():
        start = time.perf_counter()
        run("update-mime-database", mime)
        run("update-desktop-database", apps)
        return (time.perf_counter() - start) * 1000

    shared = "application/x-linst-m0-launch"
    control = "application/x-independent-m0-control"
    other = {packages / "control.xml": xml([definition(control, "*.m0control", 50)]),
             apps / "control.desktop": entry("Independent control", [control])}
    for path, content in other.items():
        write(path, content)
    handler = apps / "linst-m0.desktop"
    sample = '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><circle cx="16" cy="16" r="14"/></svg>\n'
    tokens = [f"a{i:03d}" for i in range(1, 101)]
    kinds = {key: f"{shared}-{key}" for key in tokens}
    previous = set()
    print("App types | Initial rebuild ms | Median of 3 repeats ms | Data files | Logical bytes")
    for count in (0, 1, 10, 50, 100, 99, 0):
        active = tokens[:count]
        rules = [definition(shared, "*.linstapp", 50)]
        rules.extend(definition(kinds[k], f"*.{k}.linstapp", 80) for k in active)
        write(packages / "linst-m0.xml", xml(rules))
        write(handler, entry("LINST M0", [shared] + [kinds[k] for k in active]))
        for key in previous - set(active):
            (icons / (kinds[key].replace("/", "-") + ".svg")).unlink()
        for key in set(active) - previous:
            write(icons / (kinds[key].replace("/", "-") + ".svg"), sample)
        run("desktop-file-validate", handler)
        initial = rebuild()

        # Check the first rebuild before repeats can conceal stale entries.
        globs = (mime / "globs2").read_text().splitlines()
        patterns = {line.split(":")[1]: line.split(":")[2] for line in globs
                    if line and not line.startswith("#") and line.count(":") >= 2}
        cache = (apps / "mimeinfo.cache").read_text().splitlines()
        assoc = dict(line.split("=", 1) for line in cache if "=" in line)
        binary = (mime / "mime.cache").read_bytes()
        check(patterns.get(shared) == "*.linstapp" and
              handler.name in assoc.get(shared, "").split(";"), "shared type or handler lost")
        check(all(p.read_text() == value for p, value in other.items()) and
              patterns.get(control) == "*.m0control" and
              "control.desktop" in assoc.get(control, "").split(";"), "control changed")
        for key, kind in kinds.items():
            present = key in active
            states = [kind in patterns, kind in assoc, (kind.encode() + b"\0") in binary,
                      (mime / (kind + ".xml")).is_file(),
                      (icons / (kind.replace("/", "-") + ".svg")).is_file()]
            check(all(state == present for state in states),
                  f"{count} app types, {kind}, expected {present}, glob/association/cache/XML/icon={states}")
            if present:
                check(patterns[kind] == f"*.{key}.linstapp" and
                      handler.name in assoc[kind].split(";"), f"incorrect mapping for {kind}")
        repeated = statistics.median(rebuild() for _ in range(3))
        files = [p for p in data.rglob("*") if p.is_file()]
        size = sum(p.stat().st_size for p in files)
        print(f"{count:9} | {initial:18.1f} | {repeated:22.1f} | {len(files):10} | {size:13}")
        previous = set(active)
print("PASS: Removing one and then all app types preserved the shared handler and independent control.")
PY
