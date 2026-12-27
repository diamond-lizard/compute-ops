#!/usr/bin/env python3
# Check the choice of a durable ancestor with make pytest.
"""Permissions are real on disposable directories; mount edges are injected."""

from typing import TYPE_CHECKING

import pytest
from cli_ancestor_support import mounted_at, search_only
from cli_restore_support import Machine, plain_backup
from cli_storage_support import printed
from restore_install_support import gate
from state_support import ACCOUNT

from compute_ops.cli.ancestor_climb import ClimbStop
from compute_ops.cli.durable_ancestor import durable_ancestor
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.types import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_the_choice_climbs_to_the_mount_edge_and_no_further(tmp_path: Path) -> None:
    disk = tmp_path / "disk"
    home = disk / "users" / "home"
    home.mkdir(parents=True)
    fs = mounted_at(disk, disk / "users", home)
    found = durable_ancestor(home / "absent" / "state", fs)
    assert (found.path, found.stop) == (disk, ClimbStop.MOUNT_EDGE)
    assert not found.requires_declaration


def test_an_unreadable_directory_ends_the_climb_below_it(tmp_path: Path) -> None:
    disk = tmp_path / "disk"
    home = disk / "locked" / "home"
    (home / "user").mkdir(parents=True)
    fs = mounted_at(disk, disk / "locked", home, home / "user")
    with search_only(disk / "locked"):
        found = durable_ancestor(home / "user" / "state", fs)
    assert (found.path, found.stop) == (home, ClimbStop.UNREADABLE)
    assert found.requires_declaration


def test_a_linked_path_yields_the_real_directory(tmp_path: Path) -> None:
    disk = tmp_path / "disk"
    (disk / "real").mkdir(parents=True)
    link = tmp_path / "link"
    link.symlink_to(disk / "real")
    fs = mounted_at(disk, disk / "real")
    assert durable_ancestor(link / "state", fs).path == disk


def test_a_state_directory_that_is_a_mount_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "state"
    root.mkdir()
    with pytest.raises(StateError, match="is a mount point"):
        durable_ancestor(root, mounted_at(root))


def test_an_unreadable_parent_leaves_nothing_to_declare(tmp_path: Path) -> None:
    parent = tmp_path / "locked"
    parent.mkdir()
    with search_only(parent), pytest.raises(PermissionError):
        durable_ancestor(parent / "state", native_filesystem())


def test_restore_installs_under_the_declared_lower_directory(tmp_path: Path) -> None:
    home = tmp_path / "locked" / "home"
    home.mkdir(parents=True)
    backup = plain_backup(tmp_path)
    machine = Machine(home, proof=ACCOUNT)
    with search_only(home.parent):
        shown = durable_ancestor(machine.root, native_filesystem())
        result = machine.run("--from", str(backup))
    assert (result.exit_code, machine.asked) == (5, 1), result.stdout + result.stderr
    assert (shown.path, shown.stop) == (home, ClimbStop.UNREADABLE)
    assert printed(shown) in result.stderr
    assert len(gate(machine.root)) == 1
