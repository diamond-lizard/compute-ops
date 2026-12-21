#!/usr/bin/env python3
# Assemble the immutable disclosure shown before replacement; no I/O.
"""Preview data: paths, snapshot identity, charges and safe next steps."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.recovery.preflight_account_preview import account_previews
from compute_ops.core.recovery.preflight_charges import Charge, possible_charges

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.recovery.preflight_account_preview import AccountPreview
    from compute_ops.core.recovery.preflight_comparison import Comparison
    from compute_ops.core.recovery.preflight_types import Exposure


class StepKind(StrEnum):
    """Resolutions that never release uncertainty by restoring."""

    SETTLE_ATTEMPT = "settle_attempt"
    RESOLVE_VOLUME = "resolve_volume"
    PRESERVING_SNAPSHOT = "preserving_snapshot"


@dataclass(frozen=True, slots=True, kw_only=True)
class Step:
    """One recovery step; argument is the local attempt ID or qualified volume."""

    kind: StepKind
    argument: str | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Scope:
    """The resolved input, destination, sibling paths kept and snapshot identity."""

    source: Path
    destination: Path
    preserved: tuple[Path, ...]
    snapshot_id: str


@dataclass(frozen=True, slots=True, kw_only=True)
class Preview:
    """The scope and findings a decision binds to."""

    scope: Scope
    comparison: Comparison
    charges: tuple[Charge, ...]
    accounts: tuple[AccountPreview, ...]
    steps: tuple[Step, ...]


def _steps(found: Comparison) -> tuple[Step, ...]:
    """Name each exact attempt or volume, then the preserving-snapshot option."""
    steps = [
        Step(kind=StepKind.SETTLE_ATTEMPT, argument=c.old.attempt.attempt_id)
        for c in found.lost_creates
    ]
    steps += [
        Step(kind=StepKind.SETTLE_ATTEMPT, argument=u.attempt_id)
        for u in found.lost_unreadable
    ]
    steps += [
        Step(kind=StepKind.RESOLVE_VOLUME, argument=qualified(d.old.identity))
        for d in found.lost_deletes
    ]
    if found.blocked:
        steps.append(Step(kind=StepKind.PRESERVING_SNAPSHOT, argument=None))
    return tuple(steps)


def preview(
    found: Comparison,
    outgoing: Exposure,
    scope: Scope,
) -> Preview:
    """Bind a comparison to the displayed paths and snapshot, adding local rates."""
    charges = tuple(
        charge for c in found.lost_creates for charge in possible_charges(c.old)
    )
    return Preview(
        scope=scope,
        comparison=found,
        charges=charges,
        accounts=account_previews(found.transitions, outgoing),
        steps=_steps(found),
    )
