#!/usr/bin/env python3
# Check a carried pin is used only after the provider confirms it right now.
"""Exact match runs once on a private record; any mismatch runs nothing at all."""

from typing import TYPE_CHECKING

import pytest
from checked_provider import ScriptedVerifier, instance_at, provider
from checked_support import PIN_LINE, RecordingRunner, kept_pin
from pin_support import slot_file
from state_fixtures import viewed

from compute_ops.core.state.pins import host_key
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.vast.checked_connection import run_checked
from compute_ops.providers.vast.instance_states import InstanceAbsentError

pytest_plugins = ("carried_pin_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from retrieval_support import Pinned

ABSENT = '{"instances": null}'


def saved_row(held: Pinned) -> object:
    """Read the recorded key row, which no refusal may touch."""
    with viewed(held.bound.root) as db:
        return host_key(db, 1)


@pytest.mark.parametrize("carried", [True, False])
def test_an_exact_match_runs_once_against_a_private_record(
    tmp_path: Path, *, carried: bool
) -> None:
    held = kept_pin(tmp_path, carried=carried)
    access, transport = provider(held)
    runner = RecordingRunner()
    result = run_checked(access, held.identity, "uptime", runner)
    assert result.stdout == "done"
    command = runner.commands[0]
    assert len(runner.commands) == 1
    assert command[:3] == ["ssh", "-F", "/dev/null"]
    assert "StrictHostKeyChecking=yes" in command
    assert "Port=100" in command
    assert not {"-p", "-P"} & set(command)
    assert command[-2:] == ["root@proxy", "uptime"]
    assert runner.records == [PIN_LINE]
    assert runner.modes == [0o600]
    assert not runner.paths[0].parent.exists()
    assert runner.paths[0].parent.parent == access.workspace
    assert [r.url.rpartition("/api/")[2] for r in transport.requests] == [
        "v0/instances/9/"
    ]
    assert isinstance(access.verify, ScriptedVerifier)
    assert access.verify.clients == [access.client]
    assert slot_file(held.bound.root).read_text() == PIN_LINE


@pytest.mark.parametrize(
    ("instance", "error"),
    [
        (ABSENT, InstanceAbsentError),
        (instance_at("proxy", 100, number=10), UnverifiedPinError),
        (instance_at("elsewhere", 100), UnverifiedPinError),
        (instance_at("proxy", 101), UnverifiedPinError),
        (instance_at("proxy", 0), UnverifiedPinError),
        (instance_at("Proxy", 100), UnverifiedPinError),
        (instance_at("proxy,*", 100), UnverifiedPinError),
        (instance_at("-oProxyCommand=x", 100), UnverifiedPinError),
        (instance_at("proxy:100", 100), UnverifiedPinError),
    ],
)
def test_a_provider_answer_that_is_not_the_pinned_endpoint_runs_nothing(
    cloned_pin: Pinned, instance: str, error: type[Exception]
) -> None:
    held = cloned_pin
    before = saved_row(held)
    access, _ = provider(held, instance=instance)
    runner = RecordingRunner()
    with pytest.raises(error):
        run_checked(access, held.identity, "uptime", runner)
    assert runner.commands == []
    assert saved_row(held) == before
    assert slot_file(held.bound.root).read_text() == PIN_LINE
