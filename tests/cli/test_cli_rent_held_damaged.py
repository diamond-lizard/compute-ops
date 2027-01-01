#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_held_damaged.py
"""After a held press a damaged record is still reported as damaged."""

from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

from cli_damaged_records_support import damaged
from cli_damaged_sent_support import UNDECODABLE
from fake_waiting import instant_waiting
from rent_lifecycle_support import Voices, rent_at
from test_rent_retry_lifecycle import lost_instance_site, sessions

from compute_ops.core.rent_stop import settle

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rent_types import RentPorts, RentRequest

UNIT = f"UPDATE instance_terms SET inbound_unit = {UNDECODABLE}"  # noqa: S608


def test_a_damaged_attempt_is_not_offered_a_release_command(tmp_path: Path) -> None:
    site = lost_instance_site(tmp_path)
    voices = Voices(site.bound.root, {"retry": "wait"})
    resolve = sessions(site)
    first = rent_at(site, voices, sessions=resolve)
    assert first.delivery is not None
    asked = list(voices.asked)
    damaged(site.bound.root, UNIT)
    ports = cast("RentPorts", SimpleNamespace(sessions=resolve))
    waiting = instant_waiting(site.clock)
    request = cast("RentRequest", SimpleNamespace(waiting=waiting))
    args = (site.access, request, ports, voices.askers(advance=True))
    said = settle(args, replace(first.delivery, held_back=True)).detail
    assert voices.asked == asked
    assert "compute-ops cannot release it because its record is damaged" in said
    assert "forget --rental-attempt" not in said
