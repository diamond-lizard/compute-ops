#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent.py
"""Money is spent only after consent, and every stop says why."""

from typing import TYPE_CHECKING

import pytest
from cli_rent_support import Machine
from cli_search_support import ENTRY

from compute_ops.cli.rent_host import live_rent_host

if TYPE_CHECKING:
    from pathlib import Path


def test_advance_consent_rents_once_and_hands_over_the_instance(
    tmp_path: Path,
) -> None:
    machine = Machine(tmp_path)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 0, done.stderr
    assert machine.creates() == 1
    assert machine.entries == [ENTRY]
    assert "Rented instance vast:4242" in done.stdout
    assert "destroy-instance vast:4242" in done.stdout
    assert "About to rent" in done.stderr
    assert "no local record" not in done.stderr


@pytest.mark.parametrize(("reply", "creates"), [("yes", 1), ("no", 0)])
def test_a_terminal_answer_decides_the_rental(
    tmp_path: Path, reply: str, creates: int
) -> None:
    machine = Machine(tmp_path, lambda _: reply)
    done = machine.run("vast:77")
    assert done.exit_code == (0 if creates else 1), done.stderr
    assert machine.creates() == creates


def test_nobody_to_ask_shows_the_terms_and_sends_nothing(tmp_path: Path) -> None:
    machine = Machine(tmp_path)
    done = machine.run("vast:77")
    assert done.exit_code == 1
    assert "About to rent" in done.stderr
    assert "not a terminal" in done.stderr
    assert done.stdout == ""
    assert machine.creates() == 0


def test_the_live_composition_refuses_without_any_request(tmp_path: Path) -> None:
    prove = live_rent_host().actions.prove
    machine = Machine(tmp_path, prove=prove, instance_creation=False)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1
    assert "instance creation on Vast has not been verified" in done.stderr
    assert machine.rig.wire.requests == []


def test_the_live_owner_proof_alone_still_refuses(tmp_path: Path) -> None:
    machine = Machine(tmp_path, prove=live_rent_host().actions.prove)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1
    assert "owner_proof_unavailable" in done.stderr
    assert machine.rig.wire.requests == []


def test_an_interrupt_at_the_question_keeps_the_notice(tmp_path: Path) -> None:
    def interrupt(_: str) -> str:
        raise KeyboardInterrupt

    machine = Machine(tmp_path, interrupt)
    done = machine.run("vast:77")
    assert done.exit_code == 1
    assert "may still be billing" in done.stderr
    assert "Traceback" not in done.stderr
    assert machine.creates() == 0
