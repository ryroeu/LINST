#!/usr/bin/env bash
# LINST M0, attempt 2. Use Flatpak for network operations on the app.
set -euo pipefail
umask 077

work=$(mktemp -d "$HOME/linst-gimp-XXXXXX")
cd "$work"
printf 'Build report: %s/report.txt\n' "$work"

build_bundle() {
    local app=org.gimp.GIMP arch ref head actual source_repo
    local old=6f7804763d2d872afcfd13dc4a6ec6eeb87e885afa0c4f9a0847830af22e0f1c
    local url=https://dl.flathub.org/repo/
    local descriptor="${url}flathub.flatpakrepo"

    echo 'LINST M0 GIMP bundle v2 (Flatpak fetch)'
    date -u '+UTC %Y-%m-%d %H:%M:%S'
    for tool in flatpak ostree curl base64 sha256sum; do
        command -v "$tool" >/dev/null || { echo "Missing command: $tool"; return 1; }
    done
    flatpak --version
    ostree --version
    arch=$(flatpak --default-arch)
    if [[ "$arch" != aarch64 ]]; then
        echo "This recorded GIMP build is for aarch64. Found $arch."
        return 1
    fi
    ref="app/$app/$arch/stable"
    head=$(flatpak remote-info --system --show-commit flathub "$ref")
    printf 'Ref: %s\nSelected commit: %s\nCurrent Flathub commit: %s\n' "$ref" "$old" "$head"
    if [[ ! "$head" =~ ^[0-9a-f]{64}$ || "$head" == "$old" ]]; then
        echo 'No distinct current commit to test. Check the Flathub history.'
        return 1
    fi

    # Scope writes to the new directory, including Flatpak exports and remotes.
    export FLATPAK_USER_DIR="$work/flatpak-user"
    export XDG_DATA_HOME="$work/data"
    source_repo="$FLATPAK_USER_DIR/repo"
    echo 'Adding Flathub to the isolated Flatpak installation.'
    curl --fail --silent --show-error --location --proto '=https' --retry 2 \
        "$descriptor" -o flathub.flatpakrepo
    sed -n 's/^GPGKey=//p' flathub.flatpakrepo | tr -d '\r\n' | base64 -d > flathub.gpg
    if [[ ! -s flathub.gpg ]]; then
        echo 'Missing Flathub signing key. Stopping.'
        return 1
    fi
    sha256sum flathub.gpg
    flatpak remote-add --user --from flathub "$work/flathub.flatpakrepo"
    test -f "$source_repo/config"
    echo 'Checking the selected commit through Flatpak.'
    actual=$(flatpak remote-info --user --commit="$old" --show-commit flathub "$ref")
    if [[ "$actual" != "$old" ]]; then
        echo "Unexpected remote commit: $actual"
        return 1
    fi

    # A Flatpak update needs an installed ref. Stage only the current app in
    # this private installation, then fetch the parent without deploying it.
    echo 'Staging the current GIMP build without runtimes or related extensions.'
    flatpak install --user -y --no-deps --no-related flathub "$ref"
    printf 'Staged stable commit: '
    flatpak info --user --show-commit "$ref"
    echo 'Fetching the earlier commit with Flatpak (download only).'
    flatpak update --user -y --no-deploy --no-deps --no-related --commit="$old" "$ref"
    echo 'Checking the local commit against the Flathub keyring.'
    ostree --repo="$source_repo" show --gpg-verify-remote=flathub "$old"

    # Export from a separate local archive. Never change the installed ref.
    ostree --repo=repo init --mode=archive
    ostree --repo=repo pull-local "$source_repo" "$old"
    ostree --repo=repo refs --create="$ref" "$old"
    actual=$(ostree --repo=repo rev-parse "$ref")
    printf 'Local commit: %s\n' "$actual"
    if [[ "$actual" != "$old" ]]; then
        echo 'Commit mismatch. Stopping before bundle creation.'
        return 1
    fi

    # Embed only the app. Flatpak resolves the runtime through the descriptor.
    flatpak build-bundle --arch="$arch" --repo-url="$url" --runtime-repo="$descriptor" \
        --gpg-keys=flathub.gpg repo probe.partial.flatpak "$app" stable
    test -s probe.partial.flatpak
    mv probe.partial.flatpak probe.flatpak
    sha256sum probe.flatpak | tee SHA256SUMS
    echo 'Bundle created. Debian installation and update checks are pending.'
}

trap 'echo "Build failed. Keep $work/report.txt for diagnosis." >&2' ERR
build_bundle 2>&1 | tee report.txt
