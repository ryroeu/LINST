---
title: Builder workflow
---

# Export Field Notes with LINST Builder

**Proposed walkthrough.** The controls below illustrate the future Builder workflow. It uses the same fictional Field Notes 1.2.0 release as the [CLI walkthrough](../cli/index.md).

[Builder overview](index.md) · [Project file](../cli/project.md) · [CLI reference](../cli/commands.md)

## 1. Start a project

Choose **New Project** and select the folder containing `assets/` and `builds/`. To resume an existing release, choose **Open Project** and select `linst-project.json`. Opening a project must leave its files untouched until the developer saves or exports.

Under **Application**, enter the following values.

| Field | Example |
| --- | --- |
| App ID | `org.example.FieldNotes` |
| Display name | Field Notes |
| Version | `1.2.0` |
| Publisher | Example Studio |
| Icon | `assets/field-notes.png` |

Choose **Save Project**. A draft can be saved before all builds are available. Mark unsaved edits visibly. If a newer project format cannot be safely edited, explain the version mismatch and preserve the original.

## 2. Add the builds

Under **Builds**, choose **Add Flatpak** and select `builds/field-notes-arm64.flatpak`. For a combined release, choose **Add Snap** and select both `builds/field-notes-arm64.snap` and `builds/field-notes-arm64.assert`.

Builder should read the build metadata and show the detected architecture before adding the row. When a file changes, invalidate its earlier check and run validation again. The release starts with these two targets.

| Backend | Architecture | App build | Companion file |
| --- | --- | --- | --- |
| Flatpak | arm64 | `field-notes-arm64.flatpak` | None required in this example |
| Snap | arm64 | `field-notes-arm64.snap` | `field-notes-arm64.assert` |

Do not offer to include runtime bundles or base snaps. Explain that the destination backend may need network access to obtain missing dependencies.

## 3. Resolve validation issues

Choose **Validate**. Show blocking errors first and keep **Save Project** available. A developer must be able to fix one row without re-entering the others.

| Situation | What Builder should show | Recovery |
| --- | --- | --- |
| Assertion moved since the project was saved | **Snap · arm64** — Select the matching Store assertion. | **Locate Assertion** returns to the affected row. Revalidate the pair. |
| A second arm64 Flatpak was selected | **Flatpak · arm64** — This target already has a build. | Offer **Replace** or **Cancel**. Preserve the existing choice until confirmed. |
| The build metadata disagrees with the target | Show the detected and requested architectures side by side. | Select a matching build or correct the target. |
| No amd64 builds were supplied | **No amd64 coverage** in the target summary. | Allow an intentional arm64-only release. |
| A signing profile is unavailable | **Signing profile unavailable**. Keep the release unsigned and unpublished. | Select a configured profile before exporting. |

For a missing assertion, use the same `missing_assertion` identifier as the [CLI diagnostic](../cli/commands.md#diagnostics-for-automation). Associate the message with the file control and move keyboard focus there when the user chooses the error.

## 4. Preview the installer

Choose **Preview** and select a distribution and architecture. Use the same backend selection rules as the installer. The example predicts the following choices from the supplied inputs.

| Target | Expected selection | If the Snap pair is omitted |
| --- | --- | --- |
| Debian · arm64 | Flatpak | Flatpak |
| Fedora · arm64 | Flatpak | Flatpak |
| Ubuntu · arm64 | Snap | Flatpak |
| Any of these · amd64 | No compatible build | No compatible build |

Show the app icon, name, version, declared publisher, selected backend and expected install scope. For Ubuntu, identify the Snap as system-wide. For Flatpak, show the planned per-user scope. Label the view **Preview** and show signature checks as pending until they have actually run. Previewing should never install the app, change MIME associations or request administrative privileges.

## 5. Sign and export

Save the updated project. Choose the locally configured **LINST test signer** for the prototype example and set the destination to `dist/FieldNotes-1.2.0.linst`. The publisher field still reads **Example Studio**. A test signature does not verify that publisher.

Choose **Export**. Show progress through validation, staging, hashing, signing and verification. Keep the window responsive. If the operation is cancelled before completion, remove temporary output and leave previous releases alone. If the destination already exists, offer a new filename.

On success, show the output path, size, included targets and LINST verification result. Keep backend verification separate. Offer **Show in Folder** and **Copy Equivalent CLI Command**. Export is local and never publishes to a store.

## 6. Repeat the build from the terminal

**Copy Equivalent CLI Command** should produce this command for the saved example, assuming the terminal is in the project directory.

```bash
linst-pack build --project linst-project.json --signer test \
  --output dist/FieldNotes-1.2.0.linst
```

For an automated build, use a clean output directory. If running locally after export, choose a different output filename so the existing release remains intact. Configure the same signer profile on the build machine.

If the project has unsaved changes, offer **Save and Copy** or **Cancel**. Quote paths and values for the target shell, include only the profile name and show the expected working directory. Copying should place text on the clipboard without running it.

## Interface mapping

| Builder action | Corresponding CLI operation |
| --- | --- |
| New Project | `linst-pack init` |
| Add Flatpak or Add Snap | `linst-pack add` |
| Validate | `linst-pack validate` |
| Export | `linst-pack build`, including signing |
| Review exported metadata | `linst-pack inspect` |
| Verify exported file | `linst-pack verify` |

Editing a draft, previewing a target and revealing a file are interactive actions. They do not require new terminal commands for the first release.
