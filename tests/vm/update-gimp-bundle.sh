#!/usr/bin/env bash
# LINST M0. Continue the Debian test without reinstalling or launching GIMP.
set -euo pipefail
umask 077
export LC_ALL=C

if [[ ! -t 0 || ! -t 1 ]]; then
    echo 'Run directly in a terminal without a pipe or redirection.' >&2
    exit 1
fi
# Keep Flatpak's interactive prompts on the terminal while logging checks.
exec 3>&1
cd -- "$(dirname -- "$0")"
report=$(mktemp "$PWD/debian-update-XXXXXX.txt")
printf 'Report: %s\n' "$report"

check_update() {
    local ref=app/org.gimp.GIMP/aarch64/stable
    local parent=6f7804763d2d872afcfd13dc4a6ec6eeb87e885afa0c4f9a0847830af22e0f1c
    local repo="${FLATPAK_USER_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/flatpak}/repo"
    local before after origin url target offered final_origin signature
    echo 'LINST M0 Debian GIMP update v1'
    date -u '+UTC %Y-%m-%d %H:%M:%S'
    if [[ $EUID == 0 || $(uname -m) != aarch64 ]] || ! grep -Eq '^ID="?debian"?$' /etc/os-release; then
        echo 'Run as the regular user in the Debian arm64 VM.'
        return 1
    fi
    if ! command -v ostree >/dev/null; then
        echo 'Install the Debian ostree package before running this check.'
        return 1
    fi
    flatpak --version
    ostree --version
    before=$(flatpak info --user --show-commit "$ref")
    origin=$(flatpak info --user --show-origin "$ref")
    url=$(ostree --repo="$repo" remote show-url "$origin")
    printf 'Ref: %s\nBefore: %s\nOrigin: %s\nURL: %s\n' "$ref" "$before" "$origin" "$url"
    if [[ "$origin" != gimp-origin || ${url%/} != https://dl.flathub.org/repo ]]; then
        echo 'Unexpected app origin. No update requested.'
        return 1
    fi
    target=$(flatpak remote-info --system --show-commit flathub "$ref")
    offered=$(flatpak remote-info --user --show-commit "$origin" "$ref")
    printf 'System Flathub stable: %s\nUser origin offers: %s\n' "$target" "$offered"
    if [[ ! "$target" =~ ^[0-9a-f]{64}$ || "$target" != "$offered" || "$target" == "$parent" ]]; then
        echo 'No distinct, matching stable target. No update requested.'
        return 1
    fi

    if [[ "$before" == "$parent" ]]; then
        echo 'Review the proposed GIMP update in the terminal. Prompts are not logged.'
        if flatpak update --user "$ref" >&3; then
            echo 'Flatpak update command completed.'
        else
            local status=$?
            echo "Flatpak update stopped (exit $status)."
            return "$status"
        fi
    elif [[ "$before" == "$target" ]]; then
        echo 'Already at the stable target. Inspecting the existing deployment only.'
    else
        echo 'Unexpected initial commit. No update requested.'
        return 1
    fi

    flatpak info --user "$ref"
    after=$(flatpak info --user --show-commit "$ref")
    final_origin=$(flatpak info --user --show-origin "$ref")
    printf 'After: %s\nOrigin after: %s\n' "$after" "$final_origin"
    if [[ "$after" != "$target" || "$final_origin" != "$origin" ]]; then
        echo 'Expected target and origin were not both confirmed. Review the report.'
        return 1
    fi
    echo 'Checking the deployed commit against the app origin keyring.'
    signature=$(ostree --repo="$repo" show --gpg-verify-remote="$origin" "$after") || {
        printf '%s\n' "$signature"
        echo 'OSTree could not verify the deployed commit.'
        return 1
    }
    printf '%s\n' "$signature"
    if ! grep -Eq '^[[:space:]]*Good signature from ' <<< "$signature"; then
        echo 'No good signature reported. Verification remains open.'
        return 1
    fi
    if [[ "$before" == "$after" ]]; then
        echo 'Signature found. This run did not observe the update transaction.'
        return 1
    fi
    echo 'Commit changed to the expected target. Compare the signer with the Fedora report.'
}

trap 'echo "Check stopped. Keep $report for review." >&2' ERR
check_update 2>&1 | tee "$report"
