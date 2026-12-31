#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_refusals.py
"""Bad selectors and incomplete failure settings stop before any outside call."""

from typing import TYPE_CHECKING

import pytest
from cli_rent_support import Machine

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    "args",
    [
        ("other:77",),
        ("vast:first",),
        ("vast:77", "--volume", "vast:9", "--create-volume"),
        ("vast:77", "--volume", "other:9"),
        ("vast:77", "--volume", "vast:x"),
        ("vast:77", "--volume-offer", "vast:333"),
        ("vast:77", "--new-volume-gb", "8"),
        ("vast:77", "--gpu-count", "0"),
        ("vast:77", "--create-volume", "--mount-path", "data"),
    ],
)
def test_bad_usage_exits_2_and_touches_nothing(
    tmp_path: Path, args: tuple[str, ...]
) -> None:
    machine = Machine(tmp_path)
    done = machine.run(*args, "--yes", new_volume_gb=8)
    assert done.exit_code == 2, done.stderr
    assert machine.untouched() == []


@pytest.mark.parametrize(
    ("args", "key"),
    [
        ((), "cleanup_destroy_attempts"),
        ((), "cleanup_destroy_wait_seconds"),
        ((), "unclear_outcome_wait_seconds"),
        ((), "lock_wait_seconds"),
        (("--create-volume",), "mount_path"),
        (("--create-volume",), "new_volume_gb"),
        (("--volume", "vast:9"), "mount_timeout_seconds"),
    ],
)
def test_a_missing_failure_setting_is_named_before_spending(
    tmp_path: Path, args: tuple[str, ...], key: str
) -> None:
    machine = Machine(tmp_path)
    settings = {"mount_path": "/data", "new_volume_gb": 8, key: "CHANGE_ME"}
    done = machine.run("vast:77", *args, "--yes", **settings)
    assert done.exit_code == 1
    assert key in done.stderr
    assert machine.untouched() == []


def test_a_size_or_mount_path_alone_attaches_nothing(tmp_path: Path) -> None:
    machine = Machine(tmp_path)
    args = ("vast:77", "--yes", "--mount-path", "/data")
    done = machine.run(*args, new_volume_gb=8)
    assert done.exit_code == 0, done.stderr
    assert "no persistent volume" in done.stderr
    assert "Attached volume" not in done.stdout


def test_a_capacity_price_which_does_not_fit_the_size_is_refused_before_spending(
    tmp_path: Path,
) -> None:
    machine = Machine(tmp_path)
    args = ("--create-volume", "--new-volume-gb", "8", "--mount-path", "/data")
    done = machine.run("vast:77", *args, "--yes")
    assert done.exit_code == 1, done.stderr
    assert "no single eligible capacity offer" in done.stderr
    assert machine.creates() == 0


@pytest.mark.parametrize("name", ["key", "key.pub"])
def test_an_unreadable_key_half_sends_nothing(tmp_path: Path, name: str) -> None:
    machine = Machine(tmp_path)
    (tmp_path / name).unlink()
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1
    assert "key" in done.stderr
    assert machine.creates() == 0


@pytest.mark.parametrize(
    ("offer", "why"),
    [("other:77", "only vast instance offers"), ("vast:x", "expected a")],
)
def test_a_refused_offer_is_named_as_the_offer(
    tmp_path: Path, offer: str, why: str
) -> None:
    done = Machine(tmp_path).run(offer)
    assert f"Invalid value for OFFER: {why}" in done.stderr
