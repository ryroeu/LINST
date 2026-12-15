---
title: Ubuntu 26.10 with GNOME test results
---

# Ubuntu 26.10 with GNOME test results

## M0 baseline · 13 December 2026

**Observed before LINST registration.** Files showed **Could Not Display** for `example-app.linst`, identified the type as unknown and offered **Select App**.

| Check | Result |
| --- | --- |
| System | Ubuntu 26.10, `aarch64` |
| Kernel | `7.3.0-15-generic` |
| Session | GNOME on Wayland |
| File manager | Files (Nautilus 51.0.1) |
| Python | 3.14.8 |
| Flatpak | 1.18.4 |
| Flatpak remotes | Flathub (system) |
| Flatpak apps | None listed by `flatpak list --app` |
| Snap and snapd | `2.78+ubuntu26.10` |
| VMware Fusion | 26.0.1, snapshot `00-stock` |
| Configured ISO | `ubuntu-26.10-desktop-arm64.iso` |

## First double-click

The [extension probe](../getting-started.md#first-session) created a 23-byte file named `example-app.linst` with no LINST header or manifest. The test recorded how the file manager handled it before registration.

- **Terminal MIME query** — `application/octet-stream`
- **Evidence** — VM environment check, Flatpak inventory, terminal capture `ubuntu.jpg` and desktop capture `result_ubuntu.jpg`. Original captures are stored separately.
- **Reference SHA-256** — `49499541ffd000c43ee8ee6b30b9ac7654eee9b7955bd62c0dfb33b80e64fcab`, calculated from the probe command.

Both Flatpak and snapd are present. The planned Ubuntu test uses a Store-asserted snap. This observation covers file opening only.

**Next comparison** — Repeat with the real M1 example before registration, then test the registered handler with and without the extension. These checks remain open.

## M0 development environment · 13 December 2026

All four environment checks passed after dependency installation.

| Check | Result |
| --- | --- |
| System Python and libraries | Python 3.14.8, GTK 4.24, PyGObject 3.57.1, cryptography 49.0.0 |
| Graphical session | GTK initialized and GDK found the display in the GNOME session |
| Git | 2.55.0 |
| Guest checkout | `~/LINST` on `main`, tracking `origin/main` with a clean working tree |
| Commit at clone | The readable prefix `84aa987ce9c4559b2b3f6a5adfe` in `git_ubuntu.jpg` identifies the same commit as the Mac and Debian. Some later characters were unclear. |
| Command lookup | `pkexec`, `xdg-mime`, `update-mime-database` and `update-desktop-database` resolved under `/usr/bin` |
| systemd user session | `default.target` active |
| Desktop notification | The `notify-send` test appeared on screen |
| Development snapshot | Fusion lists `10-ready` as a child of `00-stock`. Both snapshots are present. |
| Snap | `snap version` reported the 2.78 series on arm64. `systemctl is-active snapd` returned `active` and `snap list` succeeded. |

### Snap inventory before LINST testing

The terminal capture `snap_ubuntu.jpg` shows 11 installed snaps. The `snapd` entry in `snap list` shows package version 2.77.1. The service version above comes from `snap version`.

- `bare`, `core24`, `gnome-46-2404`, `gtk-common-themes`, `mesa-2404`
- `desktop-security-center`, `firefox`, `prompting-client`, `snap-store`, `snapd`, `snapd-desktop-integration`

These snaps predate LINST and must remain unmanaged. VLC, GIMP and Inkscape were absent from the list.

## M0 application candidates · 13 December 2026

The Ubuntu arm64 guest queried the system Flathub remote and the Snap Store at 04:39 UTC. The report `linst-candidates-ubuntu.txt` records the same run as 23:39 on 12 December at UTC−05:00.

| Candidate | Flathub stable, aarch64 | Snap Store latest/stable on arm64 | Recommendation |
| --- | --- | --- | --- |
| GIMP | 96.6 MB, GNOME 51 | 3.2.8, revision 564, 135 MB | Primary demo. The smaller snap reduces repeated downloads. |
| Inkscape | 95.4 MB, GNOME 50 | 1.4.4-dcaf3e7d9e-2026-05-05, revision 11532, 352 MB | Second app. Save an SVG outside app storage for the later document preservation test. |
| VLC | 57.2 MB, KDE 5.15-25.08 | `snap info vlc` returned no snap on this guest | Keep for a possible Flatpak fallback test. |

### Identifiers from the report

| Flathub ref | Commit |
| --- | --- |
| `app/org.videolan.VLC/aarch64/stable` | `fccfc6affde31cf384001732ad50ca146ff4581f09c5a014a5cd6c5132f3d05a` |
| `app/org.gimp.GIMP/aarch64/stable` | `ee9ca8b3dae6b4ea46c041b82080a6ba5a57d77998f0a6c4a108810c48dbe00e` |
| `app/org.inkscape.Inkscape/aarch64/stable` | `cbefd3e178b20833a8fc4995792fb7333b7e8e50da35c68a1f903e5a0df64da7` |

| Snap | Publisher | Store ID |
| --- | --- | --- |
| `gimp` | GIMP team | `KDHYbyuzZukmLhiogKiUksByRhXD2gYV` |
| `inkscape` | Inkscape Project | `tIrcA87dMWthuDORCCRU0VpidK5SBVOc` |

### Downloaded Snap packages

**App selection passed.** The [download check](../getting-started.md#choose-two-apps) produced both a snap and a Store assertion file for each app. The package metadata in `snap_check_report_ubuntu.txt` declares `arm64` for both. The Store IDs and revisions in the assertion files match the stable listings above.

| App | Package version | Revision | Base | Bytes in assertion |
| --- | --- | --- | --- | ---: |
| GIMP | 3.2.8 | 564 | `core24` | 135,163,904 |
| Inkscape | 1.4.4-dcaf3e7d9e-2026-05-05 | 11532 | `core22` | 351,825,920 |

Use GIMP for the first demonstration. Its base was already present in the Ubuntu inventory. Use Inkscape for the second demonstration and record whether snapd fetches the missing `core22` base. Check each app against a fresh baseline.

| File | SHA-256 from the guest |
| --- | --- |
| `gimp.snap` | `2a10d567b4ceb849cf4e9cd3b22b01233ff65deaec3dbbf2caa3a5ed70d53d01` |
| `gimp.assert` | `543c64f45741b648d0342c5a7d0578562de0764fe26e3362f3fc0f15c7d67499` |
| `inkscape.snap` | `9473ca355d070019f6bdfe4d063e51297ab61c443bd1711cae93bbca163d0ee1` |
| `inkscape.assert` | `59aebe38657bbb2a467e55a8ed548e119e2641504d5a7129ec5e835f3faeed90` |

These hashes identify the files for transfer checks. The report shows the install commands printed by `snap download`. It provides no evidence yet of snapd accepting the assertions, installing either app or refreshing it. Retain the original pairs outside the VM before restoring a snapshot.

### Candidate for the Snap refresh test

The arm64 listing in `linst-candidates-ubuntu.txt` showed GIMP 3.2.0-RC3 (revision 553) on `preview/stable` and 3.2.8 (revision 564) on `latest/stable`. These are different [tracks](https://snapcraft.io/docs/explanation/how-snaps-work/channels-and-tracks/).

**Download and metadata checks passed at 05:58 UTC on 13 December 2026.** The Ubuntu guest ran `check-gimp-snap.sh` v1 with snap and snapd `2.78+ubuntu26.10`. The Store still listed both revisions. The downloaded `preview/stable` package declared GIMP 3.2.0-RC3 for arm64 with base `core24`. The assertion metadata matched the recorded GIMP Store ID, revision 553 and package size of 134,569,984 bytes.

| File | SHA-256 from the guest |
| --- | --- |
| `probe.snap` | `c3e06cc8e243bb55b85cafd03d181cfaf0dc441e198e8a0a56b84ec06daffef5` |
| `probe.assert` | `79a01271189f8f3e3d97e73bf1b61b7e918d82f271fda247d832fdbba917dcb7` |

These are the transfer checks for the [local installation test](../getting-started.md#snap-on-ubuntu). The download script did not import the assertions, authenticate signatures or install the app.

The source channel alone cannot establish which channel a local installation tracks. Keep any deliberate channel switch separate from the automatic refresh test.

### First local install attempt · 13 December 2026, 06:09 UTC

**Stopped at authorization.** Both files passed SHA-256 verification. The initial inventory included `core24` revision 2125 and no GIMP. The refresh timer was `00:00~24:00/4` with `next: n/a`.

The regular user's `snap ack ./probe.assert` exited with status 1 and printed `error: cannot assert: access denied`. Version 1 of the script missed that form of access denial and exited before offering a privileged retry. The script never reached `snap install`. The output gives no verdict on assertion validity, tracking or refresh behavior.

Version 2 recognizes this exact response for `ack` and asks before retrying only that step with `sudo`.

### Local install with Store assertions · 13 December 2026, 06:15 UTC

**Installation passed.** The v2 report covers 06:15:24–06:15:39 UTC. Both SHA-256 checks passed before the attempt and again before the privileged retry. The tester observed a terminal password prompt followed by a graphical password prompt.

| Step | Evidence |
| --- | --- |
| Import assertions | Regular-user `snap ack ./probe.assert` returned access denied. The approved `sudo` retry succeeded. |
| Install from file | `snap install ./probe.snap` succeeded as the regular user. Change 6 completed. The prompt sequence is consistent with graphical authorization for this step. |
| Installed app | GIMP 3.2.0-RC3, revision 553, Store ID `KDHYbyuzZukmLhiogKiUksByRhXD2gYV` |
| Inventory | GIMP was the only added snap. The existing `core24` stayed at revision 2125. |
| Tracking | `snap list` displayed `-`. `snap info` omitted the tracking field and listed 553 on `preview/stable` and 564 on `latest/stable`. |
| Schedule | The last check at 01:12 EST preceded installation. The next check was scheduled for 08:46 EST (13:46 UTC, 14:46 Paris time). |

The tester saved `20-asserted` after powering down Ubuntu. On restart, the scheduled check moved to 08:54 EST.

### Automatic GIMP refresh · 13 December 2026, 13:58 UTC

**Passed.** The [observation script](../getting-started.md#snap-on-ubuntu) collected `ubuntu-snap-refresh-xPo2yF.txt` at 14:00 UTC. Change 6 recorded the original local install. Change 7 completed as `Auto-refresh snap "gimp"` at 08:58 EST (14:58 Paris time), before the script queried pending updates. Its tasks show that snapd downloaded revision 564, fetched and checked its assertions, activated the revision and completed the health check.

| Evidence | At installation | After automatic refresh |
| --- | --- | --- |
| Active GIMP version | 3.2.0-RC3 | 3.2.8 |
| Revision | 553 | 564 active, 553 disabled |
| Store ID | `KDHYbyuzZukmLhiogKiUksByRhXD2gYV` | Unchanged |
| Tracking display | `-` | `-` |

Revision 564 matched the Store's `latest/stable` listing. The download task recorded an empty channel string. This run establishes that snapd refreshed this Store-asserted local installation without a manual refresh, an explicit channel switch or `--amend`. It does not establish a persistent tracking channel or predict every snap's behavior.

### Manual GIMP refresh · 13 December 2026, 15:11 UTC

**Passed.** The manual v1 report covers 15:11:10–15:11:24 UTC. Before the request, GIMP 3.2.0-RC3 (553) was active and change 6, the local install, was the last recorded change. The command `sudo snap refresh gimp` returned exit status 0. The new change 7 was marked `Done` with the summary `Refresh "gimp" snap`. Its tasks included downloading 564, checking its Store assertions, activating it and completing the health check.

The manual and automatic trials both ended with GIMP 3.2.8 (564) active, 553 disabled, the same Store ID and tracking displayed as `-`. Both trials used change number 7 in their respective snapshot histories. The summaries and times distinguish the manual request at 10:11 EST from the automatic refresh at 08:58 EST.

### GIMP refresh with amend · 13 December 2026, 15:16 UTC

**Passed.** The [amend comparison](../getting-started.md#snap-on-ubuntu) ran from 15:15:55 to 15:16:37 UTC. The starting inventory showed GIMP 3.2.0-RC3 (553) active with tracking displayed as `-`. Change 6 was still the latest change. The command `sudo snap refresh --amend gimp` returned exit status 0.

Change 7 recorded the requested GIMP refresh. Its tasks downloaded revision 564, checked the assertions, activated the new revision and completed the health check. The concurrent automatic refresh in change 8 affected only `snap-store`. The final inventory showed GIMP 3.2.8 (564) active and 553 disabled. The Store ID remained `KDHYbyuzZukmLhiogKiUksByRhXD2gYV` and tracking still displayed `-`.

**M0 result.** All three trials reached the same active revision and retained the same Store identity. The automatic and ordinary manual paths both worked without `--amend`. Leave refreshes to snapd in the normal LINST install flow. These trials covered one Store-asserted GIMP package on Ubuntu arm64. They do not establish which channel a future refresh will select.

## M0 launcher comparison · 13 December 2026, 16:30 UTC

**Before the first double-click.** In `double_click_result(1).jpg`, the [launcher script](../getting-started.md#compare-two-launcher-formats) reported the expected type `application/x-linst-probe` and default handler `linst-probe.desktop`. GNOME Files displayed both full filenames, each wrapped across two lines. It showed a gear for `Probe.desktop` and a lined document for `Probe.linstprobe`. Neither showed the requested calculator icon.

**First double-click on `Probe.desktop`.** In `probe_desktop_result(1).jpg`, a text editor displayed the desktop entry, including `Icon=accessories-calculator`. The expected **Opened** folder was absent from the screenshot.

**First double-click on `Probe.linstprobe`.** In `probe_linstprobe_result(2).jpg`, Files showed the generic document icon and the text editor displayed `install-id=old`. The expected **Opened** folder was absent here too.

**Completed comparison.** The 16:30:55 UTC run of `launcher-report.txt` recorded both editor openings and ended with “No helper launch recorded.” Neither format opened the target through Files on the first attempt.

**[GIO comparison](../getting-started.md#check-a-launcher-that-opened-in-an-editor).** On the same `Probe.linstprobe`, both `standard::content-type` and `standard::fast-content-type` returned `application/x-linst-probe`, matching `xdg-mime`. GIO listed `accessories-calculator` first among the icon names and `linst-probe.desktop` as the default and sole registered and recommended application. These queries confirm the association in fresh processes. They leave the editor opening in Files unexplained.

**Direct GIO launch.** After `gio open` on the same probe, the helper logged `2026-12-13T16:43:44.470212+00:00 mime` and Ubuntu reported that **Opened** was ready. This confirms that the registered handler received the file through GIO. The notification alone does not establish whether the folder came to the foreground. The cause of the earlier double-click failure remains unresolved.

**Repeat double-click in Files passed.** In `icon.jpg`, `Probe.linstprobe` shows the calculator icon while `Probe.desktop` retains the gear. The tester confirmed that double-clicking the custom file opened **Opened**. A fresh read of `launches.txt` showed a second entry, `2026-12-13T16:46:34.674171+00:00 mime`, distinct from the earlier terminal launch.

The custom launcher opened its target on all three desktops, with a first-attempt failure on Ubuntu. This run alone cannot establish what caused Files to pick up the association.

## M0 timed first click · 14 December 2026, 16:25 UTC

**The editor opening reproduced.** After restoring Ubuntu to `10-ready`, the [timed test](../getting-started.md#repeat-the-first-click-in-ubuntu-files) ran under GNOME on Wayland in `~/linst-launch.3oAN3m/Launchers`. The script verified `application/x-linst-probe` and `linst-probe.desktop` at 16:25:51 UTC. The countdown started at 16:26:34 and prompted the tester to click at 16:27:04, 73 seconds after verification. The script recorded the cue time only.

The text document icon remained unchanged through the countdown. Double-clicking `Probe.linstprobe` opened the default text editor. The report contained no helper launch.

**On returning to Launchers**, the tester saw the calculator icon on `Probe.linstprobe` before the planned manual reload.

**The second double-click opened the expected folder.** The tester confirmed that the same file opened **Opened**. No manual refresh or direct `gio open` was reported between attempts. After the retry, `launches.txt` contained one entry, `2026-12-14T16:33:38.982437+00:00 mime`. The helper ran about 7 minutes 48 seconds after registration was verified and 6 minutes 35 seconds after the first click cue.

The timestamp records the successful retry. The icon had already changed by then. This trial leaves open whether the change depended on the earlier attempt to open the file. A successful registration check alone did not predict first-click success in Files.

## M0 passive icon observation · 14 December 2026, 16:45 UTC

**The text icon persisted for eight minutes.** In `~/linst-launch.wYRFXC/Launchers`, the [observation script](../getting-started.md#watch-the-ubuntu-icon-before-the-first-click) verified `application/x-linst-probe` and `linst-probe.desktop` at 16:45:08 UTC. The tester saw no icon change while the folder remained open through the 16:53:08 cutoff. The first double-click opened the default text editor. The report recorded no helper launch.

**The calculator was visible on re-entry.** After the failed click, the tester went up to the parent folder and immediately reopened **Launchers**. The calculator icon was visible on return. Both the failed click and navigation preceded this observation. The report covers only the first click and does not establish whether the file launched correctly after re-entry.

Waiting eight minutes exceeded the earlier successful retry interval. An eight-minute delay would have left the first click broken in this run.

## M0 folder re-entry before the first click · 14 December 2026

**The calculator appeared before either file was opened.** In the [folder navigation trial](../getting-started.md#re-enter-launchers-before-the-first-click), the script verified `application/x-linst-probe` and `linst-probe.desktop` at 17:03:39 UTC in `~/linst-launch.vC1CrU/Launchers`. The tester saw a text document icon, went up one level and immediately reopened **Launchers**. The calculator icon was visible on return, before the countdown started at 17:05:08 UTC.

**The first double-click passed.** The script gave the click cue at 17:05:38 UTC. The tester saw **Opened** and the helper logged `2026-12-14T17:05:49.738139+00:00 mime`. The helper ran about 2 minutes 11 seconds after registration verification. The report does not timestamp the actual click.

| First view in Files | Icon before first click | First click | Helper log |
| --- | --- | --- | --- |
| Remained open for eight minutes | Text document | Text editor | No entry |
| Went up one level and returned before clicking | Calculator | **Opened** folder | One `mime` entry |

This run demonstrates that the launcher can work on the first attempt without a prior failed click or a direct GIO launch. It does not identify the mechanism inside Files. LINST still needs a first-click path that works in the original folder view without asking users to navigate away.

## M0 registration before launcher creation · 14 December 2026, 17:15 UTC

**Registration passed. First-click activation failed.** In `~/linst-launch.9lruoe/Launchers`, the [register-first probe](../getting-started.md#register-the-type-before-creating-the-launcher) set the default handler, created `Probe.linstprobe` and verified `application/x-linst-probe` and `linst-probe.desktop`, in that order. All three steps were logged at 17:15:06 UTC. The script requested that Files open **Launchers** only after these checks.

The timer started at 17:15:24 UTC. At the click cue at 17:15:54, 48 seconds after verification, the text icon remained. The first double-click opened the default text editor. The helper logged no launch.

Reversing the creation and registration order alone did not resolve the first-click failure. The earlier folder re-entry result makes a stale view plausible. The evidence does not establish the cause. This trial also leaves open how Files handles a launcher created later with a type registered during a separate LINST setup.

## M0 delay before first display · 14 December 2026

**First display and first double-click passed in the original folder view.** The `LINST M0 register first v2` report for `~/linst-launch.I165CF/Launchers` recorded the default handler at 17:41:06 UTC. The six-second wait ended at 17:41:12. The script then created `Probe.linstprobe` and verified `application/x-linst-probe` and `linst-probe.desktop` in the same second.

The calculator icon appeared on first display and stayed visible. The countdown started at 17:42:29 and the script requested the click at 17:42:59. The first double-click opened **Opened** and the helper logged `2026-12-14T17:43:03.715915+00:00 mime`. No reload or navigation was reported.

| [Registration-first trial](../getting-started.md#register-the-type-before-creating-the-launcher) | Delay before file creation | Initial icon | First double-click |
| --- | --- | --- | --- |
| v1 | No added wait | Text document | Editor, no helper entry |
| v2 | 6 seconds | Calculator | **Opened**, one `mime` entry |

The click cue came 107 seconds after file creation, so this run left immediate activation untested.

## M0 first click without a countdown · 14 December 2026, 18:05 UTC

**Passed in the original folder view.** The [immediate-click trial](../getting-started.md#test-the-first-click-without-a-countdown) ran in `~/linst-launch.TGy8D5/Launchers` on Ubuntu 26.10 GNOME under Wayland. The script set the default handler at 18:05:35 UTC. At 18:05:41, after the six-second wait, it created `Probe.linstprobe`, verified `application/x-linst-probe` and `linst-probe.desktop`, and requested that Files open the folder.

The calculator icon was present immediately and stayed visible. The first double-click opened **Opened**. The helper logged `2026-12-14T18:05:43.077539+00:00 mime`. Roughly two seconds separated the folder-open request and the helper entry. That interval includes displaying the folder and the tester's reaction. The script did not timestamp the click itself.

Both v2 trials passed with the six-second wait before file creation. The second needed no countdown after opening the folder. These runs support the timing hypothesis for newly registered types, but do not establish the underlying mechanism, the shortest effective wait or a need to delay subsequent installations that reuse a registered type.

## M0 home Trash comparison · 13 December 2026, 16:50 UTC

**Same-path comparison passed.** The [Trash probe](../getting-started.md#match-a-file-to-its-trash-entry) matched two different installation markers to the same original `Launchers/Probe.linstprobe` path. Both entries remained in Trash after the second move.

| Test ID | Trash metadata file | Deletion time in guest |
| --- | --- | --- |
| `old` | `Probe.linstprobe.trashinfo` | 11:49:58 |
| `current` | `Probe.2.linstprobe.trashinfo` | 11:50:07 |

Files inserted `.2` before the extension, as [Nemo](debian.md) did. [Dolphin](fedora.md) appended ` (1)` after it. All three comparisons passed using the original path and the marker inside the file.

### Restore and rename · 13 December 2026, 16:53 UTC

**Passed.** The [restore check](../getting-started.md#restore-and-rename-the-current-launcher) started with the same IDs and deletion times as the comparison. At 16:52:34 UTC, Files had restored the entry stored as `Probe.2.linstprobe` to `Probe.linstprobe` with `install-id=current`. At 16:53:00 UTC, the original path was absent and `Renamed.linstprobe` still held the current ID. Only the old Trash pair remained after each step.

All three desktops reproduced the same case. The original path was missing and an old Trash entry matched it, yet the current launcher still existed under another name. LINST must check the installation ID before proposing removal. This test observed files and Trash metadata. Watcher behavior remains untested.

## M0 per-file icons · 13 December 2026, 16:56 UTC

**Metadata and visual checks passed.** In the [per-file icon comparison](../getting-started.md#compare-per-file-icons), GIO reported `application/x-linst-probe` for all three files and listed `accessories-calculator` first in each `standard::icon` field. Both `gio set` calls exited with status 0. The subsequent queries returned the requested `Circle.svg` and `Diamond.svg` URIs in the respective `metadata::custom-icon` fields. The control had no custom icon.

In `icons.jpg`, GNOME Files displayed a blue circle for `Circle.linstprobe`, a calculator for `Control.linstprobe` and an orange diamond for `Diamond.linstprobe`. The folder name matches the report. The screenshot confirms that Files displayed distinct icons for files of the same type. The time it took for the icons to appear was not measured.

## M0 SQLite registry

**15 December 2026 · All 14 tests passed.** The [registry check](../getting-started.md#check-the-sqlite-registry) ran with `python3 ~/check-registry.pyz` on Ubuntu 26.10 (`aarch64`), Python 3.14.8 and SQLite 3.53.4. The capture `Screenshot 2026-12-15 at 01.01.41.jpg` shows a successful status for each of the 14 tests.

This completes the [three-guest registry comparison](../registry.md#verification). The suite used synthetic installation records and temporary databases. It exercised interrupted rename and cleanup recovery, stale writes and ownership transitions. It did not invoke snapd or exercise GNOME Files or a live watcher.

## M0 authorization prompts · 14 December 2026

**Desktop terminal cancellation trial.** The [ID check](../getting-started.md#compare-authorization-prompts) reported `Caller UID=1000`, `Error executing command as another user: Request dismissed` and `Desktop exit=126`.

**User service cancellation trial.** The transient service reported `Request dismissed`. The main process exited with status 126 and the terminal printed `Service exit=126`.

Neither trial printed a privileged UID. Both exit statuses matched [Debian](debian.md). The original logs do not establish which dialogs appeared.

**Desktop terminal approval trial.** The terminal reported `Caller UID=1000`. The ID check printed `0` and the terminal reported `Desktop exit=0`. The command ran successfully as root. The output alone does not establish whether a graphical password prompt appeared.

**User service approval trial.** After the desktop approval trial, the transient service printed UID `0`. Systemd reported `status=0/SUCCESS` and the terminal printed `Service exit=0`. Whether a new graphical password prompt appeared remains unconfirmed.

**User service cancellation retest.** The tester confirmed that the graphical password prompt appeared and the service returned 126. The [Debian retest](debian.md) produced the same result.
