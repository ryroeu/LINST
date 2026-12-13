#!/usr/bin/env bash
# LINST M0. Retrieve the older GIMP candidate without changing installed snaps.
set -euo pipefail
umask 077
export LC_ALL=C

work=$(mktemp -d "$HOME/linst-gimp-snap-XXXXXX")
cd "$work"
printf 'Report: %s/ubuntu-snap-check.txt\n' "$work"

check_candidate() {
    local id=KDHYbyuzZukmLhiogKiUksByRhXD2gYV
    local info metadata fields
    echo 'LINST M0 Ubuntu GIMP Snap candidate v1'
    date -u '+UTC %Y-%m-%d %H:%M:%S'
    if [[ $EUID == 0 || $(uname -m) != aarch64 ]] || ! grep -Eq '^ID="?ubuntu"?$' /etc/os-release; then
        echo 'Run as the regular user in the Ubuntu arm64 VM.'
        return 1
    fi
    if ! command -v unsquashfs >/dev/null; then
        echo 'Missing unsquashfs. Install squashfs-tools before retrying.'
        return 1
    fi
    snap version
    info=$(snap info gimp)
    printf '%s\n' "$info" | grep -E '^(name:|snap-id:|tracking:|installed:|[[:space:]]+(preview|latest)/stable:)'
    if ! grep -Eq "^snap-id:[[:space:]]+$id[[:space:]]*$" <<< "$info" ||
       ! grep -Eq '^[[:space:]]+preview/stable:.*\(553\)' <<< "$info"; then
        echo 'Store ID or preview revision differs from the earlier listing. Review before downloading.'
        return 1
    fi

    echo 'Downloading the preview/stable candidate and its Store assertions.'
    snap download gimp --channel=preview/stable --basename=probe
    test -s probe.snap && test -s probe.assert || { echo 'Missing snap or assertions.'; return 1; }
    sha256sum probe.snap probe.assert
    fields=$(awk '/^type: / {rev = ($2 == "snap-revision")} rev && /^snap-(id|revision|size): / {print}' probe.assert)
    printf '%s\n' "$fields"
    if ! grep -Fxq "snap-id: $id" <<< "$fields" ||
       ! grep -Fxq 'snap-revision: 553' <<< "$fields" ||
       ! grep -Fxq "snap-size: $(stat -c %s probe.snap)" <<< "$fields"; then
        echo 'Unexpected snap ID, revision or size. Stop here.'
        return 1
    fi
    metadata=$(unsquashfs -cat probe.snap meta/snap.yaml)
    printf '%s\n' "$metadata" | grep -E '^(name:|version:|base:|architectures:|[[:space:]]*- (arm64|amd64|all)$)'
    if ! grep -Eq '^name: +gimp$' <<< "$metadata" ||
       ! awk '/^architectures:/ {arch=1; next} /^[^[:space:]-]/ {arch=0}
             arch && /^[[:space:]]*- arm64$/ {ok=1} END {exit !ok}' <<< "$metadata"; then
        echo 'Could not confirm GIMP for arm64. Review metadata.'
        return 1
    fi
    echo 'Candidate matches the recorded ID, revision, size field and architecture.'
    echo 'No assertions imported or signatures authenticated. No app installed.'
}
trap 'echo "Check stopped. Keep $work/ubuntu-snap-check.txt for review." >&2' ERR
check_candidate 2>&1 | tee ubuntu-snap-check.txt
