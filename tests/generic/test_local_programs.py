#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_local_programs.py
"""A missing program must be found before anything is asked or rented."""

from typing import TYPE_CHECKING

import pytest
from local_failure_ports import Deletable
from vast_rental_adapter_support import Rig

from compute_ops.core.command_runner import CommandResult
from compute_ops.core.local_programs import require_programs
from compute_ops.core.rent_types import Status
from compute_ops.core.rental_selection_types import SelectionError
from compute_ops.core.ssh_fingerprints import KeygenReader

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path


class Killed(BaseException):
    """Stands for the process dying; a rental handles every ordinary error."""


def _failing(command: Sequence[str]) -> CommandResult:
    del command
    return CommandResult(255, "", "unknown option")


def test_only_a_failure_to_launch_refuses() -> None:
    require_programs(_failing, KeygenReader(_failing))


def test_another_reader_needs_no_keygen() -> None:
    launched: list[str] = []

    def run(command: Sequence[str]) -> CommandResult:
        launched.append(command[0])
        return CommandResult(0, "", "")

    require_programs(run, lambda _: ("SHA256:x",))
    assert launched == ["ssh"]


@pytest.mark.parametrize("program", ["ssh", "ssh-keygen"])
def test_a_missing_program_is_refused_before_any_question_or_create(
    tmp_path: Path, program: str
) -> None:
    rig = Rig(tmp_path)
    rig.ssh.missing = {program}

    def unasked(_: Rig) -> None:
        pytest.fail("consent was asked")

    with pytest.raises(SelectionError) as refused:
        rig.rent(change=unasked)
    said = str(refused.value)
    assert f"Cannot start {program} " in said
    assert "nothing was sent for a new rental" in said
    assert "Install the OpenSSH client" in said
    assert rig.wire.sent("PUT") == []


def test_an_earlier_rental_is_cleaned_up_before_the_refusal(tmp_path: Path) -> None:
    rig = Rig(tmp_path, wire=Deletable())

    def die() -> None:
        raise Killed

    rig.ssh.during = die
    with pytest.raises(Killed):
        rig.rent()
    rig.ssh.during = lambda: None
    rig.ssh.missing = {"ssh"}
    result = rig.rent()
    assert result.status is Status.BLOCKED
    assert "Cannot start ssh " in result.detail
    assert "Earlier rental" in result.detail
    assert (len(rig.wire.sent("DELETE")), len(rig.wire.sent("PUT"))) == (1, 1)
