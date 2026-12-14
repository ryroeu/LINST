#!/usr/bin/env bash
# LINST M0. Run in a disposable Ubuntu, Fedora or Debian desktop VM.
set -euo pipefail
umask 077
if (( $# > 1 )) || [[ -n ${1:-} && $1 != --timed ]]; then
    echo 'Usage: bash check-launchers.sh [--timed]' >&2
    exit 2
fi
mode=${1:-comparison}
if [[ $EUID == 0 || ! -t 0 || -z ${DISPLAY:-}${WAYLAND_DISPLAY:-} ]]; then
    echo 'Use a terminal in the guest desktop session as your regular user.' >&2
    exit 1
fi
# Use simple absolute paths in Desktop Entry Exec fields.
if [[ ! $HOME =~ ^/home/[a-zA-Z0-9._-]+$ ]]; then
    echo 'This VM test expects a standard /home/username path.' >&2
    exit 1
fi
work=$(mktemp -d "$HOME/linst-launch.XXXXXX")
lab="$work/Launchers"
report="$work/launcher-report.txt"
data_home=${XDG_DATA_HOME:-$HOME/.local/share}
mime=application/x-linst-probe
xml="$data_home/mime/packages/linst-probe.xml"
handler="$data_home/applications/linst-probe.desktop"
printf 'Report: %s\n' "$report"

setup() {
    if [[ $mode == --timed ]]; then
        echo 'LINST M0 timed first click v1'
    else
        echo 'LINST M0 launcher comparison v1'
    fi
    date -u '+UTC %Y-%m-%d %H:%M:%S'
    grep '^PRETTY_NAME=' /etc/os-release
    printf 'Desktop=%s Session=%s\nLab=%s\n' "${XDG_CURRENT_DESKTOP:-unknown}" "${XDG_SESSION_TYPE:-unknown}" "$lab"
    for cmd in xdg-mime xdg-open update-mime-database update-desktop-database desktop-file-validate python3; do
        command -v "$cmd" >/dev/null || { echo "Missing command: $cmd"; return 1; }
    done
    if [[ -e "$xml" || -L "$xml" || -e "$handler" || -L "$handler" ]]; then
        echo 'A probe registration already exists. Keep prior results and check the guest snapshot.'
        return 1
    fi
    mkdir -p "$data_home/mime/packages" "$data_home/applications" "$lab" "$work/Opened"
    # Both launchers use a fixed target. Never interpret input file contents.
    cat > "$work/open-probe.py" <<'PY'
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys

work = Path(__file__).resolve().parent
kind = sys.argv[1]
if kind == "mime" and (
    len(sys.argv) != 3 or Path(sys.argv[2]).resolve() != work / "Launchers" / "Probe.linstprobe"
):
    sys.exit("Unexpected launcher path")
with (work / "launches.txt").open("a") as log:
    print(datetime.now(timezone.utc).isoformat(), kind, file=log)
subprocess.run(["xdg-open", str(work / "Opened")], check=True)
PY
    cat > "$lab/Probe.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Desktop Probe
Exec=/usr/bin/python3 $work/open-probe.py desktop
Icon=accessories-calculator
Terminal=false
EOF
    chmod u+x "$lab/Probe.desktop"
    printf 'install-id=old\n' > "$lab/Probe.linstprobe"
    cat > "$xml" <<'XML'
<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="application/x-linst-probe">
    <comment>LINST launcher probe</comment>
    <glob pattern="*.linstprobe"/>
    <icon name="accessories-calculator"/>
  </mime-type>
</mime-info>
XML
    cat > "$handler" <<EOF
[Desktop Entry]
Type=Application
Name=LINST Probe Handler
Exec=/usr/bin/python3 $work/open-probe.py mime %f
Icon=accessories-calculator
Terminal=false
NoDisplay=true
MimeType=$mime;
EOF
    desktop-file-validate "$lab/Probe.desktop" "$handler"
    update-mime-database "$data_home/mime"
    update-desktop-database "$data_home/applications"
    xdg-mime default linst-probe.desktop "$mime"
    local detected selected
    detected=$(xdg-mime query filetype "$lab/Probe.linstprobe")
    selected=$(xdg-mime query default "$mime")
    printf 'Detected type: %s\nDefault handler: %s\n' "$detected" "$selected"
    if [[ $detected != "$mime" || $selected != linst-probe.desktop ]]; then
        echo 'Registration check failed. Keep this report and stop before double-clicking.'
        return 1
    fi
    if [[ $mode == --timed ]]; then
        date -u '+Registration checked at %Y-%m-%d %H:%M:%S UTC'
        echo 'Watch the icon on Probe.linstprobe. Leave Desktop Probe alone.'
        echo 'Do not refresh or open anything until the countdown ends.'
    else
        echo 'Compare the two Probe files. Both request a calculator icon.'
        echo 'Record the first double-click result. Cancel trust or app chooser prompts.'
        echo 'Return to this folder if Opened appears. Leave all files in place.'
    fi
    xdg-open "$lab" </dev/null >"$work/open-folder.log" 2>&1 &
}

trap 'echo "Check stopped. Keep $report for review." >&2' ERR
setup 2>&1 | tee "$report"
if [[ $mode == --timed ]]; then
    read -r -p 'Once Launchers is visible, press Enter here to start the 30-second timer. ' _
    date -u '+Timer started at %Y-%m-%d %H:%M:%S UTC' >> "$report"
    for ((remaining=30; remaining>0; remaining--)); do
        printf '\rWatch Probe.linstprobe. Wait %2d seconds. ' "$remaining"
        sleep 1
    done
    date -u '+Click requested at %Y-%m-%d %H:%M:%S UTC' >> "$report"
    printf '\nNOW: Double-click Probe.linstprobe once. Cancel any chooser.\n'
    echo 'Wait for a result or ten seconds before answering.'
    read -r -p 'What was the initial icon? If it changed, when and to what? ' icon
    read -r -p 'What opened after the double-click? ' result
    printf 'Icon: %s\nProbe.linstprobe: %s\n' "$icon" "$result" >> "$report"
else
    for item in 'Probe.desktop (may appear as Desktop Probe)' 'Probe.linstprobe'; do
        printf '\nDouble-click %s once.\n' "$item"
        read -r -p 'Which icon appeared and what happened? ' result
        printf '%s: %s\n' "$item" "$result" >> "$report"
    done
fi
if [[ -f "$work/launches.txt" ]]; then
    cat "$work/launches.txt" >> "$report"
else
    echo 'No helper launch recorded.' >> "$report"
fi
if [[ $mode == --timed ]]; then
    printf '\n--- Copy this report ---\n'
    cat "$report"
fi
printf 'Share %s\n' "$report"
