#!/usr/bin/env python3
# Assemble the immutable disclosure shown before replacement; no I/O.
"""Preview data: paths, snapshot identity, charges and safe next steps."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.recovery.preflight_account_preview import account_previews
from compute_ops.core.recovery.preflight_charges import Charge, possible_charges
from compute_ops.core.recovery.preflight_steps import next_steps

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.recovery.preflight_account_preview import AccountPreview
    from compute_ops.core.recovery.preflight_comparison import Comparison
    from compute_ops.core.recovery.preflight_step_types import Step
    from compute_ops.core.recovery.preflight_types import Exposure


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
        steps=next_steps(found),
    )
