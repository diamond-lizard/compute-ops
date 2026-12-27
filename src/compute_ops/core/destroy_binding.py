#!/usr/bin/env python3
# Bind a destruction to the installation and the facts its answer was given against.
"""Under the writer, consent counts only for what was shown and where it was read."""

from typing import TYPE_CHECKING

from compute_ops.core.preview_local import read_under
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.deletion_port import Target
    from compute_ops.core.destroy_preview import DestructionPreview
    from compute_ops.core.preview_record import Recorded
    from compute_ops.providers.base.verified_account import VerifiedAccount

CHANGED = (
    "Local state changed since you answered; run the command again to be asked afresh"
)
CROSSED = (
    "This answer was given for a different resource or account than the one "
    "being destroyed; run the command again"
)


class ChangedAnswerError(StateError):
    """Raised when what an answer was given against has changed since."""


def require_read(preview: DestructionPreview) -> Recorded:
    """Return the state read a preview was built from, refusing one without.

    A preview made without reading local state shows nothing that can be
    checked again, so no answer to it can authorise a destruction.
    """
    if preview.read is None:
        message = (
            "This preview was not read from local state, so no answer to it "
            "can authorise a destruction; run the command again"
        )
        raise StateError(message)
    return preview.read


def require_bound(
    root: Path,
    proof: VerifiedAccount,
    target: Target,
    preview: DestructionPreview,
) -> None:
    """Refuse unless the answer still stands for the installation and facts shown.

    Call under the writer, before anything is recorded or sent. The preview must
    have been read for this exact qualified target, kind and verified account:
    an answer to one resource never authorises another. A different installation
    voids the answer even at an equal revision, and so does a recovery that was
    pending when the preview was read but is not now, or the reverse, or that
    has moved on. Otherwise at another revision of the same installation the
    label, accepted terms and pending deletion the preview showed are read
    afresh and must be unchanged.
    """
    seen = require_read(preview)
    shown = (seen.identity, seen.kind, seen.account_id)
    if shown != (target.identity, target.kind, proof.account_id):
        raise StateError(CROSSED)
    now = read_under(root, proof, target.identity, target.kind)
    if now.observed.installation_id != seen.observed.installation_id:
        raise StateError(CHANGED)
    if now.recovery != seen.recovery:
        raise StateError(CHANGED)
    if now.observed != seen.observed and now.facts() != seen.facts():
        raise StateError(CHANGED)
