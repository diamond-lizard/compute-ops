#!/usr/bin/env python3
# Imported by rental admission and reports: word one set of contradicting records.
"""Every record is named once, none as the right one, followed by the way out."""

from typing import TYPE_CHECKING

from compute_ops.core.forget_advice import forced
from compute_ops.core.forget_report import contradiction
from compute_ops.core.state.contradictory_records import contradictory_records
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from compute_ops.core.state.contradictory_records import Contradiction


def told(found: Contradiction, command: str) -> str:
    """Say what the records of one set say and how to end the contradiction."""
    records = found.records
    text = contradiction(records)
    if records.target is not None and records.keys:
        loose = ", ".join(f"{records.provider}:{k.instance_id}" for k in records.keys)
        text += f". No instance record holds the host-key record of {loose}"
    for attempt in found.attempts:
        ref = f"{attempt.provider}:{attempt.native_id}"
        text += f". Its rental attempt {ref} (label {attempt.label}) is still saved"
    if not found.forcible:
        return (
            f"{text}. Destroy the instance in the Vast console if it is not needed. "
            "No command can clear these records, so this state cannot rent again. "
            "Keep the state directory as it is."
        )
    return (
        f"{text}. Then {forced(command, found.ref)} discards that instance's records, "
        "which proves nothing about the instance. If an instance is still listed "
        f"afterwards, keep it with '{command} adopt --instance ID' or destroy it."
    )


def refusals(found: Iterable[Contradiction], command: str) -> list[str]:
    """Say why each set stops a rental."""
    return [
        f"{told(item, command)} Nothing is rented while these records remain."
        for item in found
    ]


def pending_refusals(root: Path, command: str) -> list[str]:
    """Read the current state and say why contradicting records stop a rental."""
    with installation(root) as tree, snapshot(tree) as db:
        return refusals(contradictory_records(db), command)
