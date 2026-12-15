---
title: Packaging project
---

# One project for the CLI and Builder

**Project version 1 · Flatpak prototype.** The [v0 working draft](../../spec/linst-v0.md) describes the signed release. The CLI currently accepts only Flatpak entries. Omit the Snap object below and its preceding comma when trying the example. The additional Snap fields remain a design proposal.

[Packaging walkthrough](index.md) · [Command reference](commands.md) · [Builder workflow](../gui/workflow.md)

## Three files with different audiences

| File | Who uses it | Contents |
| --- | --- | --- |
| `linst-project.json` | Developer, Builder and build job | Editable metadata, relative input paths and selected targets. Stays with the source project. |
| `manifest.json` | Packer and installer | Generated release metadata, backend identities, archive member names and hashes. Lives inside the package. |
| `FieldNotes-1.2.0.linst` | Person installing the app | Signed manifest, detached signature, icon, app builds and required verification files. |

## Example project

Store this file alongside the `assets/` and `builds/` directories. The filenames and identifiers illustrate the proposed structure. The sample contains no real app builds.

```json
{
  "projectVersion": 1,
  "app": {
    "id": "org.example.FieldNotes",
    "name": "Field Notes",
    "version": "1.2.0",
    "publisher": "Example Studio",
    "icon": "assets/field-notes.png"
  },
  "payloads": [
    {
      "backend": "flatpak",
      "arch": "arm64",
      "file": "builds/field-notes-arm64.flatpak"
    },
    {
      "backend": "snap",
      "arch": "arm64",
      "file": "builds/field-notes-arm64.snap",
      "assertion": "builds/field-notes-arm64.assert"
    }
  ]
}
```

`projectVersion` identifies the editable project format. The app version identifies the release. The distribution format has its own version. Changing a description in Builder should never silently upgrade the format of an existing project.

## How inputs become a release

| Input | Shared library behavior |
| --- | --- |
| App ID, name, version and publisher | Validate the fields and copy the approved metadata into the manifest. Keep the publisher's claim separate from the signing identity. |
| Icon | Read one image and give it a package-relative name. Desktop integration belongs to the installer. |
| Builds | Check the backend, app identity and architecture against available build metadata. Record the backend's own identifiers alongside the LINST app ID. |
| Snap assertion | Require a matching assertion file for each Store snap. Check the pairing before export. The target's snapd performs its own verification. |
| Local paths | Resolve relative to the project file's directory. Reject paths that escape it, including through symlinks. Never copy a developer's absolute paths into the manifest. |
| Signer, output location and window state | Keep these outside the package. Resolve the signing profile locally for each build. Private keys and credentials belong outside the project, archive and logs. |

A draft may have no builds. Export requires at least one valid build and at most one entry per backend and architecture pair. A Snap and a Flatpak for the same architecture are valid together. A second arm64 Flatpak would make the choice ambiguous.

### Architecture and target selection

| Example project value | Flatpak build label | Snap build label | Test coverage |
| --- | --- | --- | --- |
| `arm64` | `aarch64` | `arm64` | Planned proof-of-concept architecture |
| `amd64` | `x86_64` | `amd64` | Future coverage |

Use the same architecture mapping in both interfaces. For Field Notes, the [planned installer rule](../development-plan.md#architecture) selects the arm64 Snap on Ubuntu and the arm64 Flatpak on Debian and Fedora. Removing the Snap and its assertion leaves the Flatpak available to all three. No amd64 build is present in this example.

### Manifest and signing boundary

Under the [proposed signing design](../development-plan.md#open-decisions), the packer stages only the selected inputs, derives SHA-256 hashes from the bytes going into the archive and signs the exact generated manifest bytes. The manifest and its detached signature have reserved names. Every other member, including each assertion, is listed and hashed exactly once. Duplicate names, missing files and extra members fail verification.

The release excludes the editable project, temporary build files, signing material, unrelated files in the project directory and separate backend-managed dependencies. The installer remains responsible for target selection, backend verification, registration and launcher creation.

## Round-trip check for both clients

1. Save the example in Builder, close it and inspect the same project with the CLI.
2. Add a second architecture in the CLI when matching builds are available. Reopen the project in Builder and check that all original entries remain intact.
3. Build from each interface with identical inputs and signer. Compare the release metadata, target selection, member hashes and verification results. Byte-for-byte reproducibility is a separate design question.
4. Remove the assertion file. Both interfaces should identify the same missing input and refuse export without damaging the last successful release.
