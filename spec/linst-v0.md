---
title: LINST v0 working draft
---

# LINST v0 working draft

**15 December 2026 · Experimental, untagged.** This draft fixes the choices used by the headless prototype so independent readers can reproduce the tests. The desktop and removal gates in the [development plan](../docs/development-plan.md) are open. Treat every example key as a test key.

## File recognition

The download extension is `.linst`. The prototype MIME type is `application/x-linst`. The first eight bytes are `4c 49 4e 53 54 30 0d 0a` (ASCII LINST0 followed by CR LF). The [shared MIME rules](linst-mime.xml) match both that prefix at offset zero and the extension. Always check the header before processing a file, even when the desktop has supplied a matching type.

The installed app entry is a different file. Its extension is `.linstapp`, its common type is `application/x-linst-app`, and its contents identify an installation in the local registry. Removing the downloaded package has no effect on that installation.

## Wire format

After the eight bytes comes an uncompressed, restricted USTAR stream. The entire package is at most 4 GiB. It contains at most nine nonempty regular files, in this order.

| Member | Maximum | Purpose |
| --- | ---: | --- |
| `manifest.json` | 65,536 bytes | Signed UTF-8 bytes |
| `manifest.json.sig` | Exactly 64 bytes | Raw detached Ed25519 signature |
| Content in ascending ASCII path order | Seven files | Exactly the entries in `sha256` |

Each file starts with one 512-byte header. The draft uses the exact header emitted by Python `TarInfo(name)` with the file size, mode 0644 and `tobuf(USTAR_FORMAT)`. The type is ASCII 0. UID, GID and modification time are zero. Owner, group, link and prefix names are empty. Content is followed by zero bytes up to the next 512-byte boundary. Exactly two zero blocks and end of file finish the archive. Generic tar tools can add extra padding or extended headers. Those archives are outside this profile.

The reader compares each header with a reconstructed header for the next expected member. Reject missing, repeated, unordered, unlisted, renamed, compressed, special, linked or extended entries, malformed padding, trailing bytes and lengths outside the limits. Never pass an archive path to an unrestricted extractor. The reference reader streams content into a digest or a fresh private staging directory. A backend can see the staged files only after all checks succeed. Discard temporary copies on exit.

## Release metadata

The [JSON Schema](manifest.schema.json) defines the required fields. The [reference validator](../src/linst/manifest.py) also checks relationships between fields. Reject duplicate JSON keys at every depth, invalid UTF-8, BOM, floats, nonfinite numbers, unknown fields and unsupported versions. Require `formatVersion` equal to integer zero. Name, version and publisher are display strings, limited to 160 characters with no control or format characters or surrounding whitespace. App IDs use the draft reverse-DNS subset in the schema and are limited to 255 bytes.

An [editable project](../docs/cli/project.md) contributes the app ID, name, version and publisher. The packer translates local filenames to the following fixed paths. The project version, absolute input paths, output location, signing key, editable project, desktop commands and installation ID stay out of the signed release.

| Content | Path | Constraints |
| --- | --- | --- |
| App icon | `icon.png` | Up to 4 MiB. The packer checks the PNG header and dimensions up to 4096 × 4096. Check actual decoding before display. |
| Flatpak | `payloads/<arch>/app.flatpak` | Up to 2 GiB. `ref` must be `app/<id>/<flatpak-arch>/<branch>`. Match against the bundle before use. |
| Snap | `payloads/<arch>/app.snap` | Up to 2 GiB. Require `name`, `storeId` and `assertion`. The name and Store ID must agree across architectures. |
| Store assertion | `payloads/<arch>/app.assert` | Up to 16 MiB. Required for each Snap. Check the pairing with its Snap and rely on snapd for Store authentication. |

Require one to four payloads with distinct (backend, architecture) pairs. The icon and each payload and assertion have exactly one lowercase hexadecimal SHA-256 entry keyed by member path. The manifest and signature are outside that map. The schema reserves no slots for extra repositories, runtime builds, base snaps, hooks or dependency archives. Shared dependencies come from backend-maintained sources. If unavailable, explain the failure and allow retry. AppImage is reserved for later work.

## Trust and selection

Verify the signature over the exact stored manifest bytes against an independently provisioned public key before trusting metadata. Hash every listed member, including unselected architectures. Display the test profile as **LINST test signer**. The publisher field is an assertion by the signer. Report backend authentication separately. Neither a matching hash nor a successful LINST test signature certifies Flathub or Snap Store provenance. A read-only inspection can show explicitly unverified claims.

| Machine | LINST / Debian / Snap | Flatpak |
| --- | --- | --- |
| aarch64 | arm64 | aarch64 |
| x86_64 | amd64 | x86_64 |

Use the host machine and the exact `ID` from the operating system release data. On Ubuntu prefer the matching Snap, falling back to the matching Flatpak if no Snap exists. All other systems select the matching Flatpak. Ignore `ID_LIKE`. An unsupported machine, missing match, failed verification or unavailable selected adapter stops the operation. Switching backend after an authentication failure is forbidden. Only arm64 has been exercised in Linux containers.

## Installation contract

Show the verified identity, name, claimed publisher, version, icon, signing result, backend status, scope and required setup before requesting consent. Validate the selected payload against its native metadata. A pre-existing installation cannot be adopted. After verifying a new installation, record a fresh UUID and full backend identity in the [registry](../docs/registry.md). Keep a failed or uncertain operation visible for review. Register and verify launcher associations before publishing a non-executable entry under `~/Applications`. Resolve a launch only from the managed directory with a unique matching marker, current record and confirmed backend identity.

## Removal contract

Match a home Trash file by its current installation ID and the decoded original path in its paired metadata. Ignore stale IDs. A verified rename preserves ownership. A missing, conflicting or unprovable move requires review. Dismissal, logout and empty Trash preserve pending requests. Restoration before confirmation cancels a request. Never uninstall from a filesystem event alone.

Only confirmed LINST deletion or explicit `linst-unmanage` ends management. Recheck backend identity, scope, shared data and the exact snapshot set before acting. Purge eligible app data, settings and caches. Keep shared Flatpak data while any other copy uses it. Warn that Snap removal affects every account and remove only the named snap from each confirmed set. New snapshot scope needs renewed consent. Preserve unrelated files, backups and documents. Keep ownership and retry state until cleanup is verified. Unmanagement leaves the app, its data and snapshots intact. See [policy and decisions](../docs/project-brief.md).

## Implementation and evidence

Run `PYTHONPATH=src python3 scripts/export-spec.py --check` to compare both generated files with source. The [container trials](../docs/test-results/docker.md) cover real local Flatpak bundle creation, packaging, verification, selection and GIO identification. Snap format tests use fixtures. A complete installation, visible desktop behavior, cross-user cleanup and production signer trust are separate gates.

References include the [Trash specification](https://specifications.freedesktop.org/trash/latest/), [shared MIME database](https://specifications.freedesktop.org/shared-mime-info/latest/), [Ed25519 API](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/) and [Flatpak API](https://docs.flatpak.org/en/latest/libflatpak-api-reference.html).
