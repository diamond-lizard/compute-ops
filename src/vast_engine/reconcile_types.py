"""What a comparison between vast.ai's account and the local records found.

The categories are deliberately distinct, because each calls for something
different from the operator, and none of them may be resolved automatically.

A labelled resource no workflow accounts for is speakjump-ops's own --- its
label says so --- but unattributable: neither workflow may adopt it, and neither
may destroy it. A vanished record is the opposite: bookkeeping still describing
something the account no longer has. An unclear attempt is this project saying
plainly that it does not know what one of its own attempts did.
"""

from dataclasses import dataclass, field
from typing import TypedDict

from vast_engine.state_records import AttemptRecord, HostKeyRecord


class ReconciliationPayload(TypedDict):
    """Everything one reconciliation found, as structured output carries it."""

    unattributable: list[dict[str, object]]
    vanished: list[dict[str, object]]
    unclear_attempts: list[str]
    orphaned_host_keys: list[str]
    live: list[dict[str, object]]


@dataclass(frozen=True)
class ResourceView:
    """One instance or volume, as either side of the comparison describes it."""

    kind: str
    label: str
    vast_id: int | None = None
    machine_id: int | None = None


@dataclass(frozen=True)
class Reconciliation:
    """Everywhere the account and the local records disagree."""

    unattributable: tuple[ResourceView, ...] = ()
    vanished: tuple[ResourceView, ...] = ()
    unclear_attempts: tuple[AttemptRecord, ...] = ()
    orphaned_host_keys: tuple[HostKeyRecord, ...] = ()
    live: tuple[ResourceView, ...] = field(default=())


def is_settled(result: Reconciliation) -> bool:
    """Return whether the two sides agree about everything."""
    return not (
        result.unattributable
        or result.vanished
        or result.unclear_attempts
        or result.orphaned_host_keys
    )


def describe(view: ResourceView) -> str:
    """Return one line describing a resource, machine included.

    The machine is always named: it is what decides where a cached volume can be
    used again, and where it can never be.
    """
    identity = view.vast_id if view.vast_id is not None else "identifier not known"
    machine = view.machine_id if view.machine_id is not None else "machine not known"
    return f"{view.kind} {identity} (label {view.label}, machine {machine})"
