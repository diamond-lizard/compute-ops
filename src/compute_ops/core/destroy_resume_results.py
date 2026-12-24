#!/usr/bin/env python3
# Say what resuming one interrupted deletion did, in terms an operator can act on.
"""Each result names the exact qualified ID, what is known and what may still bill."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.installation import installation

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.deletion_port import DeletionPort, Target
    from compute_ops.providers.base.verified_account import VerifiedAccount

BILLING = "it may still exist and be billing"


class Status(StrEnum):
    """How resuming one deletion ended; only the first two settle it."""

    DELETED = "deleted"
    GONE = "gone"
    EXHAUSTED = "exhausted"
    ACKNOWLEDGED = "acknowledged"  # deleted, says the provider; still listed
    REFUSED = "refused"
    UNKNOWN = "unknown"
    UNRESOLVED = "unresolved"
    ACCOUNT = "account"
    BLOCKED = "blocked"
    UNSEEN = "unseen"


@dataclass(frozen=True, slots=True)
class Resolved:
    """A provider port and the account proof verified for it, independently.

    ``refusals`` are the provider's expected failure types; others propagate.
    """

    port: DeletionPort
    proof: VerifiedAccount
    refusals: tuple[type[Exception], ...] = ()


type Resolver = Callable[[str], Resolved | None]


@dataclass(frozen=True, slots=True)
class Result:
    """One target and what is now known about it."""

    target: Target
    status: Status
    detail: str

    @property
    def settled(self) -> bool:
        """Return whether the deletion is finished, whether sent or found gone."""
        return self.status in (Status.DELETED, Status.GONE)


def what(target: Target) -> str:
    """Name a target by kind and provider-qualified ID."""
    return f"{target.kind.value} {target.qualified}"


def destroy_command(target: Target, command: str) -> str:
    """Return the explicit command that starts a new destruction of the target."""
    return f"{command} destroy-{target.kind.value} {target.qualified}"


def forget_command(target: Target, command: str) -> str:
    """Return the exact command that discards the stale local record."""
    return f"{command} forget --{target.kind.value} {target.qualified}"


def stalled(
    target: Target, remaining: int, error: Exception | None, *, refused: bool
) -> Result:
    """Describe a pending deletion: refused only on a recorded receipt, else unknown."""
    status = Status.REFUSED if refused else Status.UNKNOWN
    note = f"{remaining} tries remain; {BILLING}"
    return Result(target, status, f"{error or 'unfinished'}; {note}")


def refused_since(root: Path, delete_id: str, spent: int) -> bool:
    """Return whether the newest try after the first ``spent`` has a refusal."""
    with installation(root) as tree, snapshot(tree) as db:
        row = db.execute(
            "SELECT reason_code FROM delete_try WHERE delete_id = ? AND ordinal > ? "
            "ORDER BY ordinal DESC LIMIT 1",
            (delete_id, spent),
        ).fetchone()
    return row is not None and row[0] in (Reply.REFUSED.value, Reply.IN_USE.value)
