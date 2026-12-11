---
title: Project Brief
---

# LINST project brief: decisions so far

The decisions made so far for the LINST proof of concept, as of December 11, 2026. The [development plan](development-plan.md) turns them into milestones, tasks and tests.

## The idea

Linux has no single, standard way to install an app. LINST proposes a cross-distro spec, in the style of freedesktop.org specs, for **one file extension and one install experience on every distro**. It is a UX contract over formats that already exist, not another packaging format: Flatpak and Snap do the actual installing underneath.

User experience target (modelled on the Mac):

- Download one `.linst` file and double-click it
- One consistent install dialog on every distro
- Every app LINST installs appears as an icon in `~/Applications`
- Drag the icon to the Trash and confirm to uninstall the app and its app data

Repo description: "One file, one install experience on every Linux distro: the .linst spec and proof of concept, built on Flatpak and Snap." The spec, the proof of concept, testing on Debian, Fedora and Ubuntu, and the white paper are all still planned.

## Decisions

| Topic | Decision |
|---|---|
| File extension | `.linst` (Linux install). Checked: not in freedesktop shared-mime-info, no known conflicting use (Adobe's `.lnst` is a different spelling). |
| File type (MIME) | `application/x-linst` for the proof of concept. The white paper treats inclusion in shared-mime-info, IANA registration (most likely under a vendor-tree name such as `application/vnd.linst`) and adoption by distros as separate steps. |
| Magic header | Recommended: fixed bytes at the start of every `.linst` file, so it is recognized even if renamed |
| Language | Python |
| Development machine | MacBook (Apple Silicon), arm64 VMs |
| Architecture scope | Proof of concept tests arm64 only. The design must still port cleanly to amd64 (see rules below). |
| Test matrix | Ubuntu (GNOME), Fedora (KDE), Debian (Cinnamon) |
| Snap strategy | Options A + C only (B and D dropped). See below. |
| Ownership | LINST owns the apps it installs. Only a deletion through LINST ends that, or `linst-unmanage <app>` run by hand for unusual cases, which leaves the app, its data and its snapshots untouched. Updates, gaps in history and LINST not running don't affect ownership, and an app removed and reinstalled some other way is still LINST's. Apps installed before LINST never become LINST's. |
| Uninstall | Once you confirm, purges the app and all of its app data, settings, caches and saved snapshots: `flatpak uninstall --delete-data <ref>` (its `~/.var/app` folder and saved permissions, unless another installed copy of the app still uses them), or `snap remove --purge` plus `snap forget <set-id> <snap>` for each snapshot set holding a snapshot of that snap, so every one goes, however old; then, once the purge completes, LINST's launcher and registry entry. Old snapshots are removed because most users don't know they exist; the confirmation lists them, so a power user can back them up first. Files the app saved elsewhere, such as in `~/Documents`, are never deleted. |

### Snap strategy (A + C)
- **C:** Flatpak on every distro except Ubuntu. On Ubuntu, a snap where one exists.
- **A:** The Ubuntu snap is installed with its Snap Store signature: the `.linst` carries the `.snap` plus its `.assert` file; the handler runs `snap ack`, then `snap install`. No `--dangerous` anywhere. Whether snapd then refreshes it from the Store is tested in M0.
- The packer can fetch both files automatically with `snap download <name>`.
- For offline installs, also bundle the base snap (e.g. `core24`) and any other required snaps, each with its assertion, unless they're already installed.
- If an app has no Store-published snap, Ubuntu users get the Flatpak instead.

### Portability rules (so amd64 works later)
- Python tools run unchanged on both architectures
- The spec defines its own architecture names and maps them: Debian and Snap say `arm64`/`amd64`, Flatpak says `aarch64`/`x86_64`
- One `.linst` can carry payloads for several architectures (like Apple's Universal apps); the handler picks the match
- Never hard-code architecture-specific paths (e.g. `/usr/lib/aarch64-linux-gnu`)
- Choose test apps that have arm64 builds

## Components to build
1. **Spec:** extension, MIME type, magic header, manifest (name, icon, publisher, signature, payloads per backend and architecture), install/uninstall behaviour, Applications folder
2. **Packer tool:** wraps an existing `.flatpak` bundle or Store snap (+ `.assert`) into a `.linst`
3. **Install handler:** registered for `application/x-linst`; one dialog; checks the signature; picks backend and architecture
4. **`~/Applications` + watcher:** one launcher icon per app LINST installs; trashing it and confirming removes the app and its app data through the right backend

## Build plan (order, no dates yet)
1. Spec v0: manifest, MIME type, architecture names
2. Packer + install handler working on Debian (Cinnamon), arm64
3. Applications folder: icons, Trash = uninstall
4. Two more distros: Fedora KDE + Ubuntu GNOME, arm64
5. White paper

## Known issues to plan for
- **Flatpak isn't preinstalled on Debian or Ubuntu**, and Flathub isn't added by default. The handler needs a first-run step that sets up Flatpak and Flathub.
- **The Applications folder is the hardest part to make feel native:** Flatpak and Snap apps aren't single files, so the folder holds stand-in launchers kept in sync with real installs.
- **Each desktop handles file types and the Trash differently** (Nautilus, Dolphin, Nemo), which is why the test matrix covers three desktops.
- **Snaps are system-wide, while LINST installs Flatpaks per user.** Removing a snap from one user's `~/Applications` removes it for every account, so LINST only removes apps it installed, and warns first.

## White paper must cover
- Prior art and why it didn't stick: LSB, Autopackage, Listaller/Limba, Zero Install
- Why LINST is different: a UX contract over existing formats, not a competitor
- Governance through freedesktop.org (how `.desktop` files and other shared specs became universal)
- Why Snap options B (`--dangerous` + own signing) and D (asking Canonical for Store-free signed snaps) were ruled out

## Not yet decided
- Whether AppImage is a backend in the proof of concept (it was listed in early architecture notes; the Snap/Flatpak decision didn't cover it)
- Container format of the `.linst` file and manifest format
- How the `.linst` file itself is signed

The development plan recommends a default for each of these under [Open decisions](development-plan.md#open-decisions); they stay open until confirmed.
