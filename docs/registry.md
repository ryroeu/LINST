---
title: SQLite installation registry
---

# LINST installation registry

**Decision · 14 December 2026.** LINST stores local installation records in one SQLite database per user. The default path is `~/.local/share/linst/linst.db`. An absolute `XDG_DATA_HOME` moves it to `$XDG_DATA_HOME/linst/linst.db`. The portable package still contains a signed JSON manifest. The registry stays on the machine.

The [Python registry](../src/linst/applications/registry.py) uses `sqlite3`. It needs no database server. The installer, launcher handler, watcher and `linst-unmanage` will share this module. The current prototype implements storage and state transitions. Desktop, confirmation and backend integration remain separate milestones.

## What a row means

A row records an installation that LINST performed. Each new install gets a fresh UUID. Renames and normal backend updates preserve it. The registry records LINST’s management decisions. Flatpak and snapd still report what is installed.

| Fields | Purpose |
| --- | --- |
| `install_id`, `app_id` | Identify this installation and the product it belongs to. The launcher carries the install ID. |
| `display_name`, `version` | Show the app name and last verified version. Updates can change the version without changing identity. |
| `backend`, `scope`, `target`, `store_id` | Store the full Flatpak ref for the user installation or the system Snap name and Store ID. A system Snap can affect every account even though the registry belongs to one user. |
| `launcher`, `icon_key`, `mime_type` | Record the filename directly under `~/Applications`, the local icon reference and the intended file type. |
| `desktop_pending`, `revision` | Track unfinished desktop updates. Every mutation advances the revision so an old result cannot overwrite a newer decision. |
| `await_restore` | After the user declines removal, suppress another request until the watcher sees the current launcher back at its recorded path. |
| `phase`, `snapshot_ids`, `last_error` | Track removal or unmanagement, the exact Snap snapshot set IDs covered by confirmation and any failure requiring review. |

The first schema used a single installations table. Schema 2 added an installation journal. Schema 3 adds the cancellation flag. Unique constraints prevent two records from claiming the same launcher filename or backend target in the same scope. A conflict requires review. It never replaces another record.

## Rename and recovery

Suppose a user renames `Circle.linstapp` to `Orbit.linstapp`.

1. The watcher must verify that the original managed launcher moved and that its install ID is unambiguous. A filename match alone is insufficient.
2. One SQL update records `Orbit.linstapp`, sets `desktop_pending` and advances the revision. The install ID and backend target stay the same.
3. After the write commits, the desktop adapter can rebuild LINST’s desired registrations from the current records. Regenerating the full set lets it remove obsolete rules even if the old filename is no longer available. Preserve unrelated registrations and user choices.
4. After verification, clear the pending flag for that revision. If another rename intervened, reload the current record and reconcile again. A failed operation stays visible on restart.

SQLite covers database writes. Filesystem changes, backend commands, MIME updates and what Dolphin displays happen separately. The [Dolphin trial](test-results/fedora.md#m0-exact-filenames-in-dolphin) demonstrated why icon rendering needs its own check. The registry does not force Dolphin to repaint.

## Ownership and cleanup

Only confirmed deletion through LINST and explicit `linst-unmanage` can end ownership.

| Phase | Meaning and allowed next steps |
| --- | --- |
| `managed` | The installation belongs to LINST. A verified Trash match can open a removal request. |
| `requested` | Await explicit confirmation. Restoration or cancellation returns to `managed`. Dismissing a notification, emptying Trash or restarting leaves the request pending. |
| `purging` | The user confirmed the removal scope. Recheck backend identity, scope, shared data and snapshot targets before acting. Record verified backend removal before continuing to cleanup. |
| `cleanup` | Retain the record while eligible app data, confirmed snapshots or LINST metadata still require cleanup. Delete the record only after verifying completion. |
| `unmanaging` | The user explicitly chose to end management. Supersede any pending purge work. Remove only LINST metadata and the launcher, then finish the record. Preserve the app and all remaining user data and snapshots. |

**Cancel and close differ.** Closing the window keeps the request open. Explicit Cancel preserves the installation, leaves the launcher in Trash and pauses further requests even across a restart. Restore the launcher to its original location to resume normal detection. If Trash was emptied, a missing launcher requires review. This prototype does not recreate a launcher automatically.

A failure records an error and retains the phase. On restart, recheck external state before offering a retry. A missing backend installation or an identity mismatch never authorizes deleting a record, adopting an app or purging a replacement. A newly discovered snapshot requires fresh confirmation. The [purge rules](project-brief.md#decisions) still apply.

## Integration boundaries

- Only initial setup opts into creating a database. Open the existing registry for normal work. Stop and report missing, corrupt, unrecognized or newer databases. Never silently reset one or infer ownership from a backend inventory.
- Use the user’s account. The prototype creates a private directory (`0700`) and database (`0600`). Schema version 3 uses SQLite application ID `LNST` and `user_version`. A v1 or v2 database requires explicit `open_registry(path, upgrade=True)`. The migration checks the prior table definitions, creates the journal if upgrading from v1 and adds the flag in one transaction. Normal opens never migrate a database.
- The storage methods record decisions. The caller must collect confirmation, validate evidence and verify external effects. A user-writable record cannot authorize a privileged operation. The helper must check its own targets.
- Use short writes. Recheck the revision before external work and serialize operations on the same target. Revision checks protect database changes but cannot interrupt a backend operation already in progress.
- Before calling the backend, reserve the target and launcher in `install_intents`. After a successful call and identity check, move the intent into `installations` in one SQLite transaction. If a call fails, verification fails or the caller exits, `pending_installs()` lists attempts for review. An intent grants no ownership. Automated recovery and explicit resolution of abandoned attempts remain open.

## Inspect a disposable installation

Use these commands from a Linux checkout as the regular test user with an existing registry. Setup and migration are separate operations. The tools refuse to create a missing database.

| Command | Behavior |
| --- | --- |
| `scripts/linst-status` | Read registry state for the current user. List pending desktop work, requests, errors and unfinished installs. |
| `scripts/linst-status --json` | Return the same local management information in JSON. No backend query or journal tokens. |
| `scripts/linst-watch --once` | Check the managed launcher folder and home Trash once. This can change the registry. |
| `scripts/linst-watch` | Reconcile on startup and follow changes in the foreground. Stop with Control+C. |

The watcher reports a JSON line on a status change. `review` means the evidence is insufficient or conflicting. `requested` records a matching Trash move. `pending` keeps an earlier request. `awaiting-restore` prevents another prompt after a decline. A single scan lacks a previously held file descriptor for a rename that took place while the watcher was stopped. Such a move requires review.

Neither command runs an app or a package manager, deletes files, or grants approval. This version has no automatic notification delivery or service installation. The status command describes local records only. Review an interrupted attempt before retrying. No supported command yet clears an abandoned attempt.

## Verification

The same 14 registry tests passed on all three arm64 guests on 14–15 December 2026.

| Guest | Python | SQLite | Passed |
| --- | --- | --- | --- |
| [Debian 13 Cinnamon](test-results/debian.md#m0-sqlite-registry) | 3.13.5 | 3.46.1 | 14/14 |
| [Fedora 45 Workstation with KDE](test-results/fedora.md#m0-sqlite-registry) | 3.15.2 | 3.54.1 | 14/14 |
| [Ubuntu 26.10 GNOME](test-results/ubuntu.md#m0-sqlite-registry) | 3.14.8 | 3.53.4 | 14/14 |

Run the [registry tests](../tests/unit/test_registry.py) in a checkout with `PYTHONPATH=src python3 -m unittest discover -s tests/unit`. The [VM check](getting-started.md#check-the-sqlite-registry) runs the same tests without installing development tools. They use synthetic identities and temporary databases. Live installations, the watcher, desktop caches and power-loss recovery require separate tests.

[Python sqlite3](https://docs.python.org/3/library/sqlite3.html) · [SQLite transactions](https://www.sqlite.org/lang_transaction.html)
