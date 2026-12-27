#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_search_refusals.py
"""Invalid usage and settings are refused before any credential or network use."""

from typing import TYPE_CHECKING

import pytest
from cli_search_support import GPU, READ, World

if TYPE_CHECKING:
    from pathlib import Path

CONFIG: dict[str, object] = {**READ, **GPU, "new_volume_gb": 8}
USAGE = [
    "--volume-offers --gpu-count 1",
    "--volume-offers --gpu-model RTX",
    "--volume-offers --volume vast:55",
    "--volume-offers --filter vast.verified=true",
    "--new-volume-gb 8",
    "--volume other:55",
    "--volume 55",
    "--volume vast:",
    "--volume vast:05",
    "--volume vast:0",
    "--filter vast.unknown=1",
    "--filter vast.machine_id=1 --filter vast.machine_id=2",
    "--gpu-count 0",
    "--min-gpu-ram-gb nan",
    "--disk-gb many",
]


@pytest.mark.parametrize(
    "args",
    [*(f"--provider vast {tail}" for tail in USAGE), "--provider other", "--json"],
)
def test_invalid_usage_exits_two_without_external_access(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], args: str
) -> None:
    world = World(tmp_path, capsys)
    code, out, err = world.run(CONFIG, *args.split())
    assert (code, out) == (2, "")
    assert err
    assert (world.entries, world.opened, world.wire.requests) == ([], 0, [])


@pytest.mark.parametrize(
    ("config", "mode", "named"),
    [
        ({**READ}, "--json", "gpu_count"),
        ({**CONFIG, "gpu_count": -1}, "--json", "gpu_count"),
        ({**READ}, "--volume-offers", "new_volume_gb"),
        ({**CONFIG, "providers": "CHANGE_ME"}, "--json", "providers"),
        (None, "--json", "init-config"),
    ],
)
def test_unusable_settings_exit_one_without_external_access(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    config: dict[str, object] | None,
    mode: str,
    named: str,
) -> None:
    world = World(tmp_path, capsys)
    code, out, err = world.run(config, "--provider", "vast", mode)
    assert (code, out) == (1, "")
    assert named in err
    assert (world.entries, world.opened) == ([], 0)


def test_help_documents_filters_without_reading_anything(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    world = World(tmp_path, capsys)
    code, out, _ = world.run(None, "--help")
    assert code == 0
    assert "vast.min_reliability" in out
    assert "vast.location" in out
    assert "vast.verification (instances)" in out
    assert "unverified or unknown" in out
    assert (world.entries, world.opened) == ([], 0)
