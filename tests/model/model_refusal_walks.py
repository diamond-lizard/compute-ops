#!/usr/bin/env python3
# Walk delayed visibility, hard kills and refused deletes, with make check-model.
"""Each unusual answer of the account is reached by a known sequence."""

from typing import TYPE_CHECKING

import pytest
from model_walk_support import cleaned, rented, walking

if TYPE_CHECKING:
    from pathlib import Path

    from model_machine import Lifecycle

INSTANCE = ("instance", "101")


def _destroy(machine: Lifecycle, fault: str) -> None:
    machine.destroy(pick=0, fault=fault, advance=False)
    machine.safe()


@pytest.mark.parametrize(
    ("fault", "raised", "sends"),
    [
        ("refused", "RefusedError", 1),
        ("blind", "PresenceUnknownError", 0),
        ("lingers", "AcknowledgedError", 1),
    ],
)
def test_an_unusual_answer_is_reached_and_deleting_again_works(
    tmp_path: Path, fault: str, raised: str, sends: int
) -> None:
    with walking(tmp_path) as machine:
        machine.outside(kind="instance")
        machine.adopt(pick=0)
        _destroy(machine, fault)
        assert f"refusal {raised}" in machine.site.seen
        assert len(machine.site.world.sends) == sends
        _destroy(machine, "")
        assert len(machine.site.world.sends) == sends + 1
        assert not machine.site.world.live


def test_a_confirmed_create_not_yet_listed_is_still_cleaned_up(
    tmp_path: Path,
) -> None:
    with walking(tmp_path) as machine:
        cleaned(machine, "plain", "ok-unlisted")
        assert machine.site.world.sends == [("cleanup", INSTANCE)]
        assert not machine.site.world.live


def test_a_never_listed_instance_stays_pending_when_tries_run_out(
    tmp_path: Path,
) -> None:
    with walking(tmp_path) as machine:
        rented(machine, "plain", "ok-unlisted")
        rented(machine, "plain", "ok")
        _destroy(machine, "stuck")
        assert "refusal UnseenPendingError" in machine.site.seen
        assert len(machine.site.world.sends) == 3
        assert len(machine.site.ledger.labels) == 1


def test_a_kill_before_the_send_leaves_an_attempt_which_blocks(
    tmp_path: Path,
) -> None:
    with walking(tmp_path) as machine:
        machine.backup()
        rented(machine, "plain", "unsent")
        rented(machine, "plain", "ok")
        machine.replay()
        machine.restore(pick=0)
        assert {"rent refused", "replay refused", "restore refused"} <= set(
            machine.site.seen
        )
        assert not machine.site.ledger.labels
        assert not machine.site.world.live
