#!/usr/bin/env python3
# Carry Vast-only instance facts in the provider's own lower-case block.
"""Only a valid machine number is published, and never as a neutral column."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_payloads import Record


def instance_extras(record: Record) -> dict[str, dict[str, object]]:
    """Return ``{"vast": {"machine_id": n}}`` for a positive integer, else nothing."""
    machine = record.get("machine_id")
    if isinstance(machine, int) and not isinstance(machine, bool) and machine > 0:
        return {"vast": {"machine_id": machine}}
    return {}
