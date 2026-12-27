#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_linked_state_create.py
"""State is created through a link which leaves the storage holding it."""

from typing import TYPE_CHECKING

import pytest
from cli_ancestor_support import search_only
from cli_rent_support import Machine
from cli_resource_action_support import Desk
from cli_storage_support import DECLARES
from destroy_support import site
from fake_transport import ScriptedTransport, ok
from link_support import linked
from vast_adoption_support import later_page

from compute_ops.cli.resource_action_records import adopt_command

if TYPE_CHECKING:
    from pathlib import Path


def _arranged(folder: Path, *, final: bool) -> tuple[Path, Path]:
    """Return a configured state path and where it leads.

    The directory above the real storage cannot be read, so the storage is not
    above the configured path.
    """
    home = folder / "locked" / "home"
    home.mkdir(parents=True)
    real = home / "state"
    if final:
        real.mkdir(mode=0o700)
        return linked(folder / "link", real), real
    return linked(folder / "link", home) / "state", real


def _shown(stderr: str, configured: Path, real: Path) -> None:
    assert f"No records were found in the state directory:\n  {real}\n" in stderr
    assert f"through a symbolic link:\n  {configured}\n" in stderr
    assert DECLARES in stderr
    assert "still exists.\n\n" in stderr
    assert (real / "active").is_dir()


@pytest.mark.parametrize("final", [False, True], ids=["ancestor", "final"])
def test_a_first_rental_creates_state_at_the_real_path(
    tmp_path: Path, *, final: bool
) -> None:
    machine = Machine(tmp_path, lambda _: "yes")
    configured, real = _arranged(tmp_path, final=final)
    with search_only(real.parent.parent):
        done = machine.run("vast:77", "--yes", state_dir=str(configured))
    assert done.exit_code == 0, done.stderr
    _shown(done.stderr, configured, real)
    assert machine.creates() == 1


@pytest.mark.parametrize("final", [False, True], ids=["ancestor", "final"])
def test_a_first_adoption_creates_state_at_the_real_path(
    tmp_path: Path, *, final: bool
) -> None:
    proof = site(tmp_path / "site").bound.account
    wire = ScriptedTransport([ok(text) for text in later_page() * 2])
    configured, real = _arranged(tmp_path, final=final)
    at = Desk(tmp_path, configured, wire, proof, ["yes", "yes"])
    with search_only(real.parent.parent):
        done = at.invoke(adopt_command, "--instance", "vast:9")
    assert done.exit_code == 0, done.stderr
    _shown(done.stderr, configured, real)


def test_a_broken_link_never_becomes_new_state(tmp_path: Path) -> None:
    machine = Machine(tmp_path, lambda _: "yes")
    root = linked(tmp_path / "link", tmp_path / "gone")
    done = machine.run("vast:77", "--yes", state_dir=str(root))
    assert done.exit_code == 1
    assert "Cannot use state directory" in done.stderr
    assert "No records were found" not in done.stderr
    assert not (tmp_path / "gone").exists()
    assert machine.untouched() == []
