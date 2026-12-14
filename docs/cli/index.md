---
title: Packaging CLI
---

# Package an app with linst-pack

**Design proposal · Commands are illustrative.** LINST is in M0. The packer is planned for M2 with Flatpak support, followed by Snap in M4. The command names, options and project fields below are candidates for the first implementation.

Use `linst-pack` to turn existing app builds into a single signed `.linst` release. A developer can prepare a project in a terminal, reopen it in [LINST Builder](../gui/index.md) and run the same build in continuous integration (CI). Packaging requires no desktop session or administrator access.

[Command reference](commands.md) · [Project file and example](project.md) · [Development plan](../development-plan.md)

## Walkthrough · Package Field Notes

Field Notes is a fictional example. Assume you already have `assets/field-notes.png` and an arm64 app bundle at `builds/field-notes-arm64.flatpak`. Start in the directory containing `assets` and `builds`. The examples use the proposed proof-of-concept test signer.

### 1. Describe the release

```bash
linst-pack init --id org.example.FieldNotes --name "Field Notes" \
  --version 1.2.0 --publisher "Example Studio" --icon assets/field-notes.png
```

This creates `linst-project.json`. Supply one icon for the app. LINST handles the desktop-specific launcher and file associations on the machine where the app is installed.

### 2. Add existing builds

```bash
linst-pack add --flatpak builds/field-notes-arm64.flatpak --arch arm64
```

The Flatpak alone is enough for the first packaging exercise. To model the later M4 workflow, add a Store snap with its matching assertion from the same download.

```bash
linst-pack add --snap builds/field-notes-arm64.snap \
  --assert builds/field-notes-arm64.assert --arch arm64
```

The [complete example project](project.md) shows the result after both additions. Leave Flatpak runtimes, Snap bases and other separately managed dependencies out of the release. The backend obtains missing dependencies at installation time.

### 3. Check and export

```bash
linst-pack validate
linst-pack build --project linst-project.json --signer test \
  --output dist/FieldNotes-1.2.0.linst
```

Validation checks the project and its inputs without writing a package. Build repeats the checks, generates the manifest, signs it and verifies the output before publishing the local file. The proposed `test` profile must be configured separately. It identifies the **LINST test signer** and conveys no production publisher identity.

### 4. Check the file you will distribute

```bash
linst-pack inspect dist/FieldNotes-1.2.0.linst
linst-pack verify dist/FieldNotes-1.2.0.linst --trust test
```

Use `inspect` to see what the file claims to contain. Use `verify` to check the release against the expected trust profile. A successful LINST check leaves the backend's own verification and installation tests outstanding.

## From Builder to automated releases

Save the project in version control. Arrange for the release job to supply the referenced builds, icon and an approved signing profile. Keep private keys outside the repository. The proposed pipeline below stops on a failed step, produces a local artifact and leaves publication to a separate release decision.

```bash
set -eu
linst-pack validate --project linst-project.json --json
linst-pack build --project linst-project.json --signer test \
  --output dist/FieldNotes-1.2.0.linst --json
linst-pack verify dist/FieldNotes-1.2.0.linst --trust test --json
```

For the next release, update the version and inputs in the project, choose a new output filename and rerun the checks. The [command reference](commands.md) describes how a job can distinguish a bad input from a failed signature check.

## Implementation order

| Stage | Deliverable |
| --- | --- |
| M1 | Review the local project fields alongside the distribution manifest. Specify which fields cross that boundary. |
| M2 | Implement the shared Python packaging library and a terminal workflow for one signed Flatpak release. Test it without a display. |
| M4 | Add Store snap and assertion pairs. Exercise a combined package across the planned desktops. |
| M5 | Document measured results, remaining risks and the proposed developer workflow. |
| After the proof of concept | Build the graphical client against the same operations. Consider a separate M6 once the command interface is stable. |

The first implementation should keep argument parsing, terminal messages and prompts in the CLI. The library should accept structured inputs and return results, progress and actionable errors. This lets the GUI use the same checks without interpreting terminal text.
