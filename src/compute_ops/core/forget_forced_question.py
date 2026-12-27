#!/usr/bin/env python3
# Imported by forced forgetting: put the question with every warning.
"""The operator is told what contradicts, what is listed and what the risk is."""

from typing import TYPE_CHECKING

from compute_ops.core.forget_outcome_text import ending
from compute_ops.core.forget_report import contradiction, removed

if TYPE_CHECKING:
    from compute_ops.core.forget_forced_look import Look
    from compute_ops.core.state.instance_found import Records

UNREADABLE = (
    "The instance listing could not be read completely, so it may exist and be billing."
)
UNSHOWN = (
    "The provider has never shown this instance. Not listed proves nothing: it may "
    "still exist and be billing, and forgetting it lets new rentals start."
)


def _leads(records: Records) -> list[str]:
    """Say which record an ID that is not its own leads to."""
    target = records.target
    if target is None or records.named == target.native_id:
        return []
    record = f"{target.provider}:{target.native_id}"
    return [f"{records.provider}:{records.named} leads to instance record {record}."]


def _attempt(look: Look) -> list[str]:
    """Say what becomes of the target's rental attempt, if it has one."""
    target = look.records.target
    if target is None or target.made_by is None:
        return []
    if not look.records.borrowed:
        return ["Its rental attempt, ID and label stay on record."]
    return [
        (
            f"Its rental attempt names {look.records.provider}:{target.made_id}, "
            "which another record claims too: it may be the other instance's. Its "
            "ID and label stay on record."
        )
    ]


def question(look: Look, listed: frozenset[str] | None) -> str:
    """Return what forcing discards and what may be left running and billing."""
    records = look.records
    name = f"{records.provider}:{records.named}"
    head = f"Saved records of instance {name} name the same ID."
    if records.contradictory:
        head = f"{contradiction(records)}."
        if records.others:
            head += " The other instance's records are kept."
    elif records.target is None:
        head = (
            f"No instance record is found for {name}; an interrupted host-key "
            "removal is left to finish."
        )
    lines = [head, *_leads(records), "Forcing removes:"]
    lines += [f"  - {item}" for item in removed(records)]
    if also := ending(records.provider, look.effects):
        lines += ["It also:", *(f"  - {item}" for item in also)]
    if listed is None:
        lines.append(f"Warning: {UNREADABLE}")
    elif listed:
        found = ", ".join(sorted(listed))
        lines.append(
            f"Warning: Vast lists {found}. What runs keeps billing; an instance "
            "listed with this tool's label and no record stops the next rental "
            "until it is destroyed or kept."
        )
    if records.target is not None and records.target.unshown:
        lines.append(f"Warning: {UNSHOWN}")
    lines += _attempt(look)
    lines.append(
        "Nothing is sent to Vast. An instance which still runs keeps billing and "
        "may go unnoticed."
    )
    if look.volume is not None:
        lines.append(f"Linked {look.volume}.")
    if look.warning:
        lines.append(look.warning)
    return "\n".join(lines)
