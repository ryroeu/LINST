---
title: Development Plan
---

# LINST proof of concept: development plan

Last updated December 11, 2026 · Ryan Roberts

## Purpose and success criteria

The proof of concept is done when one `.linst` file installs, launches and uninstalls an app the same way on Debian (Cinnamon), Fedora (KDE) and Ubuntu (GNOME), all on arm64 VMs. It produces evidence for the white paper, so a documented failure counts as a result.

**Demo script**, run on each VM from a clean snapshot:

1. Download `example-app.linst` and double-click it in the file manager.
2. The LINST dialog opens with the app's icon, name, publisher, signature status and the backend it will use.
3. Click Install. If the backend isn't ready (Flatpak on Debian), LINST sets it up first, after one password prompt.
4. The app appears in `~/Applications` with its own icon. Double-clicking it starts the app.
5. Drag the icon to the Trash. Within a few seconds the backend uninstalls the app and a notification confirms it.

**Definition of done**

- The demo passes on all three VMs, or each failure is written up with its cause.
- A `.linst` renamed without its extension is still recognised, through the magic header.
- A tampered `.linst` is refused before anything is installed.
- No `--dangerous` and no hard-coded architecture paths anywhere in the code.
- Spec v0, the code and the test results are in the [LINST repo](https://github.com/ryroeu/LINST).

## Scope

The PoC builds the four components in the [project brief](project-brief.md) and tests them on arm64 only. Everything else is designed for in the spec but not built or tested.

**In scope**

- Spec v0: extension, MIME type, magic header, container layout, manifest, architecture names, install and uninstall behaviour, `~/Applications`
- Packer: wraps a Flathub app as a `.flatpak` bundle, and a Snap Store snap with its `.assert` file
- Install handler: one dialog, signature check, backend and architecture selection, first-run Flatpak and Flathub setup
- `~/Applications` launchers, plus a watcher that uninstalls an app when its launcher goes to the Trash
- Multi-architecture payloads in the file format, even though only arm64 is tested

**Out of scope**

- amd64 testing. The portability rules in the brief still apply to every line of code.
- AppImage as a backend, pending the decision below
- Snap options B and D: `--dangerous`, self-signed snaps, Store-free signing from Canonical
- Fully offline installs. The spec describes bundling base snaps and Flatpak runtimes; the PoC fetches them online.
- An update UI. Apps keep updating through Flathub and the Snap Store as usual.
- Packaging LINST itself as `.deb` or `.rpm`. A script installs it on each VM.
- Formal MIME registration with freedesktop.org, which the white paper proposes

## Open decisions

Nine choices are still open. Each has a recommended default, so work can start now; settle each one by the milestone shown. The first three were left open in the brief; the rest came up while planning.

| Decision | Options | Recommendation | Settle by |
| --- | --- | --- | --- |
| AppImage as a PoC backend | In · out | Out. Reserve the backend name `appimage` in the spec. AppImage has no package manager to uninstall or update through, and few apps ship arm64 builds. | M1 |
| Container format | zip · tar · custom | Magic header followed by an uncompressed POSIX tar. Python's standard library reads it, and the payloads (`.flatpak`, `.snap`) are already compressed. | M1 |
| Manifest format | JSON · TOML · desktop-entry keyfile | JSON with a JSON Schema. The standard library reads and writes it, and nested payload lists fit badly in keyfile format. | M1 |
| How the `.linst` is signed | GPG · Ed25519 · Sigstore | Ed25519 detached signature over the manifest; the manifest holds a SHA-256 for every payload and the icon, so one signature covers the file. Uses `python3-cryptography`. | M1 |
| What a launcher in `~/Applications` is | `.desktop` file · a LINST launcher file with its own MIME type | Decide from the M0 spike. GNOME Files opens `.desktop` files in a text editor instead of launching them ([GNOME Discourse](https://discourse.gnome.org/t/desktop-file-double-click-can-not-launch-application/32433)), so Ubuntu likely needs a LINST launcher type (working name `application/x-linst-app`) that the handler opens. | M0 |
| When the Trash uninstalls | When moved to the Trash · when the Trash is emptied | When the launcher leaves `~/Applications`, as on the Mac. Keep user data. Restoring a launcher from the Trash offers a reinstall (stretch goal). | M3 |
| Dialog toolkit | GTK 4 via PyGObject · Qt via PySide6 · Tk | GTK 4 via PyGObject: one dialog on all three desktops, and the same library gives file monitoring, MIME lookup and notifications. | M2 |
| Where Flatpak installs get updates | Bundle only · Flathub | Build bundles with `--repo-url` and `--runtime-repo` pointing at Flathub, so installs keep updating from Flathub the way Store snaps do ([flatpak build-bundle](https://man7.org/linux/man-pages/man1/flatpak-build-bundle.1.html)). Confirm in the M0 spike. | M0 |
| Privileges | sudo · pkexec helper · snapd's own prompt | Flatpak installs per user, with no root. Root-only steps (`snap ack`, `snap install`, installing the `flatpak` package) go through one small pkexec helper with a polkit action that names LINST. | M2 |

## Architecture

The handler and the watcher only drive Flatpak and Snap through their own commands; LINST never copies app files itself. That keeps it a UX contract over existing formats, as the brief requires.

![LINST drives Flatpak and Snap; it never installs app files itself. The packer wraps existing builds into a signed .linst file; the install handler installs through a backend and adds a launcher to ~/Applications; trashing the launcher makes the watcher uninstall the app.](assets/architecture.svg)

The packer turns existing builds into one signed `.linst`. On double-click the handler installs through a backend (1) and adds a launcher (2); trashing the launcher makes the watcher uninstall through the same backend (3).

**Backend selection.** The handler reads `/etc/os-release` and the machine type, maps the machine type to a LINST architecture name, then picks a payload. On Ubuntu it takes the snap for that architecture if the file has one; otherwise, and on every other distro, it takes the Flatpak. The rule keys on `ID=ubuntu`, not `ID_LIKE`, so Ubuntu-based distros without snapd still get the Flatpak. If no payload matches the architecture, the dialog says so and installs nothing.

**Backend interface.** Every backend implements the same five calls: `available`, `setup`, `install`, `uninstall` and `is_installed`. AppImage can be added later as one more module.

**Privileges.** Flatpak installs go to the user installation (`--user`), so they need no password. Root-only steps run through one pkexec helper: `snap ack`, `snap install`, `snap remove`, and installing the `flatpak` package on first run.

**State.** A registry at `~/.local/share/linst/registry.json` records each app's backend, its Flatpak app ID or snap name, and its launcher path. The watcher reads it to know what to uninstall.

**Repo layout**

```
LINST/
├── spec/                 linst-v0.md, manifest.schema.json, linst-mime.xml
├── src/linst/
│   ├── container.py      magic header + tar, read and write
│   ├── manifest.py       model and schema validation
│   ├── arch.py           LINST, Debian/Snap and Flatpak architecture names
│   ├── select.py         picks backend and payload for this machine
│   ├── signing.py        Ed25519 sign and verify
│   ├── backends/         base.py, flatpak.py, snap.py
│   ├── packer/           linst-pack command
│   ├── handler/          linst-install command and GTK dialog
│   ├── applications/     launchers, registry, watcher
│   └── helper/           privileged steps run through pkexec
├── data/                 handler .desktop file, systemd user unit, polkit policy
├── scripts/              install.sh, uninstall.sh
├── tests/                unit/, vm/
├── docs/test-results/    one file per distro
└── whitepaper/
```

## Development environment and test matrix

All three test VMs run arm64 builds of the current releases, each on a different desktop and file manager. Debian comes first because it needs the most setup.

| Order | Distro | Release | Desktop | File manager | Backend in the PoC | Install image |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Debian | 13 "trixie", current stable ([release info](https://www.debian.org/releases/stable/)) | Cinnamon | Nemo | Flatpak, set up by LINST on first run | Debian arm64 installer, Cinnamon desktop task |
| 2 | Fedora | 45, released 3 Nov 2026 ([download](https://fedoraproject.org/kde/download/)) | KDE Plasma 6.8 | Dolphin | Flatpak | Fedora KDE Plasma Desktop 45, aarch64 live ISO |
| 3 | Ubuntu | 26.04.1 LTS ([download](https://ubuntu.com/download/desktop)) | GNOME | GNOME Files (Nautilus) | Snap with its Store assertion | `ubuntu-26.04-desktop-arm64.iso` |

**Host and VMs.** Development happens on the MacBook (Apple Silicon). Any hypervisor works if it runs arm64 guests and can snapshot or clone a VM: UTM, Parallels Desktop or VMware Fusion. Every test run starts from a clean snapshot.

**Python.** The tools run on each VM's system `python3`, so the code must work on the oldest one: Python 3.13 on Debian 13. Debian, Ubuntu and Fedora mark the system Python as externally managed, so dependencies come from distro packages, never from `pip`:

- Debian and Ubuntu: `python3-gi`, `gir1.2-gtk-4.0`, `python3-cryptography`
- Fedora: `python3-gobject`, `gtk4`, `python3-cryptography`

**Working loop.** Edit on the Mac and run the pure-Python unit tests there. Pull the repo into each VM over git to run the handler and the desktop tests.

**Test apps.** Pick two apps that have both a Flathub aarch64 build and an arm64 snap in the Snap Store, and check this in M0 before writing any code. Candidates to check: VLC, GIMP, Inkscape.

## Milestones

Six milestones follow the brief's build plan, with M0 added in front for setup and spikes. Each ends at a gate you can demonstrate on a VM; no dates are set yet.

![Each milestone ends at a gate you can demonstrate on a VM: M0 environment and spikes, M1 spec v0, M2 packer and install handler, M3 ~/Applications and Trash, M4 Fedora KDE and Ubuntu GNOME, M5 white paper.](assets/milestones.svg)

Work top to bottom: a milestone starts once the one above it passes its gate.

### M0 · Environment and spikes

- [ ] Create the three arm64 VMs (Debian 13 with Cinnamon, Fedora KDE Plasma Desktop 45, Ubuntu 26.04.1 LTS) and snapshot each clean install
- [ ] Scaffold the repo to the layout above, with pytest, ruff and GitHub Actions running the unit tests
- [ ] Spike: build a `.flatpak` bundle from an app installed from Flathub (`flatpak build-bundle` with `--repo-url` and `--runtime-repo`), install it on a clean Debian VM, and check that it then updates from Flathub
- [ ] Spike: `snap download` an app, then `snap ack` and `snap install` it on a clean Ubuntu VM; note what a non-root user is asked for
- [ ] Spike: in Nemo, Dolphin and GNOME Files, put a `.desktop` file and a custom-MIME launcher file in a folder; record whether double-click launches the app and whether the app's icon shows
- [ ] Pick two test apps with a Flathub aarch64 build and an arm64 Store snap
- [ ] Record the settled decisions in the [project brief](project-brief.md)

### M1 · Spec v0

- [ ] Write `spec/linst-v0.md`: extension, MIME type, magic header, container layout, install and uninstall behaviour, `~/Applications`
- [ ] Manifest JSON Schema: id, name, version, publisher, icon, and payloads (backend, architecture, file, SHA-256, backend-specific fields)
- [ ] Architecture table: LINST names mapped to Debian and Snap (`arm64`, `amd64`) and to Flatpak (`aarch64`, `x86_64`)
- [ ] Backend selection rule and the AppImage placeholder
- [ ] shared-mime-info XML with the `*.linst` glob and a magic match on the header
- [ ] Hand-build one example `.linst` and validate it against the schema

### M2 · Packer and install handler (Debian)

- [ ] `container` and `manifest` modules: write, read, validate; extract tar entries with Python's `data` filter so none can land outside the target folder
- [ ] `linst-pack` for Flatpak payloads, with Ed25519 signing (Snap payloads come in M4)
- [ ] `linst-install`: verify the signature and hashes, select backend and architecture, show the GTK dialog, install
- [ ] Flatpak backend: `flatpak install --user --bundle`, uninstall, is-installed
- [ ] First-run setup: install the `flatpak` package through the pkexec helper, then add Flathub to the user installation
- [ ] `scripts/install.sh`: register the MIME type and the handler, make it the default app, install the polkit policy
- [ ] Headless mode (`linst-install --yes`) for the scripted tests

### M3 · ~/Applications and Trash (Debian)

- [ ] Registry at `~/.local/share/linst/registry.json`
- [ ] Launcher writer for `~/Applications`, in the form chosen in M0, with the app's icon
- [ ] Watcher as a systemd user service, using a Gio file monitor on `~/Applications`
- [ ] On removal: uninstall through the recorded backend, keep user data, send a notification
- [ ] At startup: reconcile launchers with what the backends report as installed
- [ ] Stretch: a launcher restored from the Trash offers to reinstall

### M4 · Fedora KDE and Ubuntu GNOME

- [ ] Snap payloads in `linst-pack`: `snap download` gives the `.snap` and its `.assert`
- [ ] Snap backend: `snap ack`, then `snap install`, through the pkexec helper; `snap remove` to uninstall
- [ ] Take the Fedora KDE VM through the demo script and fix Dolphin-specific issues
- [ ] Take the Ubuntu GNOME VM through the demo script and fix GNOME Files-specific issues
- [ ] Fill in the desktop checklist for all three distros

### M5 · White paper

- [ ] Draft from spec v0 and the desktop checklist results
- [ ] Prior art and why it didn't stick: LSB, Autopackage, Listaller/Limba, Zero Install
- [ ] Why LINST is a UX contract over existing formats, not a competitor
- [ ] Governance through freedesktop.org
- [ ] Why Snap options B and D were ruled out

## Testing plan

Testing runs in three layers: unit tests on every commit, scripted install tests inside each VM, and a desktop checklist by hand whose results feed the white paper.

**Unit tests** (pytest, on the Mac and in GitHub Actions)

- Container: write and read, magic detection on a renamed file, rejection of a wrong header
- Manifest: schema validation, missing and unknown fields
- Architecture mapping and backend selection, with `/etc/os-release` and the machine type faked
- Signatures: a changed payload byte, a swapped manifest and an unknown key are all refused
- Tar safety: entries that would land outside the extraction folder are refused

**Scripted tests** (in each VM, from a clean snapshot)

- `linst-install --yes app.linst`, then confirm with `flatpak list --user --app` or `snap list`
- `gio trash ~/Applications/<launcher>`, then confirm the backend no longer lists the app. `gio trash` uses the same freedesktop Trash as the file managers.

**Desktop checklist** (by hand, at the end of M2, M3 and M4). Set each cell as you test; write up every Partial or Fail in `docs/test-results/<distro>.md`.

| Check | Debian (Cinnamon) | Fedora (KDE) | Ubuntu (GNOME) |
| --- | --- | --- | --- |
| Double-click opens the LINST dialog | Not run | Not run | Not run |
| A copy renamed without `.linst` is still recognised | Not run | Not run | Not run |
| Dialog shows icon, name, publisher and signature status | Not run | Not run | Not run |
| A tampered file is refused before install | Not run | Not run | Not run |
| First-run backend setup completes | Not run | Not run | Not run |
| App installs through the expected backend | Not run | Not run | Not run |
| Launcher in `~/Applications` shows the app icon | Not run | Not run | Not run |
| Double-clicking the launcher starts the app | Not run | Not run | Not run |
| Dragging the launcher to the Trash uninstalls the app | Not run | Not run | Not run |
| Installed app updates from Flathub or the Snap Store | Not run | Not run | Not run |

## Risks and mitigations

The biggest risks sit in desktop integration, not in the Python code, which is why M0 spikes them before any building starts.

| Risk | What goes wrong | Mitigation |
| --- | --- | --- |
| GNOME Files doesn't launch `.desktop` files | Launchers in `~/Applications` open as text on Ubuntu | A LINST launcher type that the handler opens; chosen in the M0 spike |
| File managers show per-file icons differently | Launchers show a generic icon instead of the app's | Test thumbnailers and custom-icon metadata in Nemo, Dolphin and GNOME Files during M0 |
| `flatpak build-bundle` from an installed Flathub app doesn't work cleanly | The packer can't wrap Flathub apps | M0 spike; fallback is rebuilding the app from its Flathub manifest with `flatpak-builder` |
| Single-file Flatpak bundles carry no dependencies ([Flatpak docs](https://docs.flatpak.org/en/latest/single-file-bundles.html)) | Installing needs the network to fetch the runtime | Set `--runtime-repo` to Flathub in every bundle; offline installs stay out of scope |
| `snap ack` and `snap install` need root | An extra password prompt on Ubuntu | One pkexec helper with a polkit action, so the prompt names LINST |
| A test app lacks an arm64 build on Flathub or the Snap Store | Both backends can't be shown with one app | Confirm availability in M0 before writing code |
| Desktops remove files from `~/Applications` in different ways | The watcher misses an uninstall | Treat any removal (move to Trash or permanent delete) as uninstall, and reconcile launchers with the backends at startup |
| Scope creep: AppImage, an update UI, amd64 | The PoC never finishes | Hold to the out-of-scope list; park ideas under future work in the white paper |

## Sources

This plan builds on the [project brief](project-brief.md). Outside sources:

- [Debian "trixie" release information](https://www.debian.org/releases/stable/), and the [Debian Trixie wiki page](https://wiki.debian.org/DebianTrixie) for its Python 3.13
- [Fedora KDE Plasma Desktop 45 download](https://fedoraproject.org/kde/download/), with aarch64 images
- [Ubuntu Desktop download](https://ubuntu.com/download/desktop), 26.04.1 LTS with an arm64 image
- [GNOME Discourse: desktop file double-click can not launch application](https://discourse.gnome.org/t/desktop-file-double-click-can-not-launch-application/32433)
- [flatpak-build-bundle(1) manual page](https://man7.org/linux/man-pages/man1/flatpak-build-bundle.1.html)
- [Flatpak documentation: single-file bundles](https://docs.flatpak.org/en/latest/single-file-bundles.html)
- [Snapcraft forum: download snaps and install offline](https://forum.snapcraft.io/t/download-snaps-and-install-offline/15713), for `snap ack` before `snap install`
