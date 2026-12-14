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
