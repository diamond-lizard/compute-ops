"""Verified provider identity, independent of credentials and local state."""

from dataclasses import dataclass
from typing import Protocol

from compute_ops.providers.base.identity import ResourceKind, nonempty_text

UNPROVEN_KEY = (
    "The API key could not be shown to belong to a personal account; "
    "team keys are not supported"
)
RESTRICTED_KEY_WARNING = (
    "An API key with restricted permissions can hide resources; "
    "if unsure, confirm in the provider console first."
)
UNSEEN_INSTANCES_WARNING = (
    "This API key was not shown to see every instance, so one may exist and bill "
    "without being listed; check the provider console first."
)
UNSEEN_INSTANCES_REFUSAL = (
    "This API key was not shown to see every instance, so one could already exist "
    "and bill unseen; no instance was created. Use a key with unrestricted "
    "permission to view instances"
)


def key_warning(kind: ResourceKind, *, sees_every_instance: bool) -> str:
    """Return what to say of the key where a text is about this kind, or nothing.

    Nothing shows that a key sees every volume, so a volume text always warns.
    """
    if kind is ResourceKind.VOLUME:
        return RESTRICTED_KEY_WARNING
    return "" if sees_every_instance else UNSEEN_INSTANCES_WARNING


class Sighted(Protocol):
    """Anything saying whether the API key is shown to see every instance."""

    @property
    def sees_every_instance(self) -> bool:
        """Return what was shown."""
        ...


@dataclass(frozen=True, slots=True)
class VerifiedAccount:
    """Provider evidence supplied by the caller, never inferred from local state.

    ``sees_every_instance`` is True only where the provider showed that the key
    reads every instance; unsaid, it is not shown.
    """

    provider: str
    account_id: str
    verified_at: int
    sees_every_instance: bool = False

    def __post_init__(self) -> None:
        """Check opaque identity fields and UTC microseconds before SQL affinity."""
        if ":" in nonempty_text(self.provider, "provider"):
            message = "Provider name cannot contain a colon"
            raise ValueError(message)
        nonempty_text(self.account_id, "account ID")
        sighted: object = self.sees_every_instance
        if not isinstance(sighted, bool):
            message = "Expected a boolean"
            raise TypeError(message)
        instant = self.verified_at
        if isinstance(instant, bool) or not isinstance(instant, int):
            message = "Expected an integer"
            raise TypeError(message)
        if not 0 <= instant < 1 << 63:
            message = "Expected a nonnegative SQLite integer of at least 0"
            raise ValueError(message)
