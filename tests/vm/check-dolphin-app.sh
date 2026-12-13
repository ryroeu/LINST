#!/usr/bin/env bash
# LINST M0. Run in the disposable Fedora KDE guest after the folder-link test.
set -euo pipefail
umask 077
if [[ $EUID == 0 || ! -t 0 || -z ${DISPLAY:-}${WAYLAND_DISPLAY:-} ]]; then
    echo 'Use a terminal in the guest desktop session as your regular user.' >&2
    exit 1
fi
if [[ ! $HOME =~ ^/home/[a-zA-Z0-9._-]+$ ]]; then
    echo 'This VM test expects a standard /home/username path.' >&2
    exit 1
fi
for tool in dolphin desktop-file-validate update-mime-database update-desktop-database gio; do
    command -v "$tool" >/dev/null || { echo "Missing command: $tool" >&2; exit 1; }
done
if [[ ! -x /usr/bin/kwrite && ! -x /usr/bin/kate ]]; then
    echo 'No KWrite or Kate found. Stop here and report this result.'
    exit 1
fi
data=${XDG_DATA_HOME:-$HOME/.local/share}
[[ $data == /* ]] || { echo 'Expected an absolute data directory.' >&2; exit 1; }
id=linst-m0-editor-test
xml="$data/mime/packages/$id.xml"
handler="$data/applications/$id.desktop"
for entry in "$xml" "$handler"; do
    if [[ -e $entry || -L $entry ]]; then
        echo "Existing test registration at $entry. Keep the original run and report."
        exit 1
    fi
done

work=$(mktemp -d "$HOME/linst-editor.XXXXXX")
report="$work/editor-report.txt"
printf 'Report: %s\n' "$report"
trap 'echo "Setup stopped. Keep $report and the terminal output." >&2' ERR
setup() {
    echo 'LINST M0 Dolphin editor link v1'
    date -u '+UTC %Y-%m-%d %H:%M:%S'
    dolphin --version
    echo "Lab: $work"
    mkdir "$work/Links"
    printf 'install-id=editor-test\n' > "$work/target.linstm0editor"
    printf 'LINST M0 - Dolphin opened the editor\nTest folder: %s\n' "$work" > "$work/LINST-result.txt"
    cat > "$work/Links/Editor.desktop" <<EOF
[Desktop Entry]
Type=Link
Name=Editor
Icon=accessories-text-editor
URL=file://$work/target.linstm0editor
EOF
    cat > "$work/open-editor.py" <<'PY'
from datetime import datetime, timezone
from pathlib import Path
import os
import sys

lab = Path(__file__).absolute().parent
target = lab / "target.linstm0editor"
if len(sys.argv) != 2 or sys.argv[1] != str(target) or target.is_symlink():
    sys.exit("Unexpected target")
marker = b"install-id=editor-test\n"
if not target.is_file() or target.stat().st_size != len(marker) or target.read_bytes() != marker:
    sys.exit("Unexpected marker")
# No command or app path comes from the clicked file.
editor = "/usr/bin/kwrite" if os.access("/usr/bin/kwrite", os.X_OK) else "/usr/bin/kate"
with (lab / "launches.txt").open("a") as log:
    print(datetime.now(timezone.utc).isoformat(), "handler received target", editor, file=log)
try:
    os.execv(editor, [editor, str(lab / "LINST-result.txt")])
except OSError as error:
    with (lab / "launches.txt").open("a") as log:
        print("Editor launch failed", error, file=log)
    raise
PY
    cat > "$work/$id.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=LINST M0 Editor Test
Exec=/usr/bin/python3 $work/open-editor.py %f
Terminal=false
NoDisplay=true
MimeType=application/x-linst-m0-editor;
EOF
    desktop-file-validate "$work/Links/Editor.desktop" "$work/$id.desktop"
    mkdir -p "$data/mime/packages" "$data/applications"
    # Create only the two new test registrations. Leave existing defaults alone.
    set -C
    cat > "$xml" <<'XML'
<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="application/x-linst-m0-editor">
    <comment>LINST M0 editor test</comment>
    <glob pattern="*.linstm0editor"/>
  </mime-type>
</mime-info>
XML
    cat "$work/$id.desktop" > "$handler"
    set +C
    update-mime-database "$data/mime"
    update-desktop-database "$data/applications"
    gio info -a standard::content-type "$work/target.linstm0editor"
    gio mime application/x-linst-m0-editor
    echo "In $work/Links double-click Editor.desktop once."
    echo 'Cancel any prompt or chooser. Do not select an app or change permissions.'
}
setup 2>&1 | tee "$report"
dolphin "$work/Links" </dev/null >"$work/dolphin.log" 2>&1 &
read -r -p 'After the result appears or 10 seconds pass, press Enter here. '
{
    if [[ -f $work/launches.txt ]]; then
        cat "$work/launches.txt"
    else
        echo 'No handler entry recorded at check time.'
    fi
    echo "Share $report and a screenshot of the result."
} | tee -a "$report"
