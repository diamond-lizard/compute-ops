#!/usr/bin/env python3
# Imported by the tests of a key whose sight of instances differs between reads.
"""Each verification answers for the next of the sights a test names."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_answers import NOW
from destroy_records import instance
from destroy_resume_support import KindPort
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from port_support import at
from settle_attempt_support import access_to
from shown_support import shown

from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_run import destroy
from compute_ops.core.destroy_verify import AcknowledgedError
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.vast.instance_preview import instance_preview_for

if TYPE_CHECKING:
    from destroy_support import Site
    from fake_transport import Answer
    from state_fixtures import Bound

    from compute_ops.core.destroy_preview import DestructionPreview
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.verified_account import VerifiedAccount


SEES, UNSHOWN = True, False
LOST = "not shown to see every instance, and the question did not say so"


def sighted_as(bound: Bound, sighted: bool) -> VerifiedAccount:  # noqa: FBT001
    """Return the bound account's proof with this sight of instances."""
    return replace(bound.account, sees_every_instance=sighted)


def turning(bound: Bound, *sights: bool) -> StateAccess:
    """Return access proving these sights in turn, the last one repeating."""
    return access_to(bound, *(sighted_as(bound, seen) for seen in sights))[0]


def acknowledged(place: Site) -> None:
    """Leave instance 9 with an acknowledged delete which is still listed."""
    instance(place)
    port = KindPort([Presence.LIVE], [Sent(Reply.DELETED)])
    port.gone.lingers = True
    with pytest.raises(AcknowledgedError):
        destroy(port, place.access, at(), shown(place), place.plan())


def previewed(access: StateAccess, *answers: Answer) -> DestructionPreview:
    """Preview instance 9 against the account's scripted answers."""
    client = scripted_client(ScriptedTransport(list(answers)))
    return instance_preview_for(client, access, 9, NOW)
