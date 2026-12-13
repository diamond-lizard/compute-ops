"""Destroying an instance or a volume, deliberately and never as a side effect.

Nothing else in this project calls into here. Destruction is not part of
recovering from a failure, not part of cleaning up after an interruption, and
not something a successful step triggers: a freshly rented instance whose
preparation went wrong is left running, for the operator to look at and to
destroy themselves if that is what they decide.

Once confirmed, whatever was named is destroyed --- including an instance with a
run still in progress. The confirmation exists to inform that decision, never to
overrule it.
"""

from collections.abc import Sequence
from pathlib import Path

from vast_engine.confirmation import Confirmation, confirmed
from vast_engine.destroy_preview import DestructionPreview, describe_preview
from vast_engine.destroyed_records import forget_instance, forget_volume
from vast_engine.host_keys import forget
from vast_engine.vast_client import VastClient
from vast_engine.vast_instances import destroy_instance
from vast_engine.vast_volumes import destroy_volume


class DestructionDeclinedError(Exception):
    """Raised when what would be destroyed was shown and not confirmed."""

    def __init__(self, what: str) -> None:
        """Record what was left alone."""
        self.what = what
        super().__init__(f"{what} was not confirmed; nothing was destroyed")


def destroy_instance_deliberately(
    client: VastClient,
    state_dirs: Sequence[Path],
    instance_vast_id: int,
    preview: DestructionPreview,
    confirmation: Confirmation,
) -> None:
    """Destroy one instance, once what that means has been shown and agreed.

    The instance's recorded host key goes with it. vast.ai recycles proxy hosts
    and port numbers between instances, so a fingerprint left behind would later
    make an unrelated instance look like this one having been tampered with.

    Its record goes too --- from every workflow's area that holds one. Keeping
    a record of something the operator deliberately destroyed would have the
    reconciliation check reporting it as missing for ever, burying the case
    that check exists for: something that disappeared without anyone here
    asking.
    """
    require_agreement(preview, confirmation)
    destroy_instance(client, instance_vast_id)
    for state_dir in state_dirs:
        forget(state_dir, instance_vast_id)
        forget_instance(state_dir, instance_vast_id)


def destroy_volume_deliberately(
    client: VastClient,
    state_dirs: Sequence[Path],
    volume_vast_id: int,
    preview: DestructionPreview,
    confirmation: Confirmation,
) -> None:
    """Delete one volume, once what that means has been shown and agreed.

    vast.ai refuses while an instance is still using it, which is reported as
    the refusal it is rather than worked around by destroying that instance.
    The record is discarded wherever any workflow kept one, so a deliberately
    deleted volume is never reported missing for ever afterwards.
    """
    require_agreement(preview, confirmation)
    destroy_volume(client, volume_vast_id)
    for state_dir in state_dirs:
        forget_volume(state_dir, volume_vast_id)


def require_agreement(preview: DestructionPreview, confirmation: Confirmation) -> None:
    """Show what would be destroyed, and stop unless it is agreed to."""
    agreed = confirmed(
        f"destroy {preview.what}",
        describe_preview(preview),
        confirmation,
    )
    if not agreed:
        raise DestructionDeclinedError(preview.what)
