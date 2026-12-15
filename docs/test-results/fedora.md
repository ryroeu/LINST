---
title: Fedora 45 with KDE test results
---

# Fedora 45 with KDE test results

## M0 baseline · 13 December 2026

**Observed before LINST registration.** Dolphin opened **Choose Application** directly. The chooser offered to set a default for unknown files and to find more applications in Discover.

| Check | Result |
| --- | --- |
| System | Fedora Linux 45 (Workstation Edition), `aarch64` |
| Kernel | `7.3.8-300.fc45.aarch64` |
| Session | KDE on Wayland |
| File manager | Dolphin 26.12.0 |
| Python | 3.15.2 |
| Flatpak | 1.18.6 |
| Flatpak remotes | Fedora Flatpaks (system, OCI) and Flathub (system) |
| Flatpak apps | None listed by `flatpak list --app` |
| VMware Fusion | 26.0.1, snapshot `00-stock` |
| Configured ISO | `Fedora-Workstation-Live-45-1.4.aarch64.iso` |

## First double-click

The [extension probe](../getting-started.md#first-session) created a 23-byte file named `example-app.linst` with no LINST header or manifest. The test recorded how the file manager handled it before registration.

- **Terminal MIME query** — No MIME value visible in the terminal capture. Exit status unknown.
- **Evidence** — VM environment check, Flatpak inventory, terminal capture `fedora.jpg` and desktop capture `result_fedora.jpg`. Original captures are stored separately.
- **Reference SHA-256** — `49499541ffd000c43ee8ee6b30b9ac7654eee9b7955bd62c0dfb33b80e64fcab`, calculated from the probe command.

This guest runs KDE on Workstation Edition. Keep these observations separate from a fresh Fedora KDE Plasma Desktop image. The chooser does not establish a specific MIME string. If needed, repeat the query in the sample folder and capture its output and exit status.

**Next comparison** — Repeat with the real M1 example before registration, then test the registered handler with and without the extension. These checks remain open.

## M0 development environment · 13 December 2026

**Passed after dependency installation.** The Debian and Fedora checks used the same Python imports, command lookups and desktop notification test.

| Check | Result |
| --- | --- |
| System Python and libraries | Python 3.15.2, GTK 4.24, PyGObject 3.50.1, cryptography 50.0.0 |
| Graphical session | GTK initialized and GDK found the display in the KDE session |
| Git | 2.56.1 |
| Guest checkout | `~/LINST` on `main`, tracking `origin/main` with a clean working tree |
| Commit at clone | The readable prefix `84aa987ce9c4559b2b3` in `git_fedora.jpg` matches Debian and the Mac. Some characters in the full hash were unclear. |
| Command lookup | `pkexec`, `xdg-mime`, `update-mime-database` and `update-desktop-database` resolved under `/usr/bin` |
| systemd user session | `default.target` active |
| Desktop notification | The `notify-send` test appeared on screen |
| Development snapshot | Fusion lists `10-ready` as a child of `00-stock`. Both snapshots are present. |

Authorization prompts and MIME registration still need their own tests. The command lookup alone does not explain the earlier missing MIME output.

## M0 GIMP bundle test · 13 December 2026

The Fedora report `gimp-flatpak-history.txt` lists the following consecutive commits for `app/org.gimp.GIMP/aarch64/stable`. The current commit at capture matches the [Ubuntu lookup](ubuntu.md).

| Role | Date (UTC) | Flathub commit |
| --- | --- | --- |
| Selected bundle input | 9 December 2026 23:23:37 | `6f7804763d2d872afcfd13dc4a6ec6eeb87e885afa0c4f9a0847830af22e0f1c` |
| Stable at capture | 10 December 2026 22:10:59 | `ee9ca8b3dae6b4ea46c041b82080a6ba5a57d77998f0a6c4a108810c48dbe00e` |

The first commit is the parent of the second. The later build updates Ghostscript. Compare exact commit IDs even if GIMP reports the same application version. Check the live stable commit again at update time.

### First build attempt · 13 December 2026, 05:05 UTC

**Failed during retrieval.** The Fedora build report shows Flatpak 1.18.6 and libostree 2026.4. The stable commit matched the history above, and OSTree imported one Flathub GPG key. The direct OSTree pull returned HTTP 403 for the selected parent's `.commit` object. The response did not identify a cause. The process stopped before verifying the commit or producing a bundle.

### Second build attempt · 13 December 2026, 05:10 UTC

**Bundle created.** The [v2 procedure](../getting-started.md#flatpak-on-debian) staged the current stable build in an isolated Flatpak installation and retrieved the December 9 commit without deploying it. OSTree reported a good Flathub signature on the source commit. The export repository resolved to the exact selected commit above.

| Evidence from the v2 report | Value |
| --- | --- |
| Signing key ID | `562702E9E3ED7EE8` |
| Primary key ID | `4184DD4D907A7CAE` |
| Output | `probe.flatpak` |
| Bundle SHA-256 | `80adb4c328010e25ce579c5a9f6dc475de8df73b7f01578beb8a15e114ca5633` |

The signature check covered the source commit. The SHA-256 identifies the locally generated file for transfer. [Debian confirmed the installed commit and verified the signed update](debian.md). Both commits had the same Flathub signing and primary key IDs.

## M0 launcher comparison · 13 December 2026, 16:00 UTC

**Both calculator icons appeared.** In `double_click_result.jpg`, Dolphin displayed the filenames `Probe.desktop` and `Probe.linstprobe` with both extensions visible. [Nemo on Debian](debian.md) displayed the first launcher as **Desktop Probe**.

The [launcher script](../getting-started.md#compare-two-launcher-formats) printed `/usr/bin/xdg-mime: line 885: qtpaths: command not found` and then reported the expected type `application/x-linst-probe` and default handler `linst-probe.desktop`. No connection between the warning and launcher behaviour has been established.

**First double-click on `Probe.desktop`.** In `probe_desktop_result.jpg`, Dolphin identified the file as a desktop entry and asked “What do you wish to do with this file?” It offered **Open with KWrite**, **Launch** and **Cancel**. Opening the target required an additional choice. The screenshot does not establish what selecting **Launch** would do.

**First double-click on `Probe.linstprobe`.** The tester reported the same behaviour as on Debian. In `probe_linstprobe_result(1).jpg`, Dolphin identifies the selected file as a LINST launcher probe and shows the empty **Opened** folder in a new window. The earlier `qtpaths` warning did not prevent the custom launcher from opening its target.

**Completed comparison.** In `launcher-report(1).txt`, the tester selected **Cancel** for the desktop entry. The helper logged a single `mime` invocation at 16:06:29 UTC, matching the reported direct launch of the custom file without a prompt. Both extensions were visible. This test used the same icon for both files, so it leaves distinct per-app icons open.

## M0 registration before launcher creation · 14 December 2026, 17:57 UTC

**First display and first double-click passed.** In `launcher-report(2).txt`, the [registration-first v2 trial](../getting-started.md#register-the-type-before-creating-the-launcher) ran in `~/linst-launch.6PgFtw/Launchers` on Fedora 45 KDE under Wayland. The default handler was set at 17:57:37 UTC. The six-second wait ended at 17:57:43, when the script created `Probe.linstprobe` and verified `application/x-linst-probe` and `linst-probe.desktop`.

Dolphin displayed the calculator icon from the start. The countdown began at 17:57:49 and the click cue appeared at 17:58:19. The first double-click opened **Opened** and the helper logged `2026-12-14T17:58:37.302486+00:00 mime`. The report does not timestamp the click itself.

The earlier warning recurred during registration, `/usr/bin/xdg-mime: line 885: qtpaths: command not found`. It did not prevent registration checks or activation in either run. Its cause and any impact on other operations remain unverified.

## M0 home Trash comparison · 13 December 2026, 16:15 UTC

**Same-path comparison passed.** In `trash-vczk7psf.txt`, the [Trash probe](../getting-started.md#match-a-file-to-its-trash-entry) matched two different installation markers to the same original `Launchers/Probe.linstprobe` path.

| Test ID | Trash metadata file | Deletion time in guest |
| --- | --- | --- |
| `old` | `Probe.linstprobe.trashinfo` | 11:15:19 |
| `current` | `Probe.linstprobe (1).trashinfo` | 11:15:27 |

Dolphin appended ` (1)` after the extension. [Nemo](debian.md) inserted `.2` before it. The probe matched the original path and the marker inside each file without relying on either naming pattern.

### Restore and rename · 13 December 2026, 16:23 UTC

**Passed.** The [restore check](../getting-started.md#restore-and-rename-the-current-launcher) in `restore-ivmyzyu3.txt` started with the same two IDs and deletion times as `trash-vczk7psf.txt`. At 16:23:16 UTC, the item stored as `Probe.linstprobe (1)` was back at its original path as `Probe.linstprobe` with `install-id=current`. At 16:23:51 UTC, `Renamed.linstprobe` retained that marker. Only the old Trash pair remained for the original path after both steps.

This matches the [Nemo result](debian.md). A missing original path and a matching old Trash entry can coexist with a current launcher under a new name. The probe verified the files and metadata. Watcher cancellation and registry updates remain separate tests.

## M0 per-file icons · 13 December 2026, 17:01 UTC

**Metadata passed. Visual check failed before and after refresh.** In the [per-file icon comparison](../getting-started.md#compare-per-file-icons), `icon-report.txt` identified all three files as `application/x-linst-probe`. Both `gio set` calls returned 0. GIO read back the requested `Circle.svg` and `Diamond.svg` paths from `metadata::custom-icon`. The control had no override.

In `icons(1).jpg`, Dolphin displayed the calculator for all three files in the same test folder. The tester confirmed that all three still showed calculators after refreshing the view. Only the control matched its expected appearance. [GNOME Files](ubuntu.md) displayed both custom shapes in the equivalent test. LINST cannot rely on GIO custom icon metadata alone across these desktops.

## M0 local desktop links · 13 December 2026, 17:19 UTC

**Validation and visual check passed.** The [desktop link test](../getting-started.md#compare-desktop-links-in-dolphin) in `link-report.txt` matches the folder and 17:19:39 UTC timestamp in `icons(3).jpg`. All three `Type=Link` entries validated. Their local targets were `Opened-Circle`, `Opened-Control` and `Opened-Diamond`, respectively.

Before the first double-click, Dolphin 26.12.0 showed a blue circle for `Circle.desktop`, a calculator for `Control.desktop` and an orange diamond for `Diamond.desktop`. All three filename extensions were visible.

**Circle passed.** The tester double-clicked `Circle.desktop` in **Links** and reported that Dolphin opened the folder directly. In `circle_result.jpg`, the breadcrumb shows `~/linst-links.09ooC8/Opened-Circle`, the exact target in `link-report.txt`. The folder was empty as intended. This test covers a local folder link only.

**Diamond passed.** The tester confirmed that double-clicking `Diamond.desktop` opened `Opened-Diamond` directly. Both links reached their own local folders without an extra choice. Application launch and Trash handling remain separate tests.

## M0 editor launch through a desktop link · 13 December 2026, 17:37 UTC

**First double-click failed to open the editor directly.** In `double_click_app.jpg`, Dolphin 26.12.0 selected `target.linstm0editor` in its parent folder, displayed “Trying to open a file as a folder” and offered **Open as File**. The expected editor window was absent.

The matching [editor test](../getting-started.md#launch-an-editor-through-a-dolphin-link) report, `editor-report.txt`, identified `application/x-linst-m0-editor` and the expected default handler, `linst-m0-editor-test.desktop`. No handler entry was recorded at check time. Any launch via **Open as File** requires an additional action and is a separate result.

**Open as File passed.** In `open_file.jpg`, the log shows `2026-12-13T17:43:31.660315+00:00 handler received target /usr/bin/kwrite`. KWrite displayed `LINST-result.txt` with the expected message and the matching test folder `/home/ryan/linst-editor.gEob6Z`. The registered handler worked when Dolphin opened the target as a file. The extra action means this local `Type=Link` approach did not meet the single double-click goal.

**Direct target passed.** The tester double-clicked `target.linstm0editor` itself and confirmed that KWrite opened directly. In `direct_result.jpg`, the second entry reads `2026-12-13T18:09:20.742298+00:00 handler received target /usr/bin/kwrite`. KWrite displayed the same prepared document and matching test folder. The same file worked directly and through **Open as File**. Only the initial desktop link required an extra action.

**Design implication.** Keep the directly opened data file as the Fedora candidate. The remaining question is whether Dolphin can display distinct app icons while preserving this behavior.

## M0 icons by file type · 13 December 2026, 18:14 UTC

**Registration and visual checks passed.** In the [file type comparison](../getting-started.md#compare-icons-by-file-type-in-dolphin), `shape-report.txt` recorded successful desktop entry validation, MIME and application database updates and a KDE cache rebuild. GIO reported `linst-m0-shapes.desktop` as the default handler for both types. The folder in `shapes_result.jpg` matches the report.

| File | Type reported by GIO | Icon displayed by Dolphin |
| --- | --- | --- |
| `Circle.blue.linstprobe` | `application/x-linst-m0-shapes-blue` | Blue circle |
| `Diamond.orange.linstprobe` | `application/x-linst-m0-shapes-orange` | Orange diamond |

**Both direct launches passed.** The tester confirmed that double-clicking each file opened KWrite. In `shape_launches.jpg`, the shared handler logged `Circle` at 18:20:10.117306 UTC and `Diamond` at 18:20:13.156777 UTC in the same test directory. The screenshot shows the two log entries. It does not show the open document titles.

This run demonstrated distinct icons and direct activation through one handler on Dolphin 26.12.0. Both samples used KWrite. Each sample had its own compound suffix and MIME type. The test handler accepts only the two original filenames, so launching after a rename requires a separate test.

### Rename in Dolphin · 13 December 2026

**Suffix and icon retention passed.** The tester confirmed that Dolphin selected only `Circle` for renaming. Typing `Orbit` preserved the full `.blue.linstprobe` suffix without a warning or prompt. In `circle_rename.jpg`, `Orbit.blue.linstprobe` retains the blue circle. The unchanged `Diamond.orange.linstprobe` still shows the orange diamond.

**Marker and MIME type passed.** In `verify_identity.jpg`, `Orbit.blue.linstprobe` still contains `install-id=Circle`. GIO reports `application/x-linst-m0-shapes-blue` and lists `application-x-linst-m0-shapes-blue` first among the icon names. These match the original Circle probe.

**[Activation after rename](../getting-started.md#open-the-renamed-fedora-probe) passed with the temporary handler.** In `dolphin_rename.jpg`, the 18:42:40 UTC log entry maps `Orbit.blue.linstprobe` to `Circle` and `Circle-result.txt`. KWrite displays the matching Circle document and test folder, and the terminal confirms restoration of the original v1 handler.

The first run recorded the file's device and inode after it had already been renamed. The second run tested whether those values survived another rename.

**Rename after recording identity passed.** In `dolphin_rename_2.jpg`, the second run started with Orbit. After the rename back to `Circle.blue.linstprobe`, the temporary handler accepted the same device, inode, marker and suffix. At 18:47:26 UTC it logged `Circle.blue.linstprobe` mapped to `Circle` and `Circle-result.txt`. Dolphin retained the blue icon, KWrite showed the matching document and test folder, and the script confirmed restoration of the original v1 handler.

This verifies a rename within the same folder on this guest. The LINST watcher and registry were outside the scope of both runs.

## M0 launcher type cost · 14 December 2026, 20:53 UTC

**Isolated registration and cleanup passed.** The screenshot `check_launcher_types.jpg` shows the [type cost probe](../getting-started.md#measure-launcher-registration-cost) on Fedora 45 Workstation, aarch64, KDE. The report was `~/linst-type-cost.5chRYB`. Each rebuild ran the MIME and desktop database tools once each. The median covers three additional runs at that size.

| App-specific types | Initial rebuild (ms) | Median repeat (ms) | Data files | Logical bytes |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 3.6 | 1.5 | 19 | 2,774 |
| 1 | 1.8 | 1.3 | 21 | 3,894 |
| 10 | 1.5 | 1.7 | 39 | 13,974 |
| 50 | 2.1 | 2.0 | 119 | 58,294 |
| 100 | 3.2 | 4.3 | 219 | 113,694 |
| 99 | 3.1 | 3.0 | 217 | 112,586 |
| 0 | 1.9 | 1.7 | 19 | 2,774 |

At 100 types, the synthetic tree added 200 files and 110,920 logical bytes (about 108.3 KiB) over baseline. Removing one type and then the other 99 preserved the shared handler and the independent control. File count and logical size returned to baseline.

The sample used tiny SVGs. Logical bytes exclude filesystem allocation overhead. This test measured two database rebuilds in a temporary tree. It did not time the live KDE cache, render icons, measure app startup or establish how Dolphin handles a removed type.

## M0 live Dolphin cleanup · 14 December 2026, 20:59 UTC

**Both initial launches passed. Version 1 skipped selective removal.** In `~/linst-live-z05ahm57/cleanup-report.txt`, Dolphin 26.12.0 opened **Opened-Circle** and **Opened-Diamond** as reported by the tester. The helper recorded Circle at 20:59:44 UTC and Diamond at 21:00:51 UTC. The report did not describe the visible icons.

Version 1 expected only Circle at its first prompt. It received both launches together and went directly to final cleanup. It removed its temporary registration sources and test icons, and all three cache commands succeeded. Neither launch tells us whether Diamond still works after removing Circle alone.

## M0 live Dolphin cleanup v2 · 14 December 2026, 21:06 UTC

**Selective removal passed for the surviving launcher. Dolphin still displayed the removed type’s icon.** The [v2 test](../getting-started.md#check-live-dolphin-cleanup) ran on Dolphin 26.12.0. The report was `~/linst-live-88kjypsb/cleanup-report.txt`.

Before removal, GIO reported separate types and icon names with one default handler, `linst-m0-live-90a9d1c2.desktop`. The helper recorded Circle at 21:07:05 UTC and Diamond at 21:07:09 UTC. The first typed observation ends mid-sentence, so the initial appearance of both icons cannot be established from this report alone.

| Sample after Circle’s registration was removed | GIO result | Dolphin observation |
| --- | --- | --- |
| `Circle.253b0f.linstapp` | `text/plain` with a text icon. The former Circle type had no default application. | The Circle icon was still visible. The test did not attempt to open it. |
| `Diamond.06d6ea.linstapp` | The Diamond type, icon name and shared default handler remained. | The Diamond icon was visible and **Opened-Diamond** opened. The helper recorded one fresh Diamond launch at 21:10:38 UTC. |

Final cleanup removed the temporary registration sources and test icons. All three cache commands succeeded. The script left both sample files in place. The test did not install a shared fallback type or uninstall an application.

**Final visual check passed.** The tester confirmed both samples displayed text icons after cleanup. The screenshot `icon_check.jpg` identifies the same `linst-live-88kjypsb/Launchers` folder and shows the compound names wrapping onto a second line. The observation does not establish when the icons changed or whether F5 was necessary. No final GIO query was recorded for the state after both registrations were removed.

## M0 isolated launcher cleanup retry · 14 December 2026

**All three interruption cases passed.** The Fedora KDE screenshot `launcher_retry.jpg` shows the [isolated retry probe](../getting-started.md#test-interrupted-launcher-cleanup) completing each retry and repeat. The script checked Circle’s state on disk before replaying the pending request.

| Worker stopped | Circle’s state at interruption | Retry and repeat |
| --- | --- | --- |
| After replacing the XML definition | Both generated databases still listed Circle and its icon file remained. | Passed |
| Between database rebuilds | The MIME glob was gone. The application cache still listed Circle and its icon file remained. | Passed |
| After removing the icon | Both database entries and the icon file were gone. The request was still pending. | Passed |

Each replay left Circle’s app-specific registration and icon absent while preserving Diamond’s mapping and icon, the shared launcher type and handler, and an unrelated handler. The probe removed its temporary directories. This result covers the guest’s database tools in isolated directories. The [live Dolphin retry](../getting-started.md#test-recovery-in-dolphin), recovery of LINST’s own records and a power loss are separate tests.

## M0 live Dolphin retry · 14 December 2026, 21:26 UTC

**Live recovery passed with the supervisor running.** The [live retry probe](../getting-started.md#test-recovery-in-dolphin) ran on Dolphin 26.12.0. The report was `~/linst-live-tmz8aes3/cleanup-report.txt` (uploaded as `cleanup-report(2).txt`). The tester saw both icons and opened **Opened-Circle** and **Opened-Diamond**. The helper logged those launches at 21:26:43 and 21:26:51 UTC.

| Phase | Circle filename pattern | Circle handler association | Diamond pattern and association |
| --- | --- | --- | --- |
| Baseline | Present | Present | Both present |
| Worker exited with the expected status 73 | Absent | Present | Both present |
| Retry | Absent | Absent | Both present |
| Repeat | Absent | Absent | Both present |

The worker stopped between the MIME and desktop database rebuilds. The supervisor detected the inconsistent state, reapplied the pending cleanup twice and verified the mappings and icon files each time. GIO then reported `text/plain` for Circle and no default application for its old type. Dolphin still showed both shapes. Diamond retained its type, icon and shared handler. The tester opened **Opened-Diamond** again, matching a single new Diamond record at 21:28:16 UTC. Final cleanup removed the temporary registration sources and icon files, and all three cache commands succeeded.

This run exercised two temporary folder targets with app-specific types. The shared fallback type, real application removal and recovery after losing the supervisor or restarting the VM remain untested here.

## M0 extended attributes in Dolphin

**14 December 2026 · Attribute read-back passed. Distinct icons failed.** The [extended attribute probe](../../tests/vm/check-dolphin-xattr.py) created five files with identical contents in a fresh folder. It set `user.mime_type` on two files before opening the folder in Dolphin 26.12.0. The tester confirmed that all three launchers displayed the same generic icon.

| Launcher | Verified `user.mime_type` | Dolphin icon |
| --- | --- | --- |
| `Control.linstapp` | Absent | Generic |
| `GIMP.linstapp` | `application/pdf` | Generic |
| `Inkscape.linstapp` | `application/zip` | Generic |

The untagged references were `Reference-GIMP.pdf` and `Reference-Inkscape.zip`. Their appearance was not separately confirmed. The terminal capture confirms removal of the temporary folder. The probe changed no MIME registrations or defaults.

On this guest, setting the attribute alone did not produce distinct icons. This trial did not test activation, a registered shared `*.linstapp` rule or custom app-specific types. Evidence includes the Dolphin and Konsole captures from 22.45.23 and 22.48.22, respectively, and the tester’s visual confirmation.

## M0 exact filenames in Dolphin

**14 December 2026 · Orbit opened the correct target but showed the fallback icon.** The first [exact filename trial](../getting-started.md#test-exact-launcher-filenames-in-dolphin) ran on Dolphin 26.12.0. The report was `~/linst-live-szewrybv/filename-report.txt`.

| Stage | GIO result | Dolphin and helper observations |
| --- | --- | --- |
| Initial view | Circle and Diamond matched distinct literal rules. Control matched the shared `*.linstapp` rule. All three types used one handler. | All three helper targets were recorded. The tester reported the icons remained the same without identifying each initial shape. |
| Circle renamed to Orbit | The original file and marker survived. Before updating the rule, Orbit matched Control. | The probe waited for manual confirmation of the rename. |
| Rule updated to Orbit | Orbit matched Circle again. Diamond and Control retained their types. | Orbit displayed Control’s green square and opened **Opened-Circle**. |

Version 1 required exactly one new Circle record and reported a missing launch for any other count. The log actually contains two Circle records at 22:42:47 and 22:43:20 UTC. The report establishes the correct target but cannot establish how many user actions caused those records. Cleanup removed the temporary registration sources and icon files. All cache commands succeeded.

### Exact filenames v2 · 15 December 2026, 00:08 UTC

**Initial icons and target resolution passed. Orbit displayed the correct icon after a manual reload.** The report `~/linst-live-4dygar4p/filename-report.txt` (uploaded as `filename-report(1).txt`) records Dolphin 26.12.0 and three distinct initial icons with plain filenames.

| Stage | Result |
| --- | --- |
| Initial view | Circle was blue, Diamond orange and Control green. All three types used the same handler. |
| Rename to Orbit | The original file and marker survived. GIO matched the shared fallback before the new rule was registered. |
| Updated rule, before reload | GIO reported Circle’s type and icon for Orbit. Dolphin still showed the green fallback square. |
| After **View → Reload** | The tester saw the blue circle. Folder re-entry was unnecessary. |
| Open Orbit | The tester saw **Opened-Circle**. The helper logged `Orbit.linstapp Circle` at 00:12:36, 00:12:48 and 00:13:08 UTC. |

The three records agree on the target. The report cannot establish how many user actions caused them. Cleanup removed the temporary registration sources and test icons, and all cache commands succeeded.

The manual reload test establishes that the new rule can produce the correct icon. It does not show automatic recovery or identify the cause of the stale view. The next run tested one notification for Orbit while leaving the folder open.

## M0 Dolphin rename notification

**15 December 2026, 00:19 UTC · Orbit stayed green. One launch reached the correct target.** The [notification trial](../getting-started.md#test-a-kde-file-change-notification) used Dolphin 26.12.0. The report was `~/linst-live-1g163mi5/filename-report.txt` (uploaded as `filename-report(2).txt`).

The tester confirmed all three initial icons. Orbit retained Circle’s file identity and marker. Before the rule update GIO matched the shared fallback. After the update GIO matched Circle again. The tester saw the green square both before and after the probe sent `org.kde.KDirNotify.FilesChanged` for Orbit at 00:19:58 UTC. The send command exited successfully. The report cannot establish whether Dolphin received or processed the signal.

The modification time, file identity and contents stayed unchanged. The tester saw **Opened-Circle** and the helper logged exactly one `Orbit.linstapp Circle` record at 00:20:25 UTC. Final cleanup removed the temporary registration sources and test icons. All three cache commands succeeded.

**Repeat at 00:25 UTC.** `filename-report(3).txt` from `~/linst-live-sv7g5wmd/` also identifies itself as `LINST M0 Dolphin rename notification v1`. All three initial icons matched. GIO picked up the updated Circle rule, but Orbit stayed green before and after the signal. The file identity, modification time and contents stayed unchanged. The tester saw **Opened-Circle**. The helper logged two matching launches at 00:28:03 and 00:28:38 UTC. The report cannot establish how many double-clicks occurred. Cleanup succeeded.

Neither notification run refreshed the visible icon.

## M0 content icons in Dolphin

**Passed on Fedora 45 Plasma Wayland, Dolphin 26.12.0, aarch64.** On 15 December 2026 at 23:36:07 UTC, the [v2 lab](../getting-started.md#check-content-based-icons-in-fedora) completed both activations and exited successfully after cleanup. The guest and host copies of the archive had SHA-256 `f3c6518a6adbf3c73ef08c50e609d4f059a564ba500953f70a101f61bad22e39`.

| Check | Observation |
| --- | --- |
| First view | Blue circle for `Circle.linstapp`, orange diamond for `Diamond.linstapp`, green square for `Control.linstapp`. No visible installation IDs. |
| F2 | Only `Circle` was selected. The blue circle survived both `ORBIT.linstapp` and the case correction to `Orbit.linstapp`. No warning, reload or navigation. Earlier trials also showed the direct Circle to Orbit rename. |
| Identity | Same device and inode, unchanged modification time and byte-identical generated rules. The observer reconciled the rename before activation. |
| Double-click | The handler recorded Orbit once, then Diamond once. SQLite resolved them to Circle and Diamond respectively. The registry refused the unknown control in a separate check. Control stayed unopened. |
| Exit | The pipeline succeeded with Bash `pipefail` enabled. Neither v2 temporary home remained. The private bus logged GVfs, accessibility and systemd activation warnings. KDE Welcome Center appeared during the test. |

**Earlier attempts on 15 December, UTC**

- 17:20:40, v1. The shared-folder log stopped with an I/O error. Konsole showed a failed Orbit activation check after a focus change and a temporary directory cleanup error. The receipt count was unavailable.
- 23:30:24, v1. Using guest-local files and clicking directly into Konsole, both receipts matched. Python then reported a nonempty directory. Two v1 report readers were stopped and the two old scratch directories remained under `/tmp`.
- 23:34:41, v2. The stricter check caught a Circle receipt before Orbit. An Enter intended for Konsole had been sent while focus was uncertain. This run failed the one-activation requirement. The next run verified focus before submitting each observation.

The [lab](../../tests/unit/desktop_lab.py) now runs the interactive private bus in a transient systemd user service. It compares all receipts from the start of the trial, distinguishes a receipt mismatch from a registry mismatch and prints PASS only after the temporary directory is removed. The final report SHA-256 was `dc0051d93f86dd674aa2c3a1148c1daf5af3a3e8e8402f5aa14856f0026d483e`. Visual observations are transcribed in the report. Screenshots were reviewed live and are absent from the archive. Local logs and checksums are in `dist/evidence/20261215-233607-fedora-wayland/`.

**Scope.** The guest supplied real Wayland input and display. The lab used a fresh Dolphin instance, private MIME data and two synthetic installations. The handler recorded paths without launching a backend. The [1, 2 and 100 registration comparison](docker.md#scaling-to-100-registrations) ran on X11. A running user session with existing associations, real app launch, Trash restoration, selective removal and a fresh login still need coverage together.

## M0 Dolphin rename timestamp

**15 December 2026, 00:37 UTC · First trial passed.** Dolphin 26.12.0, `--touch` v1, `~/linst-live-qk7ma36c/filename-report.txt` (uploaded as `filename-report(4).txt`). All three initial icons matched. The rename preserved the original Circle file and marker. GIO matched the fallback for Orbit, then reported the Circle type and icon after the rule update.

| Checkpoint in the open folder | Reported Orbit icon |
| --- | --- |
| First check after the rule update | Green square |
| After a further three-second wait with the file unchanged | Green square |
| First check after the probe updated the modification time at 00:39:56 UTC | Blue circle |

The probe preserved file identity and contents and sent no explicit KDE notification. The tester saw **Opened-Circle**. The helper logged one `Orbit.linstapp Circle` launch at 00:40:22 UTC. Cleanup removed the temporary registration sources and test icons. All three cache commands succeeded.

The first run establishes the order of the observations. It leaves open whether Dolphin would have refreshed on its own. [Repeat with 30 seconds of unchanged time](../getting-started.md#test-an-orbit-timestamp-change) before deciding whether to use this behavior in the prototype.

## M0 SQLite registry

**14 December 2026 · All 14 tests passed.** The [registry check](../getting-started.md#check-the-sqlite-registry) ran with `python3 ~/check-registry.pyz` on Fedora Linux 45 Workstation Edition (`aarch64`), Python 3.15.2 and SQLite 3.54.1. The terminal capture `Screenshot 2026-12-14 at 23.59.30.jpg` shows the v1 suite finishing with `OK`.

The tests reopened pending changes after an abrupt worker exit, rejected stale writes, rolled back a conflicting rename and preserved ownership through failed cleanup. They used synthetic Flatpak and Snap records in temporary databases. The live watcher, package managers and Dolphin icon rendering were outside this check.

## M0 authorization prompts · 13 December 2026

**Desktop terminal, first cancellation trial.** The tester confirmed that the graphical prompt appeared. In `auth_prompt.jpg`, KDE's **Authentication Required** dialog requests permission to run `/usr/bin/id -u` as the superuser and offers **OK** and **Cancel**. The terminal capture in `auth_test_result.jpg` shows “Error executing command as another user: Not authorized” and `Desktop exit=127`. No numeric user ID appeared.

**[User service cancellation trial](../getting-started.md#compare-authorization-prompts).** In `svc-prompt.jpg`, the transient user service `run-p4825-i6530.service` triggered the same KDE dialog for `/usr/bin/id -u`. In `svc_prompt_code.jpg`, the same unit reported “Not authorized”, main process status 127 and `Service exit=127`. No numeric user ID appeared. The service started successfully and the authorization request did not succeed.

The [pkexec manual](https://polkit.pages.freedesktop.org/polkit/pkexec.1.html) lists 126 for a dismissed dialog and 127 for authorization failure or another error. Both cancellation trials returned 127 with a visible prompt. LINST should report that authorization was not obtained and avoid inferring that a graphical agent was missing. The transient service test covers this logged-in session. The actual watcher remains a separate test.

**Desktop terminal approval passed.** The tester confirmed the expected output from the desktop approval trial. The effective user ID was `0` and the terminal reported `Desktop exit=0`.

**User service approval passed.** The tester confirmed that KDE requested a password again after the desktop approval. In `auth_final.jpg`, the ID check printed `0`, systemd reported `status=0/SUCCESS` and the terminal reported `Service exit=0`. The previous desktop approval did not suppress this service prompt.

| Fedora KDE trial | Cancellation exit | Approved effective UID | Approval exit |
| --- | --- | --- | --- |
| Desktop terminal | 127 | 0 | 0 |
| Transient user service | 127 | 0 | 0 |
