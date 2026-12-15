"""Plan and confirm a removal from fresh backend evidence. No command execution."""

from dataclasses import dataclass

from .registry import Conflict, Installation


@dataclass(frozen=True)
class Inventory:
    """One exact target and every sharing copy / snapshot observed by an adapter."""

    backend: str
    scope: str
    target: str
    store_id: str | None
    other_copies: tuple[str, ...] = ()
    snapshot_ids: tuple[int, ...] = ()
    present: bool = True
    complete: bool = True


@dataclass(frozen=True)
class Removal:
    record: Installation
    evidence: Inventory
    delete_data: bool
    all_accounts: bool

    def summary(self):
        lines = [f"Remove {self.record.display_name} ({self.record.target})?"]
        if self.all_accounts:
            lines.append("Removal affects every account on this computer.")
        if self.delete_data:
            lines.append("Delete eligible app data, settings and caches.")
        else:
            lines.append(
                "Keep shared data and permissions used by other installations."
            )
        if self.evidence.snapshot_ids:
            lines.append(
                "Delete this app's snapshots from sets "
                + ", ".join(map(str, self.evidence.snapshot_ids))
                + "."
            )
        lines.append(
            "Keep documents and other files saved outside the app's data folders."
        )
        return "\n".join(lines)


def _identity(record, evidence):
    fields = ("backend", "scope", "target", "store_id")
    if not evidence.complete or any(
        getattr(record, k) != getattr(evidence, k) for k in fields
    ):
        raise Conflict("Incomplete or mismatched backend inventory")
    if record.backend == "flatpak" and evidence.snapshot_ids:
        raise Conflict("Unexpected Flatpak snapshots")
    if record.backend == "snap" and evidence.other_copies:
        raise Conflict("Unexpected competing Snap identity")
    ids = evidence.snapshot_ids
    if len(set(ids)) != len(ids) or any(type(n) is not int or n < 1 for n in ids):
        raise Conflict("Invalid snapshot inventory")


def plan(record, evidence):
    _identity(record, evidence)
    if record.phase != "requested" or not evidence.present:
        raise Conflict("Removal requires a pending request and a matching installation")
    return Removal(
        record, evidence, not evidence.other_copies, record.backend == "snap"
    )


def confirm(db, shown, latest, *, approved):
    """Caller must reconcile the launcher and inventory again immediately before this."""
    if type(approved) is not bool:
        raise ValueError("Explicit yes or no required")
    current = db.get(shown.record.install_id)
    if current != shown.record:
        raise Conflict("Record changed. Reopen the request.")
    if not approved:
        return db.cancel_removal(current, await_restore=True)
    if shown != plan(current, latest):
        raise Conflict("Removal scope changed. Ask again.")
    return db.confirm_removal(current, snapshot_ids=latest.snapshot_ids)


def check_purge(current, shown, latest):
    """Check immediately before backend work. Never infer consent from disk state."""
    _identity(current, latest)
    if (
        current.phase != "purging"
        or current.install_id != shown.record.install_id
        or current.revision != shown.record.revision + 1
        or shown != plan(shown.record, latest)
        or current.snapshot_ids != latest.snapshot_ids
    ):
        raise Conflict("Removal needs a new review")


def cleanup_targets(current, latest):
    """Return only the remaining, previously confirmed Snap set/name pairs."""
    _identity(current, latest)
    if current.phase != "cleanup" or latest.present:
        raise Conflict("Cleanup blocked by a live target or an unverified removal")
    if not set(latest.snapshot_ids).issubset(current.snapshot_ids):
        raise Conflict("New snapshot found. Renew confirmation before cleanup.")
    return tuple((set_id, current.target) for set_id in latest.snapshot_ids)


def review(observer, key, *, inventory, ask):
    """Offer one pending request. Never call a backend mutation or infer approval."""
    db = observer.db
    if observer.reconcile(key) != "pending":
        raise Conflict("Removal request no longer pending")
    row = db.get(key)
    shown = plan(row, inventory(row))
    if db.get(key) != row or observer.reconcile(key) != "pending":
        raise Conflict("Launcher changed before confirmation")
    answer = ask(shown)
    state = observer.reconcile(key)
    if state == "restored":
        return None
    if state != "pending" or db.get(key) != row:
        raise Conflict("Launcher changed during confirmation")
    if answer is None:
        return None
    if answer is False:
        confirm(db, shown, shown.evidence, approved=False)
        return None
    if answer is not True:
        raise ValueError("Invalid confirmation response")
    latest = inventory(row)
    if observer.reconcile(key) != "pending":
        raise Conflict("Launcher changed during the backend check")
    confirm(db, shown, latest, approved=True)
    return shown
