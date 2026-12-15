---
title: Docker Desktop test results
---

# Docker Desktop test results

## Latest verified run · 15 December 2026

**77/77 per image, 231 successful test executions.** At 23:33:50 UTC, source `17bb9c5e6645` with Dockerfile `d4197f758776` passed on Debian 13 slim (8.586 s), Fedora 45 (17.862 s) and Ubuntu 26.10 (8.929 s). Each ran 69 unit tests and eight integration tests. The portable v2 check used GIO in all three images and required a successful cleanup message. The interactive service and icons were checked separately in [Fedora on Wayland](fedora.md#m0-content-icons-in-dolphin).

### Earlier runs with the Dolphin comparison

Python snapshot `09f0f656dd15` passed twice with 69 unit tests and eight integration tests per image. The first run used Dockerfile `a2d8a30870f4` and included additional Fedora Dolphin checks before the timed suite. The second restored the normal recipe `d4197f758776`. The Mac passed 69 tests and 28 subtests.

| Linux arm64 | 16:34:11 UTC · optional checks enabled | 16:36:53 UTC · normal |
| --- | ---: | ---: |
| Debian 13 slim | 8.426 s | 8.321 s |
| Fedora 45 | 17.335 s | 17.537 s |
| Ubuntu 26.10 | 8.768 s | 8.667 s |

The v1 [Fedora guest lab](../getting-started.md#check-content-based-icons-in-fedora) built `dist/check-content.pyz` with SHA-256 `6c2da4a1bd6fb7575c0d6f40fc74238a31cf66ec876bfa98804c92594826e23a`. Its automated GIO self-test passed on each image. See the [guest results](fedora.md#m0-content-icons-in-dolphin) for the v1 cleanup failure and v2 repeat.

### Launcher publication failures

The [publisher](../../src/linst/applications/launcher.py) writes and syncs a private candidate inside the destination directory before linking it to the final name. [Two tests](../../tests/unit/test_launcher.py) inject a sync error and a competing symlink. The first left no final file and allowed a successful retry. The second preserved the link and its target. Both retained the ownership record and pending desktop setup.

The filesystem must support hard links. A process killed between linking and unlinking the staged name could leave two links to a complete marker. The reader rejects multiple links. Recovery from that specific interruption and power loss remains open.

### GTK approval through Flatpak

The [dialog test](../../tests/unit/preview_probe.py) drove three mapped GTK windows through the installer using a signed, extensionless Field Notes package. It checked the displayed application ID, target, signer, user scope and the default Cancel button. Window close and Cancel each left the isolated SQLite registry without an installation or pending attempt. Native Flatpak inventory found no copy after either action. Selecting Install invoked the real user backend, verified the ref and commit and created one managed row with desktop publication pending. A repeated installation was refused.

At 16:31:47 UTC, snapshot `cdb80fa25202` passed on Debian and Ubuntu. Fedora’s helper exited successfully but the harness could not parse its standard output as JSON. Snapshot `1ec18aac0f01` at 16:32:50 UTC wrote the result to an exclusive JSON file in the test home and passed **75/75 on each distribution**. Fedora’s output included Mesa diagnostics. The fixture also logged a missing remote runtime ref with the synthetic platform already installed and denied namespace creation. No container privileges were increased. The test verifies installation and inventory, leaving application startup open.

### Keeping a second launcher after cleanup

At 16:24:41 UTC, snapshot `123e054cfb63` with Dockerfile `a2d8a30870f4` passed 75/75 per image plus the Fedora [Dolphin trials](../../tests/unit/dolphin_probe.py) with 1, 2 and 100 registrations. The two-app trial kept the same Dolphin window open on a private X11 display.

1. F2 renamed Circle to Orbit. Activating Orbit produced one receipt for Circle. The fixture explicitly unmanaged Circle, removed its test icon, rebuilt the registrations and verified the old association was gone. Only green Control and orange Diamond remained visible.
2. F2 renamed Diamond to Amber. The regenerated rules were identical. GIO moved Amber to the test Trash and the observer recorded a removal request.
3. The test moved the paired file back and cleared its temporary Trash metadata. The observer cancelled the request. Amber kept the same file identity, modification time and orange icon. Enter produced exactly one additional receipt, which resolved to Diamond.

These are synthetic registry entries. The harness performs the icon and association cleanup explicitly. This run covers neither a Plasma Wayland session nor Dolphin’s Restore menu. It does not uninstall a real app.

The 16:34:11 UTC repeat also explicitly unmanaged Amber and removed its test icon. The database had no installations left. The last app type lost its association, the shared type retained its handler and the only file left in the folder was the green Control. All three registration counts passed again.

### Earlier baseline

**75/75 per image, 225 successful test executions.** The 15:58:17 UTC run used Python snapshot `9d483ab4d88c` and Dockerfile `d4197f758776`. The same 67 unit tests and eight Linux integration tests ran in each container. Timings below cover the suite, excluding image builds. A separate Mac run passed 67 tests and 28 subtests. The optional Dolphin probes were disabled for this run.

| Linux arm64 | Suite result | Time |
| --- | ---: | ---: |
| Debian 13 slim | 75/75 | 7.931 s |
| Fedora 45 | 75/75 | 14.181 s |
| Ubuntu 26.10 | 75/75 | 8.312 s |

The final run checked the application ID and target in the GTK preview and exercised five [test-profile checks](../../tests/unit/test_signing.py). A verifier could operate with just the public key. An existing profile survived a second initialization attempt. Mismatched keys, unsafe permissions, linked key files and relative profile paths were refused. Fedora logged Mesa DRI3 warnings on the private Xvfb display. The GTK checks ran with Cairo.

| Question | Strongest evidence | Still open |
| --- | --- | --- |
| Can a KDE launcher keep its plain filename and icon? | [Dolphin F2 with 1, 2 and 100 registrations](#scaling-to-100-registrations) | [Wayland trial passed](fedora.md#m0-content-icons-in-dolphin) in isolation. Check a new login and real app icons. |
| Can a signed file open without its extension? | [GIO dispatch to a mapped GTK preview](#installer-preview-through-the-desktop-association) | Double-click in all three guest file managers |
| Does cancellation survive restarts? | [SQLite and GTK controller checks](#gtk-review-and-directory-scans) | Notification and login-service behavior |
| What if installation is interrupted? | [Three abrupt exits](#interrupted-flatpak-installs) left one visible attempt each | Operator recovery and storage failure |
| Does sharing prevent data loss? | [Two local Flatpak branches](#live-flatpak-inventory-and-confirmed-removal) retained shared data | A second account, a populated system install, portals and Snap |

The [guest lab](../getting-started.md#check-content-based-icons-in-fedora) builds `dist/check-content.pyz` with SHA-256 `24e668a1b19a6784211d040c8d0445d0728f0d63732379f30984463b9e6074b0` for this source. The build contains LINST Python modules and test code only. It has no application payloads or signing keys.

## 15 December 2026 · First arm64 run

The [Docker runner](../getting-started.md#run-linux-tests-on-the-mac) tested source snapshot `4ba72d276aa4` at 10:49:54 UTC. All three images built. The suite included 14 SQLite registry tests, a GTK and Python bindings check, and a synthetic launcher rename using the distribution’s MIME utilities.

| Container | Python | SQLite | Registry | MIME rename | GTK bindings |
| --- | --- | --- | --- | --- | --- |
| Debian 13 | 3.13.5 | 3.46.1 | 14/14 | Pass | Pass |
| Fedora 45 | 3.15.2 | 3.53.4 | 14/14 | Pass | Fail |
| Ubuntu 26.10 | 3.14.8 | 3.53.4 | 14/14 | Pass | Pass |

Fedora failed while importing GTK because `cairo-1.0.typelib` was missing. The build had installed Cairo, its GObject library and the Python binding. The [Fedora package file list](https://packages.fedoraproject.org/pkgs/gobject-introspection/gobject-introspection/fedora-45.html) identifies `gobject-introspection` as the provider of the missing file. The Dockerfile now requests that package explicitly.

The MIME test checks the file type and default handler through fresh GIO processes. It cannot observe an icon in an open Dolphin, Nemo or Files window. Keep [Fedora desktop observations](fedora.md#m0-dolphin-rename-timestamp) separate from these results.

## 15 December 2026 · Fedora fix and automatic rerun

The 10:52:56 UTC run used the same Python source with Dockerfile `3c48ca422051` and the added Fedora dependency. All three containers passed 16/16, including Fedora’s GTK import.

At 10:54:57 UTC the watcher detected the added timestamp test and ran source snapshot `c4478e5d5978` with the same Dockerfile. No manual restart was required for this source edit.

| Linux arm64 container | GTK | PyGObject | Cryptography | First GIO event | Tests passed |
| --- | --- | --- | --- | --- | --- |
| Debian 13 | 4.18 | 3.50.0 | 43.0.0 | `attribute-changed` | 17/17 |
| Fedora 45 | 4.24 | 3.58.1 | 50.0.0 | `attribute-changed` | 17/17 |
| Ubuntu 26.10 | 4.24 | 3.57.1 | 49.0.0 | `attribute-changed` | 17/17 |

The [timestamp test](../../tests/docker/check.py) monitored a temporary directory with GIO and advanced the modification time of a disposable `Orbit.linstapp` by one second through an open file descriptor. The file kept its identity and contents. All three runs observed a metadata change as the first event. This supports testing how the future LINST watcher handles its own updates. The test stops at the first event and makes no claim about later events or visible icon refresh.

## 15 December 2026 · Launcher and Trash

At 11:00:49 UTC, source `1a0d952a1bdf` with Dockerfile `3c48ca422051` passed **31/31 per distribution**. Debian 13 completed the suite in 0.451 seconds, Fedora 45 in 0.454 seconds and Ubuntu 26.10 in 0.458 seconds. These are test times, excluding image builds and container startup.

Each container used a temporary home, a real GIO directory monitor, SQLite and a disposable launcher. The observer reported `present → renamed → requested → restored`. The test renamed Circle to a filename with a space, used `gio trash`, then moved the paired file back and removed its temporary metadata to simulate restoration. The restored record returned to managed. No backend was called.

Thirteen additional unit tests cover strict marker parsing, publication checks, duplicate IDs, wrong paths, malformed metadata, links, stale entries, empty Trash, a restart, a missing launcher and timestamp-only changes. A move without a previously observed original requires review. This run does not cover an actual desktop notification, Trash UI, separate mounts or a login service.

## 15 December 2026 · Package and CLI

All three distributions rebuilt with `python3-jsonschema`, the Flatpak command and its introspection bindings. The image recipe fingerprint was `b4a00ea6774e`. No shared runtime or base was placed in a LINST package.

| UTC start | Python snapshot | Debian | Fedora | Ubuntu |
| --- | --- | --- | --- | --- |
| 11:03:44 | `304731e4efbe` | 42/42 | 42/42 | 42/42 |
| 11:05:25 | `648105080f6a` | 43/43 in 1.377 s | 43/43 in 1.356 s | 43/43 in 1.378 s |

The first run included synthetic payloads for both backends. It covered exact Ubuntu selection, unsupported architectures, malformed JSON, manifest relationships, altered content and signatures, an unknown signer, size limits, duplicate and forbidden tar entries, truncation, trailing bytes, reproducibility and refusal to overwrite an existing output.

The additional Linux test exported an inert Field Notes app into a local Flatpak repository, built a real arm64 bundle and generated a temporary Ed25519 test profile. The CLI initialized a project, added the bundle, refused a duplicate without changing the project, validated, built, inspected, verified and previewed the package. Fresh GIO processes recognized both `example.linst` and `renamed`. A trailing byte caused verification to fail. The temporary keys and files expired with each test. The app was neither installed nor launched in this trial. The local bundle has no Flathub provenance.

## 15 December 2026 · Isolated Flatpak lifecycle

At 11:13:48 UTC, snapshot `6f2419529d67` with Dockerfile `891083798a7e` passed **52/52 per container** (Debian 2.146 s, Fedora 2.052 s, Ubuntu 2.049 s). The containers ran as UID 10001 with a read-only root, writable temporary directories and no network. The platform fixture was an inert local stand-in created separately in the test home. No LINST package contained a runtime.

1. Build and verify a local Field Notes package. Delete the original app bundle before the installer reads the renamed package.
2. Run a read-only preview, explicitly request installation, compare the installed user ref and commit with the staged bundle, check one registry row and no outstanding intent, and refuse a second install.
3. Render a literal filename rule and a temporary inert desktop entry. Verify the registration, publish a launcher and resolve its exact installed user ref through `--check`. The app did not execute.
4. Use `gio trash`, observe a pending request and refuse activation. Pass explicit synthetic approval to the removal planner and recheck the fixture inventory.
5. The test driver invokes Flatpak uninstall with the exact ref and data deletion enabled. Check the user app list and absence of the app data marker. Read the preserved test document, remove the fixture’s Trash pair and MIME registrations, then finish the record.

The disposable harness coordinates these steps. The installer leaves desktop publication pending, and the test supplies the association check and confirmation. A successful test does not demonstrate a populated desktop session, app startup, login recovery, complete portal permission clearing, a real store update, Snap installation or a working graphical prompt.

### Failures during setup

| Snapshot | Observation | Follow-up |
| --- | --- | --- |
| `d807d50f13ce` | All three rejected the incomplete synthetic runtime build directory. | Created the expected build layout and set the export files directory. |
| `de544b6173d3` | Runtime installation tried to open a temporary file on a read-only filesystem. | Set temporary, XDG and Flatpak user paths within the disposable home. |
| `773a4096ddb7` | Fedora and Ubuntu installed and removed the inert app. Debian reported a missing connection. | Test with isolated D-Bus services. |
| `aa16f8e16a91` | A session bus alone did not resolve Debian’s error. | Supply a private bus for system-bus requests as well, confined to the test process. |
| `6f2419529d67` with recipe `f5dd7934a944` | D-Bus failed to resolve UID 10001. Debian stopped during installation. Fedora and Ubuntu reached data removal and reported a closed connection. | Add an unprivileged account and group to the test image. The same Python snapshot passed on all three with recipe `891083798a7e`. |

The failed removal logs also included bubblewrap namespace warnings. Container privileges stayed unchanged. Test actual app execution in Fusion.

## 15 December 2026 · Shared data and unmanagement

At 11:15:03 UTC, snapshot `054d13ceb0ab` with Dockerfile `891083798a7e` passed **52/52 per container** (Debian 2.597 s, Fedora 2.599 s, Ubuntu 2.582 s). The lifecycle check gained additional assertions. The number of test methods stayed the same.

- Install the signed stable build, then install a second beta branch directly with Flatpak. Only stable appears in the LINST registry. Check both refs and preserve the shared marker when removing stable. The beta remains installed.
- Refuse a fresh attempt to manage the app while the outside beta is present. Neither an ownership row nor a pending intent is created.
- After the fixture removes its external beta, install stable through LINST again. Declining unmanagement preserves the marker file. Approving it closes the pending request, removes the LINST launcher and record, and preserves the stable app and its shared data marker.

This tests two branches under one disposable account. A system installation shared with another account and all Snap operations remain separate gates. The fixture supplied explicit inventory and approval and called the unmanagement library directly.

## 15 December 2026 · GTK interaction under Xvfb

At 11:17:09 UTC the runner used source `83fd4091d1e2` and Dockerfile `11347615e884`. Debian passed 52/52 in 3.151 seconds, Fedora 52/52 in 6.045 seconds and Ubuntu 52/52 in 3.146 seconds. Fedora printed a Mesa DRI3 device warning. The test used the Cairo renderer on a private X11 display.

The GTK preview loaded the signed local app and had no install button. The install window showed the separate unchecked backend signature. Cancel and Install returned distinct answers. The removal window used synthetic Snap evidence and showed the all-account scope and sets 2 and 9. Dismiss, Cancel and Remove returned three distinct results. The dialog test never forwarded its answers to a backend. The registry stayed pending throughout. These checks cover mapped GTK windows and simulated button signals. They do not measure screen layout, Wayland interaction, notifications or polkit authorization.

## 15 December 2026 · Dolphin on a private X11 display

At 11:18:49 UTC, snapshot `345a8b8a964d` with Dockerfile `2f256368b8a1` ran the [optional painting probe](../../tests/unit/dolphin_probe.py) before Fedora’s unit suite. All three suites also passed 52/52. The probe opened Dolphin 26.12.0 in Xvfb with one disposable launcher, two distinctive SVG fills, and a private MIME database. Python performed the rename on disk while Dolphin stayed open. The probe counted exact RGB matches in the virtual display. It did not reload the folder.

| Checkpoint | Blue pixels | Green pixels |
| --- | ---: | ---: |
| Circle initially | 2,348 | 0 |
| Orbit before rule update | 0 | 2,704 |
| After registration at 3, 10, 20 and 30 seconds | 0 | 2,704 at each check |
| Three seconds after updating modification time | 2,348 | 0 |

GIO had already reported the updated Circle type. The original file and marker survived. This strengthens the [Wayland VM observation](fedora.md#m0-dolphin-rename-timestamp) but leaves the 30-second interactive rename on that VM open. A separate GTK trial logged window height warnings on Fedora. The follow-up gives the content a scrolling region with actions outside it.

### Can the launcher keep its modification time?

Run `e48964573632` at 11:19:57 UTC used the same Dockerfile and passed 52 tests on each image. The original times were reapplied through the open descriptor after the 30-second check. The change time advanced, the modification time stayed at 1797333601442341877 ns, and the icon still showed 2,704 green pixels and zero blue after three more seconds. Advancing modification time produced 2,348 blue and zero green three seconds later. The same record and file remained present. This rules out simply writing back the old times as a reliable fix in that trial. No GTK window measurement warnings appeared on any of the three runs after the layout change.

### F2 rename inside Dolphin

The first automated activation attempt (`c221ab602eac`) failed its association check for a script in temporary storage. The next revision used the distribution Python interpreter and a fixed inert receipt writer in the test home. Keyboard-only and pointer-assisted runs initially left Circle unchanged. The diagnostic runs `0016909fbcf7` and `81c7c7b8786c` showed that F2 selected the stem, the edited name was `Orbit.linstapp`, and **Change File Type** confirmation blocked the rename. Openbox supplied focus management on the private X11 display. No user preference was changed.

At 11:26:38 UTC, source `24193ad67b74`, Dockerfile `bff7c4db368e`, all three suites passed **59/59**. The optional probe also passed in Fedora. With the specific type declared as a subclass of the shared type, Dolphin still requested confirmation. The probe accepted that one warning in its own disposable window. The unchanged suffix and original launcher identity survived. GIO matched the updated rule. The icon remained green (2,704 pixels) at 3, 10, 20 and 30 seconds, and after reapplying both original timestamps. Advancing modification time restored blue (2,348 pixels) within the three-second observation interval. A single Enter activation produced exactly one receipt containing the full Orbit path. The private bus logged an unsuccessful systemd activation. The receipt still arrived. This checks file association and dispatch, without starting an installed application.

The regular suite now includes case-fold collisions, reserved glob characters, literal XML escaping, changed launchers during activation, invalid backend arguments, explicit v1 and v2 upgrades to v3, and refusal to ask again after Cancel until a restore. The restart check reopens the SQLite file with a new observer.

**Follow-up with matching descriptions.** At 11:27:51 UTC, `69369f878900` and the same recipe passed 61/61 per image. Both types used the description “LINST launcher”. Dolphin still displayed **Change File Type**. The unchanged and refreshed pixel counts and the single activation receipt repeated. The fixture now passes synthetic approval through the removal controller, which rechecks the launcher and inventory. Separate tests simulate a restore during the prompt, a competing installation appearing before approval, and a copied marker replacing the original.

### Content-based launcher icons

At 11:29:07 UTC, source `2d303ad082ff` with Dockerfile `a2d8a30870f4` passed 61/61 per image. The separate Fedora experiment registered the same `*.linstapp` pattern at weight 50 for Circle, Diamond and the shared type. Each specific type had a priority-90 magic rule for the UUID at the fixed offset emitted by the marker encoder. The control file contained an unrelated UUID. No literal filename appeared in a rule.

The display contained 2,704 pixels of each of the three colors on opening and after an external rename of Circle to Orbit. Those counts alone do not establish which file had which color. Fresh GIO full lookups matched Circle and Diamond but assigned the unrecognized control to Circle. Fast lookups called all three Circle. Treat these as icon hints only. A unique installation ID, managed path and registry record must still agree before launch.

**Interactive check.** Source `ea84a2184a85` at 11:30:15 UTC showed the starting colors correctly but keyboard-only selection left the rename uncommitted. The harness now selects the blue item first. Adding a lower priority shared match while retaining the subclass link still classified Control as Circle in GIO.

At 11:30:43 UTC, source `1170513ebcde` with Dockerfile `a2d8a30870f4` passed **61/61** per image. The probe omitted the subclass declaration, retained the fallback match and selected the blue item before pressing F2. It entered Orbit, followed by one Return. The directory then contained Control, Diamond and Orbit. The active window was Launchers. There was no second confirmation, rule rebuild, manual refresh or timestamp write. Each fill occupied 2,704 pixels in both frames. The captures below show the color assigned to each filename.

| Before F2 | After rename |
| --- | --- |
| ![Blue Circle, green Control and orange Diamond in the private Dolphin window](../assets/dolphin-content-initial.png) | ![Blue Orbit, green Control and orange Diamond after rename](../assets/dolphin-content-renamed.png) |

Full GIO lookups correctly distinguished the two managed markers and the shared control. Fast lookups still returned Circle for all three. This is a Fedora X11 result. Follow-up checks covered [Wayland](fedora.md#m0-content-icons-in-dolphin), larger registration sets and isolated cleanup. A second login remains open.

### Registry-backed Dolphin repeat

At 11:32:15 UTC snapshot `0f4bec5c4d44` with Dockerfile `a2d8a30870f4` passed **61/61** per image plus both optional Dolphin probes. The [registration renderer](../../src/linst/applications/desktop.py) now matches the complete serialized marker up to its newline at offset zero and uses its JSON prefix as the generic fallback. A two-app setup and a one-app setup ran on different X servers with independent databases, fresh random installation IDs and an unregistered control.

| Setup | Initial order by color | After F2, Orbit + Return | Enter activation |
| --- | --- | --- | --- |
| Circle and Control | Blue, green | Green, blue | One Orbit receipt resolved to the original Circle record |
| Circle, Control and Diamond | Blue, green, orange | Green, orange, blue | One Orbit receipt resolved to the original Circle record |

The observer held the original file across rename. Both trials checked file identity, unchanged nanosecond modification time, identical XML, handler and ID-to-type mapping, and GIO’s full lookup for each marker. No manual refresh or confirmation step was needed. Fast type queries still returned an app-specific type for Control. The tests activated an inert receipt writer, then resolved the reported file through the registry. Neither app actually ran. The isolated bus again logged systemd activation failure.

### Scaling to 100 registrations

At 11:33:28 UTC, snapshot `ae0220992383` with Dockerfile `d4197f758776` failed the new check on **all three** distributions. With one filename pattern per installation, the unknown marker received an app-specific full GIO type. The test stopped at that first failure. No launcher was activated.

The revised scheme uses two constant filename candidates, the shared type and a neutral marker type. Each app contributes only its serialized marker match, icon and subtype relationship. Both filename candidates point to the same handler. At 15:45:57 UTC, snapshot `a40ba5182478` with the same Dockerfile passed **63/63** in each arm64 container.

| Image | 100 rules | 99 rules | No individual rules | Suite |
| --- | ---: | ---: | ---: | ---: |
| Debian 13 | 9.1 ms | 3.6 ms | 2.0 ms | 3.749 s |
| Fedora 45 | 8.2 ms | 4.1 ms | 2.2 ms | 6.840 s |
| Ubuntu 26.10 | 9.4 ms | 3.7 ms | 2.1 ms | 3.828 s |

These are single observations of both database update commands combined. Generated XML measured 40,239, 39,841 and 114 bytes respectively. Each test checked 100 full MIME matches and handler registrations, the unknown control, one rename containing glob characters, stale handler removal, a surviving registration and return to the shared type after clearing the generated set. It did not time file manager startup or establish a hard limit on filename candidates.

**Why the passing lookup test was insufficient.** Snapshot `441df95ca1bb` at 15:46:35 UTC reran the fixed-candidate design with Dolphin. Both full GIO types were right. The first visible check found only green pixels for the two files. Fedora stopped before its regular suite. Debian and Ubuntu passed. This design was rejected.

**Revised content rules.** Source `5aaa887360e4`, Dockerfile `a2d8a30870f4`, 15:47:29 UTC. Keep an equal-weight filename pattern on every type. Match the canonical shared launcher prefix at priority 80, then allow an exact marker to win at 90. Remove the subtype relationship. The choice follows the high-priority branch of [GLib content detection](https://codebrowser.dev/gtk/gtk/subprojects/glib/gio/gcontenttype.c.html#814) and the [Qt candidate selection logic](https://codebrowser.dev/qt6/qtbase/src/corelib/mimetypes/qmimedatabase.cpp.html#395). The measured results apply to the test images.

| Image | Tests | Suite | Rebuild 100 / 99 / 0 rules |
| --- | ---: | ---: | --- |
| Debian 13 | 63/63 | 3.496 s | 3.7 / 3.5 / 2.0 ms |
| Fedora 45 | 63/63 | 6.384 s | 3.3 / 4.3 / 2.2 ms |
| Ubuntu 26.10 | 63/63 | 3.517 s | 3.5 / 3.6 / 1.9 ms |

Fedora also passed the mapped Dolphin checks with **1, 2 and 100** app registrations. The last trial used two visible managed files and one unregistered control with 98 additional database entries. Each trial verified the expected colors in sorted order before and after the F2 rename, preserved identity and modification time, identical generated rules and one receipt for Orbit resolving to Circle. These observations establish no guarantee for a view containing 100 icons. Full lookup and the independently checked marker remain essential. Fast lookup can still report a different app's type.

## Portable guest check

Run `2c59e304b95f`, 15:48:54 UTC, Dockerfile `d4197f758776`, passed **64/64** in Debian (4.266 s), Fedora (7.338 s) and Ubuntu (4.264 s). The [portable lab](../getting-started.md#check-content-based-icons-in-fedora) was built inside each image. Its noninteractive mode used a private D-Bus session and `gio open`. An unknown control was rejected. Orbit and Diamond each generated exactly one receipt and resolved to Circle and Diamond respectively. This checks the archive and dispatch. The later [Wayland trial](fedora.md#m0-content-icons-in-dolphin) checked appearance and input separately.

## Foreground watcher and delayed Trash metadata

The 15:51:31 UTC run, `fd8337c917f7` with Dockerfile `d4197f758776`, passed **67/67** per distribution (Debian 5.944 s, Fedora 9.231 s, Ubuntu 5.970 s). A separate watcher process began before Trash existed. The test created its subdirectories and moved the launcher, then delayed the paired metadata by 1.25 seconds after observing the incomplete move. The watcher emitted `present`, `review`, `requested` and `restored` in order. A second process using `--once` observed `pending`. The final record was managed, and SIGTERM stopped the first watcher cleanly. Separate tests held confirmation when a second Trash marker appeared and released an open descriptor after unmanagement.

Fedora and Ubuntu warned about the older GLib signal API. A follow-up selects GLibUnix where available. This test runs a foreground process. The login service, notifications and actual backend authorization remain separate checks.

## Live Flatpak inventory and confirmed removal

Source `26530c438044` on 15 December at 15:52:19 UTC introduced native inventory checks and exposed a signal API difference. Fedora and Ubuntu passed. Debian imported the GLibUnix namespace but lacked its `signal_add` function, so the watcher failed at startup. The follow-up checks the actual function and retains the older GLib fallback.

Source `b7d3567a0fe0`, 15:53:03 UTC, Dockerfile `d4197f758776`, passed **69/69** on each image. The test read installed app refs through libflatpak in the fixture’s user and available system installations. The adapter refused pre-existing builds, rechecked the approved scope, uninstalled exactly the user ref and checked the result before advancing to cleanup. Stable alone lost its eligible data. With an independent beta branch the data was retained. A document outside the app directory survived. The system locations contained no second installed test copy. Snap evidence is still synthetic.

The driver supplied the approval and an isolated process environment. No unattended removal command is exposed. Additional tests blocked a stale approval after unmanagement and prevented reusing a confirmation after the backend reported an uncertain outcome. Debian warned about importing GLibUnix without an explicit version. Fedora logged the known Mesa DRI3 warning.

## GTK review and directory scans

Run `ae03a344304a` at 15:54:21 UTC passed 69/69 per distribution. In a separate fixture on the private X11 display, the observer recognized a GIO Trash move and the review controller opened a mapped GTK removal prompt. Closing it kept the request pending. Cancel waited for restoration. On the next request, restoration immediately before the simulated approval prevented the stale answer from advancing the record. A fresh request and approval reached the confirmed phase. There were zero backend calls from this dialog test.

Run `32eea51625ed` at 15:54:58 UTC passed 70/70 per distribution. The 100-record watcher test used a single directory listing for a stable scan, then detected a duplicate marker while the other 99 records remained present. This counts directory enumerations only. Moves and mismatches still trigger separate checks. The GLib signal warnings cleared. Fedora’s Mesa DRI3 warning persisted on Xvfb.

## Interrupted Flatpak installs

At 15:55:57 UTC, source `22b86c2168b6` passed 70/70 per container with Dockerfile `d4197f758776`. The expanded lifecycle test stopped only the child process installing the synthetic build. Each case used a separate temporary registry. A fresh process queried the registry with `linst-status --json`.

| Stop point | User Flatpak present | Managed rows | Unfinished attempts | Retry |
| --- | --- | ---: | ---: | --- |
| After reservation, before the backend call | No | 0 | 1 | Refused |
| After backend install and identity verification | Yes | 0 | 1 | Refused |
| In the transaction after deleting the intent, before inserting the row | Yes | 0 | 1 | Refused |

The fixture independently removed its temporary installed copies after checking status. The attempt remained visible. No launcher was published, and the report omitted the internal token. The interrupted SQLite transaction rolled back. This test simulates abrupt process termination, without a power cut or storage failure. Explicit resolution of an abandoned attempt remains open.

## Installer preview through the desktop association

Run `3b7548497969` at 15:57:19 UTC passed 70/70 on all three distributions (Debian 8.066 s, Fedora 14.189 s, Ubuntu 8.343 s). Each [preview test](../../tests/unit/preview_probe.py) registered an isolated installer entry and used `gio open` on a signed app named `Field Notes 100%.linst`, an extensionless copy and a copy with trailing bytes. Each valid input reached one mapped GTK preview with the expected signer and no installation action. The invalid input reached the verification step and was rejected before mapping. No registry was created. Actual file-manager double-clicks remain separate checks.
