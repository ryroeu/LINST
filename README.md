# LINST

LINST (Linux Install) is a proposed cross-distro standard for installing desktop Linux apps. Double-click a `.linst` file to install an app, find it in `~/Applications`, and drag it to the Trash and confirm to uninstall it.

The spec defines what users see and do. Existing technologies such as Flatpak, Snap, and AppImage would handle the app itself behind the same install and uninstall workflow.

**Project status** · M0 desktop trials continue. The [v0 working draft](spec/linst-v0.md), Flatpak packaging CLI, GTK prompts and [SQLite registry and watcher](docs/registry.md) are available for isolated testing. [Docker results](docs/test-results/docker.md) cover Debian 13, Fedora 45 and Ubuntu 26.10 on arm64. The full desktop workflow, Snap integration and white paper remain open.

## The proposed user experience

| Step | What the user sees |
| --- | --- |
| Download | One installer extension, `.linst`, with the proposed MIME type `application/x-linst`. |
| Install | Double-click the file to open the same install dialog on each supported desktop. It shows the app icon, name, publisher, and signature status using standard metadata. |
| Find and launch | Open the app from `~/Applications`, which contains one entry per LINST-managed app. |
| Uninstall | Drag the app's entry from `~/Applications` to the Trash and confirm. LINST purges the app and all of its app data, settings, caches and snapshots, except data still used by another installed copy of the app. |

## How it would work

1. A Python packer wraps one or more existing app builds in a `.linst` file alongside a manifest, icon, and signature. A single file can carry builds for multiple backends and CPU architectures.
2. The desktop opens the install handler when the user double-clicks the file. The handler checks the signature, selects a compatible backend and build, and shows the install dialog. When the user confirms, the backend installs the app and resolves any missing dependencies. LINST never bundles shared dependencies for offline installation.
3. After a successful install, LINST adds a launchable entry to `~/Applications`. When that entry goes to the Trash, a watcher asks you to confirm, then calls the backend to remove the app and its app data. LINST manages only the apps it installs, and only a deletion through LINST, or the `linst-unmanage` command, ends that.

## Proof of concept

The Python proof of concept will start on Debian, then test the same workflow on Fedora and Ubuntu. Testing is planned on `arm64` virtual machines running on Apple silicon. The file format is intended to support `amd64` builds as well.

| Distro | Desktop | Planned backend |
| --- | --- | --- |
| Debian | Cinnamon | Flatpak |
| Fedora | KDE Plasma | Flatpak |
| Ubuntu | GNOME | Snap with its Snap Store assertion |

The Ubuntu test will pair the Snap payload with its Store-issued assertion so the backend can validate it. AppImage is a candidate backend within the proposed spec.

## Roadmap

1. Draft the v0 spec for the manifest, MIME type, app metadata, signatures, and architecture identifiers.
2. Build the Python packer and install handler, then demonstrate double-click installation on Debian.
3. Add `~/Applications` integration and verify that trashing the app entry and confirming removes the app and its app data.
4. Repeat the workflow on Fedora and Ubuntu and record the results across all three desktops.
5. Write a white paper covering the design, test results, and prior efforts such as LSB, Autopackage, Listaller, and Zero Install. Use it to prepare a proposal for freedesktop.org.

## Documentation

Project documentation lives in [`docs/`](docs/) and is published at [ryroeu.github.io/LINST](https://ryroeu.github.io/LINST/).

- [Docker Desktop tests](docs/getting-started.md#run-linux-tests-on-the-mac) run the unit suite and headless Linux checks across Debian, Fedora and Ubuntu as you edit.
- [Getting started in VMware Fusion](docs/getting-started.md) covers VM setup, the first desktop tests and the Mac development workflow.
- [SQLite installation registry](docs/registry.md) covers local state, ownership and interrupted operations.
- [Development plan](docs/development-plan.md): proof-of-concept milestones, open decisions, test matrix, desktop checklist and risks
- [Project brief](docs/project-brief.md): the idea and the decisions made so far

### Packaging tools for developers

The proposed tools share one packaging library. The CLI comes first, with the graphical client deferred until after the proof of concept.

- [Packaging CLI](docs/cli/index.md) covers the proposed `linst-pack` commands, a shared project file and an automated release workflow.
- [LINST Builder](docs/gui/index.md) shows how the graphical app would use that same project to preview, validate and export a release.

## License

LINST is released under the [MIT License](LICENSE).
