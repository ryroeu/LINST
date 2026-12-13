#!/usr/bin/env bash
# LINST M0. Observe the Ubuntu VM without requesting a Snap update.
set -euo pipefail
export LC_ALL=C
umask 077

if [[ $EUID == 0 ]] || ! grep -Eq '^ID="?ubuntu"?$' /etc/os-release; then
    echo 'Use a regular terminal on the Ubuntu test VM without sudo.' >&2
    exit 1
fi

# An optional absolute UTC time lets the user start the check in advance.
if (( $# > 1 )); then
    echo "Usage: bash $0 ['YYYY-MM-DD HH:MM UTC']" >&2
    exit 1
fi
target=0
if (( $# )); then
    target=$(date -u -d "$1" +%s)
fi
cd -- "$(dirname -- "$0")"
report=$(mktemp "$PWD/ubuntu-snap-refresh-XXXXXX.txt")
printf 'Report: %s\n' "$report"

observe() {
    local history id
    echo 'LINST M0 Ubuntu GIMP Snap refresh observation v1'
    date -u '+UTC %Y-%m-%d %H:%M:%S'
    date '+Guest time %Y-%m-%d %H:%M:%S %Z'
    snap version
    snap refresh --time
    snap list --all gimp
    history=$(snap changes)
    printf '%s\n' "$history"
    # Include grouped automatic changes even when the summary omits GIMP.
    while read -r id; do
        echo "Tasks for change $id"
        snap tasks "$id" || echo "Task details unavailable for change $id."
    done < <(awk '$1 ~ /^[0-9]+$/ && (tolower($0) ~ /refresh|gimp/) {print $1}' <<< "$history")
    snap info gimp
    echo 'Schedule and active revision at end of observation'
    snap refresh --time
    snap list gimp
    date -u '+UTC %Y-%m-%d %H:%M:%S'
    echo 'Pending updates queried separately after recording the automatic check history'
    snap refresh --list || echo 'Pending update query unavailable.'
}

trap 'echo "Check stopped. Keep $report for review." >&2' ERR
{
    remaining=$((target - $(date +%s)))
    if (( remaining > 0 )); then
        echo "Waiting until $1. Leave the VM awake and this terminal open."
        snap refresh --time
        sleep "$remaining"
    fi
    observe
    echo "Observation complete. Share $report"
} 2>&1 | tee "$report"
