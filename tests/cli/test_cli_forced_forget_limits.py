#!/usr/bin/env python3
# Check what --force never overrides.
"""Real commands and state; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_records_support import refusal
from cli_forced_forget_support import operator, recorded_instance, requests

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from pathlib import Path


def test_no_record_and_a_busy_state_are_not_overridden(tmp_path: Path) -> None:
    place = recorded_instance(tmp_path)
    unknown = refusal(
        operator(place, tmp_path), forget_command, "--instance", "vast:42", "--force"
    )
    assert "no local record mentions 42" in unknown
    at = operator(place, tmp_path)
    with writer(place.access.root):
        busy = refusal(at, forget_command, "--instance", "vast:9", "--force")
    assert "busy" in busy
    assert "--force" not in busy + unknown


@pytest.mark.parametrize(
    "selector",
    [("--volume", "vast:11"), ("--rental-attempt", "0" * 32)],
)
def test_force_is_for_instances_only(tmp_path: Path, selector: tuple[str, str]) -> None:
    place = recorded_instance(tmp_path)
    at = operator(place, tmp_path)
    done = at.invoke(forget_command, *selector, "--force")
    assert done.exit_code == 2, done.stderr
    assert "--force applies only to --instance" in done.stderr
    assert requests(at) == []
