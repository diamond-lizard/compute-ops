"""Describe irreversible resource loss before asking for confirmation.

Callers may report work that could be interrupted. The warning informs
consent; it does not override the operator's decision.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from vast_engine.costs import Price, describe_cost

if TYPE_CHECKING:
    from vast_engine.state.transactions import Stamp

RunningWork = Callable[[int], tuple[str, ...]]

UNCLAIMED = "(no workflow claims this identifier)"


@dataclass(frozen=True)
class DestructionPreview:
    """One resource, described as it stands at the moment of asking.

    ``recovery`` is the pending restoration recovery the preview was read
    against, or None. A preview built without a local state read carries None,
    which no destruction under a pending recovery accepts.
    """

    what: str
    label: str
    detail: str
    work_in_progress: tuple[str, ...] = ()
    recovery: Stamp | None = None


def describe_preview(preview: DestructionPreview) -> str:
    """Return the whole summary shown before destroying something."""
    heading = f"About to destroy {preview.what}."
    if preview.label != UNCLAIMED:
        heading = f"About to destroy {preview.what} (label {preview.label})."
    lines = [
        heading,
        f"  {preview.detail}",
        "  This cannot be undone, and nothing on it can be recovered afterwards.",
    ]
    lines.extend(
        f"  Work that may be interrupted: {item}" for item in preview.work_in_progress
    )
    return "\n".join(lines)


def instance_preview(
    instance_vast_id: int,
    label: str,
    price_per_hour: Price,
    hours: float,
    *,
    running_work: RunningWork | None = None,
) -> DestructionPreview:
    """Return what destroying one instance would destroy, and what it has cost.

    The caller supplies elapsed hours based on the provider's start time.
    If supplied, running_work returns descriptions of potentially unfinished
    workloads for the given instance ID.
    """
    return DestructionPreview(
        what=f"instance {instance_vast_id}",
        label=label,
        detail=describe_cost(price_per_hour, hours),
        work_in_progress=() if running_work is None else running_work(instance_vast_id),
    )


def volume_preview(
    volume_vast_id: int,
    label: str,
    machine_id: int | None,
) -> DestructionPreview:
    """Warn about data loss without assuming what the volume contains."""
    location = (
        "no local record identifies its machine"
        if machine_id is None
        else f"on machine {machine_id}"
    )
    return DestructionPreview(
        what=f"volume {volume_vast_id}",
        label=label,
        detail=f"{location}; deleting this volume permanently erases all its data",
    )
