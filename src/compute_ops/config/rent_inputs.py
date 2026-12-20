#!/usr/bin/env python3
# Resolve rental and failure-path settings before any provider I/O.
"""Require cleanup and settlement budgets even for rentals without a volume."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.config.gpu_inputs import gpu_requirement
from compute_ops.config.local_inputs import local_state_dir
from compute_ops.config.operation_fields import (
    IMAGE,
    LOCK_WAIT,
    MOUNT_PATH,
    MOUNT_WAIT,
    NEW_VOLUME_GB,
    READINESS_WAIT,
    STATUS_INTERVAL,
    UNCLEAR_WAIT,
    cleanup_budget,
    operator_key_path,
)
from compute_ops.config.provider_reads import resolve_reads
from compute_ops.config.rent_selection import validate_rent_selection

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.config.effective_values import Inputs
    from compute_ops.config.operation_fields import CleanupBudget
    from compute_ops.config.provider_reads import ProviderReads
    from compute_ops.config.rent_selection import RentRequest
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_filters import Requirement


@dataclass(frozen=True, slots=True)
class AttachmentInputs:
    """Only an explicit selector creates this attachment configuration."""

    volume: ResourceId | None
    offer: ResourceId | None
    size_gb: int | None
    mount_path: str
    timeout_seconds: int


@dataclass(frozen=True, slots=True)
class RentInputs:
    """Validated inputs for rental, cleanup and uncertainty resolution."""

    state_dir: Path
    reads: ProviderReads
    requirement: Requirement
    image: str
    key_path: Path
    cleanup: CleanupBudget
    lock_wait_seconds: int
    readiness_timeout_seconds: int
    status_check_interval_seconds: int
    unclear_outcome_wait_seconds: int
    attachment: AttachmentInputs | None


def _attachment(inputs: Inputs, request: RentRequest) -> AttachmentInputs | None:
    if request.volume is None and not request.create_volume:
        return None
    return AttachmentInputs(
        request.volume,
        request.volume_offer,
        inputs.require(NEW_VOLUME_GB) if request.create_volume else None,
        inputs.require(MOUNT_PATH),
        inputs.require(MOUNT_WAIT),
    )


def resolve_rent(
    inputs: Inputs,
    request: RentRequest,
    *,
    home: Path | None = None,
) -> RentInputs:
    """Resolve effective settings for all selected providers before spending."""
    validate_rent_selection(inputs, request)
    return RentInputs(
        state_dir=local_state_dir(inputs, home=home),
        reads=resolve_reads(
            inputs, (request.offer.provider, *request.recovery_providers), strict=True
        ),
        requirement=gpu_requirement(inputs),
        image=inputs.require(IMAGE),
        key_path=operator_key_path(inputs, home=home),
        cleanup=cleanup_budget(inputs),
        lock_wait_seconds=inputs.require(LOCK_WAIT),
        readiness_timeout_seconds=inputs.require(READINESS_WAIT),
        status_check_interval_seconds=inputs.require(STATUS_INTERVAL),
        unclear_outcome_wait_seconds=inputs.require(UNCLEAR_WAIT),
        attachment=_attachment(inputs, request),
    )
