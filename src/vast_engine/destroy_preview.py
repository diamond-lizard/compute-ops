"""What destroying something would actually destroy.

Shown before anything irreversible happens, because there is no undoing it and
no resuming whatever was running on it. It says what the thing is, how long it
has been costing money, how much that comes to, and whether a run was launched
on it that nothing here knows to have finished.

This informs the decision; it never makes it. Whatever is confirmed is
destroyed, including an instance with a run still in progress.
"""

from dataclasses import dataclass
from pathlib import Path

from vast_engine.costs import describe_cost
from vast_engine.record_store import list_records
from vast_engine.state_records import RunRecord

UNCLAIMED = "(no workflow claims this identifier)"


@dataclass(frozen=True)
class DestructionPreview:
    """One resource, described as it stands at the moment of asking."""

    what: str
    label: str
    detail: str
    runs_in_progress: tuple[str, ...] = ()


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
        f"  A run was launched here and is not known to have finished: {run}"
        for run in preview.runs_in_progress
    )
    return "\n".join(lines)


def instance_preview(
    instance_vast_id: int,
    label: str,
    price_per_hour: float,
    hours: float,
    state_dir: Path,
) -> DestructionPreview:
    """Return what destroying one instance would destroy, and what it has cost.

    How long it has run is worked out from vast.ai's own report of when it
    started, not from local bookkeeping, since that is what is being charged
    for; that arithmetic is the caller's, so this stays free of any clock.
    """
    return DestructionPreview(
        what=f"instance {instance_vast_id}",
        label=label,
        detail=describe_cost(price_per_hour, hours),
        runs_in_progress=unfinished_runs(state_dir, instance_vast_id),
    )


def volume_preview(
    volume_vast_id: int,
    label: str,
    machine_id: int,
) -> DestructionPreview:
    """Return what deleting one volume would delete."""
    return DestructionPreview(
        what=f"volume {volume_vast_id}",
        label=label,
        detail=(
            f"on machine {machine_id}; everything cached on it --- the Python "
            f"environment and the model weights --- goes with it"
        ),
    )


def unfinished_runs(state_dir: Path, instance_vast_id: int) -> tuple[str, ...]:
    """Return the runs launched on an instance that are not known to have ended.

    What is recorded is what was launched, so this warns about anything nothing
    has since reported finishing, rather than claiming to know it is still
    going.
    """
    runs = list_records(state_dir, RunRecord)
    return tuple(
        f"{run.run_id}, launched {run.launched_at}"
        for run in runs
        if run.instance_vast_id == instance_vast_id
    )
