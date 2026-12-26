#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent.py
"""Money is spent only after consent, and every stop says why."""

import sys
from contextlib import nullcontext
from typing import TYPE_CHECKING, cast

import pytest
from cli_rent_support import Machine
from cli_search_support import ENTRY

from compute_ops.api import VastSession
from compute_ops.providers.base.verified_account import RESTRICTED_KEY_WARNING
from compute_ops.providers.vast.account_access import personal_account_verifier

if TYPE_CHECKING:
    from contextlib import AbstractContextManager
    from io import BytesIO
    from pathlib import Path

    from compute_ops.api import LocalState, RetryConfig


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
    assert done.stderr.count(RESTRICTED_KEY_WARNING) == 1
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
    assert [text.count(RESTRICTED_KEY_WARNING) for text in shown] == [1]
    assert done.stderr.count(RESTRICTED_KEY_WARNING) == 1


def test_nobody_to_ask_shows_the_terms_and_sends_nothing(tmp_path: Path) -> None:
    machine = Machine(tmp_path)
    done = machine.run("vast:77")
    assert done.exit_code == 1
    assert "About to rent" in done.stderr
    assert done.stderr.count(RESTRICTED_KEY_WARNING) == 1
    assert "not a terminal" in done.stderr
    assert done.stdout == ""
    assert machine.creates() == 0


class LiveMachine(Machine):
    """Open sessions as the public opener does: real verifier, creation off."""

    def session(
        self, key: str, local: LocalState, _retry: RetryConfig
    ) -> AbstractContextManager[VastSession]:
        """Borrow the scripted client under the real account verifier."""
        del key
        verify = personal_account_verifier(local.clock)
        return nullcontext(VastSession(self.rig.client, verify, local))


def test_the_live_composition_refuses_without_any_request(tmp_path: Path) -> None:
    machine = LiveMachine(tmp_path)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1
    assert "instance creation on Vast has not been verified" in done.stderr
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
