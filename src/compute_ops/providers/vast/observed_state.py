#!/usr/bin/env python3
# Imported by instance_observation to map the state one Vast record reports.
"""No state is refused: an instance stays listed whatever word it carries."""

from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_inventory import InstanceState

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_payloads import Record

_STATES = {
    "creating": InstanceState.PROVISIONING,
    "starting": InstanceState.STARTING,
    "loading": InstanceState.STARTING,
    "running": InstanceState.RUNNING,
    "rebooting": InstanceState.REBOOTING,
    "stopped": InstanceState.STOPPED,
    "exited": InstanceState.STOPPED,
    "frozen": InstanceState.FROZEN,
    "offline": InstanceState.OFFLINE,
    "error": InstanceState.FAILED,
    "failed": InstanceState.FAILED,
}


def observed_state(record: Record) -> tuple[InstanceState, str | None]:
    """Return the portable state and the exact text reported, if it is text.

    A null state means provisioning. A missing, non-text or unlisted state is
    unknown. Words match exactly, without folding case or stripping.
    """
    value = record.get("actual_status")
    if isinstance(value, str):
        return _STATES.get(value, InstanceState.UNKNOWN), value
    if value is None and "actual_status" in record:
        return InstanceState.PROVISIONING, None
    return InstanceState.UNKNOWN, None
