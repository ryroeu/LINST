"""SQLite storage for LINST. Callers verify identity, consent and external effects."""

import json
import os
import sqlite3
import stat
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

_APPLICATION_ID = int.from_bytes(b"LNST", "big")
_VERSION = 3
_ADD_PAUSE = """
ALTER TABLE installations ADD COLUMN await_restore INTEGER NOT NULL
    DEFAULT 0 CHECK (await_restore IN (0, 1))
"""
_INTENTS = """
CREATE TABLE install_intents (
    token TEXT PRIMARY KEY,
    backend TEXT NOT NULL,
    scope TEXT NOT NULL,
    target TEXT NOT NULL,
    launcher TEXT NOT NULL UNIQUE,
    metadata TEXT NOT NULL,
    UNIQUE (backend, scope, target)
) STRICT
"""
_SCHEMA = """
CREATE TABLE installations (
    install_id TEXT PRIMARY KEY,
    app_id TEXT NOT NULL CHECK (length(app_id) > 0),
    display_name TEXT NOT NULL CHECK (length(display_name) > 0),
    version TEXT NOT NULL,
    backend TEXT NOT NULL,
    scope TEXT NOT NULL,
    target TEXT NOT NULL CHECK (length(target) > 0),
    store_id TEXT,
    launcher TEXT NOT NULL UNIQUE CHECK (
        launcher NOT IN ('', '.', '..') AND instr(launcher, '/') = 0
        AND instr(launcher, char(0)) = 0
    ),
    icon_key TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    desktop_pending INTEGER NOT NULL DEFAULT 1 CHECK (desktop_pending IN (0, 1)),
    phase TEXT NOT NULL DEFAULT 'managed'
        CHECK (phase IN ('managed', 'requested', 'purging', 'cleanup', 'unmanaging')),
    snapshot_ids TEXT NOT NULL DEFAULT '[]',
    last_error TEXT,
    revision INTEGER NOT NULL DEFAULT 1,
    UNIQUE (backend, scope, target),
    CHECK ((backend = 'flatpak' AND scope = 'user' AND store_id IS NULL)
        OR (backend = 'snap' AND scope = 'system' AND store_id IS NOT NULL
            AND length(store_id) > 0)),
    CHECK (snapshot_ids = '[]' OR (backend = 'snap' AND phase IN ('purging', 'cleanup')))
) STRICT
"""


class Conflict(Exception):
    """The operation is stale or incompatible with the current installation."""


@dataclass(frozen=True)
class Installation:
    install_id: str
    app_id: str
    display_name: str
    version: str
    backend: str
    scope: str
    target: str
    store_id: str | None
    launcher: str
    icon_key: str
    mime_type: str
    desktop_pending: bool
    phase: str
    snapshot_ids: tuple[int, ...]
    last_error: str | None
    revision: int
    await_restore: bool


def _installation(row):
    if row is None:
        raise Conflict(
            "Missing, stale or incompatible installation. Recheck the target."
        )
    fields = dict(row)
    fields["desktop_pending"] = bool(fields["desktop_pending"])
    fields["await_restore"] = bool(fields["await_restore"])
    fields["snapshot_ids"] = tuple(json.loads(fields["snapshot_ids"]))
    return Installation(**fields)


def registry_path() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME", ""))
    if not base.is_absolute():
        base = Path.home() / ".local/share"
    return base / "linst" / "linst.db"


@contextmanager
def open_registry(path: Path | None = None, *, create=False, upgrade=False):
    """Only initial setup should opt into creation. Never replace an existing file."""
    path = registry_path() if path is None else path.absolute()
    if create:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory = path.parent.lstat()
    if (
        not stat.S_ISDIR(directory.st_mode)
        or directory.st_uid != os.getuid()
        or directory.st_mode & 0o077
    ):
        raise PermissionError(f"Expected a private user-owned directory: {path.parent}")

    new = False
    if create:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
            new = True
    info = path.lstat()
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
        or info.st_nlink != 1
    ):
        raise PermissionError(f"Expected a private user-owned database: {path}")

    # mode=rw prevents silent creation when a registry disappears.
    with closing(
        sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, autocommit=True)
    ) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema = OFF")
        if new:
            db.execute("BEGIN IMMEDIATE")
            db.execute(_SCHEMA)
            db.execute(_INTENTS)
            db.execute(_ADD_PAUSE)
            db.execute(f"PRAGMA application_id = {_APPLICATION_ID}")
            db.execute(f"PRAGMA user_version = {_VERSION}")
            db.execute("COMMIT")
        if upgrade and not new:
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if db.execute("PRAGMA application_id").fetchone()[
                0
            ] == _APPLICATION_ID and version in (1, 2):
                old = dict(
                    db.execute("SELECT name, sql FROM sqlite_master WHERE type='table'")
                )
                expected = {"installations": _SCHEMA.strip()}
                if version == 2:
                    expected["install_intents"] = _INTENTS.strip()
                if {k: v.strip() for k, v in old.items()} != expected:
                    raise sqlite3.DatabaseError("Unexpected LINST installation schema")
                if version == 1:
                    db.execute(_INTENTS)
                db.execute(_ADD_PAUSE)
                db.execute(f"PRAGMA user_version = {_VERSION}")
            db.execute("COMMIT")
        if (
            db.execute("PRAGMA application_id").fetchone()[0] != _APPLICATION_ID
            or db.execute("PRAGMA user_version").fetchone()[0] != _VERSION
        ):
            raise sqlite3.DatabaseError("Unrecognized LINST registry or schema version")
        yield Registry(db)


class Registry:
    """Each mutation is one atomic statement. Never hold a lock across desktop work."""

    def __init__(self, db):
        self._db = db

    def get(self, install_id: str) -> Installation:
        return _installation(
            self._db.execute(
                "SELECT * FROM installations WHERE install_id = ?", (install_id,)
            ).fetchone()
        )

    def installations(self) -> list[Installation]:
        return [
            _installation(r)
            for r in self._db.execute("SELECT * FROM installations ORDER BY launcher")
        ]

    def pending_installs(self):
        """Unfinished attempts require review. They confer no ownership."""
        return [
            dict(row)
            for row in self._db.execute(
                "SELECT token, backend, scope, target, launcher FROM install_intents ORDER BY target"
            )
        ]

    def reserve_install(self, **metadata):
        token = str(uuid4())
        row = {
            **metadata,
            "token": token,
            "metadata": json.dumps(metadata, sort_keys=True),
        }
        cursor = self._db.execute(
            """
            INSERT INTO install_intents(token,backend,scope,target,launcher,metadata)
            SELECT :token,:backend,:scope,:target,:launcher,:metadata
            WHERE NOT EXISTS (SELECT 1 FROM installations WHERE launcher=:launcher
              OR (backend=:backend AND scope=:scope AND target=:target))
            ON CONFLICT DO NOTHING
            """,
            row,
        )
        if cursor.rowcount != 1:
            raise Conflict(
                "An installation or pending attempt already claims this target or launcher"
            )
        return token

    def complete_install(self, token):
        """Only for the live caller after successful installation and identity checks."""
        self._db.execute("BEGIN IMMEDIATE")
        try:
            row = self._db.execute(
                "DELETE FROM install_intents WHERE token=? RETURNING metadata", (token,)
            ).fetchone()
            if row is None:
                raise Conflict("Unknown or completed install attempt")
            result = self.record_install(**json.loads(row[0]))
            self._db.execute("COMMIT")
            return result
        except BaseException:
            self._db.execute("ROLLBACK")
            raise

    def record_install(
        self,
        *,
        app_id,
        display_name,
        version,
        backend,
        scope,
        target,
        launcher,
        icon_key,
        mime_type,
        store_id=None,
    ) -> Installation:
        """Record a verified new LINST install before publishing its launcher."""
        return _installation(
            self._db.execute(
                """
            INSERT INTO installations
                (install_id, app_id, display_name, version, backend, scope, target,
                 store_id, launcher, icon_key, mime_type)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING *
        """,
                (
                    str(uuid4()),
                    app_id,
                    display_name,
                    version,
                    backend,
                    scope,
                    target,
                    store_id,
                    launcher,
                    icon_key,
                    mime_type,
                ),
            ).fetchone()
        )

    def _change(self, current, phases, **fields):
        # Column names only come from the methods below. All data is bound.
        if current.phase not in phases:
            raise Conflict(f"Operation unavailable during {current.phase}")
        assignments = ", ".join(f"{key} = ?" for key in fields)
        row = self._db.execute(
            f"""
            UPDATE installations SET {assignments}, revision = revision + 1
            WHERE install_id = ? AND revision = ? AND phase = ? RETURNING *
        """,
            (*fields.values(), current.install_id, current.revision, current.phase),
        ).fetchone()
        return _installation(row)

    def record_version(self, current, version):
        """Refresh display metadata after verifying the same backend identity."""
        return self._change(current, ("managed",), version=version)

    def rename(self, current, new_name):
        return self._change(current, ("managed",), launcher=new_name, desktop_pending=1)

    def desktop_verified(self, current):
        return self._change(current, ("managed",), desktop_pending=0, last_error=None)

    def request_removal(self, current):
        if current.await_restore:
            raise Conflict(
                "Restore the cancelled launcher before requesting removal again"
            )
        return self._change(current, ("managed",), phase="requested")

    def cancel_removal(self, current, *, await_restore=False):
        return self._change(
            current,
            ("requested",),
            phase="managed",
            last_error=None,
            await_restore=int(await_restore),
        )

    def restored_after_cancel(self, current):
        return self._change(current, ("managed",), await_restore=0, desktop_pending=1)

    def confirm_removal(self, current, *, snapshot_ids):
        """Record exactly the snapshot set IDs covered by the user's confirmation."""
        ids = tuple(snapshot_ids)
        if any(type(n) is not int or n <= 0 for n in ids) or len(set(ids)) != len(ids):
            raise ValueError("Expected distinct positive snapshot set IDs")
        return self._change(
            current,
            ("requested",),
            phase="purging",
            snapshot_ids=json.dumps(ids),
            last_error=None,
        )

    def backend_removed(self, current):
        return self._change(current, ("purging",), phase="cleanup", last_error=None)

    def record_failure(self, current, message):
        return self._change(current, (current.phase,), last_error=message)

    def confirm_unmanage(self, current):
        """Explicit linst-unmanage confirmation supersedes pending purge work."""
        return self._change(
            current,
            ("managed", "requested", "purging", "cleanup"),
            phase="unmanaging",
            snapshot_ids="[]",
            last_error=None,
        )

    def finish_cleanup(self, current):
        """Call only after verifying the external work required by the current phase."""
        cursor = self._db.execute(
            """
            DELETE FROM installations WHERE install_id = ? AND revision = ?
            AND phase = ? AND phase IN ('cleanup', 'unmanaging')
        """,
            (current.install_id, current.revision, current.phase),
        )
        if cursor.rowcount != 1:
            raise Conflict("No matching confirmed cleanup to finish")
