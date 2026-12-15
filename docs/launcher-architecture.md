---
title: Launcher architecture
---

# How a LINST launcher should work

**M0 recommendation for review · 16 December 2026**

Use a small, non-executable data file in `~/Applications` for every managed installation. One launcher handler opens all of these files. Each launcher identifies a single installation. The [per-user SQLite registry](registry.md) maps the installation ID to a backend target. Keep the desktop-specific work confined to displaying the correct icon and registering the file type.

**Prototype recommendation.** Use `Field Notes.linstapp` on all three desktops. Keep the installation ID inside the file. On Cinnamon and GNOME, use the shared launcher type with a per-file icon. On KDE, use [content-based icon selection](test-results/fedora.md#m0-content-icons-in-dolphin) for the prototype. Dolphin kept the correct icon after rename on both X11 and Wayland. Reserve the compound suffix for compatibility testing.

## What the user sees

| Item | Example | Double-click action |
| --- | --- | --- |
| Downloaded installer | `Downloads/Field Notes.linst` | `linst-install` verifies the package and shows the install dialog. |
| Installed launcher | `~/Applications/Field Notes.linstapp` | `linst-launch` looks up the managed installation and starts it as the current user. |
| Earlier Dolphin fallback | `~/Applications/Field Notes.a7d42f.linstapp` | The same handler starts the same app. The extra suffix selects an icon. |

The last two rows are alternatives. The user gets one launcher. Deleting the downloaded installer does not uninstall the app. A developer supplies one icon through the [packaging project](cli/project.md). Neither the developer nor the package chooses a desktop-specific command, suffix or MIME rule.

## Why this design

| Candidate | Observed behavior | Recommendation |
| --- | --- | --- |
| Executable `.desktop` in the user's folder | [Nemo](test-results/debian.md) launched it. [Dolphin](test-results/fedora.md) asked what to do. [Files](test-results/ubuntu.md) opened an editor. | Reject as the common user-facing launcher. A desktop entry still registers the handler behind the scenes. |
| Local `Type=Link` pointing to a data file | Dolphin opened folder targets. Opening the editor target required **Open as File**. | Reject the extra layer. |
| Direct data file with one registered handler | All three desktops displayed the shared calculator icon and reached the target on first click in the registration-first v2 trial. | Use this activation path everywhere. |
| One type plus GIO per-file icon metadata | Nemo and Files showed the two custom icons. Dolphin showed the generic calculator even after refresh. | Use on the tested Cinnamon and GNOME desktops. |
| Plain `.linstapp` filenames with `user.mime_type` | [Dolphin 26.12.0](test-results/fedora.md#m0-extended-attributes-in-dolphin) showed the same generic icon for both tagged files and the untagged control. Both attributes read back correctly. | Do not rely on this attribute alone for KDE icons. |
| One type per app with a compound suffix | Dolphin displayed two distinct icons, opened both probes through one handler and preserved the compound suffix during ordinary rename. | Keep as a fallback for desktops where content matching fails. |
| Literal launcher filename | Dolphin could request a file-type change on rename. After a rebuild it still displayed the fallback until a reload or timestamp update. | Keep for comparison. |
| Content match on the installation marker | Orbit retained Circle’s icon and resolved to Circle with two registrations on Fedora Wayland and 1, 2 and 100 on X11. | Use for the KDE prototype. |

The earlier probes opened folders or prepared editor documents. The content trial used a handler that recorded paths. Launching the actual Flatpak and Snap apps through a registry-backed handler remains an implementation test.

## Launcher contents and activation

A proposed minimal file for one installation of Field Notes is shown below.

```json
{
  "version": 1,
  "installId": "19f82ae8-369c-43ab-ad46-70f69296d939"
}
```

Generate a fresh install ID on each new installation. Preserve it across normal updates and renames. The app ID identifies the product, the install ID distinguishes installations, and an optional icon suffix is a local display hint. The install ID is a lookup key, never proof of ownership by itself.

1. Register a shared launcher type such as `application/x-linst-app` and a single handler at setup. Keep the installer's `application/x-linst` association separate.
2. Before publishing a launcher, verify the required associations and record the managed backend, exact backend identity, scope, icon reference and expected launcher location. If publication fails after installation, keep the record and offer repair.
3. On double-click, accept a single regular local file directly inside the managed directory. Reject symlinks, malformed or oversized files, unsupported versions and unknown IDs. Resolve a pending rename before accepting a new path. Treat duplicate IDs, foreign copies and conflicting identity evidence as cases for review.
4. Check that the recorded backend installation is available and matches the record. Use the backend adapter's launch operation with validated arguments under the current user account. Never run commands or accept an executable path from launcher contents. Launching requests no administrative privileges.
5. If the record and installation disagree, explain the problem and leave ownership intact. Never install, adopt, purge or unmanage an app as a side effect of opening a launcher.

The existing [backend interface](development-plan.md#architecture) would need a launch operation. The Flatpak and Snap adapters must each demonstrate the correct app entry point, including a Snap whose command differs from its package name.

## Icons and registration

**Common path.** Register shared types once. On Nemo and Files, apply `metadata::custom-icon` to the launcher using a persistent local copy of the app icon. Test the icon again after rename, restoration and login. Keep that copy independent of the downloaded installer.

**Dolphin prototype.** The [renderer](../src/linst/applications/desktop.py) emits the same `*.linstapp` filename pattern at weight 50 for every registered type. Matching the shared marker prefix at priority 80 selects the generic type for an unknown canonical ID. Matching a complete managed marker before its newline at priority 90 selects the app icon. Each type points to the same launcher handler. The app ID and filename play no part in icon selection. Current content matching depends on the byte layout emitted by [the marker encoder](../src/linst/applications/launcher.py). The indented JSON example above illustrates the fields only.

This design adds one local type, one association and one icon per installation. A verified rename changes the SQLite row but produces byte-identical registration files. Compare the desired set before rebuilding. Preserve unrelated associations and user defaults. Keep the shared rule whenever the last individual rule is removed. A copied marker could display the original icon outside the managed directory. Full and fast MIME lookups can disagree. Neither lookup authorizes activation or removal.

**Why the filename experiments remain fallbacks.** The compound suffix wrapped even a short name onto two lines. A literal filename rule needed a rebuild after rename. The [30-second X11 comparison](test-results/docker.md#f2-rename-inside-dolphin) left Orbit green until modification time advanced. The new candidate requires no timestamp write. See [the scale trial](test-results/docker.md#scaling-to-100-registrations) for the failed low-priority fallback and the revised rule.

**Timing.** On Ubuntu, waiting eight minutes after the folder opened failed. Waiting six seconds before creating the first launcher after registering a type succeeded twice, including an immediate double-click. Retain the six-second condition for the prototype's new-type tests. Reuse an existing verified association without adding a delay to every installation. Test separately with a folder already open. Avoid changing timestamps on users' downloaded files.

## Rename, Trash and cleanup

| Event | Required behavior |
| --- | --- |
| Rename in `~/Applications` | Verify the file and install ID, then save the new filename and pending desktop update together. Retain ownership. A missing suffix can require repair. |
| Copy, conflicting IDs or missing path | Look for a moved current launcher. Block ambiguous actions and offer review. Never infer consent from disappearance. |
| Matching Trash entry | Match the original path in Trash metadata and the current install ID in the paired file. Check for the live launcher before offering removal. Ignore stale IDs and Trash storage names. |
| Restore before confirmation | Cancel the pending removal and recheck the launcher and icon. |
| Dismiss notification or empty Trash | Retain any pending request. Reopen it from LINST for explicit confirmation. |
| Confirm removal | Recheck identity and scope, perform the [existing purge rules](project-brief.md#decisions), then clean up LINST's launcher and related metadata. Keep a retryable record if cleanup fails. |
| Run `linst-unmanage` | Close pending requests and remove LINST's launcher and management metadata. Preserve the app, its data and snapshots. |

Only confirmed LINST deletion and explicit `linst-unmanage` end ownership. Remove an app-specific icon and type only after the last reference is released. Retain the shared handler and base type while LINST is installed. Renaming, restoring or merely trashing a launcher must never deregister a type.

The [private Dolphin cleanup test](test-results/docker.md#keeping-a-second-launcher-after-cleanup) checked this sequence with two synthetic installations. The second icon survived rename and restoration. The shared handler remained after both apps were unmanaged. The test harness rebuilt the registrations explicitly. The installed service still needs to perform and verify those steps.

## What the Fedora tests establish

- **Registration cost.** At 100 types, the median repeat rebuild took 4.3 ms and the synthetic data grew by 108.3 KiB. These figures cover the isolated database tools and test assets.
- **Recovery.** All three isolated interruptions passed. In the [live Dolphin retry](test-results/fedora.md), the worker stopped after removing Circle’s filename pattern while its association was still cached. The running supervisor cleared the stale association and verified the same result on repeat. Diamond retained its icon and opened the correct folder again.
- **Visual feedback.** Dolphin still displayed Circle’s icon after GIO classified it as plain text. Both icons eventually reverted to text in the earlier cleanup trial. Verify the registration and icon files independently of the folder view. Keep the cleanup request pending until verification succeeds.

## What remains to decide

1. Repeat the [Wayland trial](test-results/fedora.md#m0-content-icons-in-dolphin) with an already-running Dolphin instance and existing user associations. Check first view and first click when the target folder is already open. Verify the handler can reconcile a rename immediately before launch.
2. Check real app icons, unknown markers, renamed files and the final registration cleanup on a new login. Keep desktop-specific details outside the distribution manifest.
3. Exercise two real apps through the registry-backed handler. Remove one, then rename, trash, restore and launch the survivor. Repeat after signing in again. Test recovery after the supervising process itself stops.
4. Confirm distinct icons and direct activation together in Nemo and Files after rename and restoration. Exercise duplicate IDs and stale Trash entries in the watcher tests on all three desktops.

## References

[Shared MIME-info glob rules](https://specifications.freedesktop.org/shared-mime-info/latest-single/) · [Desktop entry file arguments](https://specifications.freedesktop.org/desktop-entry/latest/exec-variables.html) · [Default application selection](https://specifications.freedesktop.org/mime-apps/latest/default)
