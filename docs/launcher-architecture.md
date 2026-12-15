---
title: Launcher architecture
---

# How a LINST launcher should work

**M0 recommendation for review · 14 December 2026**

Use a small, non-executable data file in `~/Applications` for every managed installation. One launcher handler opens all of these files. Each launcher identifies a single installation. The [per-user SQLite registry](registry.md) maps the installation ID to a backend target. Keep the desktop-specific work confined to displaying the correct icon and registering the file type.

**Prototype recommendation.** Use a shared launcher type with per-file icons on Cinnamon and GNOME. On KDE, use an app-specific file type and a short local key in the filename to display each app’s icon. Keep the same data format, handler and ownership rules on every desktop. The [Fedora trials](test-results/fedora.md) support this choice for the prototype. The release filename convention remains open.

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
| Plain `.linstapp` filenames with `user.mime_type` | [Dolphin 26.12.0](test-results/fedora.md#m0-extended-attributes-in-dolphin) showed the same generic icon for both tagged files and the untagged control. Both attributes read back correctly. | Do not rely on this attribute alone for KDE icons. |
| One type per app with a compound suffix | Dolphin displayed two distinct icons, opened both probes through one handler and preserved the compound suffix during ordinary rename. | Prototype on KDE only. The extra suffix and registrations stay local to that desktop. |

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

**Dolphin prototype.** Generate one stable, collision-checked icon key per app locally. The short key in the example is illustrative. A more specific pattern such as `*.a7d42f.linstapp` selects the app's type and icon. A shared `*.linstapp` registration remains available. All types point to one handler. Changing a suffix must never switch the app selected by the registry.

For N distinct apps, the candidate adds N type definitions and N icon assets, plus N associations in one handler entry. Keep the generated definitions in a LINST-owned XML file. Regenerate from live references, update the databases once per batch and check the resulting mappings. Preserve unrelated associations and user defaults. Avoid deriving registration names from publisher-supplied filenames.

**Exact filename alternative under test.** The [Dolphin filename probe](getting-started.md#test-exact-launcher-filenames-in-dolphin) replaces the compound pattern with a literal name such as `Circle.linstapp` and uses `*.linstapp` for the shared fallback. This keeps the visible name short but requires updating the rule after a verified rename. The rules also match same-named files outside the managed directory. Keep the installation ID and registry checks independent of icon selection. Before adoption, evaluate stale icons, duplicate names, case differences and names containing pattern characters. Use the shared fallback whenever an exact rule cannot be represented safely.

**Filename trade-off.** In the Fedora screenshot, even the short name `Circle.253b0f.linstapp` wrapped onto two lines. Dolphin selected only the base name during the ordinary rename test. For the prototype, keeping distinct app icons and preserving the suffix during rename justify the extra text. Review real app names such as `GIMP.336b1c.linstapp` and `Inkscape.ca4fff.linstapp` before committing to a release convention. If per-app rules prove too costly or fragile, keep the shared launcher and offer a generic LINST icon as a degraded mode. Record the per-app icon requirement as unmet until a replacement passes. Switching desktops with the same home directory must never create a second managed installation.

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

## What the Fedora tests establish

- **Registration cost.** At 100 types, the median repeat rebuild took 4.3 ms and the synthetic data grew by 108.3 KiB. These figures cover the isolated database tools and test assets.
- **Recovery.** All three isolated interruptions passed. In the [live Dolphin retry](test-results/fedora.md), the worker stopped after removing Circle’s filename pattern while its association was still cached. The running supervisor cleared the stale association and verified the same result on repeat. Diamond retained its icon and opened the correct folder again.
- **Visual feedback.** Dolphin still displayed Circle’s icon after GIO classified it as plain text. Both icons eventually reverted to text in the earlier cleanup trial. Verify the registration and icon files independently of the folder view. Keep the cleanup request pending until verification succeeds.

## What remains to decide

1. The [exact filename trials](test-results/fedora.md#m0-exact-filenames-in-dolphin) showed distinct initial icons with plain filenames. After a rename, GIO reported the new mapping but Dolphin kept the fallback icon until reload in v2. Orbit remained green in both [notification trials](test-results/fedora.md#m0-dolphin-rename-notification). All recorded launches reached Circle. In the [first timestamp trial](test-results/fedora.md#m0-dolphin-rename-timestamp), Orbit stayed green through a short wait and appeared blue after a modification time update. [Repeat with a longer wait](getting-started.md#test-an-orbit-timestamp-change) to check for a delayed refresh. A timestamp change could affect date sorting or trigger a watcher event. Keep the compound suffix as a fallback during evaluation. Separately verify that the shared handler rejects unknown and removed installations.
2. Check the visible suffix with real app names and icons before fixing the release convention. Keep desktop-specific registration details outside the distribution manifest.
3. Exercise two real apps through the registry-backed handler. Remove one, then rename, trash, restore and launch the survivor. Repeat after signing in again. Test recovery after the supervising process itself stops.
4. Confirm distinct icons and direct activation together in Nemo and Files after rename and restoration. Exercise duplicate IDs and stale Trash entries in the watcher tests on all three desktops.

## References

[Shared MIME-info glob rules](https://specifications.freedesktop.org/shared-mime-info/latest-single/) · [Desktop entry file arguments](https://specifications.freedesktop.org/desktop-entry/latest/exec-variables.html) · [Default application selection](https://specifications.freedesktop.org/mime-apps/latest/default)
