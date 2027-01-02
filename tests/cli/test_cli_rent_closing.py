#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_closing.py
"""A failure gets the lines it lacks, whether it is a refusal, error or interrupt."""

from pathlib import Path
from typing import TYPE_CHECKING

import click
import pytest

from compute_ops.api_outcomes import RentResult, RentStatus
from compute_ops.cli.rent_closing import closing_failures
from compute_ops.cli.rent_outcome import outcome

if TYPE_CHECKING:
    from collections.abc import Callable

RECONCILE = (
    "`compute-ops reconcile` shows where the local records and the account differ; "
    "it changes nothing."
)


def repeat(argument: object) -> str:
    """Return the line naming the configuration file to use again."""
    said = f"Use `--config-file {argument}` with every compute-ops command named here"
    return f"{said}, as for this run."


def _refusal(said: str) -> Exception:
    return click.ClickException(said)


def _interrupt(said: str) -> BaseException:
    stopped = KeyboardInterrupt()
    stopped.add_note(said)
    return stopped


def _error(said: str) -> Exception:
    failed = OSError("disk full")
    failed.add_note(said)
    return failed


def _completed(raised: BaseException, config: Path | None) -> str:
    """Pass ``raised`` through and return everything an operator would be shown."""
    with pytest.raises(type(raised)) as caught, closing_failures(config):
        raise raised
    if isinstance(found := caught.value, click.ClickException):
        return found.message
    return "\n".join(found.__notes__)


@pytest.mark.parametrize("make", [_refusal, _interrupt, _error])
def test_every_kind_of_failure_is_completed(
    make: Callable[[str], BaseException],
) -> None:
    said = "Check the Vast console."
    config = Path("my settings.yml")
    shown = _completed(make(said), config)
    argument = f"'{config.absolute()}'"
    assert shown.splitlines() == [said, RECONCILE, repeat(argument)]


@pytest.mark.parametrize(
    ("said", "added"),
    [
        pytest.param("The offer is gone; run it again.", [], id="nothing-to-check"),
        pytest.param(
            "`compute-ops status` and `compute-ops reconcile` show it.",
            [],
            id="already-named",
        ),
        pytest.param("It may still bill.", [RECONCILE], id="may-bill"),
        pytest.param("It is unresolved and may bill.", [RECONCILE], id="unresolved"),
    ],
)
def test_without_a_configuration_file_none_is_named(
    said: str, added: list[str]
) -> None:
    assert _completed(_refusal(said), None).splitlines() == [said, *added]


def test_a_command_printed_earlier_gets_its_configuration_file() -> None:
    config = Path("my settings.yml")
    added = "Add it: `compute-ops blacklist add 7`."
    earlier = RentResult(RentStatus.FOLLOW_UP, added)
    result = RentResult(RentStatus.DECLINED, "Declined.", earlier=(earlier,))
    with (
        pytest.raises(click.ClickException) as caught,
        closing_failures(config) as shown,
    ):
        outcome(result, shown)
    argument = f"'{config.absolute()}'"
    assert caught.value.message.splitlines() == ["Declined.", repeat(argument)]
