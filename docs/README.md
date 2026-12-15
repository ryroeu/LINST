# Documentation

All LINST project documentation lives in this folder and is published with GitHub Pages.

| Document | What it covers |
| --- | --- |
| [LINST v0 working draft](../spec/linst-v0.md) | Package bytes, manifest, trust, target selection and lifecycle contract |
| [Getting started in VMware Fusion](getting-started.md) | Clean snapshots, guest setup, the Mac development workflow and the M0 experiments |
| [Development plan](development-plan.md) | Proof-of-concept milestones, open decisions, test matrix, desktop checklist and risks |
| [Launcher architecture](launcher-architecture.md) | Proposed launcher format, desktop icon strategies, ownership and cleanup tests |
| [SQLite installation registry](registry.md) | Local installation records, rename recovery, removal confirmation and ownership |
| [Project brief](project-brief.md) | The idea, the decisions made so far, the components to build and what the white paper must cover |

## Packaging tools for developers

These guides follow Field Notes from an existing Flatpak through the prototype CLI to a signed `.linst` file. The Snap and Builder examples are proposals. The commands and screens are still under design.

| Guide | What it covers |
| --- | --- |
| [Packaging CLI](cli/index.md) | Build and verify Field Notes from a terminal or a release job |
| [Command reference](cli/commands.md) | Proposed commands, options, diagnostics and exit statuses |
| [Shared project file](cli/project.md) | Editable JSON example and what belongs in the signed manifest |
| [LINST Builder](gui/index.md) | Graphical client, shared packaging library and acceptance checks |
| [Builder workflow](gui/workflow.md) | Add builds, correct errors, preview install choices, export and copy an equivalent command |

## Test results

- [Docker Desktop on arm64](test-results/docker.md) covers headless checks across all three distributions.

### VMware Fusion

- [Debian 13 with Cinnamon](test-results/debian.md)
- [Fedora 45 Workstation with KDE](test-results/fedora.md)
- [Ubuntu 26.10 with GNOME](test-results/ubuntu.md)

Diagrams used by these pages are in [`assets/`](assets/).
