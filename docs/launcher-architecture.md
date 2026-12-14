---
title: Launcher architecture
---

# How a LINST launcher should work

**M0 recommendation for review · 14 December 2026**

Use a small, non-executable data file in `~/Applications` for every managed installation. One launcher handler opens all of these files. Each launcher identifies a single installation. The local registry tells LINST which app to start. Keep the desktop-specific work confined to displaying the correct icon and registering the file type.

The file format and handler can be prototyped now. The KDE icon strategy is conditional on cleanup and cost tests. The names below are proposals. The experiments used `.linstprobe`.

## What the user sees

| Item | Example | Double-click action |
| --- | --- | --- |
| Downloaded installer | `Downloads/Field Notes.linst` | `linst-install` verifies the package and shows the install dialog. |
| Installed launcher | `~/Applications/Field Notes.linstapp` | `linst-launch` looks up the managed installation and starts it as the current user. |
| Proposed Dolphin variant | `~/Applications/Field Notes.a7d42f.linstapp` | The same handler starts the same app. The extra suffix selects an icon. |

The last two rows are alternatives. The user gets one launcher. Deleting the downloaded installer does not uninstall the app. A developer supplies one icon through the [packaging project](cli/project.md). Neither the developer nor the package chooses a desktop-specific command, suffix or MIME rule.

## Why this design

| Candidate | What the VM tests showed | Recommendation |
| --- | --- | --- |
| Executable `.desktop` in the user's folder | [Nemo](test-results/debian.md) launched it. [Dolphin](test-results/fedora.md) asked what to do. [Files](test-results/ubuntu.md) opened an editor. | Reject as the common user-facing launcher. A desktop entry still registers the handler behind the scenes. |
| Local `Type=Link` pointing to a data file | Dolphin opened folder targets. Opening the editor target required **Open as File**. | Reject the extra layer. |
| Direct data file with one registered handler | All three desktops displayed the shared calculator icon and reached the target on first click in the registration-first v2 trial. | Use this activation path everywhere. |
| One type plus GIO per-file icon metadata | Nemo and Files showed the two custom icons. Dolphin showed the generic calculator even after refresh. | Use on the tested Cinnamon and GNOME desktops. |
| One type per app with a compound suffix | Dolphin displayed two distinct icons, opened both probes through one handler and preserved the compound suffix during ordinary rename. | Evaluate on KDE only. Avoid imposing the extra suffix and registrations on the other desktops. |

These probes launched folders or prepared editor documents. Launching the actual Flatpak and Snap apps through a registry-backed handler remains an implementation test.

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

**Dolphin candidate.** Generate one stable, collision-checked icon key per app locally. The short key in the example is illustrative. A more specific pattern such as `*.a7d42f.linstapp` selects the app's type and icon. A shared `*.linstapp` registration remains available. All types point to one handler. Changing a suffix must never switch the app selected by the registry.

For N distinct apps, the candidate adds N type definitions and N icon assets, plus N associations in one handler entry. Keep the generated definitions in a LINST-owned XML file. Regenerate from live references, update the databases once per batch and check the resulting mappings. Preserve unrelated associations and user defaults. Avoid deriving registration names from publisher-supplied filenames.

**Trade-off.** Dolphin may expose the extra suffix. The naming cost is visible even if the cache rebuild is fast. If per-app rules prove too costly or fragile, keep the shared launcher and offer a generic LINST icon as a degraded mode. Record the per-app icon requirement as unmet until a replacement passes. Switching desktops with the same home directory must never create a second managed installation.

**Timing.** On Ubuntu, waiting eight minutes after the folder opened failed. Waiting six seconds before creating the first launcher after registering a type succeeded twice, including an immediate double-click. Retain the six-second condition for the prototype's new-type tests. Reuse an existing verified association without adding a delay to every installation. Test separately with a folder already open. Avoid changing timestamps on users' downloaded files.

## Rename, Trash and cleanup

| Event | Required behavior |
| --- | --- |
| Rename in `~/Applications` | Reconcile the same file and install ID, update its path and retain ownership. A missing suffix can require repair. |
| Copy, conflicting IDs or missing path | Look for a moved current launcher. Block ambiguous actions and offer review. Never infer consent from disappearance. |
| Matching Trash entry | Match the original path in Trash metadata and the current install ID in the paired file. Check for the live launcher before offering removal. Ignore stale IDs and Trash storage names. |
| Restore before confirmation | Cancel the pending removal and recheck the launcher and icon. |
| Dismiss notification or empty Trash | Retain any pending request. Reopen it from LINST for explicit confirmation. |
| Confirm removal | Recheck identity and scope, perform the [existing purge rules](project-brief.md#decisions), then clean up LINST's launcher and related metadata. Keep a retryable record if cleanup fails. |
| Run `linst-unmanage` | Close pending requests and remove LINST's launcher and management metadata. Preserve the app, its data and snapshots. |

Only confirmed LINST deletion and explicit `linst-unmanage` end ownership. Remove an app-specific icon and type only after the last reference is released. Retain the shared handler and base type while LINST is installed. Renaming, restoring or merely trashing a launcher must never deregister a type.

## What remains to decide

1. [Measure the KDE registration cost](getting-started.md#measure-launcher-registration-cost) and check that removing one app and then all app-specific types preserves the shared handler and an independent type.
2. On Dolphin, verify two real apps after removing one registration, renaming the other, restoring it from Trash and signing in again. Include a failed cleanup and retry. Check for stale associations, missing icons and visible suffixes.
3. Confirm distinct icons and direct activation together in Nemo and Files after rename and restoration. Exercise duplicate IDs and stale Trash entries in the watcher tests on all three desktops.
4. Decide whether the KDE suffix and measured cost are acceptable before freezing the filename convention. Keep desktop-specific registration details outside the distribution manifest.

## References

[Shared MIME-info glob rules](https://specifications.freedesktop.org/shared-mime-info/latest-single/) · [Desktop entry file arguments](https://specifications.freedesktop.org/desktop-entry/latest/exec-variables.html) · [Default application selection](https://specifications.freedesktop.org/mime-apps/latest/default)
