#!/usr/bin/env bash
# LINST M0. Run one comparison per fresh restore of Ubuntu 20-asserted.
set -euo pipefail
export LC_ALL=C
umask 077

if [[ $# != 1 || ( $1 != manual && $1 != amend ) ]]; then
    echo 'Usage: bash refresh-gimp-snap.sh manual|amend' >&2
    exit 1
fi
if [[ $EUID == 0 || ! -t 0 || ! -t 1 || $(uname -m) != aarch64 ]] ||
   ! grep -Eq '^ID="?ubuntu"?$' /etc/os-release; then
    echo 'Run directly in a terminal as the regular Ubuntu arm64 user.' >&2
    exit 1
fi

trial=$1
expected=KDHYbyuzZukmLhiogKiUksByRhXD2gYV
cd -- "$(dirname -- "$0")"
report=$(mktemp "$PWD/ubuntu-snap-$trial-XXXXXX.txt")
printf 'Report: %s\n' "$report"

run_trial() {
    local info before after history id status=0
    local -a args=(refresh gimp)
    if [[ $trial == amend ]]; then
        args=(refresh --amend gimp)
    fi
    echo "LINST M0 Ubuntu GIMP Snap $trial refresh v1"
    date -u '+UTC %Y-%m-%d %H:%M:%S'
    snap version
    echo 'Before request'
    snap refresh --time
    snap changes
    info=$(snap info gimp)
    printf '%s\n' "$info"
    before=$(snap list gimp)
    printf '%s\n' "$before"
    if ! grep -Eq "^snap-id:[[:space:]]+$expected[[:space:]]*$" <<< "$info" ||
       ! awk '$1 == "gimp" && $3 == "553" && $4 == "-" {ok=1} END {exit !ok}' <<< "$before"; then
        echo 'Expected the original Store ID, active revision 553 and tracking display "-". No refresh requested.'
        return 1
    fi

    echo "Requesting: sudo snap ${args[*]}"
    sudo snap "${args[@]}" || status=$?
    echo "Refresh command exit status: $status"
    date -u '+UTC %Y-%m-%d %H:%M:%S'
    echo 'After request'
    snap list --all gimp
    history=$(snap changes)
    printf '%s\n' "$history"
    while read -r id; do
        echo "Tasks for change $id"
        snap tasks "$id" || echo "Task details unavailable for change $id."
    done < <(awk '$1 ~ /^[0-9]+$/ && tolower($0) ~ /refresh|gimp/ {print $1}' <<< "$history")
    snap refresh --time
    after=$(snap info gimp)
    printf '%s\n' "$after"
    snap list gimp
    if ! grep -Eq "^snap-id:[[:space:]]+$expected[[:space:]]*$" <<< "$after"; then
        echo 'Could not confirm the original Store ID after the request.'
        return 1
    fi
    echo 'Compare the active revision and change history before attributing an update to this command.'
    return "$status"
}

trap 'echo "Stopped. Save $report before any restore or retry." >&2' ERR
run_trial 2>&1 | tee "$report"
echo "Save $report outside the VM before restoring."
