#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_cleanup_result_lines.py
"""A result is never silently lost, and claims nothing it cannot know."""

import io

import click
import pytest

from compute_ops.cli.rent_outcome import emit
from compute_ops.core.rent_delivery_lost import lost
from compute_ops.core.rent_delivery_sent import Dispatched


def test_a_result_stdout_cannot_take_goes_to_stderr_and_fails(
    capsys: pytest.CaptureFixture[str],
) -> None:
    stream = io.StringIO()
    stream.close()
    with pytest.raises(click.exceptions.Exit) as failed:
        emit("Rented instance vast:4242: ready", stream)
    assert failed.value.exit_code == 1
    assert "Rented instance vast:4242: ready" in capsys.readouterr().err


def test_without_a_known_create_nothing_is_claimed_to_be_unsent() -> None:
    said = lost("interrupted", OSError("disk full"), Dispatched(), "compute-ops")
    assert said.endswith("No create request is known to have made anything.")
