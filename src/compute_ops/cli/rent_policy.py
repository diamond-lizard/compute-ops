#!/usr/bin/env python3
# Imported by compute_ops.cli.rent_run once every setting has been validated.
"""Turn validated settings into the library's selection, request and tools."""

from typing import TYPE_CHECKING

from compute_ops.api_inputs import (
    Attachment,
    KeygenReader,
    MountLevel,
    Rental,
    RentalSelection,
    RentalTools,
    RentRequest,
)
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.vast.ssh_access import public_key_path

if TYPE_CHECKING:
    from compute_ops.cli.rent_host import RentHost
    from compute_ops.config.rent_inputs import RentInputs
    from compute_ops.config.rent_selection import RentRequest as Selectors


def _policy(found: RentInputs, create_limit: int) -> Rental:
    wanted = found.attachment
    attachment = None
    if wanted is not None:
        attachment = Attachment(
            wanted.mount_path,
            MountLevel.ATTACHMENT,
            wanted.timeout_seconds,
            wanted.volume,
        )
    return Rental(
        prefix=DEFAULT_TOOL_IDENTITY.label_prefix,
        create_limit=create_limit,
        cleanup_limit=found.cleanup.attempts,
        cleanup_wait_s=found.cleanup.wait_seconds,
        readiness_timeout_s=found.readiness_timeout_seconds,
        attachment=attachment,
    )


def rent_request(
    machine: RentHost, found: RentInputs, selected: Selectors, create_limit: int
) -> RentRequest:
    """Name the quote and terms; settlement after a prompt waits for the lock."""
    wanted = found.attachment
    offer = None if wanted is None else wanted.offer
    selection = RentalSelection(
        instance=selected.offer,
        need=found.requirement,
        image=found.image,
        policy=_policy(found, create_limit),
        new_volume_gb=None if wanted is None else wanted.size_gb,
        volume_offer=None if offer is None else offer.native_id,
    )
    interval = found.status_check_interval_seconds
    return RentRequest(selection, machine.pace(found.lock_wait_seconds, interval))


def rental_tools(machine: RentHost, found: RentInputs) -> RentalTools:
    """Bind the configured key, the unclear-outcome pacing and local commands."""
    public = public_key_path(found.key_path)
    waiting = machine.pace(
        found.unclear_outcome_wait_seconds, found.status_check_interval_seconds
    )
    return RentalTools(
        found.key_path,
        lambda: public.read_text(encoding="utf-8").strip(),
        waiting,
        machine.runner,
        KeygenReader(machine.runner),
    )
