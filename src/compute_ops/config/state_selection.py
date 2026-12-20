#!/usr/bin/env python3
# Identify state operation paths from explicit options or local evidence.
"""Configuration values cannot select a command, resource or recovery mode."""

from dataclasses import dataclass
from enum import StrEnum

from compute_ops.config.effective_values import EffectiveSettingError


class StateOperation(StrEnum):
    """The distinct state-only, reporting and resource operation paths."""

    BACKUP = "backup-state"
    MIGRATE = "migrate-state"
    RESTORE_FROM = "restore-state-from"
    RESTORE_RESUME = "restore-state-resume"
    STATUS = "status"
    RECONCILE = "reconcile"
    DESTROY_INSTANCE = "destroy-instance"
    DESTROY_VOLUME = "destroy-volume"
    FORGET_INSTANCE = "forget-instance"
    FORGET_VOLUME = "forget-volume"
    FORGET_ATTEMPT = "forget-attempt"
    ADOPT = "adopt"
    RECORD_HOST_KEY = "record-host-key"


LOCAL = frozenset({StateOperation.BACKUP, StateOperation.MIGRATE})
REPORT = frozenset({StateOperation.STATUS, StateOperation.RECONCILE})
RESTORE = frozenset({StateOperation.RESTORE_FROM, StateOperation.RESTORE_RESUME})
DESTROY = frozenset({StateOperation.DESTROY_INSTANCE, StateOperation.DESTROY_VOLUME})


@dataclass(frozen=True, slots=True)
class StateRequest:
    """Selectors validated before using settings at a state operation boundary."""

    operation: StateOperation
    provider: str | None = None
    evidenced_providers: tuple[str, ...] = ()
    charges: bool = False
    saved_delete_budget: bool = False

    def __post_init__(self) -> None:
        """Check selector scope; a target provider must come from the operation."""
        key = "operation"
        if self.charges and self.operation is not StateOperation.STATUS:
            raise EffectiveSettingError(
                key, "billing is only available for status", "--charges"
            )
        if self.saved_delete_budget and self.operation not in DESTROY:
            raise EffectiveSettingError(
                key, "only destroy can reuse its recorded budget"
            )
        if self.evidenced_providers and self.operation not in RESTORE:
            raise EffectiveSettingError(
                key, "restore evidence supplied outside restoration"
            )
        scoped = (
            self.operation in LOCAL
            or self.operation in REPORT
            or self.operation in RESTORE
        )
        if scoped and self.provider is not None:
            raise EffectiveSettingError(key, "no single target provider is accepted")
        if not scoped and not self.provider:
            raise EffectiveSettingError(key, "a qualified target provider is required")
