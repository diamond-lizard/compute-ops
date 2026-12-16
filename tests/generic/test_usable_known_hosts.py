#!/usr/bin/env python3
# Check only slot-level refusals turn a known-hosts lookup into no path.
"""Tests that an installation-level refusal is never read as an unusable pin."""

from dataclasses import replace
from pathlib import Path

import pytest
from bootstrap_support import HOST, PORT
from pin_support import fingerprints
from retrieval_support import pinned

from vast_engine.ssh_target import SshTarget
from vast_engine.state.schema import StateError
from vast_engine.usable_known_hosts import usable_known_hosts


def test_an_installation_failure_while_reading_is_not_a_missing_pin(
    tmp_path: Path,
) -> None:
    held = pinned(tmp_path)
    root = held.bound.root

    def vanish(path: Path) -> tuple[str, ...]:
        found = fingerprints(path)
        root.rename(tmp_path / "moved")
        return found

    lookup = replace(held.lookup, reader=vanish)
    target = SshTarget(held.identity, HOST, PORT, private_key_path=Path("/keys/k"))
    with pytest.raises(StateError, match="Cannot guard"):
        usable_known_hosts(lookup, target)
