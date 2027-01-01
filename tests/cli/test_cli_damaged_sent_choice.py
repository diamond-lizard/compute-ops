#!/usr/bin/env python3
# Check the retry choice when the attempt's record is missing or unreadable.
"""No question is asked, and no release command named, which would fail."""

import io
from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest
from cli_damaged_records_support import damaged
from cli_damaged_sent_support import UNDECODABLE
from fake_terminal import FakeTerminal, unexpected_prompt
from fake_waiting import instant_waiting
from rent_lifecycle_support import Voices, rent_at
from test_rent_retry_lifecycle import lost_instance_site, sessions

from compute_ops.api_interaction import Terminal
from compute_ops.core.rent_stop import settle

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rent_types import RentPorts, RentRequest

UNIT = f"UPDATE instance_terms SET inbound_unit = {UNDECODABLE}"  # noqa: S608


@pytest.mark.parametrize("stream", [FakeTerminal, io.StringIO])
@pytest.mark.parametrize(
    ("spoil", "fault"),
    [
        (UNIT, "cannot be read"),
        ("DELETE FROM attempt", "is missing"),
    ],
)
def test_a_damaged_attempt_is_not_offered_the_choice(
    tmp_path: Path, stream: type[io.StringIO], spoil: str, fault: str
) -> None:
    site = lost_instance_site(tmp_path)
    voices = Voices(site.bound.root, {"retry": "wait"})
    resolve = sessions(site)
    first = rent_at(site, voices, sessions=resolve)
    assert first.delivery is not None
    asked = list(voices.asked)
    assert [who for who, _ in asked].count("retry") == 1
    damaged(site.bound.root, spoil)
    # Only the sessions of the ports and the wait of the request are handed on.
    ports = cast("RentPorts", SimpleNamespace(sessions=resolve))
    waiting = instant_waiting(site.clock)
    request = cast("RentRequest", SimpleNamespace(waiting=waiting))
    askers = voices.askers(advance=True)
    if stream is io.StringIO:
        askers = replace(askers, retry=Terminal(unexpected_prompt, None, stream()))
    said = settle((site.access, request, ports, askers), first.delivery).detail
    assert voices.asked == asked
    assert "The rental did not become ready" in said
    assert fault in said
    assert "compute-ops cannot release it because its record is damaged" in said
    assert "Check the Vast console for its label" in said
    assert "forget --rental-attempt" not in said
