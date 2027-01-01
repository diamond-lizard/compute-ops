#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_blacklist.py
"""rent-instance refuses a blacklisted machine, also with --yes."""

from typing import TYPE_CHECKING

import pytest
from blacklist_support import REFUSAL, added, by_operator
from cli_rent_support import Machine

if TYPE_CHECKING:
    from pathlib import Path


def _refused(folder: Path) -> str:
    """End with the refusal and, once, the configuration file to repeat."""
    return (
        f"Error: {REFUSAL}\nUse `--config-file {folder / 'config.yml'}` with every "
        "compute-ops command named here, as for this run.\n"
    )


@pytest.mark.parametrize("args", [(), ("--yes",)], ids=["asked", "advance"])
def test_a_listed_machine_is_refused_before_the_terms_are_shown(
    tmp_path: Path, args: tuple[str, ...]
) -> None:
    asked: list[str] = []

    def answer(prompt: str) -> str:
        asked.append(prompt)
        return "yes"

    machine = Machine(tmp_path, answer)
    added(machine.rig.bound, by_operator(20))
    done = machine.run("vast:77", *args)
    assert (done.exit_code, done.stdout) == (1, "")
    assert done.stderr.endswith(_refused(tmp_path))
    assert "About to rent" not in done.stderr
    assert (asked, machine.creates()) == ([], 0)


def test_a_machine_listed_while_the_question_waits_is_not_rented(
    tmp_path: Path,
) -> None:
    def answer(_: str) -> str:
        added(machine.rig.bound, by_operator(20))
        return "yes"

    machine = Machine(tmp_path, answer)
    done = machine.run("vast:77")
    assert done.exit_code == 1
    assert "About to rent" in done.stderr
    assert done.stderr.endswith(_refused(tmp_path))
    assert machine.creates() == 0
