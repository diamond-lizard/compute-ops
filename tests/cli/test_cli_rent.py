#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent.py
"""Money is spent only after consent, and every stop says why."""

import sys
from typing import TYPE_CHECKING, cast

import pytest
from cli_key_warning_support import told
from cli_rent_support import Machine
from cli_search_support import ENTRY

if TYPE_CHECKING:
    from io import BytesIO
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
    assert told(done.stderr) == (0, 0)
    assert "no local record" not in done.stderr


@pytest.mark.parametrize(("reply", "creates"), [("yes", 1), ("no", 0)])
def test_a_terminal_answer_decides_the_rental(
    tmp_path: Path, reply: str, creates: int
) -> None:
    shown: list[str] = []

    def answer(_: str) -> str:
        shown.append(cast("BytesIO", sys.stderr.buffer).getvalue().decode())
        return reply

    machine = Machine(tmp_path, answer)
    done = machine.run("vast:77")
    assert done.exit_code == (0 if creates else 1), done.stderr
    assert machine.creates() == creates
    assert [told(text) for text in shown] == [(0, 0)]
    assert told(done.stderr) == (0, 0)


def test_nobody_to_ask_shows_the_terms_and_sends_nothing(tmp_path: Path) -> None:
    machine = Machine(tmp_path)
    done = machine.run("vast:77")
    assert done.exit_code == 1
    assert "About to rent" in done.stderr
    assert told(done.stderr) == (0, 0)
    assert "not a terminal" in done.stderr
    assert "  Offer vast:77: 1 x RTX 4090, 24 GB per GPU" in done.stderr.splitlines()
    assert "this would rent offer vast:77," in done.stderr
    assert "instance vast:77" not in done.stderr.lower()
    assert done.stdout == ""
    assert machine.creates() == 0


def test_an_interrupt_at_the_question_keeps_the_notice(tmp_path: Path) -> None:
    def interrupt(_: str) -> str:
        raise KeyboardInterrupt

    machine = Machine(tmp_path, interrupt)
    done = machine.run("vast:77")
    assert done.exit_code == 1
    assert "may still be billing" in done.stderr
    assert "Traceback" not in done.stderr
    assert machine.creates() == 0


def test_the_usage_line_names_the_offer(tmp_path: Path) -> None:
    done = Machine(tmp_path).run("--help")
    assert done.stdout.splitlines()[0].endswith(" rent-instance [OPTIONS] OFFER")
