#!/usr/bin/env python3
# Report each original resource a failed rental still holds, or was only linked to.
"""Plain evidence by identity or exact label; never a deletion target or consent."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.destroy_resume_results import BILLING
from compute_ops.core.instance_names import qualified
from compute_ops.core.rental_cleanup_describe import volume_note
from compute_ops.core.volume_order_text import ordered
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Mapping

    from compute_ops.core.destroy_resume_results import Result
    from compute_ops.core.state.cleanup_origins import Origin
    from compute_ops.core.state.cleanup_state import Cleanup
    from compute_ops.providers.base.identity import ResourceId


class Holding(StrEnum):
    """Why one resource is reported: unidentified, still there, or only linked."""

    UNRESOLVED = "unresolved"
    SURVIVING = "surviving"
    RETAINED = "retained"


@dataclass(frozen=True, slots=True)
class ResourceReport:
    """One resource of a failed rental, never a target for deletion by itself.

    ``identity`` is set once the provider ID is known; otherwise ``label`` is the
    exact label the unresolved creation carried. ``stage`` is the unfinished
    cleanup stage, and is None for a retained, pre-existing volume.
    """

    kind: ResourceKind
    holding: Holding
    label: str | None
    identity: ResourceId | None
    stage: str | None
    detail: str


def _report(
    kind: ResourceKind,
    origin: Origin,
    result: Result | None,
    work: Cleanup,
    command: str,
) -> ResourceReport | None:
    """Describe one original creation, or None once it is proven gone."""
    identity = origin.identity
    if identity is None:
        text = f"{kind.value} with label {origin.label} was not identified"
        if origin.candidate is not None:
            text = f"{text} (unproven candidate {qualified(origin.candidate)})"
        text = f"{text}; {BILLING}"
        return ResourceReport(
            kind, Holding.UNRESOLVED, origin.label, None, "lookup", text
        )
    if origin.gone or (result is not None and result.settled):
        return None
    name = f"{kind.value} {qualified(identity)}"
    text = result.detail if result else f"{name} is not confirmed gone; {BILLING}"
    text = volume_note(work, kind, identity, result, command) or text
    stage = f"cleanup_{kind.value}"
    return ResourceReport(kind, Holding.SURVIVING, origin.label, identity, stage, text)


def resources(
    work: Cleanup, command: str, results: Mapping[ResourceKind, Result] | None = None
) -> tuple[ResourceReport, ...]:
    """Report what the failed rental still holds, from its original evidence alone.

    An unidentified creation is named by label, a fresh volume that survives by
    its ID even while its instance is unknown, and a volume the rental only
    attached is retained. ``command`` names the program in advice to delete.
    """
    known = results or {}
    both = ((ResourceKind.INSTANCE, work.instance), (ResourceKind.VOLUME, work.volume))
    reports = [
        item
        for kind, origin in both
        if origin is not None
        if (item := _report(kind, origin, known.get(kind), work, command)) is not None
    ]
    if work.existing is not None:
        name = f"volume {qualified(work.existing)}"
        text = f"{name} existed before this rental and is retained; it is not deleted"
        retained = ResourceReport(
            ResourceKind.VOLUME, Holding.RETAINED, None, work.existing, None, text
        )
        reports.append(retained)
    return ordered(tuple(reports), command)
