#!/usr/bin/env python3
# Rent against scripted answers and require a registered refusal, for refusal tests.
"""Report what was sent and whether anything was recorded when a rental is refused."""

from typing import TYPE_CHECKING

import pytest
from fake_access import EchoTransport, access_in, nothing_recorded
from fake_client import scripted_client
from fake_rental import FIRST, request, terms

from compute_ops.core.confirmation import Confirmation
from compute_ops.providers.vast.refusals import register_refusals
from compute_ops.providers.vast.rent import rent_named_offer

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from fake_transport import Answer


def refused(
    tmp_path: Path,
    answers: Sequence[Answer],
    error: type[Exception],
    match: str,
    *,
    volume: bool = False,
    **changes: object,
) -> tuple[EchoTransport, bool]:
    """Rent expecting a registered refusal; return what was sent and kept nothing."""
    access, bound, _ = access_in(tmp_path)
    transport = EchoTransport(answers)
    plan = {"volume_plan": FIRST, "mount_path": "/volume", "terms": terms(volume=True)}
    with pytest.raises(error, match=match) as raised:
        rent_named_offer(
            scripted_client(transport),
            access,
            request(**((plan if volume else {}) | changes)),
            Confirmation(given_in_advance=True),
        )
    assert isinstance(raised.value, register_refusals())
    return transport, nothing_recorded(bound.root)
