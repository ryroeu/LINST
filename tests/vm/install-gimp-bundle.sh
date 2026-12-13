#!/usr/bin/env bash
# LINST M0: install only the recorded Fedora artifact in the Debian test VM.
set -euo pipefail
umask 077
export LC_ALL=C
if [[ ! -t 0 || ! -t 1 ]]; then
    echo 'Open a terminal and run this script directly without a pipe or redirection.' >&2
    exit 1
fi
# Flatpak 1.16.6 answers "n" when stdout is a pipe. Save the original
# terminal before tee is attached to the noninteractive checks below.
exec 3>&1
cd -- "$(dirname -- "$0")"
report=$(mktemp "$PWD/debian-install-XXXXXX.txt")
printf 'Report: %s\n' "$report"

check_install() {
    local app=org.gimp.GIMP ref=app/org.gimp.GIMP/aarch64/stable
    local expected=80adb4c328010e25ce579c5a9f6dc475de8df73b7f01578beb8a15e114ca5633
    local parent=6f7804763d2d872afcfd13dc4a6ec6eeb87e885afa0c4f9a0847830af22e0f1c
    local scope apps actual target origin
    echo 'LINST M0 Debian GIMP bundle installation v2'
    date -u '+UTC %Y-%m-%d %H:%M:%S'
    if [[ $EUID == 0 || $(uname -m) != aarch64 ]] || ! grep -Eq '^ID="?debian"?$' /etc/os-release; then
        echo 'Run as the regular user in the Debian arm64 VM.'
        return 1
    fi
    flatpak --version
    # Check only the known filename. Do not follow other paths in a manifest.
    if ! grep -Fxq "$expected  probe.flatpak" SHA256SUMS; then
        echo 'SHA256SUMS does not match the recorded Fedora v2 build.'
        return 1
    fi
    printf '%s  probe.flatpak\n' "$expected" | sha256sum --check -
    for scope in user system; do
        apps=$(flatpak list "--$scope" --app --columns=application)
        if grep -Fxq "$app" <<< "$apps"; then
            echo "GIMP is already installed in the $scope scope. Stopping."
            return 1
        fi
    done
    echo 'User remotes before installation'
    flatpak remotes --user --show-details
    echo 'Runtimes before installation'
    flatpak list --runtime --columns=ref,installation
    echo 'Review the Flatpak prompts in the terminal. Only errors and checks are logged.'
    if flatpak install --user --bundle ./probe.flatpak >&3; then
        echo 'Flatpak install command completed.'
    else
        local status=$?
        echo "Flatpak install stopped (exit $status)."
        return "$status"
    fi
    flatpak info --user "$ref"
    actual=$(flatpak info --user --show-commit "$ref")
    printf 'Installed commit: %s\n' "$actual"
    if [[ "$actual" != "$parent" ]]; then
        echo 'Unexpected installed commit. Stop before updating.'
        return 1
    fi
    echo 'Runtimes after installation'
    flatpak list --runtime --columns=ref,installation
    flatpak remotes --user --show-details
    origin=$(flatpak info --user --show-origin "$ref")
    printf 'Installed app origin: %s\n' "$origin"
    target=$(flatpak remote-info --system --show-commit flathub "$ref")
    printf 'System Flathub stable commit: %s\n' "$target"
    if [[ ! "$target" =~ ^[0-9a-f]{64}$ || "$target" == "$actual" ]]; then
        echo 'Installed commit confirmed. No distinct update target confirmed.'
        return 1
    fi
    echo 'Checking for an update via the installed app origin.'
    local offered
    offered=$(flatpak remote-info --user --show-commit "$origin" "$ref")
    printf 'User origin commit: %s\n' "$offered"
    if [[ "$offered" != "$target" ]]; then
        echo 'The user origin and system Flathub disagree. Review before updating.'
        return 1
    fi
    echo 'Installed commit confirmed. GIMP has not been launched or updated by this script.'
}

trap 'echo "Check stopped. Review $report before retrying." >&2' ERR
check_install 2>&1 | tee "$report"
