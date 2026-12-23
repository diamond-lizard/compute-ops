"""Errors raised when recovery from a transient failure runs out.

Both of these are outcomes rather than mere failures: one says nothing was
achieved despite trying, the other says nobody can currently tell what was
achieved. The second is deliberately not folded into the first, because
treating an unclear creation as a failure is exactly what would cause a
duplicate resource to be created and paid for.
"""

from typing import TYPE_CHECKING

from compute_ops.providers.vast.vast_errors import VastApiError

if TYPE_CHECKING:
    from compute_ops.providers.vast.transient import TransientFailure


class TransientFailurePersistedError(VastApiError):
    """Raised when a call kept failing transiently until attempts ran out."""

    def __init__(
        self,
        description: str,
        attempts: int,
        failure: TransientFailure,
    ) -> None:
        """Record what was attempted, how often, and what kept going wrong."""
        self.description = description
        self.attempts = attempts
        self.failure = failure
        self.provider_failure = failure.provider_failure
        message = (
            f"gave up trying to {description} after {attempts} attempts; "
            f"the last failure was a {failure.reason}: {failure.detail}"
        )
        super().__init__(message)


CREATE_ADVICE = (
    "Nothing has been retried: check vast.ai for this attempt's label before "
    "creating anything else"
)
DESTROY_ADVICE = (
    "Nothing has been resent: look the target up on vast.ai before deciding "
    "whether to spend another try"
)


class AmbiguousOutcomeError(VastApiError):
    """Raised when a call's outcome genuinely cannot be determined.

    The request may have taken effect before contact was lost, so this is never
    retried automatically. What resolves a creation is asking vast.ai what
    exists under its own label; what resolves a destruction is asking whether
    the target is still listed.
    """

    def __init__(
        self,
        description: str,
        failure: TransientFailure,
        advice: str = CREATE_ADVICE,
    ) -> None:
        """Record what was attempted and why its outcome is unknown."""
        self.description = description
        self.failure = failure
        self.provider_failure = failure.provider_failure
        self.new_contract = failure.new_contract
        message = (
            f"cannot tell whether this succeeded: {description}; "
            f"a {failure.reason} interrupted it: {failure.detail}. {advice}"
        )
        super().__init__(message)
