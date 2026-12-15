---
title: linst-pack reference
---

# linst-pack command reference

**Prototype status.** The [Linux wrapper](../../scripts/linst-pack) implements `init-key`, `init`, Flatpak `add`, `validate`, `build`, `inspect`, `verify` and `preview`. Follow the [setup instructions](index.md#prepare-a-disposable-linux-development-account). The preview command verifies a release and reports the payload selected on the current system without installation. Snap input, separate signing, localized text and aggregated diagnostics are future work. The current CLI stops at the first error, prints indented JSON by default and emits compact JSON with `--json`. Argument parsing errors use standard argparse diagnostics. The table and examples below describe the intended full interface.

[Walkthrough](index.md) · [Project format](project.md) · [Graphical equivalents](../gui/workflow.md)

## Choose a command

| Task | Command | What it writes |
| --- | --- | --- |
| Create a draft | [`init`](#init) | New project file |
| Attach a build | [`add`](#add) | Updated project file |
| Check release inputs | [`validate`](#validate) | No changes |
| Create a signed release | [`build`](#build) | Local `.linst` file |
| Review metadata | [`inspect`](#inspect) | No changes |
| Check a finished release | [`verify`](#verify) | No changes |
| Sign a prepared release separately | [`sign`](#sign) | Proposed for a later workflow |

## Common behavior

- `--project PATH` selects the editable project for `init`, `add`, `validate` and `build`. The default is `./linst-project.json`.
- Paths inside the project are relative to its directory. Explicit command-line paths are relative to the working directory. When saving an input, convert it to a project-relative path.
- `--help` lists usage and examples for the selected command. `--json` requests one result object on standard output. Progress and human diagnostics go to standard error. Automation must be able to run without prompts.
- A failed write must leave existing files intact. Reject an existing export destination and suggest a new filename. Never install a package, change desktop settings or upload a release as a side effect of packaging.

## Project commands

### init

```bash
linst-pack init --id org.example.FieldNotes --name "Field Notes" \
  --version 1.2.0 --publisher "Example Studio" --icon assets/field-notes.png
```

Create the [project file](project.md) with the supplied app metadata and an empty build list. Refuse to overwrite an existing project. The app ID remains stable across releases. The version is the app release version.

### add

```bash
linst-pack add --flatpak builds/field-notes-arm64.flatpak --arch arm64
linst-pack add --snap builds/field-notes-arm64.snap \
  --assert builds/field-notes-arm64.assert --arch arm64
```

Only the first command is implemented. The proposed full interface will accept one backend per invocation. Require `--assert` with `--snap`. A missing assertion, an architecture mismatch or a duplicate backend and architecture pair leaves the saved project unchanged. To replace a build in the proposed first version, edit its entry in the project and run `validate`.

### validate

```bash
linst-pack validate --project linst-project.json --json
```

Check required fields, supported formats, paths, input availability, target uniqueness, payload metadata and Snap assertion pairing. Report all independent issues together, with the affected field and a suggested correction. A valid project may support just one architecture. Report uncovered targets separately from invalid inputs.

## Release commands

### build

```bash
linst-pack build --project linst-project.json --signer test \
  --output dist/FieldNotes-1.2.0.linst
```

Require an output path and a configured signing profile. Revalidate the actual inputs, stage the selected files, generate and sign the manifest, then verify the completed package before moving it into place. Create the output directory if needed. If signing fails, return an error and discard temporary output. Never fall back to an unsigned release.

The `test` profile is limited to the proof of concept. Its signing material is provisioned separately. Never supply private key contents or passphrases as command arguments.

### inspect

```bash
linst-pack inspect dist/FieldNotes-1.2.0.linst --json
```

Read the package summary, target list and declared signer information without launching, installing or extracting app builds into the working directory. Label unverified metadata as such. A readable summary does not establish trust.

### verify

```bash
linst-pack verify dist/FieldNotes-1.2.0.linst --trust test
```

Use a locally configured trust profile to check the manifest signature, archive membership and hashes. Refuse an unknown signer, a changed payload, a missing assertion or an unlisted member. Report the LINST result separately from any backend checks. A successful test signature must be identified as **LINST test signer**.

### sign

**Deferred proposal.** A future release process may need a separate signing step on a controlled machine. Reserve `linst-pack sign` for that case. Define the handoff format, review of staged inputs and trust policy before specifying flags. The standard `build` path already signs its output. Developers should never need to sign that output a second time.

## Diagnostics for automation

The proposed JSON result includes an operation, a success flag and an array of issues. For a build, include the output path only after successful export. The GUI can use the same issue codes to focus the relevant field. For example, a previously saved assertion may have moved.

```json
{
  "operation": "validate",
  "ok": false,
  "issues": [
    {
      "code": "missing_assertion",
      "field": "payloads[1].assertion",
      "message": "Select the matching Store assertion for the arm64 Snap."
    }
  ]
}
```

| Proposed exit status | Meaning | Next action |
| --- | --- | --- |
| `0` | Requested operation succeeded | Continue to the next step. For `inspect`, run `verify` before relying on the contents. |
| `1` | Unexpected internal error | Stop the job and preserve diagnostics with secrets removed. |
| `2` | Invalid arguments | Check usage and the command options. |
| `3` | Invalid project or missing required input | Correct the reported field, then validate again. |
| `4` | Signing, trust or package integrity failure | Stop distribution. Check the trusted key and the original inputs. |
| `5` | File access or output failure | Check permissions, available space and the output filename. |

Scripts should use the exit status to decide whether to continue and the issue code to explain failures. Keep human-facing text free to change or be translated.
