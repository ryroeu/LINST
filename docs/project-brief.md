---
title: Project Brief
---

# LINST project brief: decisions so far

The decisions made so far for the LINST proof of concept, as of December 14, 2026. The [development plan](development-plan.md) turns them into milestones, tasks and tests.

## The idea

Linux has no single, standard way to install an app. LINST proposes a cross-distro spec, in the style of freedesktop.org specs, for **one file extension and one install experience on every distro**. It is a UX contract over formats that already exist, not another packaging format: Flatpak and Snap do the actual installing underneath.

User experience target (modelled on the Mac):

- Download one `.linst` file and double-click it
- One consistent install dialog on every distro
- Every app LINST installs appears as an icon in `~/Applications`
- Drag the icon to the Trash and confirm to uninstall the app and its app data

Repo description: "One file, one install experience on every Linux distro: the .linst spec and proof of concept, built on Flatpak and Snap." M0 includes desktop trials on Debian, Fedora and Ubuntu and an initial SQLite registry. The complete specification, installation workflow and white paper are still planned.

## Decisions

| Topic | Decision |
|---|---|
| File extension | `.linst` (Linux install). Checked: not in freedesktop shared-mime-info, no known conflicting use (Adobe's `.lnst` is a different spelling). |
| File type (MIME) | `application/x-linst` for the proof of concept. The white paper treats inclusion in shared-mime-info, IANA registration (most likely under a vendor-tree name such as `application/vnd.linst`) and adoption by distros as separate steps. |
| Registration order | On every supported distro and desktop, LINST registers the `.linst` installer type and handler during setup. It registers any shared launcher type and handler once during setup too. Before creating a launcher in `~/Applications`, LINST checks that its type and handler are ready, registering any required app-specific type first. |
| Magic header | Recommended: fixed bytes at the start of every `.linst` file, so it is recognized even if renamed |
| Language | Python |
| Development machine | MacBook (Apple Silicon), arm64 VMs |
| Architecture scope | Proof of concept tests arm64 only. The design must still port cleanly to amd64 (see rules below). |
| Test matrix | Ubuntu (GNOME), Fedora (KDE), Debian (Cinnamon) |
| Snap strategy | Options A + C only (B and D dropped). See below. |
| Shared dependencies | LINST never bundles Flatpak runtimes, Snap bases or other backend-managed dependencies for offline installation. The backend reuses installed dependencies or obtains missing ones from its repositories. Maintainers publish security fixes through those channels. |
| Local registry | One [SQLite database per user](registry.md) at `~/.local/share/linst/linst.db` by default. It records managed installations, launcher mappings, pending operations and cleanup. The signed package manifest remains JSON. |
| Ownership | LINST owns only the apps it installs. Ownership ends only when the app is deleted through LINST, or when `linst-unmanage <app>` is run, which leaves the app, its data and its snapshots untouched. Installs made with other tools are never LINST's, and nothing they do changes LINST's ownership. |
| Uninstall | Once you confirm, purges the app and all of its app data, settings, caches and saved snapshots: `flatpak uninstall --delete-data <ref>` (its `~/.var/app` folder and saved permissions, unless another installed copy of the app still uses them), or `snap remove --purge` plus `snap forget <set-id> <snap>` for each snapshot set holding a snapshot of that snap, so every one goes, however old; then, once the purge completes, LINST's launcher and registry entry. Old snapshots are removed because most users don't know they exist; the confirmation lists them, so a power user can back them up first. Files the app saved elsewhere, such as in `~/Documents`, are never deleted. |

### Snap strategy (A + C)
- **C:** Flatpak on every distro except Ubuntu. On Ubuntu, a snap where one exists.
- **A** · The `.linst` carries the `.snap` and its Store `.assert` file. The handler runs `snap ack`, then `snap install`, without `--dangerous`. Leave subsequent updates to snapd. In the [Ubuntu M0 trials](test-results/ubuntu.md), GIMP refreshed from revision 553 to 564 automatically and on manual request. Neither path required `--amend`.
- The packer can fetch both files automatically with `snap download <name>`.
- The packer includes the app snap and its Store assertion. Snapd resolves the declared base and any other required snaps.
- If an app has no Store-published snap, Ubuntu users get the Flatpak instead.

### Portability rules (so amd64 works later)
- Python tools run unchanged on both architectures
- The spec defines its own architecture names and maps them: Debian and Snap say `arm64`/`amd64`, Flatpak says `aarch64`/`x86_64`
- One `.linst` can carry payloads for several architectures (like Apple's Universal apps); the handler picks the match
- Never hard-code architecture-specific paths (e.g. `/usr/lib/aarch64-linux-gnu`)
- Choose test apps that have arm64 builds

## Components to build
1. **Spec:** extension, MIME type, magic header, manifest (name, icon, publisher, signature, payloads per backend and architecture), install/uninstall behaviour, Applications folder
2. **Packer tool** — A shared Python library wraps existing app builds into a signed `.linst`. The [packaging CLI](cli/index.md) is the first interface. The proposed [LINST Builder](gui/index.md) would use the same library and [editable project file](cli/project.md) after the proof of concept.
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

## Provisional choices for testing

The [v0 working draft](../spec/linst-v0.md) tests a restricted USTAR container with a fixed header, a JSON manifest and an Ed25519 test key. The current packer accepts Flatpak app bundles. The draft includes Snap entries and reserves AppImage for a later version. The [Docker results](test-results/docker.md) distinguish format checks from live desktop and backend evidence.

## Decisions awaiting milestone review
- Whether AppImage is a backend in the proof of concept (it was listed in early architecture notes; the Snap/Flatpak decision didn't cover it)
- Container format of the `.linst` file and manifest format
- How the `.linst` file itself is signed

The development plan recommends a default for each of these under [Open decisions](development-plan.md#open-decisions); they stay open until confirmed.
