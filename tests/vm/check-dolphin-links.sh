#!/usr/bin/env bash
# LINST M0. Test local folder links in Dolphin without changing associations.
set -euo pipefail
umask 077
if [[ $EUID == 0 || -z ${DISPLAY:-}${WAYLAND_DISPLAY:-} ]]; then
    echo 'Use a terminal in the guest desktop session as your regular user.' >&2
    exit 1
fi
if [[ ! $HOME =~ ^/home/[a-zA-Z0-9._-]+$ ]]; then
    echo 'This VM test expects a standard /home/username path.' >&2
    exit 1
fi
for tool in dolphin desktop-file-validate; do
    command -v "$tool" >/dev/null || { echo "Missing command: $tool" >&2; exit 1; }
done

work=$(mktemp -d "$HOME/linst-links.XXXXXX")
links="$work/Links"
report="$work/link-report.txt"
printf 'Report: %s\n' "$report"
mkdir "$links"
cat > "$work/Circle.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128">
  <circle cx="64" cy="64" r="57" fill="#1464dd"/>
</svg>
SVG
cat > "$work/Diamond.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128">
  <path d="M64 2 L126 64 L64 126 L2 64 Z" fill="#f97316"/>
</svg>
SVG

setup() {
    echo 'LINST M0 Dolphin local links v1'
    date -u '+UTC %Y-%m-%d %H:%M:%S'
    dolphin --version
    echo "Folder: $links"
    for name in Circle Control Diamond; do
        icon="$work/$name.svg"
        if [[ $name == Control ]]; then icon=accessories-calculator; fi
        target="$work/Opened-$name"
        mkdir "$target"
        entry="$links/$name.desktop"
        # Deliberately non-executable. Only local folder URLs and no Exec key.
        cat > "$entry" <<EOF
[Desktop Entry]
Type=Link
Name=$name
Icon=$icon
URL=file://$target
EOF
        echo "$name.desktop"
        cat "$entry"
        desktop-file-validate "$entry"
    done
    echo 'All three links validated. Take a screenshot before testing Circle.'
    echo 'If a chooser or trust prompt appears, cancel it. Leave permissions unchanged.'
}
setup 2>&1 | tee "$report"
dolphin "$links" </dev/null >"$work/dolphin.log" 2>&1 &
printf 'If the window does not appear, open %s in Dolphin.\n' "$links"
