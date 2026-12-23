#!/usr/bin/env python3
# Check that malformed resource command lines fail before anything is read.
"""A usage error exits 2 without composing a machine."""

from functools import partial
from typing import TYPE_CHECKING, Never

import pytest
from click.testing import CliRunner

from compute_ops.cli.resource_action import destroy_command
from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.cli.resource_action_records import adopt_command, record_command

if TYPE_CHECKING:
    from collections.abc import Callable

    import click


def unused() -> Never:
    message = "No machine may be composed for a usage error"
    raise AssertionError(message)


DESTROY = partial(destroy_command, "instance")
ATTEMPT = "0" * 32


@pytest.mark.parametrize(
    ("build", "args"),
    [
        (DESTROY, ["9"]),
        (DESTROY, ["runpod:9"]),
        (DESTROY, ["vast:09"]),
        (DESTROY, ["vast:9", "vast:10"]),
        (forget_command, []),
        (forget_command, ["vast:9"]),
        (forget_command, ["--instance", "vast:9", "--instance", "vast:9"]),
        (forget_command, ["--instance", "vast:9", "--volume", "vast:9"]),
        (forget_command, ["--attempt", "abc"]),
        (forget_command, ["--attempt", ATTEMPT, "--yes"]),
        (adopt_command, []),
        (adopt_command, ["--instance", "vast:9", "--volume", "vast:11"]),
        (adopt_command, ["--instance", "vast:9", "--yes"]),
        (record_command, []),
        (record_command, ["vast:x"]),
        (record_command, ["vast:9", "--yes"]),
    ],
)
def test_usage_errors_touch_nothing(
    build: Callable[[Callable[[], Never]], click.Command], args: list[str]
) -> None:
    done = CliRunner().invoke(build(unused), args)
    assert done.exit_code == 2, done.output
