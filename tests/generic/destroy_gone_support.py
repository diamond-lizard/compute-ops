#!/usr/bin/env python3
# Set up instances whose destruction was cut short and whose target then vanished.
"""The crash is real: the transport dies as the delete leaves."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import LIVE, NOW
from destroy_ledger import try_outcomes
from destroy_records import instance
from destroy_support import destroy_instance
from destroy_transports import Crashing
from fake_client import scripted_client
from fake_transport import ScriptedTransport

from compute_ops.providers.vast.instance_preview import instance_preview_for

if TYPE_CHECKING:
    from destroy_support import Site
    from fake_transport import Answer

    from compute_ops.core.destroy_preview import DestructionPreview


def interrupted(place: Site) -> None:
    """Leave instance 9 with a deletion whose only try was cut off in flight."""
    instance(place)
    with pytest.raises(RuntimeError, match="killed"):
        destroy_instance(place, Crashing([LIVE]))
    assert try_outcomes(place) == ("in_flight",)


def vanished_preview(place: Site, answers: list[Answer]) -> DestructionPreview:
    """Preview instance 9 against the account's scripted answers."""
    client = scripted_client(ScriptedTransport(answers))
    return instance_preview_for(client, place.access, 9, NOW)
