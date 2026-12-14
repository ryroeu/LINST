---
title: LINST Builder
---

# LINST Builder

**Future application · Working name.** LINST Builder is the proposed graphical packaging tool for developers. The current proof of concept prioritizes the shared packaging library and [command-line interface](../cli/index.md). The screens and controls here describe a design for a later milestone.

A developer who already has a Flatpak or a Store snap should be able to select the builds, see which systems they cover, review the installer and export one signed `.linst` file. The same saved project should work in a release job without opening a window.

[Follow a release through Builder](workflow.md) · [Shared project file](../cli/project.md) · [Command reference](../cli/commands.md)

## Design priorities

1. **Start with a build the developer already has.** Accept an existing app bundle or a Store snap with its assertion. Leave compilation, runtime distribution and updates to the existing tools.
2. **Ask for app metadata once.** One name, publisher, version and icon describe the release. Desktop-specific icon registration, launchers and Trash behavior belong to the destination installer.
3. **Show coverage before export.** Make it easy to spot a missing architecture, an invalid build or a platform with no compatible payload.
4. **Explain trust precisely.** Distinguish the publisher entered by the developer, the signer LINST can verify and the backend checks that remain for installation.
5. **Make automation a natural next step.** A saved project and **Copy Equivalent CLI Command** should let a developer repeat a successful release from the terminal.

## One packaging library, two interfaces

Both clients call the same Python operations. The CLI turns arguments into requests. Builder turns form values into the same requests. Each receives structured results and handles presentation in its own way.

| Component | Responsibility |
| --- | --- |
| Shared packaging library | Read and save projects, check inputs, match architectures, generate the manifest, sign, export, inspect and verify. Return progress and field-level errors. |
| `linst-pack` | Parse flags, support headless builds, print human-readable or JSON results and set process exit status. |
| LINST Builder | Edit projects, select files, guide corrections, preview target choices and display export progress. Format equivalent commands for the developer to copy. |
| LINST installer | Verify on the recipient's machine, select a compatible backend, request authorization when needed and manage launchers. |

Builder should call the library directly. It should never scrape terminal output or build a shell command from a file picker to execute the operation. The command shown for copying is a representation of the saved settings. The GUI and CLI should share the same command definitions so examples and supported flags stay aligned.

## What the first version should include

| Area | Proposed behavior |
| --- | --- |
| Project | New, open, save and save as. Reopen the same `linst-project.json` produced by the CLI. |
| Builds | Add, replace or remove a target. Show the backend, build ID, architecture, attached verification file and validation status. |
| Review | Group issues by build, jump to the field that needs attention and preview how the installer would choose a target. |
| Export | Select a local signing profile and output path, verify the finished package and offer to reveal it in the file manager. |
| Automation | Copy the equivalent command for a saved project without exposing secrets or transient GUI settings. |

Leave source compilation, a publisher key service, store submissions, release hosting and desktop registration outside the initial Builder scope. AppImage support remains an open project decision. No graphical framework has been selected for Builder.

## When to start implementation

The [development plan](../development-plan.md) puts Flatpak packaging in M2 and Snap support in M4. A later Builder milestone should start once a headless job can package and verify the example release, errors have stable identifiers, and both clients can share one project model. The M5 white paper can describe this proposal separately from measured prototype results.

### Acceptance checks

- A CLI-created project opens in Builder, survives a save and validates in the CLI with the same targets and input paths.
- A missing Snap assertion produces the same issue code and corrective action in both clients.
- A preview and the installer select the same backend for each example target. Previewing leaves the host unchanged.
- The copied command works with spaces in paths. It contains no credentials.
- Keyboard users can reach every control, read the status of each target and correct an error without relying on color.
- Cancelling or failing an export preserves the saved project and any existing release. The success screen appears only after verification.
