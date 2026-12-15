---
title: Development Plan
---

# LINST proof of concept: development plan

Last updated December 15, 2026

## Purpose and success criteria

The proof of concept passes when one `.linst` file installs, launches and uninstalls an app the same way on Debian (Cinnamon), Fedora (KDE) and Ubuntu (GNOME), all on arm64 VMs. It is complete once every applicable check has run on all three: a failure written up with its cause is a result for the white paper, but not a pass.

**Demo script**, run on each VM from a clean snapshot with LINST installed by `scripts/install.sh`:

1. Download `example-app.linst` and double-click it in the file manager.
2. The LINST dialog opens with the app's icon, name, publisher, signature status and the backend it will use.
3. Click Install. If the backend isn't ready (Flatpak on Debian), LINST sets it up first; the desktop asks for authorization.
4. The app appears in `~/Applications` with its own icon. Double-clicking it starts the app.
5. Drag the icon to the Trash. A notification asks you to confirm; LINST lists the app data and snapshots it will delete, and anything it will keep.
6. Confirm in LINST. The backend removes the app and its app data, and a notification reports it once the backend confirms. Emptying the Trash without confirming leaves the removal pending.

**Definition of done**

- Pass: the demo passes on all three VMs. Complete: every applicable check has run on all three, and each failure is written up with its cause.
- A `.linst` renamed without its extension is still recognised, through the magic header.
- A tampered `.linst` is refused before anything is installed.
- Uninstalling leaves none of the app's eligible data behind: no data folder (unless another installed copy of the app still uses it), no snapshot of that snap of any age, and no registry entry.
- Restoring a trashed launcher before confirming cancels the removal, and renaming a launcher never uninstalls anything.
- Files the app saved outside its own data folders, such as a document in `~/Documents`, are never deleted.
- No `--dangerous` and no hard-coded architecture paths anywhere in the code.
- Spec v0, the code and the test results are in the [LINST repo](https://github.com/ryroeu/LINST).

## Scope

The PoC builds the four components in the [project brief](project-brief.md) and tests them on arm64 only.

**Dependency policy.** The specification and the proof of concept exclude bundled copies of backend-managed dependencies. Flatpak and snapd resolve dependencies and obtain missing ones through their repositories. This keeps security updates in the maintainers' existing distribution channels.

**In scope**

- Spec v0: extension, MIME type, magic header, container layout, manifest, architecture names, install and uninstall behaviour, `~/Applications`
- Packer: wraps a Flathub app as a `.flatpak` bundle, and a Snap Store snap with its `.assert` file
- Install handler: one dialog, signature check, backend and architecture selection, first-run Flatpak and Flathub setup. The dialog is consistent in its fields and buttons; its look can follow each desktop's theme.
- `~/Applications` launchers for the apps LINST installs, plus a watcher that removes an app and its app data after its launcher goes to the Trash and you confirm
- Multi-architecture payloads in the file format, even though only arm64 is tested

**Out of scope**

- Implementing the [LINST Builder GUI](gui/index.md) during the proof of concept. Its design informs the shared packaging library and CLI.
- amd64 testing. The portability rules in the brief still apply to every line of code.
- AppImage as a backend, pending the decision below
- Snap options B and D: `--dangerous`, self-signed snaps, Store-free signing from Canonical
- Guaranteed offline installation. If the backend cannot obtain a missing dependency, LINST reports the failure and offers a retry.
- An update UI. Whether installed apps keep updating from Flathub and the Snap Store is tested in M0, not assumed.
- Packaging LINST itself as `.deb` or `.rpm`. A script installs it on each VM.
- Standardising the MIME type. The white paper treats inclusion in shared-mime-info, IANA registration (most likely under a vendor-tree name such as `application/vnd.linst`) and adoption by distros as separate steps; the PoC uses `application/x-linst`.

## Open decisions

The table tracks open choices and their milestones. The [project brief](project-brief.md#decisions) records the settled rules for SQLite storage, ownership and purging eligible app data.

| Decision | Options | Recommendation | Settle by |
| --- | --- | --- | --- |
| AppImage as a PoC backend | In · out | Out. Reserve the backend name `appimage` in the spec. AppImage has no package manager to uninstall or update through, and few apps ship arm64 builds. | M1 |
| Container format | zip · tar · custom | Magic header followed by an uncompressed POSIX tar. Python's standard library reads it, and the payloads (`.flatpak`, `.snap`) are already compressed. The draft reconstructs each expected USTAR header and streams files only to prevalidated paths with explicit size and count limits. | M1 |
| Manifest format | JSON · TOML · desktop-entry keyfile | JSON with a JSON Schema. The standard library reads and writes it, and nested payload lists fit badly in keyfile format. | M1 |
| How the `.linst` is signed, and how publishers are trusted | GPG · Ed25519 · Sigstore | The manifest is the signed object: an Ed25519 detached signature covers its bytes exactly as stored and is checked separately. The manifest (`manifest.json`) and its signature (`manifest.json.sig`) are required files with fixed names and are left out of the hash list. The manifest holds a SHA-256 for every other file in the archive, including the `.assert`; any file it doesn't list, and any duplicate name, is rejected. Uses `python3-cryptography`. For the PoC, a test key is pinned when LINST is set up and the dialog labels it "LINST test signer" rather than showing a publisher name. Backend verification (snapd's check of the assertion, or a Flatpak bundle signature) appears on its own line; a rebuilt Flatpak bundle may carry no Flathub signature, so the dialog must not imply that Flathub verified it. | M1 |
| What a launcher in `~/Applications` is | Desktop entry, local link or LINST data file | [Proposed architecture](launcher-architecture.md) uses a non-executable data file and one registry-backed handler. Use per-file icons on Nemo and Files. Evaluate content-based icon matching in Dolphin with the compound suffix as a fallback. | M0 |
| What trashing a launcher does | Uninstall at once · mark for removal and confirm | Mark for removal. Each launcher carries a unique install ID, and LINST acts only when the Trash holds that launcher: its install ID plus a Trash info entry with the matching original path ([Trash specification](https://specifications.freedesktop.org/trash/latest/)), so an older launcher trashed from the same place can't trigger it. A verified rename updates the registry and queues any required desktop changes. A launcher deleted outright asks first. Only an explicit LINST confirmation deletes anything; emptying the Trash leaves the request pending, and restoring the launcher cancels it. | M3 |
| Which installs LINST may remove | Any app with a launcher · only apps LINST installed | Only apps LINST installed; an app that was already installed before LINST isn't LINST's to remove. The registry records the backend, the Flatpak ref and installation or the snap's name and Store ID, and the install scope. Those identifiers stay the same across updates. **Decided:** LINST owns only the apps it installs. Ownership ends only when the app is deleted through LINST, or when you run `linst-unmanage <app>`. Installs made with other tools are never LINST's, and nothing they do changes LINST's ownership. Snaps are system-wide, so the confirmation warns that removing one removes it for every account on the machine. | Decided |
| Dialog toolkit | GTK 4 via PyGObject · Qt via PySide6 · Tk | GTK 4 via PyGObject: one dialog on all three desktops, and the same library gives file monitoring, MIME lookup and notifications. | M2 |
| Where installed apps get updates | Bundle only · Flathub and the Snap Store | [Debian](test-results/debian.md) verified a user-requested signed Flathub update after a local bundle install. On [Ubuntu](test-results/ubuntu.md), automatic, manual and amend trials all updated Store-asserted GIMP from 553 to 564. Leave updates to the backend. Removal after an update remains a separate check. | M0 |
| Privileges | sudo · pkexec helper · snapd's own prompt | Flatpak installs per user, with no root. Root-only steps (`snap ack`, `snap install`, `snap remove --purge`, `snap forget <set-id> <snap>`, installing the `flatpak` package) go through one small pkexec helper with a polkit action that names LINST. The helper accepts only those operations and checks each target. Prompts come from the desktop session, never from the background watcher, which only records a pending request ([pkexec manual](https://polkit.pages.freedesktop.org/polkit/pkexec.1.html)). | M2 |

## Architecture

The handler and the watcher only drive Flatpak and Snap through their own commands; LINST never copies app files itself. That keeps it a UX contract over existing formats, as the brief requires.

![LINST drives Flatpak and Snap; it never installs app files itself. The packer wraps existing builds into a signed .linst file; the install handler installs through a backend and adds a launcher to ~/Applications; trashing the launcher and confirming makes the watcher uninstall the app and its app data.](assets/architecture.svg)

The packer turns existing builds into one signed `.linst`. On double-click the handler installs through a backend (1) and adds a launcher (2). Trashing the launcher starts a removal request; once you confirm, the watcher uninstalls the app and its data through the same backend (3).

**Backend selection.** The handler reads `/etc/os-release` and the machine type, maps the machine type to a LINST architecture name, then picks a payload. On Ubuntu it takes the snap for that architecture if the file has one; otherwise, and on every other distro, it takes the Flatpak. The rule keys on `ID=ubuntu`, not `ID_LIKE`, so Ubuntu-based distros without snapd still get the Flatpak. If no payload matches the architecture, the dialog says so and installs nothing.

**Backend interface.** Every backend implements the same five calls: `available`, `setup`, `install`, `uninstall` and `is_installed`. AppImage can be added later as one more module.

**Privileges.** Flatpak installs go to the user installation (`--user`), so they need no password. Root-only steps run through one pkexec helper that accepts only `snap ack`, `snap install`, `snap remove --purge`, `snap forget <set-id> <snap>` and installing the `flatpak` package, and checks each target. Authorization prompts appear in the desktop session; a cancelled or failed prompt leaves the request pending or failed in the registry rather than half done.

**Local state.** The [SQLite registry](registry.md) defaults to `~/.local/share/linst/linst.db`. The installer, watcher, launcher handler and `linst-unmanage` will share one Python storage module. Record the install ID, backend identity and scope, launcher and icon mapping, confirmed snapshot targets and unfinished work. A revision check prevents a stale event from completing a newer operation. Verify external changes separately before marking work complete. Keep the signed package manifest in JSON.

**Ending ownership by hand.** `linst-unmanage <app>` is the one manual way to end LINST's ownership, for unusual cases. It asks for confirmation in the terminal, closes any pending removal or cleanup, and deletes the app's launcher and registry entry. The app, its data and its snapshots are left untouched. It needs no root, because the registry belongs to the user.

**Uninstall.** A confirmed removal is a full purge of the app, all of its app data, settings and caches, and its saved snapshots:

- Flatpak: `flatpak uninstall --delete-data <ref>`, always naming the app, removes its folder in `~/.var/app` and its saved permissions ([Flatpak command reference](https://docs.flatpak.org/en/latest/flatpak-command-reference.html)). That folder is shared by every installed copy of the app, and Flatpak deletes it without checking for others ([uninstall source](https://github.com/flatpak/flatpak/blob/1.16.6/app/flatpak-builtins-uninstall.c)). So LINST first checks both the user and the system installations, and leaves out `--delete-data` while another copy of the app remains; the confirmation says so.
- Snap: `snap remove --purge` keeps no new snapshot, and LINST runs `snap forget <set-id> <snap>` once for each snapshot set that holds a snapshot of that snap, so every one goes, however old. Naming the snap keeps other apps' backups in the same snapshot set safe. Old snapshots go because most users don't know they exist; the confirmation lists them, so a power user can back them up first.
- Only after the purge completes does LINST delete the launcher and the registry entry, so an interrupted purge can be retried.

Files the app saved anywhere else, such as a document in `~/Documents` or an exported photo, are never touched, and the confirmation says so. Notifications can be dismissed and their buttons are optional ([Desktop Notifications Specification](https://specifications.freedesktop.org/notification/latest-single/)), so a pending removal is notified again at the next login and listed when LINST opens. A removal cancelled before anything changes leaves the app installed. If cleanup fails after the app is already gone (Flatpak deletes data only after its uninstall finishes), LINST keeps a cleanup record, reports which data remains, and offers a retry. Before a retry, LINST checks the targets again: a data folder that a reinstall has brought back into use is left alone, and a snapshot that wasn't in the list you confirmed needs a new confirmation.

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
│   ├── packer/           shared packaging library and linst-pack command
│   ├── handler/          linst-install command and GTK dialog
│   ├── applications/     launchers, registry, watcher, linst-unmanage
│   └── helper/           privileged steps run through pkexec
├── data/                 handler .desktop file, systemd user unit, polkit policy
├── scripts/              install.sh, uninstall.sh
├── tests/                unit/, vm/
├── docs/
│   ├── cli/              packaging walkthrough, command reference and project format
│   ├── gui/              LINST Builder design and workflow
│   └── test-results/     one file per distro
└── whitepaper/
```

## Development environment and test matrix

All three test VMs run arm64 builds of the current releases, each on a different desktop and file manager. Debian comes first because it needs the most setup.

| Order | Distro | Release | Desktop | File manager | Backend in the PoC | Install image |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Debian | 13 "trixie", current stable ([release info](https://www.debian.org/releases/stable/)) | Cinnamon | Nemo | Flatpak, set up by LINST on first run | Debian arm64 installer, Cinnamon desktop task |
| 2 | Fedora | 45, released 3 Nov 2026 ([download](https://fedoraproject.org/kde/download/)) | KDE Plasma 6.8 | Dolphin | Flatpak | Fedora KDE Plasma Desktop 45, aarch64 live ISO |
| 3 | Ubuntu | 26.10 ([release images](https://cdimage.ubuntu.com/releases/26.10/release/)) | GNOME | GNOME Files (Nautilus) | Snap with its Store assertion | `ubuntu-26.10-desktop-arm64.iso` |

**Host and VMs.** Development happens on the MacBook (Apple Silicon). Any hypervisor works if it runs arm64 guests and can snapshot or clone a VM: UTM, Parallels Desktop or VMware Fusion. Every test run starts from a clean snapshot. Record each VM's exact image and package versions in `docs/test-results/<distro>.md`.

**Python.** The tools run on each VM's system `python3`, so the code must work on the oldest one: Python 3.13 on Debian 13. Debian, Ubuntu and Fedora mark the system Python as externally managed, so dependencies come from distro packages, never from `pip`:

- Debian and Ubuntu: `python3-gi`, `gir1.2-gtk-4.0`, `python3-cryptography`
- Fedora: `python3-gobject`, `gtk4`, `python3-cryptography`

**Working loop.** Run the Python unit tests on the Mac. Use the [Docker Desktop runner](getting-started.md#run-linux-tests-on-the-mac) for unattended Linux checks across all three arm64 distributions. Pull the chosen revision into Fusion for live desktop and backend checks.

**Test apps.** Use GIMP for the primary demonstration and Inkscape for the second app. The [Ubuntu candidate checks](test-results/ubuntu.md) found stable Flathub aarch64 refs and downloaded arm64 snaps with Store assertion files for both. VLC remains a possible Flatpak fallback test.

## Milestones

Six milestones follow the brief's build plan, with M0 added in front for setup and spikes. Each ends at a gate you can demonstrate on a VM; no dates are set yet.

![Each milestone ends at a gate you can demonstrate on a VM: M0 environment and spikes, M1 spec v0, M2 packer and install handler, M3 ~/Applications and Trash, M4 Fedora KDE and Ubuntu GNOME, M5 white paper.](assets/milestones.svg)

Use the gates in order for milestone sign-off. The [Docker trials](test-results/docker.md) let us test draft components early while VM gates remain open. No v0 release has been tagged.

### M0 · Environment and spikes

- [ ] Create the three arm64 VMs (Debian 13 with Cinnamon, Fedora KDE Plasma Desktop 45, Ubuntu 26.10), snapshot each clean install, and record each image and package versions
- [x] Build the [SQLite registry prototype](registry.md) and test isolated state transitions, stale writes and interrupted rename recovery on the development host.
- [x] [Run the registry suite on Fedora](test-results/fedora.md#m0-sqlite-registry). All 14 tests passed with Python 3.15.2 and SQLite 3.54.1.
- [x] [Run the registry suite on Debian](test-results/debian.md#m0-sqlite-registry). All 14 tests passed with Python 3.13.5 and SQLite 3.46.1.
- [x] [Run the registry suite on Ubuntu](test-results/ubuntu.md#m0-sqlite-registry). All 14 tests passed with Python 3.14.8 and SQLite 3.53.4.
- [x] Add a local test runner, pytest configuration, Ruff checks and a [CI workflow](../.github/workflows/tests.yml). The workflow awaits a hosted run.
- [x] Exercise rename, home Trash matching and simulated restoration with a GIO directory monitor in all three disposable containers. See [Docker results](test-results/docker.md).
- [x] Build the exact GIMP ref on [Fedora](test-results/fedora.md) with `flatpak build-bundle`, `--repo-url` and `--runtime-repo`. Install the bundle on Debian and [verify the signed Flathub update, origin and signing key](test-results/debian.md).
- [x] [Repeat the install](test-results/debian.md) from Debian's clean `10-ready` snapshot without a pre-existing user remote.
- [x] [Verify the signed Flathub update](test-results/debian.md) again on that clean installation.
- [x] [Download and install an older Store-asserted snap on Ubuntu](test-results/ubuntu.md). Record the authorization prompts, Store ID, installed revision and tracking display.
- [x] [Verify automatic refresh on Ubuntu](test-results/ubuntu.md). GIMP advanced from 553 to 564 with the same Store ID and tracking display.
- [x] [Verify manual refresh](test-results/ubuntu.md) from `20-asserted` and compare it with the automatic refresh.
- [x] [Compare `snap refresh --amend`](test-results/ubuntu.md) with the other trials from `20-asserted`. Revision 564 became active with the original Store ID.
- [x] [Compare launcher formats in Nemo](test-results/debian.md). Both showed the calculator icon and opened the test folder without prompts.
- [x] [Compare launcher formats in Dolphin](test-results/fedora.md). The desktop entry prompted for a choice. The custom launcher opened directly.
- [x] [Compare launcher formats in GNOME Files](test-results/ubuntu.md). Both files opened in the editor initially. The custom launcher showed the calculator icon and opened the target on retry after a direct GIO launch.
- [x] [Repeat the Ubuntu first-click test](test-results/ubuntu.md) from `10-ready` without an intervening `gio open`. The click cue came 73 seconds after verification. The text icon persisted, the editor opened and the helper logged no launch.
- [x] [Check the Ubuntu icon before reloading](test-results/ubuntu.md). The calculator icon was already visible on returning to the folder.
- [x] [Retry the Ubuntu probe after the icon changed](test-results/ubuntu.md). The same file opened **Opened** with no manual reload or direct GIO launch reported.
- [x] [Verify the Ubuntu retry in the helper log](test-results/ubuntu.md). The single `mime` entry was about 7 minutes 48 seconds after registration verification. The icon change was earlier and was not timed.
- [x] [Observe the Ubuntu icon for eight minutes](test-results/ubuntu.md). The text icon persisted and the first click opened the editor. The calculator was visible after going up one folder and back.
- [x] [Re-enter Launchers before opening either file](test-results/ubuntu.md). The calculator icon appeared immediately on return, before the first double-click.
- [x] [Verify the first double-click after folder re-entry](test-results/ubuntu.md). Files opened **Opened** and the helper recorded one `mime` entry.
- [x] [Test registration before launcher creation on Ubuntu](test-results/ubuntu.md). Registration passed. The original view still showed the text icon, the first click opened the editor and the helper logged no launch.
- [x] [Observe the initial icon in the Ubuntu follow-up](test-results/ubuntu.md). The calculator appeared on first display.
- [x] [Verify Ubuntu registration-first v2](test-results/ubuntu.md). After a six-second delay before file creation, the initial calculator icon, **Opened** folder and one `mime` entry confirmed the first-click result.
- [x] [Verify Ubuntu v2 without a countdown](test-results/ubuntu.md). After the six-second wait before file creation, the calculator appeared immediately and the first double-click opened **Opened** with one `mime` entry.
- [ ] [Test a reload of the original Ubuntu folder](getting-started.md#reload-the-original-ubuntu-folder) before navigating away or opening the file via GIO.
- [x] [Verify Debian registration-first v2](test-results/debian.md). Nemo displayed the calculator immediately. The first double-click opened **Opened** and the helper logged one `mime` entry.
- [x] [Verify Fedora registration-first v2](test-results/fedora.md). Dolphin displayed the calculator immediately. The first double-click opened **Opened** and logged one `mime` entry despite the recurring `qtpaths` warning.
- [x] [Verify distinct per-file icons in GNOME Files](test-results/ubuntu.md). Both custom SVGs appeared alongside the default calculator icon for the same file type.
- [x] [Compare per-file icons in Dolphin](test-results/fedora.md). GIO stored both custom icons. All three files showed the calculator even after refresh.
- [x] [Verify distinct per-file icons in Nemo](test-results/debian.md). Both SVGs appeared alongside the default calculator icon.
- [x] [Verify distinct icons on local desktop links in Dolphin](test-results/fedora.md). Both SVGs and the control icon appeared correctly.
- [x] [Verify that Dolphin follows the local folder links](test-results/fedora.md). Circle and Diamond each opened their intended folder directly.
- [x] [Test application launch through a Dolphin link](test-results/fedora.md). Direct launch failed. Dolphin tried to open the target as a folder and the handler log had no entry at check time.
- [x] [Test Open as File separately](test-results/fedora.md). The handler received the target and KWrite displayed the matching test document after this extra action.
- [x] [Open the target file directly in Dolphin](test-results/fedora.md). KWrite displayed the test document without a prompt and the handler recorded a second entry.
- [x] [Compare icons by file type in Dolphin](test-results/fedora.md). Dolphin displayed distinct icons and GIO reported one default handler for both types.
- [x] [Test both files through the shared handler](test-results/fedora.md). Both opened KWrite and produced distinct Circle and Diamond log entries.
- [x] [Check the default rename in Dolphin](test-results/fedora.md). Only `Circle` was selected. Renaming it to `Orbit` preserved the compound suffix and blue icon without a prompt.
- [x] [Verify the marker and MIME type after rename](test-results/fedora.md). Orbit retained the Circle marker, blue file type and icon name.
- [x] [Open the renamed Fedora probe](test-results/fedora.md) using a temporary handler. Orbit opened the Circle document and the script restored the original handler.
- [x] [Rename the file after the temporary handler records its identity](test-results/fedora.md). Circle opened the matching document and the script restored the original handler.
- [x] [Compare launcher designs](launcher-architecture.md) against the desktop, rename and Trash results.
- [x] [Measure isolated registration cost and cleanup on Fedora](test-results/fedora.md). At 100 types the repeat median was 4.3 ms. Both cleanup steps passed and the final counts matched baseline.
- [x] [Verify both initial folder launches in Dolphin](test-results/fedora.md). Circle and Diamond opened their respective folders. The v1 script removed its temporary registrations on exit.
- [x] [Verify selective removal in Dolphin](test-results/fedora.md). Diamond displayed its icon and opened its target again. GIO classified Circle as plain text while Dolphin still showed its old icon.
- [x] [Check the two remaining sample icons after final cleanup](test-results/fedora.md). Both displayed text icons in Dolphin. The timing of the change is unknown.
- [x] [Test interrupted cleanup and retry in an isolated Fedora data directory](test-results/fedora.md). All three interruptions passed on retry and repeat.
- [x] [Verify recovery in a live Dolphin window](test-results/fedora.md). Retry and repeat cleared Circle’s stale association. Diamond kept its icon and opened the correct folder again.
- [x] [Review the visible KDE suffix](launcher-architecture.md#icons-and-registration). Retain the compound suffix as a fallback. It can wrap onto a second line.
- [x] [Test plain filenames with user.mime_type](test-results/fedora.md#m0-extended-attributes-in-dolphin). The values persisted but all three icons looked alike.
- [x] [Test exact launcher filenames and the shared fallback in Dolphin](test-results/fedora.md#m0-exact-filenames-in-dolphin). Orbit opened Circle’s folder after rename. GIO reported the Circle type while Dolphin showed the fallback square.
- [x] [Compare Orbit before and after reload](test-results/fedora.md#m0-exact-filenames-in-dolphin). All three initial icons matched. Orbit changed from the fallback square to the blue circle on reload.
- [x] [Test a KDE file-change notification](test-results/fedora.md#m0-dolphin-rename-notification). Orbit stayed green in both runs. The first run logged one correct launch and the repeat logged two.
- [x] [Compare an unchanged wait with updating Orbit’s modification time](test-results/fedora.md#m0-dolphin-rename-timestamp). Orbit stayed green through the wait and turned blue after the timestamp update. One launch reached Circle.
- [ ] [Repeat with a 30-second wait](getting-started.md#test-an-orbit-timestamp-change) in the same open view. Record whether the icon changes before the timestamp update.
- [x] [Compare content matches in Dolphin on a private X display](test-results/docker.md#scaling-to-100-registrations). The installation ID stayed inside the launcher, and the icon survived F2 with 1, 2 and 100 registered types.
- [x] [Check cleanup in the same Dolphin window](test-results/docker.md#keeping-a-second-launcher-after-cleanup). Rename, trash, restore and activate the remaining launcher, then verify the shared handler survives the last cleanup.
- [x] [Check the same content rules in Fedora Plasma on Wayland](test-results/fedora.md#m0-content-icons-in-dolphin). The initial icons matched. Orbit retained the blue circle without a warning or reload. Each double-click reached its expected synthetic installation once and v2 cleaned up successfully.
- [ ] Repeat with an already-running Dolphin instance, existing file associations and the folder open during registration.
- [ ] Decide whether to retain the visible KDE suffix for release after testing the shared fallback and real app launchers.
- [x] [Compare Fedora cancellation trials](test-results/fedora.md). Both the desktop terminal and the transient systemd user service displayed a KDE prompt and returned 127.
- [x] [Verify Fedora desktop approval](test-results/fedora.md). The ID check printed `0` and returned exit status 0.
- [x] [Verify Fedora user service approval](test-results/fedora.md). KDE requested a password again. The service printed UID 0 and exited successfully.
- [x] [Verify Debian desktop approval and cancellation](test-results/debian.md). Approval printed UID 0 and exited with 0. Cancellation returned 126. An earlier prompt-free success remains unexplained.
- [x] [Compare Debian user service results](test-results/debian.md). Dismissal returned 126. The approval trial printed UID 0 and exited with 0.
- [x] [Repeat Debian user service cancellation](test-results/debian.md). The graphical password prompt appeared and the service returned 126.
- [x] [Compare Ubuntu cancellation results](test-results/ubuntu.md). Both the desktop terminal and the transient user service reported dismissal with exit status 126.
- [x] [Verify Ubuntu desktop execution](test-results/ubuntu.md). The caller had UID 1000. The approval trial printed UID 0 and exited with 0.
- [x] [Verify Ubuntu user service execution](test-results/ubuntu.md). The approval trial printed UID 0 and exited with 0.
- [x] [Repeat Ubuntu user service cancellation](test-results/ubuntu.md). The graphical password prompt appeared and the service returned 126.
- [ ] Test the handoff from the watcher to confirmation and the helper, including notification dismissal.
- [x] [Verify same-path Trash matching, restoration and renaming in Nemo](test-results/debian.md) with the test script.
- [x] [Verify same-path Trash matching, restoration and renaming in Dolphin](test-results/fedora.md) with the test script.
- [x] [Verify same-path Trash matching, restoration and renaming in GNOME Files](test-results/ubuntu.md) with the test script.
- [ ] Test the watcher on all three desktops. Verify that restoration cancels a pending removal and that renaming the current launcher with an old Trash entry present triggers no new removal request.
- [ ] Before installing LINST, double-click a `.linst` on each stock VM and note what happens, for the white paper
- [x] Pick two test apps with a Flathub aarch64 build and an arm64 Store snap — [GIMP and Inkscape](test-results/ubuntu.md)
- [ ] Record the settled decisions in the [project brief](project-brief.md)

### M1 · Spec v0

[Working draft](../spec/linst-v0.md) · [Manifest schema](../spec/manifest.schema.json) · [MIME registration](../spec/linst-mime.xml)

Checked items record draft implementation. The choices in the open decisions table remain subject to the desktop and removal gates.

- [x] Review the [editable project proposal](cli/project.md) alongside the signed manifest. Define which project fields become release metadata and which remain local.
- [x] Write `spec/linst-v0.md`: extension, MIME type, magic header, container layout, install and uninstall behaviour, `~/Applications`
- [x] Manifest JSON Schema: id, name, version, publisher, icon, payloads (backend, architecture, file, backend-specific fields) and a SHA-256 for every file except the manifest and its signature, which have fixed names
- [x] Architecture table: LINST names mapped to Debian and Snap (`arm64`, `amd64`) and to Flatpak (`aarch64`, `x86_64`)
- [x] Backend selection rule and the AppImage placeholder
- [x] Limit package payloads to app builds and their verification files. Exclude separate runtime bundles, base snaps and offline dependency repositories.
- [x] Signing and trust: the manifest as the signed object, with it and its signature under fixed names and outside the hash list, hashes for every other file, rejection of unlisted and duplicate entries, the PoC's "LINST test signer" label, and backend verification shown separately
- [x] Uninstall rules: what counts as a trashed launcher (its install ID), which installs LINST may remove, exactly what data is deleted, and what is never touched
- [x] shared-mime-info XML with the `*.linst` glob and a magic match on the header
- [x] Generate a signed Field Notes example from a locally built Flatpak and validate it against the schema. Each test uses new temporary keys and files.
- [ ] Throwaway prototype for the gates: a stub handler that opens the example `.linst` and shows its manifest fields, and a command-line script that removes an app by the uninstall rules; M2 and M3 replace both
- [x] [Verify desktop association dispatch through GIO](test-results/docker.md#installer-preview-through-the-desktop-association) into the GTK preview on all three distributions, including the extensionless installer and tampered input.
- [ ] Gate: with the MIME rule installed, open the example `.linst`, with and without its extension, in Nemo, Dolphin and GNOME Files
- [ ] Gate: before tagging v0, run a minimal end-to-end removal on Debian (Flatpak) and Ubuntu (snap), covering confirm, cancel and retry, an app installed before LINST, two user accounts, and files saved outside the app's data folder; check that every account's `~/snap/<name>` is gone, that a second installed copy of a Flatpak keeps its shared data, that an unrelated app's snapshot in the same set survives, that a LINST snap can still be removed after it updates, and that a cleanup failure after removal can be retried to finish. Then check ownership: a normal update and a stretch with LINST stopped both keep it; an app installed with another tool is never LINST's; and `linst-unmanage` ends it while leaving the app, its data and its snapshots untouched

### M2 · Packer and install handler (Debian)

- [x] Implement the draft [container](../src/linst/container.py) and [manifest](../src/linst/manifest.py) with strict per-member headers and streaming into private, fixed paths. No general tar extraction is used.
- [x] Package a local Flatpak, sign with Ed25519 and verify through the [CLI](cli/index.md) in all three containers. Snap export and production trust remain outside this check.
- [x] Add a read-only verified CLI preview with host selection. The GTK preview and install prompts also run on three private X11 displays.
- [x] [Drive the mapped GTK install dialog through the user Flatpak backend](test-results/docker.md#gtk-approval-through-flatpak) on all three images. Verify close, Cancel, Install and duplicate refusal with a test signer.
- [ ] `linst-install`: verify the manifest's signature against the pinned key and every other file's hash, select backend and architecture, show the GTK dialog, install
- [x] Reserve targets in SQLite before a Flatpak install, verify the installed ref and commit and complete the record before publishing a launcher. Reopen an unfinished test attempt without adopting it.
- [x] [Interrupt an isolated Flatpak install](test-results/docker.md#interrupted-flatpak-installs) after reservation, after backend verification and during the final SQLite transaction. Confirm that restarts keep the attempt visible without adopting a target.
- [ ] Design explicit operator recovery of unfinished attempts and test it against a replaced or independently installed target.
- [x] Exercise user bundle installation, libflatpak inventory and [confirmed removal](test-results/docker.md#live-flatpak-inventory-and-confirmed-removal) with and without a second user branch.
- [ ] Test the same app in a system installation and a user installation, including shared permissions and a second account.
- [ ] pkexec helper that accepts only its fixed operations and checks each target
- [ ] First-run setup: install the `flatpak` package through the pkexec helper, then add Flathub to the user installation
- [ ] In `scripts/install.sh`, register the `.linst` installer type and its default handler, register any shared launcher type and handler, update the desktop and MIME databases, and install the polkit policy. Reuse existing correct registrations on subsequent runs.
- [x] Headless mode (`linst-install --yes`) for isolated user Flatpak tests. The installer checks the bundle and installed commit before recording ownership. Desktop publication remains pending.

### M3 · ~/Applications and Trash (Debian)

**Container evidence, 15 December.** [Docker results](test-results/docker.md) cover real GIO events, a private Flatpak installation, GTK prompts, and separate registry and cleanup steps. Full desktop gates below stay open.

- [x] Verify a launcher against the database and installed user Flatpak ref with `linst-launch --check`. Block activation during a removal request.
- [x] [Test failed writes and name collisions](test-results/docker.md#launcher-publication-failures) before publishing a launcher.
- [ ] Check abrupt termination during publication and recovery of leftover staging files.
- [x] Observe rename, Trash and restore with a GIO monitor in a disposable home. Retain requests after emptying Trash and reject duplicate and stale markers.
- [x] Check shared Flatpak data with two branches. Preserve data used by the second branch. Check that unmanagement leaves the installed app intact.
- [x] Distinguish GTK dismissal, cancellation and approval. Display the all-account warning and exact snapshot sets for simulated Snap evidence.

- [ ] Integrate the [SQLite registry](registry.md) with the launcher handler, watcher, confirmation UI and `linst-unmanage`. Verify pending desktop changes and failed cleanup across restarts.
- [ ] Before creating a launcher on any desktop, register any required app-specific type and verify the launcher type and handler. If registration fails, report the failure and leave the launcher unpublished.
- [ ] Write the launcher to `~/Applications` in the form chosen in M0, with the app's icon.
- [x] Run a [foreground watcher](registry.md#inspect-a-disposable-installation) with GIO. Verify delayed Trash metadata, concurrent confirmation, a second process checking state and clean shutdown.
- [ ] Install and verify the watcher as a systemd user service and test notifications across login.
- [ ] Treat a launcher as trashed only when the Trash holds a file with its install ID and a matching original path; a verified rename updates the registry and schedules desktop reconciliation, and a launcher deleted outright asks first
- [ ] Mark the app for removal and ask for confirmation in a notification that lists the app data and snapshots to be deleted and anything kept; warn when a snap is removed for every account
- [ ] On explicit confirmation only (emptying the Trash leaves the request pending): check that the backend still holds the recorded install, uninstall it and its app data by the rules above, delete the launcher and registry entry, and notify once the backend confirms
- [ ] Pending removals: notify again at the next login and list them when LINST opens
- [ ] Cleanup records: if cleanup fails after the app is gone, report which data remains and offer a retry; check the targets again before retrying
- [ ] Ownership: LINST owns only the apps it installs; ownership ends only on a deletion through LINST or `linst-unmanage`; installs made with other tools are never LINST's
- [ ] `linst-unmanage <app>`: confirm in the terminal, close any pending removal or cleanup, delete the launcher and registry entry, and leave the app, its data and its snapshots untouched
- [ ] Restoring the launcher from the Trash cancels a pending removal
- [ ] At startup: reconcile launchers, pending removals and backend state, and report mismatches instead of acting on them

### M4 · Fedora KDE and Ubuntu GNOME

- [ ] Snap payloads in `linst-pack`: `snap download` gives the `.snap` and its `.assert`
- [ ] Snap backend: `snap ack`, then `snap install`, through the pkexec helper; `snap remove --purge` plus `snap forget <set-id> <snap>` for each snapshot set holding that snap to uninstall; ownership tracked by name and Store ID across updates
- [ ] Take the Fedora KDE VM through the demo script and fix Dolphin-specific issues
- [ ] Take the Ubuntu GNOME VM through the demo script and fix GNOME Files-specific issues
- [ ] Fill in the desktop checklist for all three distros

### M5 · White paper

- [ ] Draft from spec v0 and the desktop checklist results
- [ ] Prior art and why it didn't stick: LSB, Autopackage, Listaller/Limba, Zero Install
- [ ] Why LINST is a UX contract over existing formats, not a competitor
- [ ] Governance through freedesktop.org
- [ ] MIME standardisation as separate steps: shared-mime-info, IANA registration (most likely in the vendor tree), distro adoption
- [ ] Why Snap options B and D were ruled out

## Proposed follow-up after M5

Consider [LINST Builder](gui/index.md) for a future M6. Its [graphical workflow](gui/workflow.md) would use the same saved projects, validation, signing and export operations as the CLI. Keep this proposal separate from the proof-of-concept completion criteria and describe its implementation status in the white paper.

## Testing plan

Run unit tests on each commit and [headless Linux checks](getting-started.md#run-linux-tests-on-the-mac) while editing. Use the VMs for scripted install tests and the desktop checklist. Record the observed desktop results for the white paper.

**Unit tests** (pytest, on the Mac and in GitHub Actions)

- Container: write and read, magic detection on a renamed file, rejection of a wrong header
- Manifest: schema validation, missing and unknown fields
- Architecture mapping and backend selection, with `/etc/os-release` and the machine type faked
- Signatures: a changed payload byte, a swapped manifest and an unknown key are all refused
- Tar safety: entries that would land outside the extraction folder, and archives over the size or file-count limits, are refused
- Uninstall rules: a rename, a move elsewhere, a missing Trash info entry and an older launcher trashed from the same path never trigger a removal
- Archive members: files the manifest doesn't list, and duplicate names, are refused; the manifest and its signature must be present under their fixed names
- Ownership: only a deletion through LINST or `linst-unmanage` ends it; an install made with another tool is never LINST's

**Scripted tests** (in each VM, from a clean snapshot)

- `linst-install --yes app.linst`, then confirm with `flatpak list --user --app` or `snap list`
- `gio trash ~/Applications/<launcher>`, confirm the removal in headless mode, then check that the backend no longer lists the app and that its data folder is gone. `gio trash` uses the same freedesktop Trash as the file managers.

**Desktop checklist** (by hand, at the end of M2, M3 and M4). Set each cell as you test; write up every Partial or Fail in `docs/test-results/<distro>.md`. N/A marks a check for the backend that distro doesn't use.

| Check | Debian (Cinnamon) | Fedora (KDE) | Ubuntu (GNOME) |
| --- | --- | --- | --- |
| With LINST installed, double-click opens the LINST dialog | Not run | Not run | Not run |
| A copy renamed without `.linst` is still recognised | Not run | Not run | Not run |
| Dialog shows icon, name, publisher and signature status | Not run | Not run | Not run |
| A tampered file is refused before install | Not run | Not run | Not run |
| First-run backend setup completes | Not run | Not run | Not run |
| App installs through the expected backend | Not run | Not run | Not run |
| Launcher in `~/Applications` shows the app icon | Not run | Not run | Not run |
| First double-click starts the app without refreshing or reopening the folder | Not run | Not run | Not run |
| Trash plus confirmation removes the app and its app data | Not run | Not run | Not run |
| Restoring the launcher from the Trash cancels the removal | Not run | Not run | Not run |
| Renaming a launcher does not uninstall the app | Not run | Not run | Not run |
| Emptying the Trash without confirming leaves the removal pending | Not run | Not run | Not run |
| Files the app saved outside its data folder remain after removal | Not run | Not run | Not run |
| A second installed copy of a Flatpak keeps its shared data | Not run | Not run | N/A |
| An unrelated app's snapshot in the same snapshot set survives | N/A | N/A | Not run |
| A LINST Flatpak can still be removed after it updates | Not run | Not run | N/A |
| A LINST snap can still be removed after it updates | N/A | N/A | Not run |
| A cleanup failure after removal can be retried to finish | Not run | Not run | Not run |
| Restoring and trashing again across a watcher restart works | Not run | Not run | Not run |
| An app installed with another tool is not managed by LINST | Not run | Not run | Not run |
| `linst-unmanage` ends ownership and leaves the app and its data untouched | Not run | Not run | Not run |
| Installed app updates from Flathub or the Snap Store | Not run | Not run | Not run |

**Acceptance checks** for the VM prototypes:

| Scenario | Expected result |
| --- | --- |
| A LINST-managed app gets a normal update | LINST keeps ownership and can still carry out a confirmed purge |
| LINST is stopped for a while, or the backend history has gaps | Ownership is unchanged |
| An app is installed with another tool | LINST doesn't own it, and that install doesn't change LINST's ownership of the apps it installed |
| You run `linst-unmanage` on a managed app | LINST closes any pending request, deletes its launcher and record, and leaves the app, its data and its snapshots untouched |
| You confirm the deletion of a managed app | The backend removes the app, all of its app data and its snapshots; LINST checks that the purge completed, then clears the launcher and record; another app's backup in a shared snapshot set survives, and so does Flatpak data still used by another installed copy of the app |
| Cleanup fails partway through a purge | LINST reports the incomplete purge; a retry finishes it after checking the targets again |

## Risks and mitigations

The biggest risks sit in desktop integration, not in the Python code, which is why M0 spikes them before any building starts.

| Risk | What goes wrong | Mitigation |
| --- | --- | --- |
| GNOME Files opened a desktop entry in an editor | Users cannot launch the app directly | Test the [shared data-file handler](launcher-architecture.md) against actual backend apps. |
| File managers show per-file icons differently | Launchers show a generic icon instead of the app's | Check GIO icon persistence in Nemo and Files and evaluate per-app icon registration on Dolphin. |
| A bundle built from a repository holding the app's exact ref doesn't install or update cleanly | The packer can't wrap Flathub apps | M0 spike; fallback is rebuilding the app from its Flathub manifest with `flatpak-builder` |
| A required runtime or base is missing | The backend may need network access | Point [Flatpak](https://docs.flatpak.org/en/latest/single-file-bundles.html) to Flathub with `--runtime-repo` and let snapd resolve bases. Test a failed download followed by a retry. |
| Root-only steps need a polkit authentication agent | No prompt appears from the background watcher, or the user cancels | Prompts come only from the desktop session; the registry keeps the request pending or failed; one narrow pkexec helper whose polkit action names LINST |
| A test app lacks an arm64 build on Flathub or the Snap Store | Both backends can't be shown with one app | Confirm availability in M0 before writing code |
| A launcher disappears for a reason other than the Trash (rename, move, unavailable folder) | An app and its data are deleted by mistake | Act only on a Trash entry carrying the launcher's install ID, and only after explicit confirmation; report mismatches at startup instead of acting on them |
| Two installed copies of an app share one data folder | Removing one deletes the other's data | LINST checks the user and system installations itself, because Flatpak doesn't, and skips `--delete-data` while another copy remains |
| A snap's revision changes when it updates | LINST can no longer remove an app it installed | Track ownership by snap name and Store ID |
| `snap forget` without a snap name deletes every app's snapshot in a set | Other apps' backups are lost | Always name the snap |
| Snaps are installed for every account | Removing one from a user's folder removes it for everyone | Only remove apps LINST installed; the confirmation warns that it affects every account |
| An app or backend version behaves differently from the tested GIMP builds | Installed apps go stale | Repeat the update checks for other builds. A blank tracking field alone cannot establish whether a snap will refresh. |
| Scope creep: AppImage, an update UI, amd64 | The PoC never finishes | Hold to the out-of-scope list; park ideas under future work in the white paper |

## Sources

This plan builds on the [project brief](project-brief.md) and was revised after five rounds of adversarial review on December 11, 2026. Outside sources:

- [Debian "trixie" release information](https://www.debian.org/releases/stable/), and the [Debian Trixie wiki page](https://wiki.debian.org/DebianTrixie) for its Python 3.13
- [Fedora KDE Plasma Desktop 45 download](https://fedoraproject.org/kde/download/), with aarch64 images
- [Ubuntu 26.10 release images](https://cdimage.ubuntu.com/releases/26.10/release/), with the arm64 desktop image
- [GNOME Discourse: desktop file double-click can not launch application](https://discourse.gnome.org/t/desktop-file-double-click-can-not-launch-application/32433)
- [flatpak-build-bundle(1) manual page](https://man7.org/linux/man-pages/man1/flatpak-build-bundle.1.html)
- [Flatpak documentation: single-file bundles](https://docs.flatpak.org/en/latest/single-file-bundles.html)
- [Snapcraft forum: download snaps and install offline](https://forum.snapcraft.io/t/download-snaps-and-install-offline/15713), for `snap ack` before `snap install`
- [GLib: GFileMonitor::changed](https://docs.gtk.org/gio/signal.FileMonitor.changed.html), for how move events depend on the monitor backend
- [freedesktop.org Trash specification](https://specifications.freedesktop.org/trash/latest/)
- [Snap: data snapshots](https://snapcraft.io/docs/how-to-guides/manage-snaps/create-data-snapshots/), for the snapshot `snap remove` keeps unless `--purge` is used
- [Snap: manage updates](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/)
- [pkexec(1) manual page](https://polkit.pages.freedesktop.org/polkit/pkexec.1.html)
- [Flatpak command reference](https://docs.flatpak.org/en/latest/flatpak-command-reference.html), for what `--delete-data` removes
- [Snap: decommissioning](https://snapcraft.io/docs/explanation/security/decommissioning/), for what `snap remove --purge` leaves behind
- [Desktop Notifications Specification](https://specifications.freedesktop.org/notification/latest-single/)
- [Flatpak 1.16.6 uninstall source](https://github.com/flatpak/flatpak/blob/1.16.6/app/flatpak-builtins-uninstall.c), for how `--delete-data` deletes by app ID
