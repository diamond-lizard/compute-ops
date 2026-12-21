#!/usr/bin/env python3
# Build reconciliation payloads for rendering tests, empty unless told otherwise.
"""One value names what a report found; the payload is derived from it."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.reconcile_types import ReconciliationPayload

VANISHED_LABEL = "compute_ops_aa661f3dc8f845d2a410a1eff80f1424"
LIVE_LABEL = "compute_ops_a9"
VANISHED: dict[str, object] = {
    "kind": "volume",
    "label": VANISHED_LABEL,
    "machine_id": 54907,
    "vast_id": "48511849",
}
LIVE: dict[str, object] = {
    "kind": "instance",
    "label": LIVE_LABEL,
    "machine_id": 6,
    "vast_id": "9",
    "price_per_hour": 0.3,
    "cost_estimate": "2.0h at $0.300/hour, about $0.60 so far",
}
WORK: dict[str, object] = {
    "operation": "op-7",
    "stage": "instance_create",
    "provider": "vast",
    "attempts": ["a-1"],
    "targets": ["vast:9"],
}


@dataclass(frozen=True)
class Found:
    """What a reconciliation found; every category starts empty."""

    unattributable: list[dict[str, object]] = field(default_factory=list)
    vanished: list[dict[str, object]] = field(default_factory=list)
    unclear_attempts: list[str] = field(default_factory=list)
    orphaned_host_keys: list[str] = field(default_factory=list)
    interrupted: list[dict[str, object]] = field(default_factory=list)
    active: list[dict[str, object]] = field(default_factory=list)
    live: list[dict[str, object]] = field(default_factory=list)


def payload(found: Found | None = None) -> ReconciliationPayload:
    """Return the payload for what was found, or an all-clear one."""
    seen = Found() if found is None else found
    return {
        "unattributable": seen.unattributable,
        "vanished": seen.vanished,
        "unclear_attempts": seen.unclear_attempts,
        "orphaned_host_keys": seen.orphaned_host_keys,
        "interrupted": seen.interrupted,
        "active": seen.active,
        "live": seen.live,
    }
