"""Outcomes shared by provider contracts and the core's lifecycle decisions."""

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_failures import ProviderFailure


class OperationOutcome(StrEnum):
    """Failure or stop reasons that cannot be treated as a missing resource."""

    AMBIGUOUS_OUTCOME = "ambiguous_outcome"
    TRANSIENT_FAILURE_PERSISTED = "transient_failure_persisted"
    QUOTE_UNAVAILABLE = "quote_unavailable"
    QUOTE_UNSUITABLE = "quote_unsuitable"
    LOCK_CONTENTION = "lock_contention"
    UNRESOLVED_ATTEMPT = "unresolved_attempt"
    STOPPED_AFTER_ADOPTION = "stopped_after_adoption"


class DestroyResult(StrEnum):
    """One delete dispatch: a not-found response still needs verification."""

    ACKNOWLEDGED = "acknowledged"
    NOT_FOUND = "not_found"


class ProviderCallError(Exception):
    """A failed provider call with a classified cause and rejection evidence."""

    def __init__(self, failure: ProviderFailure, message: str) -> None:
        """Retain the classified facts alongside the operator message."""
        super().__init__(message)
        self.failure = failure


class OperationError(Exception):
    """A lifecycle failure or stop with a classified outcome."""

    def __init__(self, outcome: OperationOutcome, message: str) -> None:
        """Keep the outcome available without parsing the message."""
        super().__init__(message)
        self.outcome = outcome
