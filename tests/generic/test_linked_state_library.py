#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_linked_state_library.py
"""Library calls work where the state root really leads."""

from typing import TYPE_CHECKING

import pytest
from installation_support import install
from library_api_support import empty_account
from link_support import linked, retargeting
from restore_install_script import clock
from state_support import ACCOUNT

from compute_ops.api import LocalState, RetryConfig, open_vast_session
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_paths import slot_path
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.maintenance import DurableStorage, bind_state
from compute_ops.types import StateError

if TYPE_CHECKING:
    from pathlib import Path

RETRY = RetryConfig(initial_backoff_seconds=1, max_backoff_seconds=1, max_attempts=1)


def test_a_session_keeps_the_directory_found_when_it_opened(tmp_path: Path) -> None:
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()
    root = linked(tmp_path / "link", first)
    local = LocalState(root, clock())
    with open_vast_session("not-a-real-key", local, RETRY) as session:
        retargeting(root, second)()
        assert session.state.root == first


def test_known_hosts_paths_name_the_real_directory(tmp_path: Path) -> None:
    real = tmp_path / "real"
    install(real)
    with writer(linked(tmp_path / "link", real)) as owner:
        assert slot_path(owner, 1) == real / "active" / "known-hosts" / slot_name(1)


@pytest.mark.parametrize("final", [False, True], ids=["ancestor", "final"])
def test_binding_compares_the_ancestor_with_the_real_root(
    tmp_path: Path, *, final: bool
) -> None:
    disk = tmp_path / "disk"
    (disk / "state").mkdir(parents=True, mode=0o700)
    side = tmp_path / "side"
    side.mkdir()
    if final:
        root = linked(side / "link", disk / "state")
    else:
        root = linked(side / "link", disk) / "state"
    with pytest.raises(StateError, match="above"):
        bind_state(empty_account(root, ACCOUNT), DurableStorage(side))
    assert not (disk / "state" / "writer.lock").exists()
    bind_state(empty_account(root, ACCOUNT), DurableStorage(disk))
    assert (disk / "state" / "active").is_dir()
