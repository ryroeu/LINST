#!/usr/bin/env bash
# LINST M0. Test only the recorded Ubuntu arm64 GIMP revision 553 pair.
set -euo pipefail
export LC_ALL=C
umask 077

if [[ ! -t 0 || ! -t 1 || $EUID == 0 ]]; then
    echo 'Run directly in a terminal as your regular user, without sudo or a pipe.' >&2
    exit 1
fi
cd -- "$(dirname -- "$0")"
report=$(mktemp "$PWD/ubuntu-snap-install-XXXXXX.txt")
printf 'Report: %s\n' "$report"

check_pair() {
    local package=c3e06cc8e243bb55b85cafd03d181cfaf0dc441e198e8a0a56b84ec06daffef5
    local assertions=79a01271189f8f3e3d97e73bf1b61b7e918d82f271fda247d832fdbba917dcb7
    printf '%s  probe.snap\n%s  probe.assert\n' "$package" "$assertions" | sha256sum --check -
}

# Match the entire denial, including the command-specific prefix from snap ack.
# Other errors (including failed assertion validation) must stop the test.
access_denied() {
    case "$2" in
        'error: cannot assert: access denied') [[ "$1" == ack ]] ;;
        'error: access denied'|'error: access denied (try with sudo)'|'error: access denied (try with `sudo`)') return 0 ;;
        *) return 1 ;;
    esac
}

snap_step() {
    local output status answer
    echo "Regular user: snap $*"
    if output=$(snap "$@" 2>&1); then
        printf '%s\n' "$output"
        echo "snap $1 succeeded as the regular user."
        return 0
    else
        status=$?
        printf '%s\n' "$output"
        echo "snap $1 exited with status $status."
    fi
    if ! access_denied "$1" "$output"; then
        return "$status"
    fi
    read -r -p "Retry only 'snap $*' with sudo? [y/N] " answer
    if [[ "$answer" != y && "$answer" != Y ]]; then
        echo 'Retry declined.'
        return "$status"
    fi
    check_pair
    echo "Approved retry: sudo snap $*"
    sudo snap "$@"
    echo "snap $1 succeeded with sudo."
}

install_probe() {
    local id=KDHYbyuzZukmLhiogKiUksByRhXD2gYV
    local before after info
    echo 'LINST M0 Ubuntu GIMP Snap installation v2'
    date -u '+UTC %Y-%m-%d %H:%M:%S'
    if [[ $(uname -m) != aarch64 ]] || ! grep -Eq '^ID="?ubuntu"?$' /etc/os-release; then
        echo 'Use the Ubuntu arm64 test guest.'
        return 1
    fi
    snap version
    check_pair
    echo 'Snap inventory before installation'
    before=$(snap list --all)
    printf '%s\n' "$before"
    if grep -Eq '^gimp[[:space:]]' <<< "$before"; then
        echo 'GIMP is already present. No changes requested.'
        return 1
    fi
    echo 'Refresh schedule before installation'
    snap refresh --time
    echo 'Keep GIMP closed. Note any graphical authorization prompts.'
    snap_step ack ./probe.assert
    snap_step install ./probe.snap

    date -u '+UTC %Y-%m-%d %H:%M:%S'
    echo 'Installed GIMP and tracking channel'
    after=$(snap list gimp)
    printf '%s\n' "$after"
    echo 'Snap inventory after installation'
    snap list --all
    snap refresh --time
    snap changes
    info=$(snap info gimp)
    printf '%s\n' "$info"
    if ! awk '$1 == "gimp" && $3 == "553" {seen=1} END {exit !seen}' <<< "$after" ||
       ! grep -Eq "^snap-id:[[:space:]]+$id[[:space:]]*$" <<< "$info"; then
        echo 'Could not confirm revision 553 and the recorded Store ID. Review before continuing.'
        return 1
    fi
    echo 'Confirmed GIMP revision 553 and the recorded Store ID.'
    echo 'Take the 20-asserted snapshot now. No manual refresh was requested.'
}

trap 'echo "Stopped. Keep $report for review before retrying." >&2' ERR
install_probe 2>&1 | tee "$report"
