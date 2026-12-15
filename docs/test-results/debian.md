---
title: Debian 13 with Cinnamon test results
---

# Debian 13 with Cinnamon test results

## M0 baseline · 13 December 2026

**Observed before LINST registration.** Nemo reported an unknown file type and no associated program. It offered **Choose a program**.

| Check | Result |
| --- | --- |
| System | Debian GNU/Linux 13 (trixie), `aarch64` |
| Kernel | `6.12.121+deb13-arm64` |
| Session | Cinnamon on X11 |
| File manager | Nemo 6.4.5 |
| Python | 3.13.5 |
| Flatpak | 1.16.6 |
| Flatpak remotes | Flathub (system) |
| Flatpak apps | None listed by `flatpak list --app` |
| VMware Fusion | 26.0.1, snapshot `00-stock` |
| Configured ISO | `debian-13.8.0-arm64-DVD-1.iso` |

## First double-click

The [extension probe](../getting-started.md#first-session) created a 23-byte file named `example-app.linst` with no LINST header or manifest. The test recorded how the file manager handled it before registration.

- **Terminal MIME query** — `application/octet-stream`
- **Evidence** — VM environment check, Flatpak inventory, terminal capture `debian.jpg` and desktop capture `result_debian.jpg`. Original captures are stored separately.
- **Reference SHA-256** — `49499541ffd000c43ee8ee6b30b9ac7654eee9b7955bd62c0dfb33b80e64fcab`, calculated from the probe command.

Flatpak and the system Flathub remote already exist. Test first-run setup without Flatpak on a separate baseline. Preserve this one for testing an existing configuration.

**Next comparison** — Repeat with the real M1 example before registration, then test the registered handler with and without the extension. These checks remain open.

## M0 development environment · 13 December 2026

**Passed after dependency installation.** The following results come from the Debian terminal output and a visual check of the notification.

| Check | Result |
| --- | --- |
| System Python and libraries | Python 3.13.5, GTK 4.18, PyGObject 3.50.0, cryptography 43.0.0 |
| Graphical session | GTK initialized and GDK found the display |
| Git | 2.47.3 |
| Guest checkout | `~/LINST` on `main`, tracking `origin/main` with a clean working tree |
| Commit at clone | `84aa987ce9c4559b2b3f6a5adfe6610c51466cfa` matched the Mac checkout's HEAD |
| Command lookup | `pkexec`, `xdg-mime`, `update-mime-database` and `update-desktop-database` resolved under `/usr/bin` |
| systemd user session | `default.target` active |
| Desktop notification | The `notify-send` test appeared on screen |
| Development snapshot | Fusion lists `10-ready` as a child of `00-stock`. Both snapshots are present. |

The command lookup confirms that the tools are present. Authorization prompts and MIME registration still need their own tests.

## M0 GIMP bundle test · 13 December 2026

### First install attempt · 05:28 UTC

**Transfer passed, installation stopped.** In `debian-install-X4hno9.txt`, the [Fedora bundle](fedora.md) passed the SHA-256 check. The runtime list was empty. Flatpak asked to configure `https://dl.flathub.org/repo/` for the user, printed `n` and could not resolve `org.gnome.Platform/aarch64/51`.

The first script piped the entire install through `tee`. [Flatpak 1.16.6's prompt code](https://github.com/flatpak/flatpak/blob/1.16.6/app/flatpak-tty-utils.c#L160-L179) prints `n` automatically when either standard input or standard output is not a terminal. This was a script error. The result gives no evidence that the user declined or that the runtime was unavailable from Flathub.

### Second install attempt · 05:33 UTC

**Installation and update discovery passed.** In `debian-install-JGceFd.txt`, version 2 kept the Flatpak prompts on the terminal. The Fedora bundle passed the checksum check again. Flatpak 1.16.6 installed GIMP 3.2.8 for the current user from the exact selected commit.

| Check | Result |
| --- | --- |
| App ref | `app/org.gimp.GIMP/aarch64/stable` |
| Installed commit | `6f7804763d2d872afcfd13dc4a6ec6eeb87e885afa0c4f9a0847830af22e0f1c` |
| App origin | `gimp-origin` at `https://dl.flathub.org/repo/` |
| Stable commit offered by both the app origin and system Flathub | `ee9ca8b3dae6b4ea46c041b82080a6ba5a57d77998f0a6c4a108810c48dbe00e` |

The retry began with no installed runtimes. After installation, the user had `org.gnome.Platform/aarch64/51`, the default GL extensions for `26.08` and `26.08-extra`, and the extra codecs extension for `26.08-extra`. Flatpak resolved these separately from the app-only bundle.

The retry already had a per-user `gimp-origin` remote. A per-user `flathub` remote appeared during installation. This prompted the clean repeat below.

### Signed Flathub update · 05:39 UTC

**Passed.** In `debian-update-u5YoYK.txt`, Flatpak 1.16.6 updated the per-user GIMP installation on request. The starting commit matched the Fedora bundle input. The deployed commit matched both stable targets above and listed the starting commit as its parent.

| Check | Result |
| --- | --- |
| Origin before and after | `gimp-origin` |
| Origin URL before update | `https://dl.flathub.org/repo/` |
| Updated commit | `ee9ca8b3dae6b4ea46c041b82080a6ba5a57d77998f0a6c4a108810c48dbe00e` |
| Signature check | libostree 2025.2 reported one good signature from the Flathub Repo Signing Key against the app origin's keyring |
| Signing key ID | `562702E9E3ED7EE8` |
| Primary key ID | `4184DD4D907A7CAE` |

Both key IDs matched the [Fedora source commit check](fedora.md). GIMP still reported 3.2.8. The new build updated Ghostscript from 10.08.0 to 10.08.1, so the commit IDs establish the change.

This run demonstrates a manually requested, signed update through Flatpak. Automatic updates and a signature on the local bundle itself were outside this test.

### Clean installation from `10-ready` · 05:46 UTC

**Passed on the first attempt after restore.** In `debian-install-IbXy8g.txt`, installer v2 confirmed the Fedora bundle checksum. The user had no Flatpak remotes and the runtime inventory was empty. System Flathub was part of the baseline.

Flatpak installed GIMP 3.2.8 at the same bundled commit and added the same four runtime and extension refs as the earlier retry. Both `flathub` and `gimp-origin` appeared as user remotes during this installation. The app used `gimp-origin`, which offered the same stable commit as system Flathub. The install succeeded without the remote left by the interrupted attempt.

### Signed update after clean installation · 05:50 UTC

**Passed.** The [update check](../getting-started.md#flatpak-on-debian) produced `debian-update-OQgQ6q.txt`. Only the run timestamp differed from the 05:39 UTC report. The initial commit matched the clean install, the new commit matched the stable target, and the origin remained `gimp-origin`. OSTree reported a good Flathub signature with signing key ID `562702E9E3ED7EE8` and primary key ID `4184DD4D907A7CAE`.

This completes the M0 Flatpak experiment. The result covers a user-requested update on Debian with system Flathub already configured and no pre-existing user remotes or runtimes.

## M0 launcher comparison · 13 December 2026, 15:23 UTC

**Registration and initial icon display passed.** The screenshot `check_result.jpg` shows the [launcher test](../getting-started.md#compare-two-launcher-formats) in Cinnamon on X11. The script detected `application/x-linst-probe` with `linst-probe.desktop` as its default handler.

| File | Nemo label | Icon before first click |
| --- | --- | --- |
| `Probe.desktop` | Desktop Probe | Calculator |
| `Probe.linstprobe` | Probe.linstprobe | Calculator |

**Both first double-clicks passed.** The tester reported the same behaviour for both launchers. Each opened the empty `Opened` folder in a new Nemo window without a warning or chooser. The screenshots `desktop_probe_result.jpg` and `probe_linstprobe_result.jpg` show the target folder in each run.

The completed `launcher-report.txt` confirms that the helper logged `desktop` at 15:25:59 UTC and `mime` at 15:28:47 UTC. The two entries corroborate the observed folder openings. Both files requested the same icon. The custom type still needs a separate test for distinct per-app icons.

## M0 registration before launcher creation · 14 December 2026, 17:48 UTC

**First display and first double-click passed.** The [registration-first v2 trial](../getting-started.md#register-the-type-before-creating-the-launcher) ran in `~/linst-launch.a685Un/Launchers` on Debian 13 Cinnamon under X11. The script set the default handler at 17:48:44 UTC. At 17:48:50, after the six-second wait, it created `Probe.linstprobe` and verified `application/x-linst-probe` and `linst-probe.desktop`.

Nemo displayed the calculator icon immediately and it stayed visible. The countdown started at 17:49:12 and the click cue appeared at 17:49:42. The first double-click opened **Opened**. The helper logged `2026-12-14T17:50:34.648847+00:00 mime`. The report records the cue and helper invocation, so the actual click time and launch latency remain unknown. The earlier Debian comparison also succeeded without an added wait.

## M0 home Trash comparison · 13 December 2026, 15:36 UTC

**Same-path comparison passed.** In `trash-27rqtwqs.txt`, the [Trash probe](../getting-started.md#match-a-file-to-its-trash-entry) found two distinct file and metadata pairs for the same original `Launchers/Probe.linstprobe` path. The file contents identified the installation represented by each entry.

| Test ID | Trash metadata file | Deletion time in guest |
| --- | --- | --- |
| `old` | `Probe.linstprobe.trashinfo` | 10:35:18 |
| `current` | `Probe.2.linstprobe.trashinfo` | 10:36:02 |

The original path alone matched both files. The extra `.2` was observed in this run and carries no installation identity. This probe did not exercise a LINST watcher or uninstall an app.

### Rebuilt Trash entries · 13 December 2026, 15:49 UTC

**Repeat passed.** The Trash was emptied after the first comparison. The [rebuild procedure](../getting-started.md#match-a-file-to-its-trash-entry) created fresh probes at the same path. In `trash-uzy_lqai.txt`, the old marker corresponded to `Probe.linstprobe.trashinfo` at 10:49:09 guest time and the current marker to `Probe.2.linstprobe.trashinfo` at 10:49:18. Both were deleted in the same minute. If the file manager omits seconds, the test markers have distinct byte counts. The restore check verifies the actual marker contents.

### Restore and rename · 13 December 2026, 15:53 UTC

**Passed.** The [restore check](../getting-started.md#restore-and-rename-the-current-launcher) in `restore-jwhyi3wg.txt` started with the same two IDs, metadata names and deletion times as the rebuilt pair.

| Observation | Launchers folder | Trash entries matching the original path |
| --- | --- | --- |
| After restore at 15:51:59 UTC | `Probe.linstprobe` contained `install-id=current` | Only the old pair remained |
| After rename at 15:53:03 UTC | `Renamed.linstprobe` retained `install-id=current`. The original path was absent. | Only the old pair remained |

After the rename, the original path was missing and a Trash entry still referenced it, even though the current launcher remained in the folder. A watcher using only the path could mistake that rename for a removal. The install ID distinguishes the two copies. Watcher cancellation and registry updates still need implementation tests.

## M0 per-file icons · 13 December 2026, 17:12 UTC

**Metadata and visual checks passed.** In the [per-file icon comparison](../getting-started.md#compare-per-file-icons), `icon-report(1).txt` identified all three files as `application/x-linst-probe`. Both writes succeeded and GIO read back the requested `Circle.svg` and `Diamond.svg` paths. The control had no custom icon.

In `icons(2).jpg`, Nemo displayed the blue circle, calculator and orange diamond on the corresponding files in the same folder as the report. [GNOME Files](ubuntu.md) produced the same result. [Dolphin](fedora.md) showed three calculators even after refresh. The screenshot does not establish how soon the icons appeared.

## M0 SQLite registry

**15 December 2026 · All 14 tests passed.** The [registry check](../getting-started.md#check-the-sqlite-registry) ran with `python3 ~/check-registry.pyz` on Debian GNU/Linux 13 (trixie), `aarch64`, with Python 3.13.5 and SQLite 3.46.1. The capture `Screenshot 2026-12-15 at 00.05.28.jpg` shows a successful status for each of the 14 tests.

This verifies the storage layer on the oldest Python version in the VM matrix. The tests used synthetic installation records and temporary databases. Live Nemo events and backend operations remain separate checks.

## M0 authorization prompts · 14 December 2026

**Initial script run.** The tester reported no password prompt. The [ID check](../getting-started.md#compare-authorization-prompts) printed `0` and `Desktop exit=0`. The command succeeded with effective UID 0. No cancellation was possible on this run.

**Same-terminal follow-up.** The tester ran the scripts with Bash without `sudo`. The shell reported UID 1000. Both `/usr/bin/pkexec` and `/bin/pkexec` resolved to `/usr/bin/pkexec`. The supplied output showed no temporary authorization entries and did not include the exit status of `pkcheck --list-temp`.

**Registered policy.** For `org.freedesktop.policykit.exec`, `pkaction` reported `auth_admin` for all three defaults (any, inactive and active). The reason the first invocation succeeded without a prompt remains unknown.

**Desktop terminal approval passed.** On the first repeat with `Caller UID=1000`, the tester entered a password in the graphical prompt. The ID check printed `0` and the terminal reported `Desktop exit=0`.

**Desktop terminal cancellation passed.** On the next run, again with `Caller UID=1000`, the tester clicked **Cancel** in the graphical prompt. The terminal reported `Error executing command as another user: Request dismissed` and `Desktop exit=126`. No privileged UID was printed. The [Fedora desktop trial](fedora.md) returned 127 after the same user action.

**User service cancellation trial.** The transient service reported `Request dismissed`. Both the systemd process status and `Service exit=126` matched the desktop cancellation result. No privileged UID was printed.

**User service approval trial.** The ID check printed `0`, systemd reported `status=0/SUCCESS` and the terminal reported `Service exit=0`. The command ran as root. The output alone does not establish whether the tester saw a graphical prompt or entered a password.

**User service cancellation retest.** The tester confirmed that the graphical password prompt appeared and the service returned 126. The [Ubuntu retest](ubuntu.md) produced the same result.
