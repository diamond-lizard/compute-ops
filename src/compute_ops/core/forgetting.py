"""Forgetting records of resources a provider no longer has, deliberately.

Reconciliation reports a record whose resource has vanished for as long as
the record is kept, and that is right: a silent disappearance is exactly
what the check exists to surface. Once the operator has seen the report and
decided the record teaches nothing worth keeping, this discards it.

Two refusals guard the discard. While the provider still lists the identifier,
forgetting would erase bookkeeping about something real that is costing
money; an account that cannot be read conclusively is a question, not an
answer. One kind is forgotten at a time, so a volume sharing a number with an
instance is never swept away with it.
"""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import PresenceUnknownError
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.deletion_port import Target


class NothingRecordedError(Exception):
    """Raised when no local record mentions the identifier."""

    def __init__(self, native_id: str) -> None:
        """Record the identifier nothing was found for."""
        super().__init__(f"no local record mentions {native_id}")


class StillOnAccountError(Exception):
    """Raised when the provider still lists what was asked to forget."""

    def __init__(self, kind: str, qualified: str, advice: str | None = None) -> None:
        """Record which resource the provider still lists, by qualified ID."""
        super().__init__(
            f"the provider still lists {kind} {qualified}; forgetting the local "
            f"record would hide something real. "
            f"{advice or 'Destroy it first if that is what you want'}"
        )


class ForgetUnknownError(PresenceUnknownError):
    """Raised when the listing cannot say, with what else can be done."""

    def __init__(self, target: Target, advice: str | None = None) -> None:
        """Name the target and, where there is a record, the next steps."""
        super().__init__(target)
        if advice is not None:
            self.args = (f"{self.args[0]}. {advice}",)


class RecordsContradictError(StateError):
    """Raised when the saved records of an instance disagree."""


class ForgetDeclinedError(Exception):
    """Raised when what would be forgotten was shown and not confirmed."""

    def __init__(self) -> None:
        """Refuse with the same plain wording every refusal carries."""
        super().__init__("nothing was confirmed; no record was forgotten")
