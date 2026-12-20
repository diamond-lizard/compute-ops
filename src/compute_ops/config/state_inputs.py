#!/usr/bin/env python3
# Resolve only dependencies of the selected state operation.
"""Local-only work and offline restore do not consult provider settings."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

from compute_ops.config.local_inputs import local_state_dir
from compute_ops.config.operation_fields import (
    CHARGES_DAYS,
    LOCK_WAIT,
    cleanup_budget,
    operator_key_path,
)
from compute_ops.config.provider_reads import report_reads, resolve_reads
from compute_ops.config.state_selection import DESTROY, LOCAL, REPORT, StateOperation

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.config.effective_values import Inputs
    from compute_ops.config.operation_fields import CleanupBudget
    from compute_ops.config.provider_reads import ProviderReads
    from compute_ops.config.state_selection import StateRequest


@dataclass(frozen=True, slots=True)
class StateInputs:
    """Only the validated settings relevant to the selected state operation."""

    state_dir: Path
    reads: ProviderReads | None = None
    key_path: Path | None = None
    charges_days: int | None = None
    cleanup: CleanupBudget | None = None
    lock_wait_seconds: int | None = None


def _scopes(inputs: Inputs, request: StateRequest) -> ProviderReads | None:
    op = request.operation
    if op in LOCAL:
        return None
    if op is StateOperation.RESTORE_FROM:
        if request.evidenced_providers:
            return resolve_reads(inputs, request.evidenced_providers)
        return None
    if op is StateOperation.RESTORE_RESUME:
        return report_reads(inputs, request.evidenced_providers)
    if op in REPORT:
        return report_reads(inputs)
    # StateRequest requires a provider for non-local, non-report operations.
    return resolve_reads(inputs, (cast("str", request.provider),), strict=True)


def resolve_state(
    inputs: Inputs,
    request: StateRequest,
    *,
    home: Path | None = None,
) -> StateInputs:
    """Do not inspect settings for unused provider, charge or cleanup work."""
    op = request.operation
    state_dir = local_state_dir(inputs, home=home)
    reads = _scopes(inputs, request)
    key = operator_key_path(inputs, home=home) if op is StateOperation.STATUS else None
    charges = inputs.require(CHARGES_DAYS) if request.charges else None
    cleanup = (
        cleanup_budget(inputs)
        if op in DESTROY and not request.saved_delete_budget
        else None
    )
    settle = inputs.require(LOCK_WAIT) if op is StateOperation.FORGET_ATTEMPT else None
    return StateInputs(state_dir, reads, key, charges, cleanup, settle)
