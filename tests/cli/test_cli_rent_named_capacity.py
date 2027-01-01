#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_named_capacity.py
"""A named capacity offer which is unusable is refused, even with --yes."""

from typing import TYPE_CHECKING

from cli_rent_support import Machine
from vast_rental_wire_support import ROOM

if TYPE_CHECKING:
    from pathlib import Path

NEW = ("--create-volume", "--new-volume-gb", "8", "--mount-path", "/data")
# At 8 GiB the first offer's two prices disagree and the second's agree.
USABLE = {**ROOM, "id": 334, "storage_total_cost": 0.0005}


def test_an_unusable_named_offer_is_not_replaced_by_a_usable_one(
    tmp_path: Path,
) -> None:
    machine = Machine(tmp_path)
    machine.rig.wire.rooms = [dict(ROOM), USABLE]
    args = (*NEW, "--volume-offer", "vast:333", "--yes")
    done = machine.run("vast:77", *args)
    assert done.exit_code == 1, done.stderr
    assert "the capacity offer could not be read exactly" in done.stderr
    assert machine.creates() == 0
