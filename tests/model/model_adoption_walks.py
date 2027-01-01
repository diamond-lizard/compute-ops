#!/usr/bin/env python3
# Walk claimed volumes and a returned instance, with make check-model.
"""Both once made the model disagree with what the product may do."""

from typing import TYPE_CHECKING

from model_walk_support import rented, walking

if TYPE_CHECKING:
    from pathlib import Path

VOLUME = ("volume", "101")


def test_a_volume_claimed_but_not_listed_blocks_everything(tmp_path: Path) -> None:
    with walking(tmp_path) as machine:
        rented(machine, "fresh", "ok-unlisted", "ok")
        rented(machine, "plain", "ok")
        assert "rent refused" in machine.site.seen
        assert len(machine.site.ledger.labels) == 1
        assert machine.site.ledger.uncertain
        assert machine.site.world.hidden == [VOLUME]
        assert not machine.site.world.sends


def test_adopting_a_returned_instance_ends_the_consent_on_its_volume(
    tmp_path: Path,
) -> None:
    with walking(tmp_path) as machine:
        rented(machine, "fresh", "ok", "ok")
        machine.destroy(pick=1, fault="returns", advance=False)
        machine.safe()
        machine.destroy(pick=0, fault="before", advance=False)
        machine.safe()
        machine.reveal(pick=0)
        machine.adopt(pick=1)
        assert "adopted" in machine.site.seen
        ledger = machine.site.ledger
        assert VOLUME not in ledger.rented | ledger.explicit.keys()
        machine.resume_deletes(fault="")
        machine.clean(fault="")
        machine.safe()
        assert len(machine.site.world.sends) == 2
        machine.destroy(pick=0, fault="before", advance=False)
        machine.safe()
        assert machine.site.world.sends[-1] == ("destroy", VOLUME)
        assert machine.site.ledger.explicit[VOLUME] == 1
