#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_ownership_changes.py
"""An account switched at a question sends, records and creates nothing."""

from functools import partial
from typing import TYPE_CHECKING

import pytest
from cli_ownership_support import desk, owned_site
from destroy_answers import EMPTY, LIVE
from destroy_ledger import recorded
from destroy_records import instance
from fake_transport import ok
from vast_adoption_support import later_page

from compute_ops.cli.resource_action import destroy_command
from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.cli.resource_action_records import adopt_command

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    import click
    from fake_transport import Answer

DESTROY = partial(destroy_command, "instance")
ADOPTION = tuple(ok(text) for text in later_page())


@pytest.mark.parametrize(
    ("command", "args", "answers", "shown"),
    [
        (DESTROY, ("vast:9",), (LIVE,), "different resource or account"),
        (forget_command, ("--instance", "vast:9"), (EMPTY,), "account changed"),
        (adopt_command, ("--instance", "vast:9"), ADOPTION, "account changed"),
    ],
    ids=["destroy", "forget", "adopt"],
)
def test_an_account_switched_at_the_question_sends_and_records_nothing(
    tmp_path: Path,
    command: Callable[..., click.Command],
    args: tuple[str, ...],
    answers: tuple[Answer, ...],
    shown: str,
) -> None:
    place = owned_site(tmp_path)
    if command is not adopt_command:
        instance(place)
    at, wire = desk(tmp_path, place.access.root, *answers)
    at.replies, at.during = ["yes"], partial(setattr, wire, "account", 99)
    before = recorded(place)
    done = at.invoke(command, *args)
    assert done.exit_code == 1, done.output
    assert shown in done.stderr
    assert len(wire.others) == len(answers)
    assert {sent.method for sent in wire.others} == {"GET"}
    assert recorded(place) == before


def test_an_account_switched_at_the_storage_question_creates_no_state(
    tmp_path: Path,
) -> None:
    root = tmp_path / "fresh"
    at, wire = desk(tmp_path, root)
    at.replies, at.during = ["yes"], partial(setattr, wire, "account", 99)
    done = at.invoke(adopt_command, "--instance", "vast:9")
    assert done.exit_code == 1
    assert "no state was published" in done.stderr
    assert not (root / "active").exists()
    assert wire.others == []
