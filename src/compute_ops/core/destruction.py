"""Showing what destroying something means, and refusing unless it is agreed.

Nothing else in this project calls into here. Destruction is not part of
recovering from a failure, not part of cleaning up after an interruption, and
not something a successful step triggers: a freshly rented instance whose
preparation went wrong is left running, for the operator to look at and to
destroy themselves if that is what they decide.

Once confirmed, whatever was named is destroyed --- including an instance with a
run still in progress. The confirmation exists to inform that decision, never to
overrule it. It is asked for before any lock is taken, so it never holds one.
"""

from typing import TYPE_CHECKING

from compute_ops.core.destroy_preview import DestructionPreview, describe_preview
from compute_ops.core.recovery_permissions import ask

if TYPE_CHECKING:
    from compute_ops.core.confirmation import Confirmation


class DestructionDeclinedError(Exception):
    """Raised when what would be destroyed was shown and not confirmed."""

    def __init__(self, what: str) -> None:
        """Record what was left alone."""
        self.what = what
        super().__init__(f"{what} was not confirmed; nothing was destroyed")


class VolumeAbsentError(Exception):
    """Raised when the account no longer lists the volume to be deleted."""

    def __init__(
        self, volume_vast_id: int, command_name: str, *, closed: bool = False
    ) -> None:
        """Record the absent identifier; ``closed`` says its deletion was closed."""
        self.volume_vast_id = volume_vast_id
        outcome = (
            "nothing was sent, and its pending deletion is now closed"
            if closed
            else "there is nothing to delete"
        )
        super().__init__(
            f"volume {volume_vast_id} is not on vast.ai's account; {outcome}. "
            "If reconciliation reports a stale record for it, discard it with "
            f"'{command_name} forget --volume vast:{volume_vast_id}'"
        )


def require_agreement(preview: DestructionPreview, confirmation: Confirmation) -> None:
    """Show what would be destroyed, and stop unless it is agreed to.

    A preview read under a pending restoration recovery is agreed to only
    interactively; advance consent is refused before anything is shown.
    """
    agreed = ask(
        f"destroy {preview.what}",
        describe_preview(preview),
        confirmation,
        recovering=preview.recovery is not None,
    )
    if not agreed:
        raise DestructionDeclinedError(preview.what)
