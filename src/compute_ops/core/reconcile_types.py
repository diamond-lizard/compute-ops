"""What a comparison between vast.ai's account and the local state found.

The categories are deliberately distinct, because each calls for something
different from the operator, and none of them may be resolved automatically.

A tool-labelled resource with no local record is unattributable. Its label
classifies the resource; it does not grant authority to adopt or destroy it.
A vanished record is the opposite: bookkeeping still describing something the
account no longer has. An unclear attempt is this project saying plainly that
it does not know what one of its own attempts did. Interrupted work stopped
without finishing; active work is only reported, never an issue.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from decimal import Decimal

    from compute_ops.core.reconcile_work_types import OperationView, OrphanedKey
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.providers.base.identity import ResourceId, ResourceKind

ISSUES_EXIT = 4


class ReconciliationPayload(TypedDict):
    """Everything one reconciliation found, as structured output carries it."""

    unattributable: list[dict[str, object]]
    vanished: list[dict[str, object]]
    unclear_attempts: list[str]
    orphaned_host_keys: list[str]
    interrupted: list[dict[str, object]]
    active: list[dict[str, object]]
    live: list[dict[str, object]]


@dataclass(frozen=True)
class ResourceView:
    """One instance or volume, as either side of the comparison describes it.

    ``ref`` is the provider-qualified identity, opaque to this module. ``rate``
    is the accepted hourly price on record; it is None for anything unrecorded
    and for a recorded resource without accepted terms.
    """

    kind: ResourceKind
    label: str
    ref: ResourceId
    machine_id: int | None = None
    rate: Decimal | None = None


@dataclass(frozen=True)
class Reconciliation:
    """Everywhere the account and the local state disagree, and what is running."""

    unattributable: tuple[ResourceView, ...] = ()
    vanished: tuple[ResourceView, ...] = ()
    unclear_attempts: tuple[Attempt, ...] = ()
    orphaned_host_keys: tuple[OrphanedKey, ...] = ()
    live: tuple[ResourceView, ...] = ()
    interrupted: tuple[OperationView, ...] = ()
    active: tuple[OperationView, ...] = ()


def is_settled(result: Reconciliation) -> bool:
    """Return whether the two sides agree about everything and nothing stalled."""
    return not (
        result.unattributable
        or result.vanished
        or result.unclear_attempts
        or result.orphaned_host_keys
        or result.interrupted
    )


def exit_status(result: Reconciliation) -> int:
    """Return the exit code of a complete reconciliation: 0, or 4 with issues.

    Active work alone is not an issue. A failed or incomplete provider listing
    never reaches here; it is reported as a failure with its own code.
    """
    return 0 if is_settled(result) else ISSUES_EXIT


def describe(view: ResourceView) -> str:
    """Return one line describing a resource, machine included.

    The machine is always named: it is what decides where a cached volume can be
    used again, and where it can never be. It is a live fact, so a record the
    account no longer lists has none.
    """
    machine = "machine not known"
    if view.machine_id is not None:
        machine = f"machine {view.machine_id}"
    return f"{view.kind.value} {view.ref.native_id} (label {view.label}, {machine})"
