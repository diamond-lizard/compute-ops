#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_search_failures.py
"""A failed external read leaves stdout empty and releases what it opened."""

from typing import TYPE_CHECKING

from cli_search_support import ENTRY, GPU, READ, World
from cli_search_wire import VOLUMES

from compute_ops.core.credential_errors import EntryUnreadableError

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def test_unobserved_volume_is_refused_before_quotes_are_requested(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    world = World(tmp_path, capsys)
    world.wire.volumes = []
    code, out, err = world.run(
        {**READ, **GPU}, "--provider", "vast", "--volume", "vast:55", "--json"
    )
    assert (code, out) == (1, "")
    assert "volume vast:55 could not be verified" in err
    assert world.wire.routes() == [VOLUMES]
    assert (world.opened, world.closed) == (1, 1)


def test_provider_refusal_names_its_cause(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    world = World(tmp_path, capsys)
    world.wire.status = 401
    code, out, err = world.run({**READ, **GPU}, "--provider", "vast", "--json")
    assert (code, out) == (1, "")
    assert "instance search failed: auth" in err
    assert (world.opened, world.closed) == (1, 1)


def test_unreadable_credential_opens_no_transport(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    error = EntryUnreadableError(ENTRY, "no such entry")
    world = World(tmp_path, capsys, key_error=error)
    code, out, err = world.run({**READ, **GPU}, "--provider", "vast")
    assert (code, out) == (1, "")
    assert "could not read your vast.ai API key" in err
    assert (world.entries, world.opened) == ([ENTRY], 0)
