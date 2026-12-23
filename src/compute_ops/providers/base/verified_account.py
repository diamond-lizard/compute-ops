"""Verified provider identity, independent of credentials and local state."""

from dataclasses import dataclass

from compute_ops.providers.base.identity import nonempty_text

UNPROVEN_KEY = (
    "The API key could not be shown to belong to a personal account; "
    "team keys are not supported"
)
RESTRICTED_KEY_WARNING = (
    "An API key with restricted permissions can hide resources; "
    "if unsure, confirm in the provider console first."
)


@dataclass(frozen=True, slots=True)
class VerifiedAccount:
    """Provider evidence supplied by the caller, never inferred from local state."""

    provider: str
    account_id: str
    verified_at: int

    def __post_init__(self) -> None:
        """Check opaque identity fields and UTC microseconds before SQL affinity."""
        if ":" in nonempty_text(self.provider, "provider"):
            message = "Provider name cannot contain a colon"
            raise ValueError(message)
        nonempty_text(self.account_id, "account ID")
        instant = self.verified_at
        if isinstance(instant, bool) or not isinstance(instant, int):
            message = "Expected an integer"
            raise TypeError(message)
        if not 0 <= instant < 1 << 63:
            message = "Expected a nonnegative SQLite integer of at least 0"
            raise ValueError(message)
