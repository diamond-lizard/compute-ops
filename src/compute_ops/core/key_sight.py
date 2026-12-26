#!/usr/bin/env python3
# Imported where an answer is followed by a change which rests on an absence.
"""A question put without a key warning needs a key which still earns none."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.providers.base.verified_account import Sighted

SIGHT_LOST: Final = (
    "The API key is not shown to see every instance, and the question did not say "
    "so; nothing was sent or settled; run the command again"
)


def require_sight_kept(kind: ResourceKind, *, asked: bool, proof: Sighted) -> None:
    """Refuse an instance change whose question left out a warning now due.

    ``asked`` says the question carried no key warning. Asked again, it carries
    one.
    """
    if kind is ResourceKind.INSTANCE and asked and not proof.sees_every_instance:
        raise StateError(SIGHT_LOST)
